import argparse
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from FT_JTAG.jtag_tap import JTAG_TAP


class FakeFTTransport:
    def __init__(self, usb_buffer_size=0x10000):
        self.isReady = True
        self.usb_buffer_size = usb_buffer_size
        self.tx_data_buffer = bytearray()
        self._pins = {}

    def mpss_init(self, latency_ms=None, usb_buffer_size=None):
        if usb_buffer_size is not None:
            self.usb_buffer_size = usb_buffer_size

    def creat_pin(self, name, pin, dir, odata, write_cfg=False):
        self._pins[name] = odata

    def mpsse_setclk(self, clk_hz):
        self.clk_hz = clk_hz

    def pin_get_out_data(self, name):
        return self._pins.get(name, 0)

    def pin_out_mode(self, name, odata, write_cfg=False):
        self._pins[name] = odata

    def flush_port_tab(self):
        pass

    def clktms_nout_noread(self, length, byte1):
        self.tx_data_buffer.extend([0x4B, (length - 1) if length else 0, byte1])

    def clkdata_nOut_pIn_bytes_lsb(self, odata):
        odata = bytes(odata)
        payload_len = len(odata) - 1
        self.tx_data_buffer.extend([0x39, payload_len & 0xFF, (payload_len >> 8) & 0xFF])
        self.tx_data_buffer.extend(odata)

    def clktms_pout_nin(self, length, byte1):
        self.tx_data_buffer.extend([0x6B, (length - 1) if length else 0, byte1])

    def clkdata_nOut_bits(self, bit_list):
        bit_list = list(bit_list)
        send_byte = 0
        bit_index = 7
        for bit in bit_list[:8]:
            if bit:
                send_byte |= (1 << bit_index)
            bit_index -= 1
        self.tx_data_buffer.extend([0x13, max(len(bit_list) - 1, 0), send_byte])

    def clktms_pout_noread(self, length, byte1):
        self.tx_data_buffer.extend([0x4A, (length - 1) if length else 0, byte1])

    def write_read_usb(self, data_list, rlen):
        return bytearray(rlen)


def run_case(op_count, force_ir_miss=False):
    tap = JTAG_TAP(ft=FakeFTTransport(), clk_hz=1_000_000, activity_led=False)

    queue_start = time.perf_counter()
    for index in range(op_count):
        if force_ir_miss:
            tap.current_ir = None
        tap.dtm_dmi_read(index & 0x7F)
    queue_duration = time.perf_counter() - queue_start

    tx_bytes = len(tap.ft.tx_data_buffer)

    flush_start = time.perf_counter()
    tap.dtm_dmi_op_flush()
    flush_duration = time.perf_counter() - flush_start

    return {
        "ops": op_count,
        "tx_bytes": tx_bytes,
        "queue_s": queue_duration,
        "flush_s": flush_duration,
    }


def print_result(label, result):
    total_s = result["queue_s"] + result["flush_s"]
    ops_per_s = result["ops"] / total_s if total_s else 0
    tx_per_read = result["tx_bytes"] / result["ops"] if result["ops"] else 0
    print(
        f"{label:12s} ops={result['ops']:6d} "
        f"queue={result['queue_s']:.4f}s flush={result['flush_s']:.4f}s "
        f"ops/s={ops_per_s:10.1f} tx/read={tx_per_read:6.1f}B"
    )


def main():
    parser = argparse.ArgumentParser(description="Benchmark JTAG DMI queue/flush overhead without hardware.")
    parser.add_argument("--ops", type=int, default=10000, help="Number of DMI reads to queue")
    args = parser.parse_args()

    cached = run_case(args.ops, force_ir_miss=False)
    forced = run_case(args.ops, force_ir_miss=True)

    print_result("cached-ir", cached)
    print_result("force-ir", forced)

    if cached["tx_bytes"]:
        reduction = 1.0 - (cached["tx_bytes"] / forced["tx_bytes"])
        print(f"tx reduction with IR cache: {reduction:.1%}")


if __name__ == "__main__":
    main()
