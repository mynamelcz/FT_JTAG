"""
基本连接示例

演示如何连接 FTDI 设备并初始化 JTAG 接口。
"""

from FT_JTAG import RV_JTAG


def main():
    print("FT_JTAG 基本连接示例")
    print("-" * 50)

    # 创建 JTAG 实例
    jtag = RV_JTAG()

    try:
        # 打开 FTDI 设备
        print("正在连接 FTDI 设备...")
        jtag.open_device()
        print("✓ 设备连接成功")

        # 初始化 JTAG 接口
        print("正在初始化 JTAG 接口...")
        jtag.init_jtag()
        print("✓ JTAG 初始化成功")

        # 读取 IDCODE
        print("正在读取 IDCODE...")
        idcode = jtag.read_idcode()
        print(f"✓ IDCODE: 0x{idcode:08x}")

        # 检查 CPU 状态
        print("正在检查 CPU 状态...")
        is_halted = jtag.is_halted()
        status = "已暂停" if is_halted else "运行中"
        print(f"✓ CPU 状态: {status}")

        print("-" * 50)
        print("连接测试完成！")

    except Exception as e:
        print(f"✗ 错误: {e}")

    finally:
        # 关闭设备
        if hasattr(jtag, 'close_device'):
            jtag.close_device()
            print("设备已关闭")


if __name__ == "__main__":
    main()
