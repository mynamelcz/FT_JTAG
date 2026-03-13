import unittest
from unittest import mock

from FT_JTAG import RV_JTAG
from FT_JTAG.jtag_dm import JTAG_DM, RISCV_DM_DATA0, RISCV_DM_SB_DATA0
from FT_JTAG.jtag_tap import JTAG_TAP


class RVJTAGRegressionTests(unittest.TestCase):
    def test_close_link_is_safe_before_open(self):
        jtag = RV_JTAG()

        jtag.close_link()

        self.assertIsNone(jtag.dm)

    def test_read_bytes_zero_length_returns_empty(self):
        jtag = RV_JTAG()
        jtag.read_mem8 = mock.Mock(return_value=[0xAA])
        jtag.read_mem32 = mock.Mock(return_value=[0x11223344])

        self.assertEqual(jtag.read_bytes(1, 0), [])
        jtag.read_mem8.assert_not_called()
        jtag.read_mem32.assert_not_called()

    def test_read_bytes_short_unaligned_length_does_not_overread(self):
        jtag = RV_JTAG()
        jtag.read_mem8 = mock.Mock(return_value=[0x11, 0x22])
        jtag.read_mem32 = mock.Mock(return_value=[0x11223344])

        data = jtag.read_bytes(1, 2)

        self.assertEqual(data, [0x11, 0x22])
        jtag.read_mem8.assert_called_once_with(1, 2)
        jtag.read_mem32.assert_not_called()

    def test_write_bytes_empty_is_noop(self):
        jtag = RV_JTAG()
        jtag.write_mem8 = mock.Mock()
        jtag.write_mem32 = mock.Mock()

        jtag.write_bytes(1, [])

        jtag.write_mem8.assert_not_called()
        jtag.write_mem32.assert_not_called()

    def test_write_bytes_short_unaligned_length_uses_byte_write_only(self):
        jtag = RV_JTAG()
        jtag.write_mem8 = mock.Mock()
        jtag.write_mem32 = mock.Mock()

        jtag.write_bytes(1, [0x11, 0x22])

        jtag.write_mem8.assert_called_once_with(1, [0x11, 0x22])
        jtag.write_mem32.assert_not_called()


class JTAGTAPBatchReadTests(unittest.TestCase):
    def test_dtm_dmi_read_batch_reuses_existing_read_path(self):
        tap = object.__new__(JTAG_TAP)
        tap.dmi_op_list = []
        tap.dtm_dmi_read = mock.Mock()
        tap.dtm_dmi_op_flush = mock.Mock(return_value=[0x11, 0x22])

        result = tap.dtm_dmi_read_batch([0x04, 0x05])

        self.assertEqual(result, [0x11, 0x22])
        tap.dtm_dmi_read.assert_has_calls([mock.call(0x04), mock.call(0x05)])
        tap.dtm_dmi_op_flush.assert_called_once_with()

    def test_dtm_dmi_read_batch_rejects_pending_operations(self):
        tap = object.__new__(JTAG_TAP)
        tap.dmi_op_list = [("pending",)]

        with self.assertRaisesRegex(Exception, "dmi op is not end"):
            tap.dtm_dmi_read_batch([0x04])


class JTAGDMMemoryReadRegressionTests(unittest.TestCase):
    def _make_fake_tap(self, final_flush_result, batch_result):
        tap = mock.Mock()
        tap._flush_results = [[], final_flush_result]

        def flush_side_effect():
            if not tap._flush_results:
                return []
            return tap._flush_results.pop(0)

        tap.dtm_dmi_op_flush.side_effect = flush_side_effect
        tap.dtm_dmi_read_batch.return_value = batch_result
        return tap

    def test_read_memory_by_abstract_keeps_last_word_and_uses_real_status_word(self):
        dm = object.__new__(JTAG_DM)
        dm.tap = self._make_fake_tap([0x100, 0x0], [0x11])

        data = JTAG_DM.read_memory_byAbstract(dm, aamsize=2, addr=0x1000, rlen=2)

        self.assertEqual(data, [0x11, 0x100])
        dm.tap.dtm_dmi_read_batch.assert_called_once_with([RISCV_DM_DATA0])

    def test_read_memory_by_sysbus_keeps_last_word(self):
        dm = object.__new__(JTAG_DM)
        dm.tap = self._make_fake_tap([0x44, 0x0], [0x22])

        data = JTAG_DM.read_memory_bySysbus(dm, sbaccess=2, addr=0x1000, rlen=2)

        self.assertEqual(data, [0x22, 0x44])
        dm.tap.dtm_dmi_read_batch.assert_called_once_with([RISCV_DM_SB_DATA0])

    def test_low_level_memory_helpers_treat_zero_length_as_noop(self):
        dm = object.__new__(JTAG_DM)
        dm.tap = mock.Mock()

        self.assertEqual(JTAG_DM.read_memory_byAbstract(dm, aamsize=2, addr=0x1000, rlen=0), [])
        self.assertEqual(JTAG_DM.read_memory_bySysbus(dm, sbaccess=2, addr=0x1000, rlen=0), [])
        JTAG_DM.write_memory_byAbstract(dm, aamsize=2, addr=0x1000, data_list=[])
        JTAG_DM.write_memory_bySysbus(dm, sbaccess=2, addr=0x1000, data_list=[])

        dm.tap.dtm_dmi_write.assert_not_called()
        dm.tap.dtm_dmi_read.assert_not_called()
        dm.tap.dtm_dmi_op_flush.assert_not_called()


if __name__ == "__main__":
    unittest.main()
