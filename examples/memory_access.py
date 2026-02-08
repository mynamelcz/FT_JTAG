"""
内存访问示例

演示如何读写 RISC-V 处理器的内存，支持 8/16/32 位访问。
"""

from FT_JTAG import RV_JTAG


def main():
    print("FT_JTAG 内存访问示例")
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

        # 定义测试地址（请根据实际硬件修改）
        test_addr = 0x80000000

        # 1. 读取内存（32位）
        print("1. 读取内存（32位）")
        print("-" * 30)
        data = jtag.read_mem(test_addr, 4)
        print(f"  地址 0x{test_addr:08x}: {data.hex()}")
        value = int.from_bytes(data, byteorder='little')
        print(f"  值: 0x{value:08x}\n")

        # 2. 批量读取内存
        print("2. 批量读取内存（16字节）")
        print("-" * 30)
        data = jtag.read_mem(test_addr, 16)
        print(f"  地址 0x{test_addr:08x}:")
        for i in range(0, len(data), 4):
            chunk = data[i:i+4]
            value = int.from_bytes(chunk, byteorder='little')
            print(f"    +0x{i:02x}: 0x{value:08x}")
        print()

        # 3. 写入内存（32位）
        print("3. 写入内存（32位）")
        print("-" * 30)
        test_value = 0xDEADBEEF
        write_data = test_value.to_bytes(4, byteorder='little')
        print(f"  写入地址 0x{test_addr:08x}: 0x{test_value:08x}")
        jtag.write_mem(test_addr, write_data)

        # 读回验证
        readback = jtag.read_mem(test_addr, 4)
        readback_value = int.from_bytes(readback, byteorder='little')
        print(f"  读回: 0x{readback_value:08x}")
        if readback_value == test_value:
            print("  ✓ 写入验证成功\n")
        else:
            print("  ✗ 写入验证失败\n")

        # 4. 16位访问
        print("4. 16位内存访问")
        print("-" * 30)
        if hasattr(jtag, 'read_mem16'):
            data = jtag.read_mem16(test_addr, 2)
            value = int.from_bytes(data, byteorder='little')
            print(f"  读取 16位: 0x{value:04x}\n")
        else:
            print("  ⚠ 使用 32位访问模拟 16位访问\n")

        # 5. 8位访问
        print("5. 8位内存访问")
        print("-" * 30)
        if hasattr(jtag, 'read_mem8'):
            data = jtag.read_mem8(test_addr, 1)
            print(f"  读取 8位: 0x{data[0]:02x}\n")
        else:
            print("  ⚠ 使用 32位访问模拟 8位访问\n")

        print("-" * 50)
        print("内存访问测试完成！")

    except Exception as e:
        print(f"✗ 错误: {e}")

    finally:
        if hasattr(jtag, 'close_device'):
            jtag.close_device()
            print("设备已关闭")


if __name__ == "__main__":
    main()
