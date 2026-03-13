import unittest
from unittest import mock

from FT_JTAG.MyFTDI import MyFTOP
from FT_JTAG.jtag_tap import JTAG_TAP


class FakeFTDevice:
    def __init__(self):
        self.latency_timer = None
        self.timeout_args = None
        self.usb_parameters = None
        self.bitmode_calls = []
        self.purge_calls = []
        self.writes = []

    def setTimeouts(self, read_timeout, write_timeout):
        self.timeout_args = (read_timeout, write_timeout)

    def setLatencyTimer(self, latency_ms):
        self.latency_timer = latency_ms

    def setBitMode(self, mask, mode):
        self.bitmode_calls.append((mask, mode))

    def purge(self, flags):
        self.purge_calls.append(flags)

    def setUSBParameters(self, in_size, out_size):
        self.usb_parameters = (in_size, out_size)

    def write(self, data):
        self.writes.append(bytes(data))
        return len(data)

    def read(self, rlen):
        return bytes(range(rlen))


class MyFTOPTransportTests(unittest.TestCase):
    def test_mpss_init_uses_configured_latency_and_usb_buffer(self):
        op = MyFTOP(latency_ms=3, usb_buffer_size=4096)
        op.ft = FakeFTDevice()

        op.mpss_init()

        self.assertEqual(op.ft.latency_timer, 3)
        self.assertEqual(op.ft.usb_parameters, (4096, 4096))

    def test_data_flush_appends_optional_payload_without_extra_state(self):
        op = MyFTOP()
        op.ft = FakeFTDevice()
        op.tx_data_buffer.extend(b"\x01\x02")

        op.data_flush(tx_data=b"\x03\x04")

        self.assertEqual(bytes(op.ft.writes[0]), b"\x01\x02\x03\x04")
        self.assertEqual(op.tx_data_buffer, bytearray())

    def test_read_usb_returns_mutable_bytearray(self):
        op = MyFTOP()
        op.ft = FakeFTDevice()

        data = op.read_usb(4)

        self.assertIsInstance(data, bytearray)
        self.assertEqual(data, bytearray([0, 1, 2, 3]))


class JTAGTAPOptimizationTests(unittest.TestCase):
    def test_tap_shift_ir_skips_duplicate_ir_transitions(self):
        tap = object.__new__(JTAG_TAP)
        tap.ft = mock.Mock()
        tap.current_ir = None

        JTAG_TAP.tap_shift_ir(tap, 0x11)
        first_counts = (
            tap.ft.clktms_nout_noread.call_count,
            tap.ft.clkdata_nOut_bits.call_count,
            tap.ft.clktms_pout_noread.call_count,
        )
        JTAG_TAP.tap_shift_ir(tap, 0x11)
        second_counts = (
            tap.ft.clktms_nout_noread.call_count,
            tap.ft.clkdata_nOut_bits.call_count,
            tap.ft.clktms_pout_noread.call_count,
        )

        self.assertEqual(first_counts, second_counts)
        self.assertEqual(tap.current_ir, 0x11)

    def test_dmi_flush_uses_configured_chunking_without_led_toggles(self):
        tap = object.__new__(JTAG_TAP)
        tap.DMI_OP_NOP = 0
        tap.DMI_OP_READ = 1
        tap.DMI_OP_WRITE = 2
        tap.DMI_TX_BYTES_PER_OP = 29
        tap.DMI_RX_BYTES_PER_OP = 6
        tap.dmi_chunk_size = 29 * 2
        tap.activity_led = False
        tap.dmi_op_list = [(tap.DMI_OP_NOP, 0, 0)] * 4
        tap.led_togle = mock.Mock()
        tap.ft = mock.Mock()
        tap.ft.tx_data_buffer = bytearray(29 * 4)
        tap.ft.write_read_usb.side_effect = [bytearray(12), bytearray(12)]

        result = JTAG_TAP.dtm_dmi_op_flush(tap)

        self.assertEqual(result, [])
        self.assertEqual(tap.ft.write_read_usb.call_count, 2)
        self.assertEqual(tap.ft.tx_data_buffer, bytearray())
        tap.led_togle.assert_not_called()


if __name__ == "__main__":
    unittest.main()
