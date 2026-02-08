# API 参考文档

## RV_JTAG 类

`RV_JTAG` 是 FT_JTAG 库的主要接口类，提供 RISC-V 处理器的 JTAG 调试功能。

### 初始化

```python
from FT_JTAG import RV_JTAG

jtag = RV_JTAG()
```

### 设备管理

#### open_device()

打开 FTDI 设备并建立连接。

```python
jtag.open_device()
```

**参数：** 无

**返回值：** 无

**异常：** 如果设备未找到或无法打开，抛出异常

---

#### close_device()

关闭 FTDI 设备连接。

```python
jtag.close_device()
```

**参数：** 无

**返回值：** 无

---

#### init_jtag()

初始化 JTAG 接口，配置 TAP 状态机。

```python
jtag.init_jtag()
```

**参数：** 无

**返回值：** 无

---

### CPU 控制

#### halt()

暂停 CPU 执行。

```python
jtag.halt()
```

**参数：** 无

**返回值：** 无

**说明：** CPU 将停止执行指令，进入调试模式

---

#### run()

恢复 CPU 执行。

```python
jtag.run()
```

**参数：** 无

**返回值：** 无

**说明：** CPU 将从当前 PC 位置继续执行

---

#### reset()

复位 CPU。

```python
jtag.reset()
```

**参数：** 无

**返回值：** 无

**说明：** 执行硬件或软件复位

---

#### is_halted()

检查 CPU 是否处于暂停状态。

```python
is_halted = jtag.is_halted()
```

**参数：** 无

**返回值：** `bool` - True 表示 CPU 已暂停，False 表示正在运行

---

### 寄存器访问

#### read_core_reg(reg_name)

读取核心寄存器。

```python
value = jtag.read_core_reg('x10_a0')
pc = jtag.read_core_reg('pc')
```

**参数：**
- `reg_name` (str): 寄存器名称

**支持的寄存器名称：**
- 通用寄存器: `'x0_zero'`, `'x1_ra'`, `'x2_sp'`, ..., `'x31_t6'`
- 程序计数器: `'pc'`
- CSR 寄存器: 根据实现而定

**返回值：** `int` - 寄存器值

**异常：** 如果寄存器名称无效或读取失败，抛出异常

---

#### write_core_reg(reg_name, value)

写入核心寄存器。

```python
jtag.write_core_reg('x10_a0', 0x12345678)
jtag.write_core_reg('pc', 0x80000000)
```

**参数：**
- `reg_name` (str): 寄存器名称
- `value` (int): 要写入的值

**返回值：** 无

**异常：** 如果寄存器名称无效或写入失败，抛出异常

**注意：** 某些寄存器（如 x0_zero）是只读的

---

### 内存访问

#### read_mem(address, length)

读取内存数据。

```python
data = jtag.read_mem(0x80000000, 16)
```

**参数：**
- `address` (int): 内存地址
- `length` (int): 读取字节数

**返回值：** `bytes` - 读取的数据

**异常：** 如果地址无效或读取失败，抛出异常

---

#### write_mem(address, data)

写入内存数据。

```python
data = b'\x01\x02\x03\x04'
jtag.write_mem(0x80000000, data)
```

**参数：**
- `address` (int): 内存地址
- `data` (bytes): 要写入的数据

**返回值：** 无

**异常：** 如果地址无效或写入失败，抛出异常

---

### JTAG 底层操作

#### read_idcode()

读取 JTAG IDCODE。

```python
idcode = jtag.read_idcode()
print(f"IDCODE: 0x{idcode:08x}")
```

**参数：** 无

**返回值：** `int` - IDCODE 值

**说明：** IDCODE 包含制造商 ID、器件型号等信息

---

## 常量和枚举

### 日志级别

- `LOG_LEVEL_ERROR` - 错误级别
- `LOG_LEVEL_WARNING` - 警告级别
- `LOG_LEVEL_INFO` - 信息级别
- `LOG_LEVEL_DEBUG` - 调试级别

### USB 驱动类型

- `USB_DRV_FTD2XX` - 使用 FTD2XX 驱动
- `USB_DRV_MYUSB` - 使用自定义 USB 驱动

---

## 使用示例

### 完整示例

```python
from FT_JTAG import RV_JTAG

# 创建实例
jtag = RV_JTAG()

try:
    # 连接设备
    jtag.open_device()
    jtag.init_jtag()

    # 暂停 CPU
    jtag.halt()

    # 读取寄存器
    pc = jtag.read_core_reg('pc')
    sp = jtag.read_core_reg('x2_sp')

    # 读取内存
    code = jtag.read_mem(pc, 16)

    # 修改寄存器
    jtag.write_core_reg('x10_a0', 0x42)

    # 恢复运行
    jtag.run()

finally:
    jtag.close_device()
```

---

## 错误处理

所有方法在失败时都会抛出异常。建议使用 try-except 块处理错误：

```python
try:
    jtag.open_device()
except Exception as e:
    print(f"设备打开失败: {e}")
```

---

## 注意事项

1. 在进行寄存器和内存操作前，必须先暂停 CPU
2. 某些操作可能需要特定的硬件支持
3. 内存访问地址必须对齐（根据访问宽度）
4. 使用完毕后应调用 `close_device()` 释放资源
