"""
CPU 控制示例

演示如何控制 RISC-V CPU 的运行状态，包括 halt、run、reset 等操作。
"""

from FT_JTAG import RV_JTAG
import time


def main():
    print("FT_JTAG CPU 控制示例")
    print("-" * 50)

    jtag = RV_JTAG()

    try:
        # 连接设备
        print("正在连接设备...")
        jtag.open_device()
        jtag.init_jtag()
        print("✓ 设备连接成功\n")

        # 1. 暂停 CPU
        print("1. 暂停 CPU")
        jtag.halt()
        time.sleep(0.1)
        if jtag.is_halted():
            print("✓ CPU 已暂停\n")
        else:
            print("✗ CPU 暂停失败\n")

        # 2. 读取当前 PC
        print("2. 读取程序计数器 (PC)")
        pc = jtag.read_core_reg('pc')
        print(f"✓ PC = 0x{pc:08x}\n")

        # 3. 恢复 CPU 运行
        print("3. 恢复 CPU 运行")
        jtag.run()
        time.sleep(0.1)
        if not jtag.is_halted():
            print("✓ CPU 正在运行\n")
        else:
            print("✗ CPU 恢复运行失败\n")

        # 4. 再次暂停
        print("4. 再次暂停 CPU")
        jtag.halt()
        time.sleep(0.1)
        print("✓ CPU 已暂停\n")

        # 5. 单步执行（如果支持）
        print("5. 单步执行")
        if hasattr(jtag, 'step'):
            jtag.step()
            new_pc = jtag.read_core_reg('pc')
            print(f"✓ 单步执行后 PC = 0x{new_pc:08x}\n")
        else:
            print("⚠ 当前版本不支持单步执行\n")

        print("-" * 50)
        print("CPU 控制测试完成！")

    except Exception as e:
        print(f"✗ 错误: {e}")

    finally:
        if hasattr(jtag, 'close_device'):
            jtag.close_device()
            print("设备已关闭")


if __name__ == "__main__":
    main()
