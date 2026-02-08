# 架构说明

## 项目概述

FT_JTAG 是一个用于 RISC-V 处理器 JTAG 调试的 Python 库，通过 FTDI USB-to-JTAG 适配器实现与目标处理器的通信。

## 模块结构

```
FT_JTAG/
├── __init__.py           # 包初始化，导出主要接口
├── jtag_riscv.py         # RISC-V JTAG 高层接口
├── jtag_dm.py            # Debug Module 寄存器定义和操作
├── jtag_tap.py           # JTAG TAP 状态机实现
├── cjtag_tap.py          # Compact JTAG 实现
├── MyFTDI.py             # FTDI 设备接口封装
├── jtag_def.py           # JTAG 寄存器定义
├── jtag_log.py           # 日志工具
├── riscv_encoding.py     # RISC-V CSR 编码
└── utils.py              # 工具函数
```

## 层次架构

```
┌─────────────────────────────────────┐
│      RV_JTAG (jtag_riscv.py)       │  ← 用户接口层
│  CPU控制、寄存器访问、内存访问      │
└─────────────────────────────────────┘
                 ↓
┌─────────────────────────────────────┐
│      JTAG_DM (jtag_dm.py)          │  ← Debug Module 层
│  Debug Module 寄存器操作            │
└─────────────────────────────────────┘
                 ↓
┌─────────────────────────────────────┐
│   JTAG_TAP (jtag_tap.py)           │  ← JTAG 协议层
│   TAP 状态机、IR/DR 扫描            │
└─────────────────────────────────────┘
                 ↓
┌─────────────────────────────────────┐
│     MyFTDI (MyFTDI.py)             │  ← 硬件接口层
│     FTDI 设备驱动封装               │
└─────────────────────────────────────┘
                 ↓
┌─────────────────────────────────────┐
│         FTDI 硬件设备               │  ← 物理层
└─────────────────────────────────────┘
```

## 核心模块说明

### 1. jtag_riscv.py - 高层接口

**职责：**
- 提供用户友好的 API
- 实现 CPU 控制功能（halt、run、reset）
- 实现寄存器读写
- 实现内存访问

**主要类：**
- `RV_JTAG`: 主要接口类

### 2. jtag_dm.py - Debug Module

**职责：**
- 实现 RISC-V Debug Module 规范
- 管理 Debug Module 寄存器
- 提供 Abstract Command 和 System Bus 访问

**主要类：**
- `JTAG_DM`: Debug Module 操作类

**关键寄存器：**
- `dmcontrol`: Debug Module 控制
- `dmstatus`: Debug Module 状态
- `abstractcs`: Abstract Command 状态
- `command`: Abstract Command 命令
- `data0-data11`: 数据寄存器

### 3. jtag_tap.py - TAP 状态机

**职责：**
- 实现 JTAG TAP 状态机
- 执行 IR/DR 扫描
- 管理 JTAG 指令

**主要类：**
- `JTAG_TAP`: TAP 状态机类

**TAP 状态：**
```
Test-Logic-Reset → Run-Test/Idle
       ↓                ↓
   Select-DR      Select-IR
       ↓                ↓
   Capture-DR     Capture-IR
       ↓                ↓
   Shift-DR       Shift-IR
       ↓                ↓
   Exit1-DR       Exit1-IR
```

### 4. MyFTDI.py - FTDI 接口

**职责：**
- 封装 FTDI D2XX 驱动
- 提供 MPSSE 模式操作
- 实现 JTAG 信号控制

**主要类：**
- `MyFTOP`: FTDI 操作类

## JTAG 协议层次

### JTAG 信号

- **TCK**: Test Clock - 时钟信号
- **TMS**: Test Mode Select - 模式选择
- **TDI**: Test Data In - 数据输入
- **TDO**: Test Data Out - 数据输出
- **TRST**: Test Reset - 复位信号（可选）

### JTAG 指令

- `IDCODE`: 读取设备 ID
- `DTMCS`: Debug Transport Module 控制/状态
- `DMI`: Debug Module Interface 访问

## Debug Module 接口

### Abstract Command 方式

用于访问寄存器：

1. 写入 `command` 寄存器
2. 等待 `abstractcs.busy` 清零
3. 从 `data0` 读取结果

### System Bus 方式

用于访问内存：

1. 配置 `sbcs` 寄存器
2. 写入 `sbaddress0` 设置地址
3. 读写 `sbdata0` 进行数据传输

## 数据流

### 读取寄存器流程

```
用户调用 read_core_reg()
    ↓
RV_JTAG 构造 Abstract Command
    ↓
JTAG_DM 写入 command 寄存器
    ↓
JTAG_TAP 执行 DMI 访问
    ↓
MyFTDI 发送 JTAG 信号
    ↓
FTDI 硬件传输数据
```

### 内存访问流程

```
用户调用 read_mem()
    ↓
RV_JTAG 使用 System Bus
    ↓
JTAG_DM 配置 sbcs 和 sbaddress
    ↓
JTAG_DM 读取 sbdata
    ↓
JTAG_TAP 执行 DMI 访问
    ↓
返回内存数据
```

## 扩展性

### 支持新的 JTAG 设备

在 `MyFTDI.py` 中添加新的设备驱动封装。

### 支持新的调试功能

在 `jtag_riscv.py` 中添加新的高层 API，利用现有的 Debug Module 接口。

### 支持其他架构

参考 `jtag_riscv.py` 的实现，创建新的架构特定模块。

## 性能考虑

- 批量操作优于单次操作
- System Bus 访问通常快于 Abstract Command
- 缓存 TAP 状态可减少不必要的状态转换

## 错误处理

- 硬件层错误：FTDI 设备异常
- 协议层错误：JTAG 通信失败
- Debug Module 错误：命令执行失败
- 应用层错误：参数无效

每层都应该捕获并向上传递错误信息。
