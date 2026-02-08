# 硬件配置指南

## 概述

本指南介绍如何配置 FTDI 设备与 RISC-V 处理器的 JTAG 连接。

## 支持的 FTDI 设备

FT_JTAG 支持以下 FTDI 芯片：

- **FT2232H** - 双通道高速 USB 转串口/JTAG
- **FT4232H** - 四通道高速 USB 转串口/JTAG
- **FT232H** - 单通道高速 USB 转多协议

推荐使用 FT2232H 或 FT4232H，因为它们提供独立的 JTAG 通道。

## 硬件连接

### JTAG 信号定义

| 信号 | 方向 | 说明 |
|------|------|------|
| TCK  | 输出 | 测试时钟 |
| TMS  | 输出 | 测试模式选择 |
| TDI  | 输出 | 测试数据输入 |
| TDO  | 输入 | 测试数据输出 |
| TRST | 输出 | 测试复位（可选） |
| GND  | -    | 地线 |

### FT2232H 引脚映射

使用 Channel A 作为 JTAG 接口：

| FTDI 引脚 | JTAG 信号 | 说明 |
|-----------|-----------|------|
| ADBUS0    | TCK       | 时钟输出 |
| ADBUS1    | TDI       | 数据输出 |
| ADBUS2    | TDO       | 数据输入 |
| ADBUS3    | TMS       | 模式选择 |
| ADBUS4    | TRST      | 复位（可选） |
| GND       | GND       | 地线 |

### 连接示例

```
┌─────────────┐         ┌──────────────┐
│  FTDI       │         │  RISC-V      │
│  FT2232H    │         │  Target      │
├─────────────┤         ├──────────────┤
│ ADBUS0 (TCK)├────────→│ TCK          │
│ ADBUS1 (TDI)├────────→│ TDI          │
│ ADBUS2 (TDO)│←────────┤ TDO          │
│ ADBUS3 (TMS)├────────→│ TMS          │
│ ADBUS4      ├────────→│ TRST (可选)  │
│ GND         ├─────────┤ GND          │
└─────────────┘         └──────────────┘
```

## 驱动安装

### Windows

1. 下载 FTDI D2XX 驱动：
   - 访问 [FTDI 官网](https://ftdichip.com/drivers/d2xx-drivers/)
   - 下载适用于 Windows 的驱动程序
   - 运行安装程序

2. 安装 Python 库：
   ```bash
   pip install ftd2xx
   ```

### Linux

1. 安装 libftd2xx：
   ```bash
   # 下载 libftd2xx
   wget https://ftdichip.com/wp-content/uploads/2022/07/libftd2xx-x86_64-1.4.27.tgz

   # 解压并安装
   tar -xzf libftd2xx-x86_64-1.4.27.tgz
   cd release/build
   sudo cp libftd2xx.* /usr/local/lib
   sudo chmod 0755 /usr/local/lib/libftd2xx.so.1.4.27
   sudo ln -sf /usr/local/lib/libftd2xx.so.1.4.27 /usr/local/lib/libftd2xx.so
   sudo ldconfig
   ```

2. 配置 udev 规则（可选，避免需要 root 权限）：
   ```bash
   sudo nano /etc/udev/rules.d/99-ftdi.rules
   ```

   添加以下内容：
   ```
   SUBSYSTEM=="usb", ATTRS{idVendor}=="0403", ATTRS{idProduct}=="6010", MODE="0666"
   SUBSYSTEM=="usb", ATTRS{idVendor}=="0403", ATTRS{idProduct}=="6011", MODE="0666"
   SUBSYSTEM=="usb", ATTRS{idVendor}=="0403", ATTRS{idProduct}=="6014", MODE="0666"
   ```

   重新加载 udev 规则：
   ```bash
   sudo udevadm control --reload-rules
   sudo udevadm trigger
   ```

3. 安装 Python 库：
   ```bash
   pip install ftd2xx
   ```

### macOS

1. 安装 D2XX 驱动：
   ```bash
   # 下载并安装 FTDI D2XX 驱动
   # 从 FTDI 官网下载 macOS 版本
   ```

2. 安装 Python 库：
   ```bash
   pip install ftd2xx
   ```

## 验证连接

### 检查设备

运行以下 Python 代码检查 FTDI 设备：

```python
import ftd2xx as ftd

# 列出所有 FTDI 设备
num_devices = ftd.createDeviceInfoList()
print(f"找到 {num_devices} 个 FTDI 设备")

for i in range(num_devices):
    info = ftd.getDeviceInfoDetail(i)
    print(f"设备 {i}:")
    print(f"  序列号: {info['serial'].decode()}")
    print(f"  描述: {info['description'].decode()}")
```

### 测试连接

使用 FT_JTAG 测试连接：

```python
from FT_JTAG import RV_JTAG

jtag = RV_JTAG()
try:
    jtag.open_device()
    print("✓ 设备连接成功")

    jtag.init_jtag()
    print("✓ JTAG 初始化成功")

    idcode = jtag.read_idcode()
    print(f"✓ IDCODE: 0x{idcode:08x}")

except Exception as e:
    print(f"✗ 错误: {e}")
finally:
    jtag.close_device()
```

## 常见问题

### 问题 1：找不到设备

**症状：** 程序报告找不到 FTDI 设备

**解决方案：**
1. 检查 USB 连接
2. 确认驱动已正确安装
3. 在 Linux 上检查 udev 规则
4. 尝试使用不同的 USB 端口

### 问题 2：无法读取 IDCODE

**症状：** IDCODE 读取失败或返回全 0 或全 1

**解决方案：**
1. 检查 JTAG 信号连接
2. 确认目标设备已上电
3. 检查 TCK 时钟频率是否合适
4. 验证 TDO 信号是否正常

### 问题 3：权限错误（Linux）

**症状：** 提示权限不足

**解决方案：**
1. 配置 udev 规则（见上文）
2. 或使用 sudo 运行
3. 将用户添加到 dialout 组：
   ```bash
   sudo usermod -a -G dialout $USER
   ```

### 问题 4：通信不稳定

**症状：** 偶尔出现通信错误

**解决方案：**
1. 使用较短的连接线
2. 添加地线连接
3. 降低 TCK 时钟频率
4. 检查电源稳定性

## 电气特性

### 电压电平

- FTDI 输出：3.3V CMOS
- 目标设备：确保兼容 3.3V 信号
- 如需要，使用电平转换器

### 时钟频率

- 默认：1 MHz
- 最大：30 MHz（取决于连接质量）
- 建议：6 MHz 以下以确保稳定性

## 高级配置

### 多设备支持

如果连接多个 FTDI 设备，可以通过序列号选择：

```python
jtag = RV_JTAG()
jtag.open_device(serial="FT12345")  # 指定序列号
```

### 自定义引脚映射

如需使用不同的引脚映射，可以修改 `MyFTDI.py` 中的配置。

## 参考资料

- [FTDI D2XX Programmer's Guide](https://ftdichip.com/document/programming-guides/)
- [FTDI MPSSE Basics](https://ftdichip.com/document/application-notes/)
- [JTAG IEEE 1149.1 Standard](https://standards.ieee.org/standard/1149_1-2013.html)
