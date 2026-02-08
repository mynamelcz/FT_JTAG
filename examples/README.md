# FT_JTAG 示例代码

本目录包含 FT_JTAG 库的使用示例。

## 示例列表

- **basic_connection.py** - 基本连接示例，演示如何连接 FTDI 设备并初始化 JTAG
- **cpu_control.py** - CPU 控制示例，演示 halt、run、reset 等操作
- **register_access.py** - 寄存器访问示例，演示读写核心寄存器
- **memory_access.py** - 内存访问示例，演示内存读写操作

## 硬件连接

在运行示例之前，请确保：

1. FTDI 设备已正确连接到计算机
2. JTAG 接口已连接到目标 RISC-V 处理器
3. 目标处理器已上电

## 运行前提条件

- 已安装 FT_JTAG 库：`pip install FT_JTAG`
- 已安装 ftd2xx 驱动：`pip install ftd2xx`
- 具有访问 FTDI 设备的权限

## 运行示例

```bash
cd examples
python basic_connection.py
```

## 注意事项

- 某些操作可能需要目标处理器处于特定状态
- 请根据实际硬件配置调整示例代码中的参数
- 如遇到连接问题，请检查硬件连接和驱动安装
