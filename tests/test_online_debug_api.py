import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock
from urllib import error, request

from FT_JTAG import RV_JTAG
from FT_JTAG.api_server import create_server


class FakeRVJTAG:
    def __init__(self):
        self.link_open = False
        self.cpu_connected = False
        self.cpu_state_name_value = "running"
        self.link_config = {}
        self.inf_manufld = 0x123
        self.inf_sbasize = 32
        self.regs = {
            "pc": 0x1000,
            "x1_ra": 0x1111,
            "x2_sp": 0x2222,
            "x8_s0": 0x8888,
            "x10_a0": 0xAAAA,
            "x11_a1": 0xBBBB,
        }
        self.regs_by_addr = {0x7B1: self.regs["pc"]}
        self.memory = {}

    def open_device(self, **kwargs):
        self.link_open = True
        self.cpu_connected = False
        self.link_config = dict(kwargs)

    def close_device(self):
        self.link_open = False
        self.cpu_connected = False

    def init_jtag(self):
        self.cpu_connected = True

    def get_status(self):
        return {
            "link_open": self.link_open,
            "cpu_connected": self.cpu_connected,
            "cpu_state": self.cpu_state_name(),
            "inf_manufld": self.inf_manufld,
            "inf_sbasize": self.inf_sbasize,
            "link_config": dict(self.link_config),
        }

    def cpu_state(self):
        mapping = {
            "halted": 0,
            "reset": 1,
            "running": 3,
        }
        return mapping.get(self.cpu_state_name_value)

    def cpu_state_name(self):
        return self.cpu_state_name_value

    def halt(self, hartsello=0):
        self.cpu_state_name_value = "halted"

    def run(self, hartsello=0):
        self.cpu_state_name_value = "running"

    def reset(self, hartsello=0, halt=False):
        self.regs["pc"] = 0
        self.regs_by_addr[0x7B1] = 0
        self.cpu_state_name_value = "halted" if halt else "running"

    def step(self):
        if self.cpu_state_name_value != "halted":
            return False
        self.regs["pc"] += 4
        self.regs_by_addr[0x7B1] = self.regs["pc"]
        return True

    def get_pc(self):
        return self.regs["pc"]

    def reset_and_halt(self, timeout_ms=1000):
        self.reset(halt=True)
        return True

    def run_until_halt(self, timeout_ms=1000, poll_interval_ms=1, resume=True):
        if resume:
            self.run()
        self.cpu_state_name_value = "halted"
        return {
            "halted": True,
            "elapsed_ms": min(timeout_ms, 5),
            "timeout_ms": timeout_ms,
            "pc": self.regs["pc"],
        }

    def read_core_reg(self, name):
        return self.regs[name]

    def write_core_reg(self, name, value):
        self.regs[name] = value
        if name == "pc":
            self.regs_by_addr[0x7B1] = value

    def read_core_reg_by_addr(self, addr):
        return self.regs_by_addr.get(addr, 0)

    def write_core_reg_by_addr(self, addr, value):
        self.regs_by_addr[addr] = value

    def read_mem(self, address, length):
        return bytes(self.memory.get(address + index, 0) for index in range(length))

    def write_mem(self, address, data):
        for index, value in enumerate(bytes(data)):
            self.memory[address + index] = value

    def read_hard_id(self):
        return 7

    def load_image(
        self,
        path,
        image_format=None,
        base_address=None,
        set_pc=False,
        verify=False,
        chunk_size=1024,
        halt=True,
    ):
        payload = Path(path).read_bytes()
        address = base_address if base_address is not None else 0x80000000
        if halt:
            self.halt()
        self.write_mem(address, payload)
        if set_pc:
            self.write_core_reg("pc", address)
        return {
            "path": str(path),
            "format": image_format or "bin",
            "entry_point": address,
            "entry_point_hex": f"0x{address:08x}",
            "total_size": len(payload),
            "segments": [
                {"address": address, "address_hex": f"0x{address:08x}", "size": len(payload), "flags": 0}
            ],
            "programmed_segments": [
                {
                    "address": address,
                    "size": len(payload),
                    "chunks_written": 1,
                    "verify": {"verified": True},
                }
            ],
            "verified": True,
            "set_pc": set_pc,
            "cpu_state": self.cpu_state_name(),
            "pc": self.regs["pc"],
        }

    def verify_image(self, path, image_format=None, base_address=None, chunk_size=1024):
        payload = Path(path).read_bytes()
        address = base_address if base_address is not None else 0x80000000
        actual = self.read_mem(address, len(payload))
        return {
            "path": str(path),
            "format": image_format or "bin",
            "entry_point": address,
            "entry_point_hex": f"0x{address:08x}",
            "total_size": len(payload),
            "segments": [
                {"address": address, "address_hex": f"0x{address:08x}", "size": len(payload), "flags": 0}
            ],
            "verified": actual == payload,
            "verifications": [
                {
                    "verified": actual == payload,
                    "address": address,
                    "bytes_compared": len(payload),
                }
            ],
        }


class RVJTAGCompatibilityApiTests(unittest.TestCase):
    def test_documented_aliases_delegate_to_existing_methods(self):
        jtag = RV_JTAG()
        jtag.open_link = mock.Mock()
        jtag.close_link = mock.Mock()
        jtag.connet_cpu = mock.Mock()
        jtag.cpu_halt = mock.Mock()
        jtag.cpu_run = mock.Mock()
        jtag.cpu_reset_run = mock.Mock()
        jtag.cpu_reset_halt = mock.Mock()
        jtag.step_instruction = mock.Mock(return_value=True)

        jtag.open_device(ft_serial="TEST")
        jtag.close_device()
        jtag.init_jtag()
        jtag.connect_cpu()
        jtag.halt()
        jtag.run()
        jtag.reset()
        jtag.reset(halt=True)

        self.assertTrue(jtag.step())
        jtag.open_link.assert_called_once_with(ft_serial="TEST")
        jtag.close_link.assert_called_once_with()
        self.assertEqual(jtag.connet_cpu.call_count, 2)
        jtag.cpu_halt.assert_called_once_with(0)
        jtag.cpu_run.assert_called_once_with(0)
        jtag.cpu_reset_run.assert_called_once_with(0)
        jtag.cpu_reset_halt.assert_called_once_with(0)
        jtag.step_instruction.assert_called_once_with()

    def test_read_mem_and_write_mem_bridge_byte_helpers(self):
        jtag = RV_JTAG()
        jtag.read_bytes = mock.Mock(return_value=[0x11, 0x22, 0x33])
        jtag.write_bytes = mock.Mock()

        data = jtag.read_mem(0x1000, 3)
        jtag.write_mem(0x1000, b"\xAA\xBB")
        jtag.write_mem(0x1002, [0xCC, 0xDD])

        self.assertEqual(data, b"\x11\x22\x33")
        jtag.read_bytes.assert_called_once_with(0x1000, 3)
        jtag.write_bytes.assert_has_calls(
            [
                mock.call(0x1000, [0xAA, 0xBB]),
                mock.call(0x1002, [0xCC, 0xDD]),
            ]
        )

    def test_get_debug_snapshot_uses_status_and_register_helpers(self):
        jtag = RV_JTAG()
        jtag.dm = object()
        jtag._cpu_connected = True
        jtag.inf_manufld = 0x5A
        jtag.inf_sbasize = 32
        jtag.cpu_state_name = mock.Mock(return_value="halted")
        jtag.read_core_regs_by_name = mock.Mock(return_value={"pc": 0x1000})
        jtag.read_hard_id = mock.Mock(return_value=3)

        snapshot = jtag.get_debug_snapshot(register_names=["pc"])

        self.assertEqual(snapshot["cpu_state"], "halted")
        self.assertEqual(snapshot["registers"], {"pc": 0x1000})
        self.assertEqual(snapshot["hart_id"], 3)


class OnlineDebugApiServerTests(unittest.TestCase):
    def setUp(self):
        self.server = create_server(host="127.0.0.1", port=0, jtag_factory=FakeRVJTAG)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        host, port = self.server.server_address
        self.base_url = f"http://{host}:{port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def _request(self, method, path, payload=None):
        url = f"{self.base_url}{path}"
        data = None
        headers = {}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = request.Request(url, data=data, headers=headers, method=method)
        try:
            with request.urlopen(req, timeout=5) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_open_snapshot_and_memory_debug_flow(self):
        status, body = self._request(
            "POST",
            "/api/session/open",
            {
                "ft_serial": "FT123",
                "khz": "2000",
                "connect_cpu": True,
            },
        )
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertTrue(body["data"]["link_open"])
        self.assertEqual(body["data"]["link_config"]["ft_serial"], "FT123")

        status, body = self._request("POST", "/api/cpu/halt", {})
        self.assertEqual(status, 200)
        self.assertEqual(body["data"]["state"], "halted")

        status, body = self._request("POST", "/api/cpu/step", {})
        self.assertEqual(status, 200)
        self.assertTrue(body["data"]["stepped"])
        self.assertEqual(body["data"]["pc"]["value"], 0x1004)

        status, body = self._request(
            "POST",
            "/api/registers/write",
            {"name": "pc", "value": "0x2000"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["data"]["value"], 0x2000)

        status, body = self._request(
            "POST",
            "/api/memory/write",
            {"address": "0x80000000", "data_hex": "11223344"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["data"]["data_hex"], "11223344")

        status, body = self._request(
            "POST",
            "/api/debug/snapshot",
            {
                "registers": ["pc", "x1_ra"],
                "memory": {"address": "0x80000000", "length": 4},
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["data"]["registers"]["pc"]["value"], 0x2000)
        self.assertEqual(body["data"]["memory"]["data_hex"], "11223344")
        self.assertEqual(body["data"]["hart_id"]["value"], 7)

    def test_invalid_register_read_returns_structured_error(self):
        self._request("POST", "/api/session/open", {"connect_cpu": True})

        status, body = self._request("POST", "/api/registers/read", {})

        self.assertEqual(status, 400)
        self.assertFalse(body["ok"])
        self.assertEqual(body["error"]["code"], "bad_request")

    def test_image_load_and_run_until_halt_flow(self):
        self._request("POST", "/api/session/open", {"connect_cpu": True})

        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = Path(temp_dir) / "firmware.bin"
            image_path.write_bytes(b"\xDE\xAD\xBE\xEF")

            status, body = self._request(
                "POST",
                "/api/image/load",
                {
                    "path": str(image_path),
                    "format": "bin",
                    "address": "0x80000000",
                    "set_pc": True,
                    "verify": True,
                },
            )
            self.assertEqual(status, 200)
            self.assertTrue(body["data"]["verified"])
            self.assertEqual(body["data"]["pc"]["value"], 0x80000000)

            status, body = self._request(
                "POST",
                "/api/image/verify",
                {
                    "path": str(image_path),
                    "format": "bin",
                    "address": "0x80000000",
                },
            )
            self.assertEqual(status, 200)
            self.assertTrue(body["data"]["verified"])

            status, body = self._request(
                "POST",
                "/api/cpu/run-until-halt",
                {"timeout_ms": 50, "resume": True},
            )
            self.assertEqual(status, 200)
            self.assertTrue(body["data"]["halted"])
            self.assertEqual(body["data"]["state"], "halted")

            status, body = self._request("POST", "/api/cpu/reset-halt", {"timeout_ms": 20})
            self.assertEqual(status, 200)
            self.assertTrue(body["data"]["reset_halted"])
            self.assertEqual(body["data"]["state"], "halted")


if __name__ == "__main__":
    unittest.main()
