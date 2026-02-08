import time

from FT_JTAG.MyFTDI import MyFTOP, print_run_time
from FT_JTAG.jtag_log import *
from FT_JTAG.utils import split_list


class JTAG_TAP():
    def __init__(self, ft: MyFTOP, clk_hz):
        self.ft = ft
        if not self.ft.isReady:
            raise Exception("FT Device Not Open")
        self.ft.mpss_init()
        self.ft.creat_pin(name="TCK", pin=0, dir=1, odata=0)
        self.ft.creat_pin(name="TDI", pin=1, dir=1, odata=0)
        self.ft.creat_pin(name="TDO", pin=2, dir=0, odata=0)
        self.ft.creat_pin(name="TMS", pin=3, dir=1, odata=0)
        self.ft.creat_pin(name="LED1", pin=11, dir=1, odata=1)
        self.ft.creat_pin(name="LED2", pin=12, dir=1, odata=1, write_cfg=True)
        self.ft.mpsse_setclk(clk_hz)

        self.DMI_OP_NOP = 0
        self.DMI_OP_READ = 1
        self.DMI_OP_WRITE = 2
        self.dmi_op_list = []
        # self.reset_escape()

    def reset_escape(self):
        '''
        xm6371 恢复默认4线jtag
        :return:
        '''
        jtag_log.debug("reset_escape...")
        self.ft.pin_out_mode(name="TMS", odata=0, write_cfg=True)
        self.ft.pin_out_mode(name="TCK", odata=1, write_cfg=True)
        self.ft.pin_out_mode(name="TCK", odata=0, write_cfg=True)
        self.ft.pin_out_mode(name="TCK", odata=1, write_cfg=True)
        for _ in range(5):
            self.ft.pin_out_mode(name="TMS", odata=1, write_cfg=True)
            self.ft.pin_out_mode(name="TMS", odata=0, write_cfg=True)
        self.ft.pin_out_mode(name="TCK", odata=0, write_cfg=True)

    def led_togle(self):
        if self.ft.pin_get_out_data("LED1") == 1:
            self.ft.pin_out_mode(name="LED1", odata=0, write_cfg=False)
        else:
            self.ft.pin_out_mode(name="LED1", odata=1, write_cfg=False)
        self.ft.flush_port_tab()

    ####################  TAP  ####################
    def tap_run_test_idle(self):
        self.ft.clktms_nout_noread(length=7, byte1=0x3f)

    def tap_shift_dr_dmi(self, data: int):
        self.ft.clktms_nout_noread(length=3, byte1=0x1)
        self.ft.clkdata_nOut_pIn_bytes_lsb([((data >> 0) & 0xff),
                                            ((data >> 8) & 0xff),
                                            ((data >> 16) & 0xff),
                                            ((data >> 24) & 0xff),
                                            ((data >> 32) & 0xff)])
        lastbit = (data >> 40) & 0x1
        self.ft.clktms_pout_nin(length=1, byte1=((lastbit << 7) & 0x80) | 0x1)
        self.ft.clktms_nout_noread(length=2, byte1=0x1)

    def tap_shift_dr_32bit(self, data: int):
        self.ft.clktms_nout_noread(length=3, byte1=0x1)
        self.ft.clkdata_nOut_pIn_bytes_lsb([((data >> 0) & 0xff),
                                            ((data >> 8) & 0xff),
                                            ((data >> 16) & 0xff)])
        self.ft.clkdata_nOut_pIn_bits_lsb(7, ((data >> 24) & 0xff))
        lastbit = (data >> 31) & 0x1
        self.ft.clktms_pout_nin(length=1, byte1=((lastbit << 7) & 0x80) | 0x1)
        self.ft.clktms_nout_noread(length=2, byte1=0x1)

    def tap_shift_dr_bits(self, bits_list, need_read_dr=False):
        self.ft.clktms_nout_noread(length=3, byte1=0x1)
        if (len(bits_list) > 1):
            if not need_read_dr:
                self.ft.clkdata_nOut_bits_list(bits_list[0:-1])
            else:
                self.ft.clkdata_nOut_pIn_bits_list_msb(bits_list[0:-1])
        lastbit = bits_list[-1]
        if not need_read_dr:
            self.ft.clktms_pout_noread(length=1, byte1=((lastbit << 7) & 0x80) | 0x1)
        else:
            self.ft.clktms_pout_nin(length=1, byte1=((lastbit << 7) & 0x80) | 0x1)
        self.ft.clktms_nout_noread(length=2, byte1=0x1)

    def tap_shift_ir_bits(self, bits_list):
        self.ft.clktms_nout_noread(length=4, byte1=0x3)
        self.ft.clkdata_nOut_bits(bits_list[:-1])
        self.ft.clktms_pout_noread(length=1, byte1=(bits_list[-1] << 7) | 0x1)
        self.ft.clktms_nout_noread(length=2, byte1=0x1)

    def tap_shift_ir(self, ir):
        ir_bits = []
        for index in range(5):
            ir_bits.append((ir >> index) & 0x1)
        self.ft.clktms_nout_noread(length=4, byte1=0x3)
        self.ft.clkdata_nOut_bits(ir_bits[:-1])
        self.ft.clktms_pout_noread(length=1, byte1=(ir_bits[-1] << 7) | 0x1)
        self.ft.clktms_nout_noread(length=2, byte1=0x1)

    ####################  DTM  ####################
    def dtm_idcode(self):
        self.tap_run_test_idle()
        self.tap_shift_ir(ir=0x01)
        self.tap_shift_dr_32bit(data=0x00)
        if len(self.dmi_op_list):
            raise Exception("dmi op is not end")
        self.ft.data_flush()
        data = self.ft.read_data(5)
        self.ft.purge()
        idcode = data[0] | (data[1] << 8) | (data[2] << 16) | (data[3] << 24)
        return idcode

    def dtm_dtmcs(self, dr):
        self.tap_shift_ir(ir=0x10)
        self.tap_shift_dr_32bit(data=dr)
        if len(self.dmi_op_list):
            raise Exception("dmi op is not end")
        self.ft.data_flush()
        data = self.ft.read_data(5)
        self.ft.purge()

        dtmcs = data[0] | (data[1] << 8) | (data[2] << 16) | (data[3] << 24)

        return dtmcs

    # def dtm_bypass(self):
    #     self.tap_shift_ir(ir=0x11)
    #     self.tap_shift_dr(data=0, bitlen=1)
    #     self.flush()
    #     data = self.read(1)
    #     jtag_log.debug(f"BYPASS: {hex(data[0])}")

    def __generate_dmi_read_bytes(self, addr):
        """
        Generate raw bytes for a single DMI READ operation.
        Returns bytearray containing IR shift + DR shift (READ)
        """
        usb_data = bytearray()

        # Tap Shift IR (ir=0x11): Move to DMI register
        # clktms_nout_noread(length=4, byte1=0x3) -> TMS sequence to get to IR
        # clkdata_nOut_bits(ir_bits) -> Send IR bits (5 bits)
        # clktms_pout_noread(length=1) -> Exit IR
        # clktms_nout_noread(length=2) -> RTI

        # IR = 0x11 = bits [1,0,0,0,1]
        ir = 0x11
        # TMS sequence for IR capture: 1,1,1,0
        usb_data.append(0x4b)  # clktms_nout_noread(length=4, byte1=0x3) with 4 ones = 0x4b
        # IR bits LSB first: 10001 -> bits: [1,0,0,0,1]
        usb_data.append(0x19)  # clkdata_nOut_bits for IR bits
        # TMS to exit IR
        usb_data.append(0x01)  # clktms_pout_noread(length=1) with TMS=1
        # RTI
        usb_data.append(0x03)  # clktms_nout_noread(length=2) with TMS=0

        # Tap Shift DR (DMI read): Send DR (addr<<34 | data<<2 | op)
        dr = (addr << 34) | (0 << 2) | 1  # READ operation

        # TMS sequence to get to DR: 1,1,1
        usb_data.append(0x07)  # clktms_nout_noread(length=3, byte1=0x1)

        # DR bytes (41 bits): LSB first, 5 bytes total
        usb_data.append(dr & 0xff)
        usb_data.append((dr >> 8) & 0xff)
        usb_data.append((dr >> 16) & 0xff)
        usb_data.append((dr >> 24) & 0xff)
        usb_data.append((dr >> 32) & 0xff)

        # Last bit with TMS=1 to exit DR
        last_bit = ((dr >> 40) & 0x1) | 0x80
        usb_data.append(last_bit)

        # RTI
        usb_data.append(0x01)  # clktms_nout_noread(length=2)

        return bytes(usb_data)

    def __generate_dmi_nop_bytes(self, addr):
        """
        Generate raw bytes for a single DMI NOP operation.
        Returns bytearray containing DR shift (NOP) - no IR shift needed
        """
        usb_data = bytearray()

        # NOP operation on same address
        dr = (addr << 34) | (0 << 2) | 0  # NOP operation

        # TMS sequence to get to DR: 1,1,1
        usb_data.append(0x07)  # clktms_nout_noread(length=3, byte1=0x1)

        # DR bytes (41 bits): LSB first, 5 bytes total
        usb_data.append(dr & 0xff)
        usb_data.append((dr >> 8) & 0xff)
        usb_data.append((dr >> 16) & 0xff)
        usb_data.append((dr >> 24) & 0xff)
        usb_data.append((dr >> 32) & 0xff)

        # Last bit with TMS=1 to exit DR
        last_bit = ((dr >> 40) & 0x1) | 0x80
        usb_data.append(last_bit)

        # RTI
        usb_data.append(0x01)  # clktms_nout_noread(length=2)

        return bytes(usb_data)

    def dtm_dmi_read_batch(self, addr_list):
        """
        Batch DMI read operation - pre-generates all USB data at once.

        This is optimized for reading many consecutive or random DMI registers.
        Reduces function calls by ~90% compared to calling dtm_dmi_read repeatedly.

        Args:
            addr_list: List of addresses to read

        Returns:
            List of read data values
        """
        if not addr_list:
            return []

        # Pre-generate all USB bytes
        usb_data = bytearray()

        # First operation: Shift to DMI IR (only once for all reads)
        # IR = 0x11 = bits [1,0,0,0,1]
        usb_data.append(0x4b)  # TMS to IR
        usb_data.append(0x19)  # IR bits
        usb_data.append(0x01)  # Exit IR
        usb_data.append(0x03)  # RTI

        # Generate READ + NOP for each address
        for addr in addr_list:
            # READ operation
            dr = (addr << 34) | (0 << 2) | 1

            usb_data.append(0x07)  # TMS to DR

            # DR bytes (41 bits): LSB first
            usb_data.append(dr & 0xff)
            usb_data.append((dr >> 8) & 0xff)
            usb_data.append((dr >> 16) & 0xff)
            usb_data.append((dr >> 24) & 0xff)
            usb_data.append((dr >> 32) & 0xff)

            # Last bit with TMS=1
            last_bit = ((dr >> 40) & 0x1) | 0x80
            usb_data.append(last_bit)

            # RTI
            usb_data.append(0x01)

            # NOP operation (no IR shift, just DR)
            dr_nop = (addr << 34) | (0 << 2) | 0

            usb_data.append(0x07)  # TMS to DR

            # DR bytes (41 bits): LSB first
            usb_data.append(dr_nop & 0xff)
            usb_data.append((dr_nop >> 8) & 0xff)
            usb_data.append((dr_nop >> 16) & 0xff)
            usb_data.append((dr_nop >> 24) & 0xff)
            usb_data.append((dr_nop >> 32) & 0xff)

            # Last bit with TMS=1
            last_bit = ((dr_nop >> 40) & 0x1) | 0x80
            usb_data.append(last_bit)

            # RTI
            usb_data.append(0x01)

        # Send all data at once
        self.ft.write_usb(usb_data)

        # Read all responses (each response is 6 bytes)
        rx_len = len(addr_list) * 6
        rx_data = self.ft.read_usb(rx_len)

        # Parse responses
        result = []
        for i in range(len(addr_list)):
            offset = i * 6

            # Each response is 6 bytes containing 41-bit response
            # Parse the same way as in __dtm_dmi_op_flush
            tmp = (rx_data[offset + 0] |
                   (rx_data[offset + 1] << 8) |
                   (rx_data[offset + 2] << 16) |
                   (rx_data[offset + 3] << 24) |
                   (rx_data[offset + 4] << 32) |
                   ((rx_data[offset + 5] & 0x1) << 40))

            r_addr = (tmp >> 34) & 0x7f
            r_data = (tmp >> 2) & 0xffffffff
            r_op = tmp & 0x3

            # Only collect data from READ operations (skip NOP responses)
            # Response pattern: READ followed by NOP
            # We collect data from READ (i*2), skip NOP (i*2+1)
            read_op_idx = i * 2
            if read_op_idx < len(rx_data) // 6:
                offset_read = read_op_idx * 6
                tmp_read = (rx_data[offset_read + 0] |
                           (rx_data[offset_read + 1] << 8) |
                           (rx_data[offset_read + 2] << 16) |
                           (rx_data[offset_read + 3] << 24) |
                           (rx_data[offset_read + 4] << 32) |
                           ((rx_data[offset_read + 5] & 0x1) << 40))
                r_data_read = (tmp_read >> 2) & 0xffffffff
                result.append(r_data_read)

        return result

    def __dtm_dmi(self, addr, data, op):
        '''
        :param addr:
        :param data:
        :param op:  写   0: nop      1: read   2: write     3: RFU
                    读   0: ok       1: RFU    2: err       3: busy
                        err 发生后需要向 dtmcs.dmireset 位写1 才能清除错误
        :return:
        '''
        dr = (addr << 34) + (data << 2) + op
        self.tap_shift_ir(ir=0x11)
        self.tap_shift_dr_dmi(data=dr)
        self.dmi_op_list.append((op, addr, data))

    def dtm_dmi_read(self, addr):
        self.__dtm_dmi(addr, 0, 1)
        self.__dtm_dmi(addr, 0, 0)

    def dtm_dmi_write(self, addr, data):
        self.__dtm_dmi(addr, data, 2)
        self.__dtm_dmi(addr, data, 0)

    # @print_run_time
    def dtm_dmi_op_flush(self):
        ''' 每个 __dtm_dmi  tx: 29字节  rx:6字节 '''
        # t0 = time.time()
        reg_data_list = []
        ft_data = []
        dmi_op_list_len = len(self.dmi_op_list)

        if not dmi_op_list_len:
            return reg_data_list
        if len(self.ft.tx_data_buffer) != dmi_op_list_len * 29:
            raise Exception("dmi op list len err1")
        expect_len = dmi_op_list_len * 6
        for index, wdata in split_list(self.ft.tx_data_buffer, 29 * 2000):
            self.led_togle()
            r_len = int(len(wdata) / 29 * 6)
            ft_data += self.ft.write_read_usb(wdata, r_len)

        # print(f"T: {round(time.time() - t0, 3)} s")
        # t0 = time.time()

        self.ft.tx_data_buffer.clear()
        # self.ft.purge()

        if len(ft_data) != expect_len:
            print(f"rlen: {len(ft_data)}  expect_len:{expect_len} ")
            raise Exception("dmi op list len err2")
        tmp_last_op = self.DMI_OP_NOP
        for index, (op, addr, data) in enumerate(self.dmi_op_list):
            op_res = ft_data[index * 6:(index * 6 + 6)]
            tmp = (op_res[0] << 0) + (op_res[1] << 8) + (op_res[2] << 16) + (op_res[3] << 24) + (op_res[4] << 32) + (
                    (op_res[5] & 0x1) << 40)
            r_addr = (tmp >> 34) & 0x7f
            r_data = (tmp >> 2) & 0xffffffff
            r_op = tmp & 0x3
            if op == self.DMI_OP_NOP:
                if r_op != 0:
                    raise Exception("r_op err")
                if tmp_last_op == self.DMI_OP_READ:
                    reg_data_list.append(r_data)
                    tmp_last_op = self.DMI_OP_NOP
            elif op == self.DMI_OP_READ:
                tmp_last_op = self.DMI_OP_READ
            elif op == self.DMI_OP_WRITE:
                tmp_last_op = self.DMI_OP_WRITE
            else:
                raise Exception("op err")
        self.dmi_op_list.clear()

        return reg_data_list


if __name__ == '__main__':
    ft = MyFTOP()
    ft.show_devices()
    ft.open_ftd2xx_device(serial="208IBEUE")
    tap = JTAG_TAP(ft=ft, clk_hz=1000000)
    tap.dtm_idcode()
