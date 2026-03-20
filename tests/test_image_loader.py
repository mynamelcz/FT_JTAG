import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from FT_JTAG.image_loader import load_image_file
from FT_JTAG.jtag_riscv import RV_JTAG


def build_test_elf32(path: Path):
    e_ident = b"\x7fELF" + bytes([1, 1, 1, 0, 0]) + bytes(7)
    elf_header = struct.pack(
        "<HHIIIIIHHHHHH",
        2,
        243,
        1,
        0x80000000,
        0x34,
        0,
        0,
        0x34,
        0x20,
        2,
        0,
        0,
        0,
    )
    program_header_1 = struct.pack(
        "<IIIIIIII",
        1,
        0x100,
        0x80000000,
        0x80000000,
        4,
        8,
        5,
        4,
    )
    program_header_2 = struct.pack(
        "<IIIIIIII",
        1,
        0x108,
        0x80000010,
        0x80000010,
        4,
        4,
        6,
        4,
    )

    blob = bytearray(0x10C)
    blob[0:16] = e_ident
    blob[16:52] = elf_header
    blob[52:84] = program_header_1
    blob[84:116] = program_header_2
    blob[0x100:0x104] = b"\x11\x22\x33\x44"
    blob[0x108:0x10C] = b"\x55\x66\x77\x88"
    path.write_bytes(blob)


class ImageLoaderTests(unittest.TestCase):
    def test_load_bin_requires_base_address(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = Path(temp_dir) / "firmware.bin"
            image_path.write_bytes(b"\x01\x02")

            with self.assertRaisesRegex(ValueError, "base_address"):
                load_image_file(str(image_path))

            plan = load_image_file(str(image_path), base_address=0x80000000)
            self.assertEqual(plan.entry_point, 0x80000000)
            self.assertEqual(plan.total_size, 2)
            self.assertEqual(plan.segments[0].data, b"\x01\x02")

    def test_load_elf_collects_loadable_segments_and_zero_fills_bss(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = Path(temp_dir) / "firmware.elf"
            build_test_elf32(image_path)

            plan = load_image_file(str(image_path))

            self.assertEqual(plan.format, "elf")
            self.assertEqual(plan.entry_point, 0x80000000)
            self.assertEqual(len(plan.segments), 2)
            self.assertEqual(plan.segments[0].address, 0x80000000)
            self.assertEqual(plan.segments[0].data, b"\x11\x22\x33\x44\x00\x00\x00\x00")
            self.assertEqual(plan.segments[1].address, 0x80000010)
            self.assertEqual(plan.segments[1].data, b"\x55\x66\x77\x88")


class ImageProgrammingWorkflowTests(unittest.TestCase):
    def test_load_image_programs_segments_and_sets_pc(self):
        plan = mock.Mock()
        plan.segments = [
            mock.Mock(address=0x80000000, data=b"\x01\x02\x03\x04"),
            mock.Mock(address=0x80000010, data=b"\xAA\xBB"),
        ]
        plan.entry_point = 0x80000000
        plan.to_dict.return_value = {
            "path": "dummy.elf",
            "format": "elf",
            "entry_point": 0x80000000,
            "entry_point_hex": "0x80000000",
            "total_size": 6,
            "segments": [
                {"address": 0x80000000, "address_hex": "0x80000000", "size": 4, "flags": 0},
                {"address": 0x80000010, "address_hex": "0x80000010", "size": 2, "flags": 0},
            ],
        }

        jtag = RV_JTAG()
        jtag.is_halted = mock.Mock(return_value=False)
        jtag.halt = mock.Mock()
        jtag.wait_halt = mock.Mock(return_value=True)
        jtag.program_data = mock.Mock(side_effect=[
            {"address": 0x80000000, "size": 4, "chunks_written": 1, "verify": {"verified": True}},
            {"address": 0x80000010, "size": 2, "chunks_written": 1, "verify": {"verified": True}},
        ])
        jtag.set_pc = mock.Mock()
        jtag.cpu_state_name = mock.Mock(return_value="halted")
        jtag.get_pc = mock.Mock(return_value=0x80000000)

        with mock.patch("FT_JTAG.jtag_riscv.load_image_file", return_value=plan):
            result = jtag.load_image("dummy.elf", set_pc=True, verify=True, chunk_size=64, halt=True)

        jtag.halt.assert_called_once_with()
        jtag.wait_halt.assert_called_once_with(timeout_ms=1000)
        jtag.set_pc.assert_called_once_with(0x80000000)
        self.assertTrue(result["verified"])
        self.assertEqual(len(result["programmed_segments"]), 2)
        self.assertEqual(result["pc"], 0x80000000)

    def test_verify_data_reports_first_mismatch(self):
        jtag = RV_JTAG()
        jtag.read_mem = mock.Mock(side_effect=[b"\xAA\xFF"])

        result = jtag.verify_data(0x1000, b"\xAA\xBB", chunk_size=2)

        self.assertFalse(result["verified"])
        self.assertEqual(result["failed_at"], 0x1001)
        self.assertEqual(result["expected"], 0xBB)
        self.assertEqual(result["actual"], 0xFF)


if __name__ == "__main__":
    unittest.main()
