"""
RISC-V JTAG 调试接口模块

本模块提供了通过 JTAG 接口与 RISC-V 处理器进行调试通信的高层接口。
支持 CPU 控制、寄存器读写、内存访问等功能。
"""

import time
from FT_JTAG.MyFTDI import MyFTOP, print_run_time, FTDI_LATENCY, FTDI_USB_BUFFER_SIZE
from FT_JTAG.jtag_dm import JTAG_DM, USB_DRV_FTD2XX, USB_DRV_MYUSB
from FT_JTAG.riscv_encoding import *
from FT_JTAG.jtag_log import *


class RV_JTAG():
    """
    RISC-V JTAG 调试类

    提供 RISC-V 处理器的 JTAG 调试功能，包括：
    - CPU 状态控制（halt、run、reset）
    - 核心寄存器读写
    - 内存访问（支持 8/16/32 位）
    - 支持 System Bus 和 Abstract Command 两种访问方式
    """
    def __init__(self):
        """
        初始化 RV_JTAG 实例

        设置核心寄存器映射表、日志级别常量和设备信息变量
        """
        # RISC-V 核心寄存器映射表
        # 0x1000 标志表示这是通用寄存器（GPR），低12位是寄存器编号
        self.CORE_REGS = {
            'x0_zero': 0 | 0x1000,   # 零寄存器，硬连线为0
            'x1_ra': 1 | 0x1000,     # 返回地址寄存器
            'x2_sp': 2 | 0x1000,     # 栈指针寄存器
            'x3_gp': 3 | 0x1000,     # 全局指针寄存器
            'x4_tp': 4 | 0x1000,     # 线程指针寄存器
            'x5_t0': 5 | 0x1000,     # 临时寄存器 t0
            'x6_t1': 6 | 0x1000,     # 临时寄存器 t1
            'x7_t2': 7 | 0x1000,     # 临时寄存器 t2
            'x8_s0': 8 | 0x1000,     # 保存寄存器 s0 / 帧指针 fp
            'x9_s1': 9 | 0x1000,     # 保存寄存器 s1
            'x10_a0': 10 | 0x1000,   # 函数参数/返回值寄存器 a0
            'x11_a1': 11 | 0x1000,   # 函数参数/返回值寄存器 a1
            'x12_a2': 12 | 0x1000,   # 函数参数寄存器 a2
            'x13_a3': 13 | 0x1000,   # 函数参数寄存器 a3
            'x14_a4': 14 | 0x1000,   # 函数参数寄存器 a4
            'x15_a5': 15 | 0x1000,   # 函数参数寄存器 a5
            'x16_a6': 16 | 0x1000,   # 函数参数寄存器 a6
            'x17_a7': 17 | 0x1000,   # 函数参数寄存器 a7
            'x18_s2': 18 | 0x1000,   # 保存寄存器 s2
            'x19_s3': 19 | 0x1000,   # 保存寄存器 s3
            'x20_s4': 20 | 0x1000,   # 保存寄存器 s4
            'x21_s5': 21 | 0x1000,   # 保存寄存器 s5
            'x22_s6': 22 | 0x1000,   # 保存寄存器 s6
            'x23_s7': 23 | 0x1000,   # 保存寄存器 s7
            'x24_s8': 24 | 0x1000,   # 保存寄存器 s8
            'x25_s9': 25 | 0x1000,   # 保存寄存器 s9
            'x26_s10': 26 | 0x1000,  # 保存寄存器 s10
            'x27_s11': 27 | 0x1000,  # 保存寄存器 s11
            'x28_t3': 28 | 0x1000,   # 临时寄存器 t3
            'x29_t4': 29 | 0x1000,   # 临时寄存器 t4
            'x30_t5': 30 | 0x1000,   # 临时寄存器 t5
            'x31_t6': 31 | 0x1000,   # 临时寄存器 t6
            'pc': CSR_DPC,           # 程序计数器（调试模式下的 PC）
        }

        # 日志级别常量定义
        self.LOG_LVEL_CRITICAL = 50  # 严重错误
        self.LOG_LVEL_ERROR = 40     # 错误
        self.LOG_LVEL_WARNING = 30   # 警告
        self.LOG_LVEL_INFO = 20      # 信息
        self.LOG_LVEL_DEBUG = 10     # 调试
        self.LOG_LVEL_NOTSET = 0     # 未设置

        # 设备信息
        self.dm = None
        self.inf_sbasize = 0  # system bus 位宽，为0表示不支持 system bus
        self.inf_manufld = 0  # 厂家ID

    @staticmethod
    def show_link_devices():
        """
        显示所有可用的 FTDI 设备列表

        静态方法，无需实例化即可调用
        """
        print(MyFTOP.show_devices())

    def logLevel(self, level):
        """
        设置日志输出级别

        Args:
            level: 日志级别，可选值：
                CRITICAL = 50  严重错误
                ERROR = 40     错误
                WARNING = 30   警告
                INFO = 20      信息
                DEBUG = 10     调试
                NOTSET = 0     未设置
        """
        jtag_log.setLevel(level)

    def open_link(self, usb_drv=USB_DRV_FTD2XX,
                  ft_serial: str = None,
                  ft_description: str = None,
                  khz=1000,
                  cjtag_en: bool = False,
                  latency_ms=FTDI_LATENCY,
                  usb_buffer_size=FTDI_USB_BUFFER_SIZE,
                  activity_led=False):
        """
        打开 JTAG 调试链接

        Args:
            usb_drv: USB 驱动类型，默认使用 FTD2XX 驱动
            ft_serial: FTDI 设备序列号，用于指定特定设备
            ft_description: FTDI 设备描述字符串
            khz: JTAG 时钟频率（单位：kHz），默认 1000kHz
            cjtag_en: 是否启用 cJTAG 模式，默认 False
            latency_ms: FTDI 读写延迟，默认 2ms
            usb_buffer_size: FTDI USB 收发缓冲大小
            activity_led: 是否在大批量传输时闪烁活动灯

        Raises:
            Exception: 链接打开失败时抛出异常
        """
        try:
            self.dm = JTAG_DM(usb_drv=usb_drv, ft_serial=ft_serial, ft_description=ft_description, khz=khz,
                              cjtag_en=cjtag_en, latency_ms=latency_ms,
                              usb_buffer_size=usb_buffer_size, activity_led=activity_led)
        except Exception as msg:
            self.dm = None
            raise Exception(f"Link Open Err:{msg}")

    def close_link(self):
        """
        关闭 JTAG 调试链接

        释放 USB 设备资源并清空调试模块对象
        """
        if self.dm is None:
            return

        try:
            ft_op = getattr(self.dm, "ft", None)
            ft_handle = getattr(ft_op, "ft", None)
            if ft_handle is not None:
                ft_handle.close()
        finally:
            self.dm = None

    def connet_cpu(self):
        """
        连接到目标 CPU

        执行初始化序列：
        1. 读取 IDCODE 识别设备
        2. 复位 Debug Module 和 DMI
        3. 读取 hart 信息、抽象命令状态、系统总线状态
        4. 保存厂家 ID 和系统总线位宽信息
        """
        self.dm.dm_r_idcode()
        # dmohardresert = 1  dmirest = 1  复位 Debug Module 和 DMI
        self.dm.dm_dtmcs(dr=(1 << 17) | (1 << 16))
        self.dm.dm_r_hartinfo()
        self.dm.dm_r_abstractcs()
        self.dm.dm_r_sbcs()
        self.inf_manufld = self.dm.v_idcode_Manufld
        self.inf_sbasize = self.dm.v_sbcs_sbasize

    def exit_debug(self):
        """
        退出调试模式

        恢复 CPU 运行并退出调试状态
        """
        self.dm.cpu_resume()
        self.dm.cpu_exit_debug()

    def read_hard_id(self):
        """
        读取 Hart ID

        Returns:
            int: Hart ID 值（硬件线程标识符）
        """
        reg = self.dm.read_core_reg(addr=CSR_MHARTID)
        jtag_log.debug(f"hartid: {reg}")
        return reg

    def cpu_state(self):
        """
        获取 CPU 当前状态

        Returns:
            int: CPU 状态码
                0 - CPU 已停止（halted）
                1 - CPU 已复位（reset）
                3 - CPU 正在运行（running）
        """
        self.dm.dm_r_dmstatus()
        if self.dm.v_dmstatus_allhalted:
            return 0
        if self.dm.v_dmstatus_allhavereset:
            return 1
        if self.dm.v_dmstatus_allrunning:
            return 3

    def cpu_halt(self, hartsello=0):
        """
        停止 CPU 运行

        Args:
            hartsello: Hart 选择器低位，用于多核系统选择目标核心，默认为 0
        """
        self.dm.cpu_halt(hartsello)

    def cpu_run(self, hartsello=0):
        """
        启动 CPU 运行

        Args:
            hartsello: Hart 选择器低位，用于多核系统选择目标核心，默认为 0
        """
        self.dm.cpu_resume(hartsello)

    def cpu_assert_reset(self, hartsello=0):
        """
        保持 CPU 复位状态

        Args:
            hartsello: Hart 选择器低位，用于多核系统选择目标核心，默认为 0
        """
        self.dm.cpu_assert_reset(hartsello)

    def cpu_deassert_reset(self, hartsello=0):
        """
        释放 CPU 复位信号

        Args:
            hartsello: Hart 选择器低位，用于多核系统选择目标核心，默认为 0
        """
        self.dm.cpu_deassert_reset(hartsello)

    def cpu_reset_run(self, hartsello=0):
        """
        复位 CPU 后立即运行

        Args:
            hartsello: Hart 选择器低位，用于多核系统选择目标核心，默认为 0
        """
        self.dm.cpu_reset_run(hartsello)

    def cpu_reset_halt(self, hartsello=0):
        """
        复位 CPU 并停止在复位后的第一条指令

        Args:
            hartsello: Hart 选择器低位，用于多核系统选择目标核心，默认为 0
        """
        self.dm.cpu_reset_halt(hartsello)

    def read_core_reg(self, name):
        """
        通过寄存器名称读取核心寄存器

        Args:
            name: 寄存器名称，如 'x0_zero', 'x1_ra', 'pc' 等

        Returns:
            int: 寄存器值
        """
        addr = self.CORE_REGS[name]
        reg = self.dm.read_core_reg(addr=addr)
        return reg

    def write_core_reg(self, name, data):
        """
        通过寄存器名称写入核心寄存器

        Args:
            name: 寄存器名称，如 'x0_zero', 'x1_ra', 'pc' 等
            data: 要写入的数据值
        """
        addr = self.CORE_REGS[name]
        self.dm.write_core_reg(addr=addr, data=data)

    def read_core_reg_by_addr(self, addr):
        """
        通过寄存器地址读取核心寄存器

        Args:
            addr: 寄存器地址（CSR 地址或 GPR 编号）

        Returns:
            int: 寄存器值
        """
        reg = self.dm.read_core_reg(addr=addr)
        return reg

    def write_core_reg_by_addr(self, addr, data):
        """
        通过寄存器地址写入核心寄存器

        Args:
            addr: 寄存器地址（CSR 地址或 GPR 编号）
            data: 要写入的数据值
        """
        self.dm.write_core_reg(addr=addr, data=data)

    # @print_run_time
    def write_mem32(self, addr, data_list):
        """
        写入 32 位内存数据

        根据设备是否支持 System Bus 自动选择访问方式

        Args:
            addr: 内存地址（需要 4 字节对齐）
            data_list: 要写入的 32 位数据列表
        """
        if not data_list:
            return
        if self.inf_sbasize:
            self.dm.write_memory_bySysbus(sbaccess=2, addr=addr, data_list=data_list)
        else:
            self.dm.write_memory_byAbstract(aamsize=2, addr=addr, data_list=data_list)

    # @print_run_time
    def read_mem32(self, addr, rlen):
        """
        读取 32 位内存数据

        根据设备是否支持 System Bus 自动选择访问方式

        Args:
            addr: 内存地址（需要 4 字节对齐）
            rlen: 要读取的 32 位数据个数

        Returns:
            list: 32 位数据列表
        """
        if rlen <= 0:
            return []
        if self.inf_sbasize:
            data = self.dm.read_memory_bySysbus(sbaccess=2, addr=addr, rlen=rlen)
        else:
            data = self.dm.read_memory_byAbstract(aamsize=2, addr=addr, rlen=rlen)
        return data

    def write_mem16(self, addr, data_list):
        """
        写入 16 位内存数据

        根据设备是否支持 System Bus 自动选择访问方式

        Args:
            addr: 内存地址（需要 2 字节对齐）
            data_list: 要写入的 16 位数据列表
        """
        if not data_list:
            return
        if self.inf_sbasize:
            self.dm.write_memory_bySysbus(sbaccess=1, addr=addr, data_list=data_list)
        else:
            self.dm.write_memory_byAbstract(aamsize=1, addr=addr, data_list=data_list)

    def read_mem16(self, addr, rlen):
        """
        读取 16 位内存数据

        根据设备是否支持 System Bus 自动选择访问方式

        Args:
            addr: 内存地址（需要 2 字节对齐）
            rlen: 要读取的 16 位数据个数

        Returns:
            list: 16 位数据列表
        """
        if rlen <= 0:
            return []
        if self.inf_sbasize:
            data = self.dm.read_memory_bySysbus(sbaccess=1, addr=addr, rlen=rlen)
        else:
            data = self.dm.read_memory_byAbstract(aamsize=1, addr=addr, rlen=rlen)
        return data

    def write_mem8(self, addr, data_list):
        """
        写入 8 位内存数据

        根据设备是否支持 System Bus 自动选择访问方式

        Args:
            addr: 内存地址（无对齐要求）
            data_list: 要写入的 8 位数据列表
        """
        if not data_list:
            return
        if self.inf_sbasize:
            self.dm.write_memory_bySysbus(sbaccess=0, addr=addr, data_list=data_list)
        else:
            self.dm.write_memory_byAbstract(aamsize=0, addr=addr, data_list=data_list)

    def read_mem8(self, addr, rlen):
        """
        读取 8 位内存数据

        根据设备是否支持 System Bus 自动选择访问方式

        Args:
            addr: 内存地址（无对齐要求）
            rlen: 要读取的字节数

        Returns:
            list: 8 位数据列表
        """
        if rlen <= 0:
            return []
        if self.inf_sbasize:
            data = self.dm.read_memory_bySysbus(sbaccess=0, addr=addr, rlen=rlen)
        else:
            data = self.dm.read_memory_byAbstract(aamsize=0, addr=addr, rlen=rlen)
        return data

    def read_bytes(self, addr, blen):
        """
        读取任意长度的字节数据（智能优化版）

        自动选择最优的访问方式：
        - 对于未对齐的起始地址，使用 8 位访问
        - 对于对齐的中间部分，使用 32 位访问以提高效率
        - 对于未对齐的结尾部分，使用 8 位访问

        Args:
            addr: 起始内存地址（无对齐要求）
            blen: 要读取的字节数

        Returns:
            list: 字节数据列表
        """
        if blen < 0:
            raise ValueError("blen must be >= 0")
        if blen == 0:
            return []

        lead_bytes = min((-addr) % 4, blen)
        aligned_addr = addr + lead_bytes
        remaining = blen - lead_bytes
        word_num = remaining >> 2
        tail_bytes = remaining & 0x3
        tail_addr = aligned_addr + (word_num << 2)

        data_bytes = []

        # 读取起始未对齐部分（使用 8 位访问）
        if lead_bytes:
            data_bytes += self.read_mem8(addr, lead_bytes)

        # 读取中间对齐部分（使用 32 位访问以提高效率）
        if word_num:
            wdatas = self.read_mem32(aligned_addr, word_num)
            # 将 32 位数据拆分为字节
            for tmp in wdatas:
                data_bytes.append((tmp >> 0) & 0xff)   # 字节 0
                data_bytes.append((tmp >> 8) & 0xff)   # 字节 1
                data_bytes.append((tmp >> 16) & 0xff)  # 字节 2
                data_bytes.append((tmp >> 24) & 0xff)  # 字节 3

        # 读取结尾未对齐部分（使用 8 位访问）
        if tail_bytes:
            data_bytes += self.read_mem8(tail_addr, tail_bytes)

        return data_bytes

    def write_bytes(self, addr, bdata: list):
        """
        写入任意长度的字节数据（智能优化版）

        自动选择最优的访问方式：
        - 对于未对齐的起始地址，使用 8 位访问
        - 对于对齐的中间部分，使用 32 位访问以提高效率
        - 对于未对齐的结尾部分，使用 8 位访问

        Args:
            addr: 起始内存地址（无对齐要求）
            bdata: 要写入的字节数据列表
        """
        bdata = [(value & 0xff) for value in bdata]
        if not bdata:
            return

        lead_bytes = min((-addr) % 4, len(bdata))
        aligned_addr = addr + lead_bytes
        remaining = len(bdata) - lead_bytes
        word_num = remaining >> 2
        tail_bytes = remaining & 0x3
        tail_addr = aligned_addr + (word_num << 2)

        index = 0

        # 写入起始未对齐部分（使用 8 位访问）
        if lead_bytes:
            self.write_mem8(addr, bdata[0:lead_bytes])
            index += lead_bytes

        # 写入中间对齐部分（使用 32 位访问以提高效率）
        if word_num:
            wdatas = []
            # 将字节数据组合成 32 位字
            for _ in range(word_num):
                wtmp = bdata[index] + (bdata[index + 1] << 8) + (bdata[index + 2] << 16) + (bdata[index + 3] << 24)
                index += 4
                wdatas.append(wtmp)

            self.write_mem32(aligned_addr, wdatas)

        # 写入结尾未对齐部分（使用 8 位访问）
        if tail_bytes:
            self.write_mem8(tail_addr, bdata[index:index + tail_bytes])

    # ==================== 状态查询增强 API ====================

    def is_halted(self):
        """
        检查 CPU 是否已停止

        Returns:
            bool: True 表示 CPU 已停止，False 表示未停止
        """
        return self.cpu_state() == 0

    def is_running(self):
        """
        检查 CPU 是否正在运行

        Returns:
            bool: True 表示 CPU 正在运行，False 表示未运行
        """
        return self.cpu_state() == 3

    def is_reset(self):
        """
        检查 CPU 是否处于复位状态

        Returns:
            bool: True 表示 CPU 处于复位状态，False 表示未复位
        """
        return self.cpu_state() == 1

    def wait_halt(self, timeout_ms=1000):
        """
        等待 CPU 停止运行

        Args:
            timeout_ms: 超时时间（毫秒），默认 1000ms

        Returns:
            bool: True 表示 CPU 成功停止，False 表示超时
        """
        start_time = time.time()
        while (time.time() - start_time) * 1000 < timeout_ms:
            if self.is_halted():
                return True
            time.sleep(0.001)  # 休眠 1ms
        return False

    # ==================== 单步执行 API ====================

    def step_instruction(self):
        """
        单步执行一条指令

        CPU 必须处于 halt 状态才能单步执行。
        执行后 CPU 会自动停止在下一条指令处。

        Returns:
            bool: True 表示单步执行成功，False 表示失败
        """
        if not self.is_halted():
            jtag_log.warning("CPU 未处于 halt 状态，无法单步执行")
            return False

        # 读取 DCSR 寄存器
        dcsr = self.read_core_reg_by_addr(CSR_DCSR)

        # 设置 step 位（bit 2）
        dcsr |= (1 << 2)
        self.write_core_reg_by_addr(CSR_DCSR, dcsr)

        # 恢复运行
        self.cpu_run()

        # 等待 CPU 再次停止
        success = self.wait_halt(timeout_ms=1000)

        # 清除 step 位
        dcsr = self.read_core_reg_by_addr(CSR_DCSR)
        dcsr &= ~(1 << 2)
        self.write_core_reg_by_addr(CSR_DCSR, dcsr)

        return success

    # ==================== 地址-数据对写入 API ====================

    def write_mem32_pairs(self, addr_data_pairs):
        """
        写入多个地址-数据对（32 位）

        适用于需要写入多个不连续地址的场景，比如配置寄存器组。

        Args:
            addr_data_pairs: 地址-数据对列表，格式为 [(addr1, data1), (addr2, data2), ...]
                           或字典格式 {addr1: data1, addr2: data2, ...}

        Example:
            # 使用列表格式
            jtag.write_mem32_pairs([
                (0x40000000, 0x12345678),
                (0x40000010, 0xABCDEF00),
                (0x40000020, 0x11223344)
            ])

            # 使用字典格式
            jtag.write_mem32_pairs({
                0x40000000: 0x12345678,
                0x40000010: 0xABCDEF00,
                0x40000020: 0x11223344
            })
        """
        # 支持字典格式，转换为列表
        if isinstance(addr_data_pairs, dict):
            addr_data_pairs = list(addr_data_pairs.items())

        # 逐个写入地址-数据对
        for addr, data in addr_data_pairs:
            self.write_mem32(addr, [data])


if __name__ == '__main__':
    RV_JTAG.show_link_devices()
    xm = RV_JTAG()
    xm.open_link(ft_serial="218YC73A", khz=1000, cjtag_en=False)
