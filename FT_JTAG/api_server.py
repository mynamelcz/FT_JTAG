"""
HTTP JSON API for FT_JTAG online debug workflows.

The server intentionally uses only the Python standard library so it can run
in lab environments without extra web dependencies.
"""

from __future__ import annotations

import argparse
import json
import threading
from collections.abc import Iterable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from .jtag_riscv import RV_JTAG


DEFAULT_SNAPSHOT_REGISTERS = ["pc", "x1_ra", "x2_sp", "x8_s0", "x10_a0", "x11_a1"]


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def _hex(value: Optional[int], min_width: int = 0) -> Optional[str]:
    if value is None:
        return None
    if value < 0:
        return f"-0x{(-value):x}"
    width = max(min_width, ((value.bit_length() + 3) // 4))
    width = max(width, 1)
    return f"0x{value:0{width}x}"


def _parse_bool(value: Any, field_name: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "on"}:
            return True
        if normalized in {"0", "false", "no", "off"}:
            return False
    raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", f"{field_name} must be a boolean")


def _parse_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool):
        raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", f"{field_name} must be an integer")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value.strip(), 0)
        except ValueError as exc:
            raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", f"{field_name} must be an integer") from exc
    raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", f"{field_name} must be an integer")


def _parse_optional_int(value: Any, field_name: str) -> Optional[int]:
    if value is None:
        return None
    return _parse_int(value, field_name)


def _parse_string(value: Any, field_name: str) -> str:
    if isinstance(value, str) and value.strip():
        return value.strip()
    raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", f"{field_name} must be a non-empty string")


def _parse_register_value(value: int) -> Dict[str, Any]:
    return {
        "value": value,
        "value_hex": _hex(value, 8),
    }


def _parse_memory_payload(body: Dict[str, Any]) -> bytes:
    if "data" in body:
        payload = body["data"]
        if isinstance(payload, str):
            payload = payload.strip()
            if payload.startswith("0x"):
                payload = payload[2:]
            payload = payload.replace(" ", "")
            if len(payload) % 2 != 0:
                raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", "data hex string must have even length")
            try:
                return bytes.fromhex(payload)
            except ValueError as exc:
                raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", "data must be a byte list or hex string") from exc
        if isinstance(payload, Iterable):
            data = []
            for index, item in enumerate(payload):
                byte_value = _parse_int(item, f"data[{index}]")
                if byte_value < 0 or byte_value > 0xFF:
                    raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", f"data[{index}] must be in range 0..255")
                data.append(byte_value)
            return bytes(data)

    if "data_hex" in body:
        return _parse_memory_payload({"data": body["data_hex"]})

    raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", "memory write requires data or data_hex")


class DebugSession:
    def __init__(self, jtag_factory=RV_JTAG):
        self._jtag_factory = jtag_factory
        self._lock = threading.RLock()
        self._jtag = None

    def _require_session(self):
        if self._jtag is None:
            raise ApiError(HTTPStatus.CONFLICT, "session_not_open", "debug session is not open")
        return self._jtag

    def _serialize_status(self, status: Dict[str, Any]) -> Dict[str, Any]:
        result = dict(status)
        if "inf_manufld" in result:
            result["inf_manufld_hex"] = _hex(result["inf_manufld"])
        if "inf_sbasize" in result:
            result["inf_sbasize_hex"] = _hex(result["inf_sbasize"])
        return result

    def status(self) -> Dict[str, Any]:
        with self._lock:
            if self._jtag is None:
                return {
                    "link_open": False,
                    "cpu_connected": False,
                    "cpu_state": "disconnected",
                    "link_config": {},
                }
            return self._serialize_status(self._jtag.get_status())

    def open(self, config: Dict[str, Any], connect_cpu: bool = True) -> Dict[str, Any]:
        with self._lock:
            self.close()
            jtag = self._jtag_factory()
            try:
                jtag.open_device(**config)
                if connect_cpu:
                    jtag.init_jtag()
                self._jtag = jtag
            except Exception:
                try:
                    jtag.close_device()
                except Exception:
                    pass
                raise
            return self.status()

    def close(self) -> Dict[str, Any]:
        with self._lock:
            if self._jtag is not None:
                self._jtag.close_device()
            self._jtag = None
            return {
                "link_open": False,
                "cpu_connected": False,
                "cpu_state": "disconnected",
                "link_config": {},
            }

    def cpu_state(self) -> Dict[str, Any]:
        with self._lock:
            jtag = self._require_session()
            state_name = jtag.cpu_state_name()
            state_code = jtag.cpu_state()
            return {
                "state": state_name,
                "state_code": state_code,
                "halted": state_name == "halted",
            }

    def halt(self) -> Dict[str, Any]:
        with self._lock:
            jtag = self._require_session()
            jtag.halt()
            return self.cpu_state()

    def run(self) -> Dict[str, Any]:
        with self._lock:
            jtag = self._require_session()
            jtag.run()
            return self.cpu_state()

    def reset(self, halt: bool = False) -> Dict[str, Any]:
        with self._lock:
            jtag = self._require_session()
            jtag.reset(halt=halt)
            return self.cpu_state()

    def reset_halt(self, timeout_ms: int = 1000) -> Dict[str, Any]:
        with self._lock:
            jtag = self._require_session()
            halted = jtag.reset_and_halt(timeout_ms=timeout_ms)
            response = self.cpu_state()
            response["reset_halted"] = halted
            try:
                response["pc"] = _parse_register_value(jtag.get_pc())
            except Exception:
                response["pc"] = None
            return response

    def step(self) -> Dict[str, Any]:
        with self._lock:
            jtag = self._require_session()
            success = jtag.step()
            response = {
                "stepped": success,
                "state": jtag.cpu_state_name(),
            }
            try:
                pc = jtag.read_core_reg("pc")
                response["pc"] = _parse_register_value(pc)
            except Exception:
                response["pc"] = None
            return response

    def run_until_halt(self, timeout_ms: int = 1000, poll_interval_ms: int = 1, resume: bool = True) -> Dict[str, Any]:
        with self._lock:
            jtag = self._require_session()
            result = jtag.run_until_halt(
                timeout_ms=timeout_ms,
                poll_interval_ms=poll_interval_ms,
                resume=resume,
            )
            if result.get("pc") is not None:
                result["pc"] = _parse_register_value(result["pc"])
            result["state"] = jtag.cpu_state_name()
            return result

    def read_register(self, name: Optional[str] = None, addr: Optional[int] = None) -> Dict[str, Any]:
        with self._lock:
            jtag = self._require_session()
            if name is None and addr is None:
                raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", "register read requires name or addr")
            if name is not None:
                value = jtag.read_core_reg(name)
                return {
                    "name": name,
                    **_parse_register_value(value),
                }
            value = jtag.read_core_reg_by_addr(addr)
            return {
                "addr": addr,
                "addr_hex": _hex(addr, 4),
                **_parse_register_value(value),
            }

    def write_register(self, value: int, name: Optional[str] = None, addr: Optional[int] = None) -> Dict[str, Any]:
        with self._lock:
            jtag = self._require_session()
            if name is None and addr is None:
                raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", "register write requires name or addr")
            if name is not None:
                jtag.write_core_reg(name, value)
                return self.read_register(name=name)
            jtag.write_core_reg_by_addr(addr, value)
            return self.read_register(addr=addr)

    def read_registers(self, names: Iterable[str]) -> Dict[str, Any]:
        with self._lock:
            jtag = self._require_session()
            registers = {}
            for name in names:
                value = jtag.read_core_reg(name)
                registers[name] = _parse_register_value(value)
            return {"registers": registers}

    def read_memory(self, address: int, length: int) -> Dict[str, Any]:
        with self._lock:
            jtag = self._require_session()
            if length < 0:
                raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", "length must be >= 0")
            data = bytes(jtag.read_mem(address, length))
            return {
                "address": address,
                "address_hex": _hex(address, 8),
                "length": len(data),
                "data": list(data),
                "data_hex": data.hex(),
            }

    def write_memory(self, address: int, data: bytes) -> Dict[str, Any]:
        with self._lock:
            jtag = self._require_session()
            jtag.write_mem(address, data)
            return self.read_memory(address, len(data))

    def load_image(
        self,
        path: str,
        image_format: Optional[str] = None,
        address: Optional[int] = None,
        set_pc: bool = True,
        verify: bool = True,
        chunk_size: int = 1024,
        halt: bool = True,
    ) -> Dict[str, Any]:
        with self._lock:
            jtag = self._require_session()
            result = jtag.load_image(
                path=path,
                image_format=image_format,
                base_address=address,
                set_pc=set_pc,
                verify=verify,
                chunk_size=chunk_size,
                halt=halt,
            )
            if result.get("pc") is not None:
                result["pc"] = _parse_register_value(result["pc"])
            return result

    def verify_image(
        self,
        path: str,
        image_format: Optional[str] = None,
        address: Optional[int] = None,
        chunk_size: int = 1024,
    ) -> Dict[str, Any]:
        with self._lock:
            jtag = self._require_session()
            return jtag.verify_image(
                path=path,
                image_format=image_format,
                base_address=address,
                chunk_size=chunk_size,
            )

    def snapshot(
        self,
        register_names: Optional[Iterable[str]] = None,
        memory_spec: Optional[Dict[str, int]] = None,
        include_hart_id: bool = True,
    ) -> Dict[str, Any]:
        with self._lock:
            jtag = self._require_session()
            snapshot = {
                "session": self.status(),
                "registers": {},
            }

            register_names = list(register_names or DEFAULT_SNAPSHOT_REGISTERS)
            for name in register_names:
                snapshot["registers"][name] = _parse_register_value(jtag.read_core_reg(name))

            if include_hart_id:
                hart_id = jtag.read_hard_id()
                snapshot["hart_id"] = _parse_register_value(hart_id)

            if memory_spec is not None:
                snapshot["memory"] = self.read_memory(memory_spec["address"], memory_spec["length"])

            return snapshot


class FTJTAGHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, server_address, RequestHandlerClass=None, session: Optional[DebugSession] = None):
        if RequestHandlerClass is None:
            RequestHandlerClass = FTJTAGRequestHandler
        self.session = session or DebugSession()
        super().__init__(server_address, RequestHandlerClass)


class FTJTAGRequestHandler(BaseHTTPRequestHandler):
    server_version = "FTJTAGHTTP/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        return

    def do_OPTIONS(self):
        self.send_response(HTTPStatus.NO_CONTENT)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def _dispatch(self, method: str):
        try:
            parsed = urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            body = self._read_json_body() if method == "POST" else {}

            if method == "GET" and path == "/api/health":
                self._send_json(HTTPStatus.OK, {"ok": True, "data": {"service": "ft_jtag_online_debug"}})
                return

            if method == "GET" and path == "/api/session":
                self._send_json(HTTPStatus.OK, {"ok": True, "data": self.server.session.status()})
                return

            if method == "GET" and path == "/api/cpu/state":
                self._send_json(HTTPStatus.OK, {"ok": True, "data": self.server.session.cpu_state()})
                return

            if method == "GET" and path == "/api/debug/snapshot":
                self._send_json(HTTPStatus.OK, {"ok": True, "data": self.server.session.snapshot()})
                return

            if method == "POST" and path == "/api/session/open":
                connect_cpu = True if "connect_cpu" not in body else _parse_bool(body["connect_cpu"], "connect_cpu")
                config = {
                    "usb_drv": _parse_int(body["usb_drv"], "usb_drv") if "usb_drv" in body else 0,
                    "ft_serial": body.get("ft_serial"),
                    "ft_description": body.get("ft_description"),
                    "khz": _parse_int(body["khz"], "khz") if "khz" in body else 1000,
                    "cjtag_en": _parse_bool(body["cjtag_en"], "cjtag_en") if "cjtag_en" in body else False,
                    "latency_ms": _parse_int(body["latency_ms"], "latency_ms") if "latency_ms" in body else 2,
                    "usb_buffer_size": _parse_int(body["usb_buffer_size"], "usb_buffer_size")
                    if "usb_buffer_size" in body
                    else 0x10000,
                    "activity_led": _parse_bool(body["activity_led"], "activity_led")
                    if "activity_led" in body
                    else False,
                }
                self._send_json(HTTPStatus.OK, {"ok": True, "data": self.server.session.open(config, connect_cpu)})
                return

            if method == "POST" and path == "/api/session/close":
                self._send_json(HTTPStatus.OK, {"ok": True, "data": self.server.session.close()})
                return

            if method == "POST" and path == "/api/cpu/halt":
                self._send_json(HTTPStatus.OK, {"ok": True, "data": self.server.session.halt()})
                return

            if method == "POST" and path == "/api/cpu/run":
                self._send_json(HTTPStatus.OK, {"ok": True, "data": self.server.session.run()})
                return

            if method == "POST" and path == "/api/cpu/reset":
                halt = _parse_bool(body["halt"], "halt") if "halt" in body else False
                self._send_json(HTTPStatus.OK, {"ok": True, "data": self.server.session.reset(halt=halt)})
                return

            if method == "POST" and path == "/api/cpu/reset-halt":
                timeout_ms = _parse_int(body["timeout_ms"], "timeout_ms") if "timeout_ms" in body else 1000
                self._send_json(HTTPStatus.OK, {"ok": True, "data": self.server.session.reset_halt(timeout_ms)})
                return

            if method == "POST" and path == "/api/cpu/step":
                self._send_json(HTTPStatus.OK, {"ok": True, "data": self.server.session.step()})
                return

            if method == "POST" and path == "/api/cpu/run-until-halt":
                timeout_ms = _parse_int(body["timeout_ms"], "timeout_ms") if "timeout_ms" in body else 1000
                poll_interval_ms = (
                    _parse_int(body["poll_interval_ms"], "poll_interval_ms") if "poll_interval_ms" in body else 1
                )
                resume = _parse_bool(body["resume"], "resume") if "resume" in body else True
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "data": self.server.session.run_until_halt(
                            timeout_ms=timeout_ms,
                            poll_interval_ms=poll_interval_ms,
                            resume=resume,
                        ),
                    },
                )
                return

            if method == "POST" and path == "/api/registers/read":
                name = body.get("name")
                addr = _parse_optional_int(body.get("addr"), "addr")
                self._send_json(
                    HTTPStatus.OK,
                    {"ok": True, "data": self.server.session.read_register(name=name, addr=addr)},
                )
                return

            if method == "POST" and path == "/api/registers/write":
                name = body.get("name")
                addr = _parse_optional_int(body.get("addr"), "addr")
                value = _parse_int(body.get("value"), "value")
                self._send_json(
                    HTTPStatus.OK,
                    {"ok": True, "data": self.server.session.write_register(value=value, name=name, addr=addr)},
                )
                return

            if method == "POST" and path == "/api/registers/read-many":
                names = body.get("names")
                if not isinstance(names, list) or not names:
                    raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", "names must be a non-empty list")
                self._send_json(HTTPStatus.OK, {"ok": True, "data": self.server.session.read_registers(names)})
                return

            if method == "POST" and path == "/api/memory/read":
                address = _parse_int(body.get("address"), "address")
                length = _parse_int(body.get("length"), "length")
                self._send_json(
                    HTTPStatus.OK,
                    {"ok": True, "data": self.server.session.read_memory(address, length)},
                )
                return

            if method == "POST" and path == "/api/memory/write":
                address = _parse_int(body.get("address"), "address")
                data = _parse_memory_payload(body)
                self._send_json(
                    HTTPStatus.OK,
                    {"ok": True, "data": self.server.session.write_memory(address, data)},
                )
                return

            if method == "POST" and path == "/api/image/load":
                path_value = _parse_string(body.get("path"), "path")
                image_format = body.get("format") or body.get("image_format")
                address = _parse_optional_int(body.get("address"), "address")
                set_pc = _parse_bool(body["set_pc"], "set_pc") if "set_pc" in body else True
                verify = _parse_bool(body["verify"], "verify") if "verify" in body else True
                halt = _parse_bool(body["halt"], "halt") if "halt" in body else True
                chunk_size = _parse_int(body["chunk_size"], "chunk_size") if "chunk_size" in body else 1024
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "data": self.server.session.load_image(
                            path=path_value,
                            image_format=image_format,
                            address=address,
                            set_pc=set_pc,
                            verify=verify,
                            chunk_size=chunk_size,
                            halt=halt,
                        ),
                    },
                )
                return

            if method == "POST" and path == "/api/image/verify":
                path_value = _parse_string(body.get("path"), "path")
                image_format = body.get("format") or body.get("image_format")
                address = _parse_optional_int(body.get("address"), "address")
                chunk_size = _parse_int(body["chunk_size"], "chunk_size") if "chunk_size" in body else 1024
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "data": self.server.session.verify_image(
                            path=path_value,
                            image_format=image_format,
                            address=address,
                            chunk_size=chunk_size,
                        ),
                    },
                )
                return

            if method == "POST" and path == "/api/debug/snapshot":
                register_names = body.get("registers")
                if register_names is not None and not isinstance(register_names, list):
                    raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", "registers must be a list")
                memory = body.get("memory")
                memory_spec = None
                if memory is not None:
                    if not isinstance(memory, dict):
                        raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", "memory must be an object")
                    memory_spec = {
                        "address": _parse_int(memory.get("address"), "memory.address"),
                        "length": _parse_int(memory.get("length"), "memory.length"),
                    }
                include_hart_id = True
                if "include_hart_id" in body:
                    include_hart_id = _parse_bool(body["include_hart_id"], "include_hart_id")
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "data": self.server.session.snapshot(
                            register_names=register_names,
                            memory_spec=memory_spec,
                            include_hart_id=include_hart_id,
                        ),
                    },
                )
                return

            raise ApiError(HTTPStatus.NOT_FOUND, "not_found", f"unknown endpoint: {path}")
        except ApiError as exc:
            self._send_json(exc.status, {"ok": False, "error": {"code": exc.code, "message": exc.message}})
        except Exception as exc:
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"ok": False, "error": {"code": "internal_error", "message": str(exc)}},
            )

    def _read_json_body(self) -> Dict[str, Any]:
        content_length = int(self.headers.get("Content-Length", "0") or 0)
        if content_length <= 0:
            return {}
        raw_body = self.rfile.read(content_length)
        try:
            body = json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", "request body must be valid JSON") from exc
        if not isinstance(body, dict):
            raise ApiError(HTTPStatus.BAD_REQUEST, "bad_request", "request body must be a JSON object")
        return body

    def _send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def _send_json(self, status: int, payload: Dict[str, Any]):
        encoded = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        self.send_response(status)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


def create_server(host: str = "127.0.0.1", port: int = 8000, jtag_factory=RV_JTAG) -> FTJTAGHTTPServer:
    return FTJTAGHTTPServer((host, port), session=DebugSession(jtag_factory=jtag_factory))


def serve(host: str = "127.0.0.1", port: int = 8000, jtag_factory=RV_JTAG) -> FTJTAGHTTPServer:
    server = create_server(host=host, port=port, jtag_factory=jtag_factory)
    try:
        server.serve_forever()
    finally:
        server.session.close()
        server.server_close()
    return server


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="FT_JTAG online debug HTTP server")
    parser.add_argument("--host", default="127.0.0.1", help="Host interface to bind")
    parser.add_argument("--port", type=int, default=8000, help="TCP port to listen on")
    args = parser.parse_args(list(argv) if argv is not None else None)

    server = create_server(host=args.host, port=args.port)
    print(f"FT_JTAG online debug server listening on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.session.close()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
