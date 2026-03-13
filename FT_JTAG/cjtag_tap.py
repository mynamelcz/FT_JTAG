from FT_JTAG.MyFTDI import MyFTOP
from FT_JTAG.jtag_log import *


class cJTAG_TAP():
    DMI_TX_BYTES_PER_OP = 794
    DMI_RX_BYTES_PER_OP = 46

    def __init__(self, ft: MyFTOP, clk_hz, activity_led=False):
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
        self.dmi_op_tx_bytes = []
        self.current_ir = None
        self.activity_led = activity_led
        usb_buffer_size = getattr(self.ft, "usb_buffer_size", 0x10000)
        self.dmi_chunk_size = max(
            self.DMI_TX_BYTES_PER_OP,
            (usb_buffer_size // self.DMI_TX_BYTES_PER_OP) * self.DMI_TX_BYTES_PER_OP,
        )

        self.jtag_2_cjtag()

    def jtag_2_cjtag(self):
        '''
        xm6371 jtag -> cjyag 切换序列
        :return:
        '''
        self.ft.pin_out_mode(name="TMS", odata=0, write_cfg=True)
        self.ft.pin_out_mode(name="TCK", odata=1, write_cfg=True)
        self.ft.pin_out_mode(name="TCK", odata=0, write_cfg=True)
        self.ft.pin_out_mode(name="TCK", odata=1, write_cfg=True)
        for _ in range(5):
            self.ft.pin_out_mode(name="TMS", odata=1, write_cfg=True)
            self.ft.pin_out_mode(name="TMS", odata=0, write_cfg=True)
        self.ft.pin_out_mode(name="TCK", odata=0, write_cfg=True)
        self.ft.pin_out_mode(name="TCK", odata=1, write_cfg=True)
        for _ in range(3):
            self.ft.pin_out_mode(name="TMS", odata=1, write_cfg=True)
            self.ft.pin_out_mode(name="TMS", odata=0, write_cfg=True)
        self.ft.pin_out_mode(name="TMS", odata=1, write_cfg=True)
        self.ft.pin_out_mode(name="TCK", odata=0, write_cfg=True)

        for tmp in [0, 0, 1, 1, 0, 0, 0, 1, 0, 0, 0, 0]:
            self.ft.pin_out_mode(name="TMS", odata=tmp, write_cfg=True)
            self.ft.pin_out_mode(name="TCK", odata=0, write_cfg=True)
            self.ft.pin_out_mode(name="TCK", odata=1, write_cfg=True)
        self.ft.pin_out_mode(name="TCK", odata=0, write_cfg=True)
        self.ft.data_flush()
        self.current_ir = None

    def led_togle(self):
        if self.ft.pin_get_out_data("LED1") == 1:
            self.ft.pin_out_mode(name="LED1", odata=0, write_cfg=False)
        else:
            self.ft.pin_out_mode(name="LED1", odata=1, write_cfg=False)
        self.ft.flush_port_tab()

    def __ntdi_tms_tdo(self, tdi, tms):
        self.ft.clktms_nout_noread(length=2, byte1=(tms << 1) + tdi)
        self.ft.tms_in_mode()
        self.ft.clkdata_pIn_bits(lbits=1)
        self.ft.tms_out_mode(bit=tms)

    ####################  TAP  ####################
    def tap_run_test_idle(self):
        self.ft.clktms_nout_noread(length=7, byte1=0x3f)

    def tap_shift_dr_dmi(self, data: int):
        dr_bits = []
        for index in range(41):
            dr_bits.append((data >> index) & 0x1)
        self.ft.clktms_nout_noread(length=3, byte1=0x1)
        for bit in dr_bits[:-1]:
            self.__ntdi_tms_tdo(tdi=bit, tms=0)
        self.__ntdi_tms_tdo(tdi=dr_bits[-1], tms=1)
        self.ft.clktms_nout_noread(length=2, byte1=0x1)

    def tap_shift_dr_32bit(self, data: int):
        dr_bits = []
        for index in range(32):
            dr_bits.append((data >> index) & 0x1)
        self.ft.clktms_nout_noread(length=3, byte1=0x1)

        for bit in dr_bits[:-1]:
            self.__ntdi_tms_tdo(tdi=bit, tms=0)
        self.__ntdi_tms_tdo(tdi=dr_bits[-1], tms=1)
        self.ft.clktms_nout_noread(length=2, byte1=0x1)

    def tap_shift_ir(self, ir):
        ir &= 0x1f
        if self.current_ir == ir:
            return
        ir_bits = []
        for index in range(5):
            ir_bits.append((ir >> index) & 0x1)
        self.ft.clktms_nout_noread(length=4, byte1=0x3)
        for bit in ir_bits[:-1]:
            self.__ntdi_tms_tdo(tdi=bit, tms=0)
        self.__ntdi_tms_tdo(tdi=ir_bits[-1], tms=1)
        self.ft.clktms_nout_noread(length=2, byte1=0x1)
        self.current_ir = ir

    ####################  DTM  ####################
    def dtm_idcode(self):
        self.tap_run_test_idle()
        self.tap_shift_ir(ir=0x01)
        self.tap_shift_dr_32bit(data=0x00)
        if len(self.dmi_op_list):
            raise Exception("dmi op is not end")
        self.ft.data_flush()
        data = self.ft.read_data(37)
        self.ft.purge()
        idcode = 0
        for index, bit in enumerate(data[5:]):
            bit = bit & 0x1
            idcode |= (bit << index)

        self.v_idcode = idcode
        self.v_idcode_Version = (idcode >> 28) & 0xf
        self.v_idcode_PartNumber = (idcode >> 12) & 0xffff
        self.v_idcode_Manufld = (idcode >> 1) & 0x7ff

        jtag_log.debug(f"IDOCE:{hex(idcode)} \t>> "
                       f" Version:{hex(self.v_idcode_Version)}"
                       f" PartNumber:{hex(self.v_idcode_PartNumber)}"
                       f" Manufld:{hex(self.v_idcode_Manufld)}")
        return idcode

    def dtm_dtmcs(self, dr):
        self.tap_shift_ir(ir=0x10)
        self.tap_shift_dr_32bit(data=dr)
        if len(self.dmi_op_list):
            raise Exception("dmi op is not end")
        self.ft.data_flush()
        data = self.ft.read_data(37)
        self.ft.purge()
        dtmcs = 0
        for index, bit in enumerate(data[5:]):
            bit = bit & 0x1
            dtmcs |= (bit << index)
        self.v_dtmcs = dtmcs
        self.v_dtmcs_idle = ((dtmcs >> 12) & 0x7)
        self.v_dtmcs_dmistat = ((dtmcs >> 10) & 0x3)
        self.v_dtmcs_abits = ((dtmcs >> 4) & 0x3f)
        self.v_dtmcs_version = ((dtmcs >> 0) & 0xf)
        jtag_log.debug(f"DTMCS:{hex(self.v_dtmcs)} \t>> "
                       f" idle:{hex(self.v_dtmcs_idle)}"
                       f" dmistat:{hex(self.v_dtmcs_dmistat)}"
                       f" abits:{hex(self.v_dtmcs_abits)}"
                       f" version:{hex(self.v_dtmcs_version)}")
        if self.v_dtmcs_abits != 7:
            jtag_log.error("dtmcs_abits != 7  代码目前不支持")
            input()
        return dtmcs

    # def dtm_bypass(self):
    #     self.tap_shift_ir(ir=0x11)
    #     self.tap_shift_dr(data=0, bitlen=1)
    #     self.flush()
    #     data = self.read(1)
    #     jtag_log.debug(f"BYPASS: {hex(data[0])}")

    def __dtm_dmi(self, addr, data, op):
        '''
        :param addr:
        :param data:
        :param op:  写   0: nop      1: read   2: write     3: RFU
                    读   0: ok       1: RFU    2: err       3: busy
                        err 发生后需要向 dtmcs.dmireset 位写1 才能清除错误
        :return:
        '''
        start_len = len(self.ft.tx_data_buffer)
        dr = (addr << 34) + (data << 2) + op
        self.tap_shift_ir(ir=0x11)
        self.tap_shift_dr_dmi(data=dr)
        self.dmi_op_list.append((op, addr, data))
        self.dmi_op_tx_bytes.append(len(self.ft.tx_data_buffer) - start_len)

    def dtm_dmi_read(self, addr):
        self.__dtm_dmi(addr, 0, 1)
        self.__dtm_dmi(addr, 0, 0)

    def dtm_dmi_write(self, addr, data):
        self.__dtm_dmi(addr, data, 2)
        self.__dtm_dmi(addr, data, 0)

    def dtm_dmi_op_flush(self):
        '''  '''
        reg_data_list = []
        ft_data = bytearray()
        dmi_op_list_len = len(self.dmi_op_list)
        if not dmi_op_list_len:
            return reg_data_list
        dmi_bits_num = 41 + 5
        dmi_op_tx_bytes = getattr(self, "dmi_op_tx_bytes", [])
        if len(dmi_op_tx_bytes) != dmi_op_list_len:
            op_tx_bytes = [self.DMI_TX_BYTES_PER_OP] * dmi_op_list_len
        else:
            op_tx_bytes = dmi_op_tx_bytes
        if len(self.ft.tx_data_buffer) != sum(op_tx_bytes):
            raise Exception("dmi op list len err1")
        expect_len = dmi_op_list_len * self.DMI_RX_BYTES_PER_OP
        tx_view = memoryview(self.ft.tx_data_buffer)
        chunk_offset = 0
        chunk_bytes = 0
        chunk_ops = 0
        for op_tx_len in op_tx_bytes:
            if chunk_ops and (chunk_bytes + op_tx_len > self.dmi_chunk_size):
                wdata = tx_view[chunk_offset:chunk_offset + chunk_bytes]
                if self.activity_led:
                    self.led_togle()
                tmp = self.ft.write_read_usb(wdata, chunk_ops * self.DMI_RX_BYTES_PER_OP)
                ft_data.extend(tmp)
                if len(tmp) != chunk_ops * self.DMI_RX_BYTES_PER_OP:
                    jtag_log.error(f"rxlen:{len(ft_data)} expect_len:{expect_len}")
                    raise Exception("dmi op list len err3")
                wdata.release()
                chunk_offset += chunk_bytes
                chunk_bytes = 0
                chunk_ops = 0

            chunk_bytes += op_tx_len
            chunk_ops += 1

        if chunk_ops:
            wdata = tx_view[chunk_offset:chunk_offset + chunk_bytes]
            if self.activity_led:
                self.led_togle()
            tmp = self.ft.write_read_usb(wdata, chunk_ops * self.DMI_RX_BYTES_PER_OP)
            ft_data.extend(tmp)
            if len(tmp) != chunk_ops * self.DMI_RX_BYTES_PER_OP:
                jtag_log.error(f"rxlen:{len(ft_data)} expect_len:{expect_len}")
                raise Exception("dmi op list len err3")
            wdata.release()
        tx_view.release()
        tx_view = None
        self.ft.tx_data_buffer.clear()
        if hasattr(self, "dmi_op_tx_bytes"):
            self.dmi_op_tx_bytes.clear()
        self.ft.purge()
        if len(ft_data) != expect_len:
            jtag_log.error(f"rxlen:{len(ft_data)} expect_len:{expect_len}")
            raise Exception("dmi op list len err2")
        tmp_last_op = self.DMI_OP_NOP
        # LOG_HEX("FT_DAT:",ft_data)
        for index, (op, addr, data) in enumerate(self.dmi_op_list):
            op_res = ft_data[index * dmi_bits_num:(index * dmi_bits_num + dmi_bits_num)]
            tmp = 0
            for offset, bit in enumerate(op_res[5:]):
                tmp |= ((bit & 0x1) << offset)

            r_addr = (tmp >> 34) & 0x7f
            r_data = (tmp >> 2) & 0xffffffff
            r_op = tmp & 0x3
            if op == self.DMI_OP_NOP:
                if r_op != 0:
                    raise Exception("r_op err")
                # jtag_log.debug(f"dmi nop   {hex(r_addr)} {hex(r_data)} {hex(r_op)}")
                if tmp_last_op == self.DMI_OP_READ:
                    reg_data_list.append(r_data)
                    tmp_last_op = self.DMI_OP_NOP
            elif op == self.DMI_OP_READ:
                tmp_last_op = self.DMI_OP_READ
                # jtag_log.debug(f"dmi read  {hex(addr)}")
            elif op == self.DMI_OP_WRITE:
                tmp_last_op = self.DMI_OP_WRITE
                # jtag_log.debug(f"dmi write {hex(addr)} {hex(data)}")
            else:
                raise Exception("op err")
        self.dmi_op_list.clear()

        return reg_data_list


if __name__ == '__main__':
    ft = MyFTOP()
    ft.show_devices()
    ft.open_ftd2xx_device(serial="FT8MWWHB")
    tap = cJTAG_TAP(ft=ft, clk_hz=1000000)
    while True:
        input("init")
        tap.led_togle()
    # tap.dtm_idcode()
    # tap.dtm_dtmcs(dr=(1 << 17) | (1 << 16))
    #
    # RISCV_DM_ABSTRACT_CS = 0x16
    # tap.dtm_dmi_read(addr=RISCV_DM_ABSTRACT_CS)
    # abstractcs = tap.dtm_dmi_op_flush()[0]
