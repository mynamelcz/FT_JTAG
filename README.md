# FT_JTAG - RISC-V JTAG Debug Interface

通过 FTDI USB-to-JTAG 适配器与 RISC-V 处理器进行调试通信的 Python 库。

## 主要特性

- **CPU 状态控制** - halt、run、reset 等操作
- **核心寄存器读写** - 支持通用寄存器 x0-x31、PC、CSR
- **内存访问** - 支持 8/16/32 位读写操作
- **多种访问方式** - 支持 System Bus 和 Abstract Command
- **JTAG 协议支持** - 支持标准 JTAG 和 Compact JTAG (cJTAG)

## 安装

### 安装依赖

```bash
pip install ftd2xx
```

### 安装 FT_JTAG

```bash
pip install FT_JTAG
```

或从源码安装：

```bash
git clone https://github.com/lcz/FT_JTAG.git
cd FT_JTAG
pip install -e .
```

## 快速开始

```python
from FT_JTAG import RV_JTAG

# 创建 JTAG 实例并连接
jtag = RV_JTAG()
jtag.open_device()

# 暂停 CPU
jtag.halt()

# 读取程序计数器
pc = jtag.read_core_reg('pc')
print(f"PC = 0x{pc:08x}")

# 读取内存
data = jtag.read_mem(0x80000000, 4)
print(f"Memory at 0x80000000: {data.hex()}")

# 恢复 CPU 运行
jtag.run()
```

## 硬件要求

- FTDI FT2232H/FT4232H 或兼容设备
- 支持 JTAG 接口的 RISC-V 处理器

## 依赖要求

- Python 3.8+
- ftd2xx >= 1.3.0

## 文档

详细文档请参阅 [docs/](docs/) 目录：

- [API 参考](docs/api_reference.md)
- [架构说明](docs/architecture.md)
- [硬件配置指南](docs/hardware_setup.md)

## 示例

更多示例代码请参阅 [examples/](examples/) 目录：

- [基本连接](examples/basic_connection.py)
- [CPU 控制](examples/cpu_control.py)
- [寄存器访问](examples/register_access.py)
- [内存访问](examples/memory_access.py)

## 许可证

本项目采用 MIT License - 详见 [LICENSE](LICENSE) 文件

## 贡献

欢迎贡献！请查看 [CONTRIBUTING.md](CONTRIBUTING.md) 了解如何参与项目。

## 问题反馈

如有问题或建议，请在 GitHub Issues 中提交。
