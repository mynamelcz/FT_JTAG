"""
寄存器访问示例

演示如何读写 RISC-V 核心寄存器，包括通用寄存器、PC 和 CSR。
"""

from FT_JTAG import RV_JTAG


def main():
    print("FT_JTAG 寄存器访问示例")
    print("-" * 50)

    jtag = RV_JTAG()

    try:
        # 连接设备
        print("正在连接设备...")
        jtag.open_device()
        jtag.init_jtag()
        print("✓ 设备连接成功\n")

        # 暂停 CPU
        print("暂停 CPU...")
        jtag.halt()
        print("✓ CPU 已暂停\n")

        # 1. 读取通用寄存器
        print("1. 读取通用寄存器")
        print("-" * 30)
        registers = ['x1_ra', 'x2_sp', 'x8_s0', 'x10_a0', 'x11_a1']
        for reg_name in registers:
            value = jtag.read_core_reg(reg_name)
            print(f"  {reg_name:10s} = 0x{value:08x}")
        print()

        # 2. 读取 PC
        print("2. 读取程序计数器")
        print("-" * 30)
        pc = jtag.read_core_reg('pc')
        print(f"  PC = 0x{pc:08x}\n")

        # 3. 写入寄存器（示例：写入 x10_a0）
        print("3. 写入寄存器")
        print("-" * 30)
        test_value = 0x12345678
        print(f"  写入 x10_a0 = 0x{test_value:08x}")
        jtag.write_core_reg('x10_a0', test_value)

        # 读回验证
        readback = jtag.read_core_reg('x10_a0')
        print(f"  读回 x10_a0 = 0x{readback:08x}")
        if readback == test_value:
            print("  ✓ 写入验证成功\n")
        else:
            print("  ✗ 写入验证失败\n")

        # 4. 读取 CSR（如果支持）
        print("4. 读取 CSR 寄存器")
        print("-" * 30)
        if hasattr(jtag, 'read_csr'):
            # mstatus, mtvec, mepc 等
            csr_list = [
                ('mstatus', 0x300),
                ('mtvec', 0x305),
                ('mepc', 0x341),
            ]
            for csr_name, csr_addr in csr_list:
                try:
                    value = jtag.read_csr(csr_addr)
                    print(f"  {csr_name:10s} (0x{csr_addr:03x}) = 0x{value:08x}")
                except:
                    print(f"  {csr_name:10s} (0x{csr_addr:03x}) = 读取失败")
        else:
            print("  ⚠ 当前版本不支持 CSR 访问")
        print()

        print("-" * 50)
        print("寄存器访问测试完成！")

    except Exception as e:
        print(f"✗ 错误: {e}")

    finally:
        if hasattr(jtag, 'close_device'):
            jtag.close_device()
            print("设备已关闭")


if __name__ == "__main__":
    main()
