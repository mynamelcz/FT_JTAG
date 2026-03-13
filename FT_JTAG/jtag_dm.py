import time
from FT_JTAG.MyFTDI import MyFTOP, FTDI_LATENCY, FTDI_USB_BUFFER_SIZE
from FT_JTAG.jtag_tap import JTAG_TAP
from FT_JTAG.cjtag_tap import cJTAG_TAP
from FT_JTAG.jtag_def import *
from FT_JTAG.jtag_log import *

USB_DRV_FTD2XX = 0
USB_DRV_MYUSB = 1


class JTAG_DM():
    """
    JTAG Debug Module 类

    提供 RISC-V Debug Module 的底层访问接口
    """

    # Abstract Command 错误码映射
    ABSTRACT_CMD_ERRORS = {
        0: "no error",
        1: "busy",
        2: "not supported",
        3: "exception",
        4: "halt/resume",
        5: "bus error",
        6: "other",
        7: "other"
    }

    # System Bus 错误码映射
    SBUS_ERRORS = {
        0: "no error",
        1: "timeout",
        2: "bad address",
        3: "alignment error",
        4: "unsupported size"
    }

    def __init__(self, usb_drv=USB_DRV_FTD2XX, ft_serial: str = None, ft_description: str = None, khz=1000,
                 cjtag_en: bool = False, latency_ms=FTDI_LATENCY, usb_buffer_size=FTDI_USB_BUFFER_SIZE,
                 activity_led=False):
        try:
            if usb_drv == USB_DRV_FTD2XX:
                self.ft = MyFTOP(latency_ms=latency_ms, usb_buffer_size=usb_buffer_size)
            else:
                raise Exception(f"Link Open Err :usb_drv ")
            self.ft.open_ftd2xx_device(serial=ft_serial, description=ft_description)
            if cjtag_en:
                self.tap = cJTAG_TAP(ft=self.ft, clk_hz=khz * 1000, activity_led=activity_led)
            else:
                self.tap = JTAG_TAP(ft=self.ft, clk_hz=khz * 1000, activity_led=activity_led)
        except Exception as msg:
            print(msg)
            raise Exception(f"Link Open Err:{msg}")

    #################### DM ########################
    def dm_r_idcode(self):
        self.tap.tap_run_test_idle()
        idcode = self.tap.dtm_idcode()
        self.v_idcode = idcode
        self.v_idcode_Version = (idcode >> 28) & 0xf
        self.v_idcode_PartNumber = (idcode >> 12) & 0xffff
        self.v_idcode_Manufld = (idcode >> 1) & 0x7ff

        jtag_log.debug(f"IDOCE:{hex(idcode)} \t>> "
                       f" Version:{hex(self.v_idcode_Version)}"
                       f" PartNumber:{hex(self.v_idcode_PartNumber)}"
                       f" Manufld:{hex(self.v_idcode_Manufld)}")
        return idcode

    def dm_dtmcs(self, dr):
        dtmcs = self.tap.dtm_dtmcs(dr)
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
            raise Exception("dtmcs_abits != 7  代码目前不支持")
        return dtmcs

    def dm_r_dmstatus(self):
        self.tap.dtm_dmi_op_flush()
        self.tap.dtm_dmi_read(addr=RISCV_DM_STATUS)
        dmstatus = self._safe_dmi_flush("dm_r_dmstatus")[0]
        self.v_dmstatus = dmstatus
        self.v_dmstatus_version = (dmstatus >> 0) & 0xf
        self.v_dmstatus_confstrptrvalid = (dmstatus >> 4) & 0x1
        self.v_dmstatus_hasresethaltreq = (dmstatus >> 5) & 0x1
        self.v_dmstatus_authbusy = (dmstatus >> 6) & 0x1
        self.v_dmstatus_aythenticated = (dmstatus >> 7) & 0x1
        self.v_dmstatus_anyhalted = (dmstatus >> 8) & 0x1
        self.v_dmstatus_allhalted = (dmstatus >> 9) & 0x1
        self.v_dmstatus_anyrunning = (dmstatus >> 10) & 0x1
        self.v_dmstatus_allrunning = (dmstatus >> 11) & 0x1

        self.v_dmstatus_anyunavail = (dmstatus >> 12) & 0x1
        self.v_dmstatus_allunavail = (dmstatus >> 13) & 0x1

        self.v_dmstatus_anyhavereset = (dmstatus >> 18) & 0x1
        self.v_dmstatus_allhavereset = (dmstatus >> 19) & 0x1
        self.v_dmstatus_impebreak = (dmstatus >> 22) & 0x1
        jtag_log.debug(f"dmstatus:{hex(self.v_dmstatus)} \t>> "
                       f" impebreak:{hex(self.v_dmstatus_impebreak)}"
                       f" allhavereset:{hex(self.v_dmstatus_allhavereset)}"
                       f" allrunning:{hex(self.v_dmstatus_allrunning)}"
                       # f" anyrunning:{hex(self.v_dmstatus_anyrunning)}"
                       f" allhalted:{hex(self.v_dmstatus_allhalted)}"
                       # f" anyhalted:{hex(self.v_dmstatus_anyhalted)}"
                       f" allunavail:{hex(self.v_dmstatus_allunavail)}"
                       f" aythenticated:{hex(self.v_dmstatus_aythenticated)}"
                       # f" authbusy:{hex(self.v_dmstatus_authbusy)}"
                       f" hasresethaltreq:{hex(self.v_dmstatus_hasresethaltreq)}"
                       # f" confstrptrvalid:{hex(self.v_dmstatus_confstrptrvalid)}"
                       f" version:{hex(self.v_dmstatus_version)}"
                       )

    def dm_r_hartinfo(self):
        self.tap.dtm_dmi_op_flush()
        self.tap.dtm_dmi_read(addr=RISCV_DM_HART_INFO)
        hartinfo = self._safe_dmi_flush("dm_r_hartinfo")[0]
        self.v_hartinfo = hartinfo
        self.v_hartinfo_dataaddr = (hartinfo >> 0) & 0xfff
        self.v_hartinfo_datasize = (hartinfo >> 12) & 0xf
        self.v_hartinfo_dataaccess = (hartinfo >> 16) & 0x1
        self.v_hartinfo_nscratch = (hartinfo >> 20) & 0xf
        jtag_log.debug(f"hartinfo:{hex(self.v_hartinfo)} \t>> "
                       f" nscratch:{hex(self.v_hartinfo_nscratch)}"
                       f" dataaccess:{hex(self.v_hartinfo_dataaccess)}"
                       f" datasize:{hex(self.v_hartinfo_datasize)}"
                       f" dataaddr:{hex(self.v_hartinfo_dataaddr)}"
                       )

    def dm_r_abstractcs(self):
        self.tap.dtm_dmi_op_flush()
        self.tap.dtm_dmi_read(addr=RISCV_DM_ABSTRACT_CS)
        abstractcs = self._safe_dmi_flush("dm_r_abstractcs")[0]
        self.v_abstractcs = abstractcs
        self.v_abstractcs_datacount = (abstractcs >> 0) & 0xf
        self.v_abstractcs_cmderr = (abstractcs >> 8) & 0x7
        self.v_abstractcs_busy = (abstractcs >> 12) & 0x1
        self.v_abstractcs_progbufsize = (abstractcs >> 24) & 0x1f
        jtag_log.debug(f"abstractcs:{hex(self.v_abstractcs)} \t>> "
                       f" datacount:{hex(self.v_abstractcs_datacount)}"
                       f" cmderr:{hex(self.v_abstractcs_cmderr)}"
                       f" busy:{hex(self.v_abstractcs_busy)}"
                       f" progbufsize:{hex(self.v_abstractcs_progbufsize)}"
                       )

    def dm_r_sbcs(self):
        self.tap.dtm_dmi_op_flush()
        self.tap.dtm_dmi_read(addr=RISCV_DM_SB_CS)
        sbcs = self._safe_dmi_flush("dm_r_sbcs")[0]
        self.v_sbcs = sbcs
        self.v_sbcs_sbaccess8 = (sbcs >> 0) & 0x1  # 表示 是否支持 8 位总线访问
        self.v_sbcs_sbaccess16 = (sbcs >> 1) & 0x1  # 表示 是否支持 16 位总线访问
        self.v_sbcs_sbaccess32 = (sbcs >> 2) & 0x1  # 表示 是否支持 32 位总线访问
        self.v_sbcs_sbaccess64 = (sbcs >> 3) & 0x1  # 表示 是否支持 64 位总线访问
        self.v_sbcs_sbaccess128 = (sbcs >> 4) & 0x1  # 表示 是否支持 128 位总线访问
        self.v_sbcs_sbasize = (sbcs >> 5) & 0x7f  # 系统总线位宽  0:表示不支持总线访问
        self.v_sbcs_sberror = (sbcs >> 12) & 0x7
        self.v_sbcs_sbreadondata = (sbcs >> 15) & 0x1
        self.v_sbcs_sbautoincrement = (sbcs >> 16) & 0x1
        self.v_sbcs_absccess = (sbcs >> 17) & 0x7
        self.v_sbcs_sbreadonaddr = (sbcs >> 20) & 0x1
        self.v_sbcs_sbbusy = (sbcs >> 21) & 0x1
        self.v_sbcs_sbbusyerror = (sbcs >> 22) & 0x1
        self.v_sbcs_sbversion = (sbcs >> 29) & 0x7
        jtag_log.debug(f"sbcs:{hex(self.v_sbcs)} \t>> "
                       f" sbaccess  8:{hex(self.v_sbcs_sbaccess8)}"
                       f"  16:{hex(self.v_sbcs_sbaccess16)}"
                       f"  32:{hex(self.v_sbcs_sbaccess32)}"
                       f"  64:{hex(self.v_sbcs_sbaccess64)}"
                       f"  128:{hex(self.v_sbcs_sbaccess128)}"
                       f" sbasize:{hex(self.v_sbcs_sbasize)}"
                       f" sberror:{hex(self.v_sbcs_sberror)}"
                       f" sbreadondata:{hex(self.v_sbcs_sbreadondata)}"
                       f" sbautoincrement:{hex(self.v_sbcs_sbautoincrement)}"
                       f" absccess:{hex(self.v_sbcs_absccess)}"
                       f" sbreadonaddr:{hex(self.v_sbcs_sbreadonaddr)}"
                       f" sbbusy:{hex(self.v_sbcs_sbbusy)}"
                       f" sbbusyerror:{hex(self.v_sbcs_sbbusyerror)}"
                       f" sbversion:{hex(self.v_sbcs_sbversion)}")

    def __check_abstractcs(self, abstractcs):
        """
        检查 Abstract Command 状态寄存器

        Args:
            abstractcs: abstractcs 寄存器值

        Returns:
            bool: True 表示无错误，False 表示有错误
        """
        self.v_abstractcs = abstractcs
        self.v_abstractcs_datacount = (abstractcs >> 0) & 0x1f
        self.v_abstractcs_cmderr = (abstractcs >> 8) & 0x7
        self.v_abstractcs_busy = (abstractcs >> 12) & 0x1
        self.v_abstractcs_progbufsize = (abstractcs >> 24) & 0x1f

        if self.v_abstractcs_cmderr:
            jtag_log.debug(f"abstractcs: 0x{self.v_abstractcs:08x} | "
                           f"datacount: {self.v_abstractcs_datacount} | "
                           f"cmderr: {self.v_abstractcs_cmderr} | "
                           f"busy: {self.v_abstractcs_busy} | "
                           f"progbufsize: {self.v_abstractcs_progbufsize}")

            # 使用字典映射获取错误信息
            error_msg = self.ABSTRACT_CMD_ERRORS.get(
                self.v_abstractcs_cmderr,
                "unknown error"
            )
            jtag_log.error(f"Abstract Command Error: {error_msg}")
            return False

        return True

    def __check_sbcs(self, sbcs):
        """
        检查 System Bus 状态寄存器

        Args:
            sbcs: sbcs 寄存器值

        Returns:
            bool: True 表示无错误，False 表示有错误
        """
        self.v_sbcs = sbcs
        self.v_sbcs_sberror = (sbcs >> 12) & 0x7

        if self.v_sbcs_sberror:
            # 使用字典映射获取错误信息
            error_msg = self.SBUS_ERRORS.get(
                self.v_sbcs_sberror,
                "unknown error"
            )
            jtag_log.error(f"System Bus Error: {error_msg}")
            return False

        return True

    def _safe_dmi_flush(self, method_name=""):
        """
        安全地执行 dtm_dmi_op_flush 并返回结果

        Args:
            method_name: 调用者方法名，用于错误信息

        Returns:
            list: DMI 操作结果，非空列表

        Raises:
            Exception: 当返回空列表时
        """
        result = self.tap.dtm_dmi_op_flush()
        if not result:
            raise Exception(f"DMI operation failed to return data: {method_name}")
        return result

    #######   abstract functions  #########
    def dm_w_abstract_cmd(self, cmdtype, control):
        self.tap.dtm_dmi_write(addr=RISCV_DM_ABSTRACT_CMD, data=((cmdtype & 0xff) << 24) + (control & 0xffffff))

    def dm_w_abstractauto(self, autoexecdata, autoexecprogbuf):
        '''
        :param autoexecdata:
        :param autoexecprogbuf:
        :return:
        '''
        self.tap.dtm_dmi_write(addr=RISCV_DM_ABSTRACT_AUTO,
                               data=((autoexecprogbuf & 0xffff) << 16) + (autoexecdata & 0xfff))

    def dm_r_datax(self, index):
        self.tap.dtm_dmi_read(addr=RISCV_DM_DATA0 + index)

    def dm_w_datax(self, index, data):
        self.tap.dtm_dmi_write(addr=RISCV_DM_DATA0 + index, data=data)

    def dm_abstract_access_register(self, regno, write, transfer, postexec, size):
        '''
        :param regno:       内核寄存器地址
        :param write:       0: 读取寄存器值到 arg0  1：将arg0数据写入到寄存器
        :param transfer:    0: 不执行操作， 可以用于只执行 program buffer
        :param postexec:    1: 寄存器访问完成后，执行一次program buffer  0 : 不执行program buffer
        :param size:        2: 32bit    3: 64bit
        :return:
        '''
        cmdtype = 0
        control = (regno & 0xFFFF) + ((write & 0x1) << 16) + ((transfer & 0x1) << 17) + ((postexec & 0x1) << 18) + (
                (size & 0x7) << 20)
        self.dm_w_abstract_cmd(cmdtype, control)

    def dm_abstract_quick_access(self):
        '''
        执行一下流程:
            1. halt cpu
            2. 执行program buffer
            3. resume
        :return:
        '''
        cmdtype = 1
        control = 0
        self.dm_w_abstract_cmd(cmdtype, control)

    def dm_abstract_access_memory(self, write, aampostincrement, aamsize, aamvirtual):
        '''
        :param write:               0: 读取mem值到 arg0  1：将arg0数据写入到mem
        :param aampostincrement:    1: 操作完成后递增arg1 递增步进根据 ammsize确定
        :param aamsize:             0: 8bits  1: 16bits  2: 32bits  3: 64bits
        :param aamvirtual:          0： Addresses are physical
        :return:
        '''

        cmdtype = 2
        control = ((write & 0x1) << 16) + ((aampostincrement & 0x1) << 19) + ((aamsize & 0x3) << 20) + (
                (aamvirtual & 0x7) << 23)
        self.dm_w_abstract_cmd(cmdtype, control)

    #######     System bus  functions #########
    def dm_w_scbcs(self, sbaccess, sbreadondata, sbreadonaddr, sbautoincrement):
        '''
        :param sbaccess:    访问位宽: 0:8  1:16   2:32   3:64    4:128
        :param sbreadondata:
        :param sbreadonaddr:
        :param sbautoincrement:
        :return:
        '''
        sbcs = ((sbaccess & 0x7) << 17) + ((sbreadondata & 0x1) << 15) + ((sbreadonaddr & 0x1) << 20) + (
                (sbautoincrement & 0x1) << 16)
        self.tap.dtm_dmi_write(addr=RISCV_DM_SB_CS, data=sbcs)

    def dm_w_sbaddressx(self, index, data):
        if index == 0:
            self.tap.dtm_dmi_write(addr=RISCV_DM_SB_ADDR0, data=data)
        elif index == 1:
            self.tap.dtm_dmi_write(addr=RISCV_DM_SB_ADDR1, data=data)
        elif index == 2:
            self.tap.dtm_dmi_write(addr=RISCV_DM_SB_ADDR2, data=data)
        else:
            self.tap.dtm_dmi_write(addr=RISCV_DM_SB_ADDR3, data=data)

    def dm_w_sbdatax(self, index, data):
        if index == 0:
            self.tap.dtm_dmi_write(addr=RISCV_DM_SB_DATA0, data=data)
        elif index == 1:
            self.tap.dtm_dmi_write(addr=RISCV_DM_SB_DATA1, data=data)
        elif index == 2:
            self.tap.dtm_dmi_write(addr=RISCV_DM_SB_DATA2, data=data)
        else:
            self.tap.dtm_dmi_write(addr=RISCV_DM_SB_DATA3, data=data)

    def dm_r_sbdatax(self, index):
        if index == 0:
            self.tap.dtm_dmi_read(addr=RISCV_DM_SB_DATA0)
        elif index == 1:
            self.tap.dtm_dmi_read(addr=RISCV_DM_SB_DATA1)
        elif index == 2:
            self.tap.dtm_dmi_read(addr=RISCV_DM_SB_DATA2)
        else:
            self.tap.dtm_dmi_read(addr=RISCV_DM_SB_DATA3)

    ######################## User API ####################################
    def write_core_reg(self, addr, data):
        self.dm_w_datax(index=0, data=data)
        self.dm_abstract_access_register(regno=addr, write=1, transfer=1, postexec=0, size=2)
        self.tap.dtm_dmi_read(addr=RISCV_DM_ABSTRACT_CS)
        abstractcs = self._safe_dmi_flush("write_core_reg")[0]
        if not self.__check_abstractcs(abstractcs):
            raise Exception(f"cmderr {hex(abstractcs)}")

    def read_core_reg(self, addr):
        '''
        :param addr:
                    CSRs : 0x0000 - 0x0fff
                    GPRS : 0x1000 - 0x101f
                    FPRs : 0x1020 - 0x103f
                    RFU  : 0xC000 - 0xffff
        :return:
        '''
        self.dm_abstract_access_register(regno=addr, write=0, transfer=1, postexec=0, size=2)
        self.tap.dtm_dmi_read(addr=RISCV_DM_ABSTRACT_CS)
        self.dm_r_datax(index=0)
        res = self._safe_dmi_flush("read_core_reg")
        regdata = res[1]
        abstractcs = res[0]
        if not self.__check_abstractcs(abstractcs):
            raise Exception(f"cmderr {hex(abstractcs)}")
        return regdata

    def write_core_regs(self, addr, data_list):
        '''
        :param addr:
                    CSRs : 0x0000 - 0x0fff
                    GPRS : 0x1000 - 0x101f
                    FPRs : 0x1020 - 0x103f
                    RFU  : 0xC000 - 0xffff
        :return:
        '''
        if len(data_list) == 1:
            self.dm_w_datax(index=0, data=data_list[0])
            self.dm_abstract_access_register(regno=addr, write=1, transfer=1, postexec=0, size=2)
            self.tap.dtm_dmi_read(addr=RISCV_DM_ABSTRACT_CS)
            abstractcs = self._safe_dmi_flush("write_core_regs")[0]
            if not self.__check_abstractcs(abstractcs):
                raise Exception(f"cmderr {hex(abstractcs)}")
        else:
            self.dm_w_datax(index=0, data=data_list[0])
            self.dm_abstract_access_register(regno=addr, write=1, transfer=1, postexec=0, size=2)
            self.dm_w_abstractauto(autoexecprogbuf=0, autoexecdata=1)  # re-execute the cmd when data0 accessed
            for index in range(1, len(data_list)):
                self.dm_w_datax(index=0, data=data_list[index])
                self.dm_abstract_access_register(regno=addr + index, write=1, transfer=1, postexec=0, size=2)
            self.dm_w_abstractauto(autoexecprogbuf=0, autoexecdata=0)
            self.tap.dtm_dmi_read(addr=RISCV_DM_ABSTRACT_CS)
            abstractcs = self._safe_dmi_flush("write_core_regs")[0]
            if not self.__check_abstractcs(abstractcs):
                raise Exception(f"cmderr {hex(abstractcs)}")

    def read_core_regs(self, addr, reglen):
        '''
        :param addr:
                    CSRs : 0x0000 - 0x0fff
                    GPRS : 0x1000 - 0x101f
                    FPRs : 0x1020 - 0x103f
                    RFU  : 0xC000 - 0xffff
        :return:
        '''
        if reglen == 1:
            self.dm_abstract_access_register(regno=addr, write=0, transfer=1, postexec=0, size=2)
            self.tap.dtm_dmi_read(addr=RISCV_DM_ABSTRACT_CS)
            self.dm_r_datax(index=0)
            res = self._safe_dmi_flush("read_core_regs")
            regdata = res[1]
            abstractcs = res[0]
            if not self.__check_abstractcs(abstractcs):
                raise Exception(f"cmderr {hex(abstractcs)}")
            return [regdata]
        else:
            self.dm_abstract_access_register(regno=addr, write=0, transfer=1, postexec=0, size=2)
            self.dm_w_abstractauto(autoexecprogbuf=0, autoexecdata=1)  # re-execute the cmd when data0 accessed
            for index in range(reglen - 1):
                self.dm_r_datax(index=0)
                self.dm_abstract_access_register(regno=addr + index + 1, write=0, transfer=1, postexec=0, size=2)
            self.dm_w_abstractauto(autoexecprogbuf=0, autoexecdata=0)
            self.dm_r_datax(index=0)
            self.tap.dtm_dmi_read(addr=RISCV_DM_ABSTRACT_CS)
            regs = self._safe_dmi_flush("read_core_regs")
            if (len(regs) != (reglen + 1)):
                raise Exception(f"read_core_GPRs ERR")
            abstractcs = regs[reglen]
            if not self.__check_abstractcs(abstractcs):
                raise Exception(f"cmderr {hex(abstractcs)}")
            return regs[0:-1]

    # @fun_run_time
    def read_memory_byAbstract(self, aamsize, addr, rlen=1):
        # :param aamsize:             0: 8bits  1: 16bits  2: 32bits  3: 64bits
        if aamsize > 2:
            raise Exception(f"aamsize err")
        if rlen <= 0:
            return []
        if rlen == 1:
            self.dm_w_datax(index=1, data=addr)
            self.dm_abstract_access_memory(write=0, aampostincrement=0, aamsize=aamsize, aamvirtual=0)
            self.tap.dtm_dmi_read(addr=RISCV_DM_ABSTRACT_CS)
            self.dm_r_datax(index=0)
            res = self._safe_dmi_flush("read_memory_byAbstract")
            regdata = res[1]
            abstractcs = res[0]
            if not self.__check_abstractcs(abstractcs):
                raise Exception(f"cmderr {hex(abstractcs)}")
            return [regdata]
        else:
            self.dm_w_abstractauto(autoexecprogbuf=0, autoexecdata=1)  # re-execute the cmd when data0 accessed
            self.dm_w_datax(index=1, data=addr)
            self.dm_abstract_access_memory(write=0, aampostincrement=1, aamsize=aamsize, aamvirtual=0)

            self.tap.dtm_dmi_op_flush()

            addr_list = [RISCV_DM_DATA0] * (rlen - 1)
            data_results = self.tap.dtm_dmi_read_batch(addr_list)
            if len(data_results) != (rlen - 1):
                raise Exception("read_memory_byAbstract ERR")

            self.dm_w_abstractauto(autoexecprogbuf=0, autoexecdata=0)
            self.dm_r_datax(index=0)
            self.tap.dtm_dmi_read(addr=RISCV_DM_ABSTRACT_CS)
            res = self._safe_dmi_flush("read_memory_byAbstract")
            final_data = res[0]
            abstractcs = res[1]
            if not self.__check_abstractcs(abstractcs):
                raise Exception(f"cmderr {hex(abstractcs)}")

            data_results.append(final_data)
            return data_results

    def write_memory_byAbstract(self, aamsize, addr, data_list):
        # :param aamsize:             0: 8bits  1: 16bits  2: 32bits  3: 64bits
        if not data_list:
            return

        if len(data_list) == 1:
            self.dm_w_datax(index=1, data=addr)
            self.dm_w_datax(index=0, data=data_list[0])
            self.dm_abstract_access_memory(write=1, aampostincrement=0, aamsize=aamsize, aamvirtual=0)
            self.tap.dtm_dmi_read(addr=RISCV_DM_ABSTRACT_CS)
            res = self._safe_dmi_flush("write_memory_byAbstract")
            abstractcs = res[0]
            if not self.__check_abstractcs(abstractcs):
                raise Exception(f"cmderr {hex(abstractcs)}")
        else:
            self.dm_w_datax(index=1, data=addr)
            self.dm_w_datax(index=0, data=data_list[0])
            self.dm_abstract_access_memory(write=1, aampostincrement=1, aamsize=aamsize, aamvirtual=0)
            self.dm_w_abstractauto(autoexecprogbuf=0, autoexecdata=1)  # re-execute the cmd when data0 accessed
            for tmp in data_list[1:]:
                self.dm_w_datax(index=0, data=tmp)
            self.dm_w_abstractauto(autoexecprogbuf=0, autoexecdata=0)
            self.tap.dtm_dmi_read(addr=RISCV_DM_ABSTRACT_CS)
            abstractcs = self._safe_dmi_flush("write_memory_byAbstract")[0]
            if not self.__check_abstractcs(abstractcs):
                raise Exception("cmderr")

    def read_memory_bySysbus(self, sbaccess, addr, rlen=1):
        # :param sbaccess:             0: 8bits  1: 16bits  2: 32bits  3: 64bits
        if rlen <= 0:
            return []
        if rlen == 1:
            self.dm_w_scbcs(sbaccess=sbaccess, sbreadondata=0, sbreadonaddr=1, sbautoincrement=0)
            self.dm_w_sbaddressx(index=0, data=addr)
            self.dm_r_sbdatax(index=0)
            self.tap.dtm_dmi_read(addr=RISCV_DM_SB_CS)
            res = self._safe_dmi_flush("read_memory_bySysbus")
            regdata = res[0]
            sbcs = res[1]
            if not self.__check_sbcs(sbcs):
                raise Exception(f"sberror {hex(sbcs)}")
            return [regdata]
        else:
            self.dm_w_scbcs(sbaccess=sbaccess, sbreadondata=1, sbreadonaddr=1, sbautoincrement=1)
            self.dm_w_sbaddressx(index=0, data=addr)

            self.tap.dtm_dmi_op_flush()

            addr_list = [RISCV_DM_SB_DATA0] * (rlen - 1)
            data_results = self.tap.dtm_dmi_read_batch(addr_list)
            if len(data_results) != (rlen - 1):
                raise Exception("read_memory_bySysbus ERR")

            self.dm_w_scbcs(sbaccess=sbaccess, sbreadondata=0, sbreadonaddr=0, sbautoincrement=0)
            self.dm_r_sbdatax(index=0)
            self.tap.dtm_dmi_read(addr=RISCV_DM_SB_CS)
            res = self._safe_dmi_flush("read_memory_bySysbus")
            final_data = res[0]
            sbcs = res[1]
            if not self.__check_sbcs(sbcs):
                raise Exception(f"sberror {hex(sbcs)}")

            data_results.append(final_data)
            return data_results

    def write_memory_bySysbus(self, sbaccess, addr, data_list):
        # :param sbaccess:             0: 8bits  1: 16bits  2: 32bits  3: 64bits
        if not data_list:
            return
        if len(data_list) == 1:
            self.dm_w_scbcs(sbaccess=sbaccess, sbreadondata=0, sbreadonaddr=0, sbautoincrement=0)
            self.dm_w_sbaddressx(index=0, data=addr)
            self.dm_w_sbdatax(index=0, data=data_list[0])
            self.tap.dtm_dmi_read(addr=RISCV_DM_SB_CS)
            sbcs = self._safe_dmi_flush("write_memory_bySysbus")[0]
            if not self.__check_sbcs(sbcs):
                raise Exception(f"sberror {hex(sbcs)}")
        else:
            self.dm_w_scbcs(sbaccess=sbaccess, sbreadondata=0, sbreadonaddr=0, sbautoincrement=1)
            self.dm_w_sbaddressx(index=0, data=addr)
            for tmp in data_list:
                self.dm_w_sbdatax(index=0, data=tmp)
            self.tap.dtm_dmi_read(addr=RISCV_DM_SB_CS)
            sbcs = self._safe_dmi_flush("write_memory_bySysbus")[0]
            if not self.__check_sbcs(sbcs):
                raise Exception(f"sberror {hex(sbcs)}")

    def cpu_exit_debug(self):
        self.tap.dtm_dmi_write(addr=RISCV_DM_CONTROL, data=0)
        self.tap.dtm_dmi_op_flush()

    def cpu_halt(self, hartsello=0):
        wdata = (0x1 | (1 << 31) | (hartsello << 16))
        self.tap.dtm_dmi_write(addr=RISCV_DM_CONTROL, data=wdata)
        self.tap.dtm_dmi_op_flush()

    def cpu_resume(self, hartsello=0):
        wdata = (0x1 | (1 << 30) | (hartsello << 16))
        self.tap.dtm_dmi_write(addr=RISCV_DM_CONTROL, data=wdata)
        self.tap.dtm_dmi_op_flush()

    def cpu_assert_reset(self, hartsello=0):
        wdata = (0x1 | (1 << 1) | (hartsello << 16))
        self.tap.dtm_dmi_write(addr=RISCV_DM_CONTROL, data=wdata)
        self.tap.dtm_dmi_op_flush()

    def cpu_deassert_reset(self, hartsello=0):
        wdata = (0x1 | (1 << 28) | (hartsello << 16))
        self.tap.dtm_dmi_write(addr=RISCV_DM_CONTROL, data=wdata)
        self.tap.dtm_dmi_op_flush()

    def cpu_reset_halt(self, hartsello=0):
        # wdata = (0x1 | (1 << 1) | (1 << 31) | (hartsello << 16))
        # self.tap.dtm_dmi_write(addr=RISCV_DM_CONTROL, data=wdata)
        # self.tap.dtm_dmi_op_flush()
        # wdata = (0x1 | (1 << 28) | (1 << 31) | (hartsello << 16))
        # self.tap.dtm_dmi_write(addr=RISCV_DM_CONTROL, data=wdata)
        # self.tap.dtm_dmi_op_flush()

        wdata = (0x1 | (1 << 3) | (hartsello << 16))  # setresethaltreq
        self.tap.dtm_dmi_write(addr=RISCV_DM_CONTROL, data=wdata)
        wdata = (0x1 | (1 << 1) | (hartsello << 16))
        self.tap.dtm_dmi_write(addr=RISCV_DM_CONTROL, data=wdata)
        wdata = (0x1 | (hartsello << 16))
        self.tap.dtm_dmi_write(addr=RISCV_DM_CONTROL, data=wdata)
        wdata = (0x1 | (1 << 2) | (hartsello << 16))
        self.tap.dtm_dmi_write(addr=RISCV_DM_CONTROL, data=wdata)
        self.tap.dtm_dmi_op_flush()

    def cpu_reset_run(self, hartsello=0):
        self.cpu_assert_reset(hartsello)
        self.cpu_deassert_reset(hartsello)

    def test(self):
        start = time.time()
        for _ in range(32):
            for i in range(1024):
                self.dm_w_datax(0, 0x11223344)
        end = time.time()
        print(f"run time: {round(end - start, 3)}")


if __name__ == '__main__':
    xm = JTAG_DM(ft_serial="FT8052LF", khz=3000, cjtag_en=False)
    xm.test()
