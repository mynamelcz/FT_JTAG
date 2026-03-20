"""
FT_JTAG - RISC-V JTAG Debug Interface Library

通过 FTDI USB-to-JTAG 适配器与 RISC-V 处理器进行调试通信的 Python 库。

主要功能：
- CPU 状态控制（halt、run、reset）
- 核心寄存器读写（x0-x31, PC, CSR）
- 内存访问（支持 8/16/32 位读写）
- 支持 System Bus 和 Abstract Command 两种访问方式
- 支持标准 JTAG 和 Compact JTAG (cJTAG)
"""

__version__ = "0.68"
__author__ = "lcz"

from .jtag_riscv import RV_JTAG
from .api_server import create_server, serve
from .image_loader import ImagePlan, ImageSegment, load_image_file

__all__ = ['RV_JTAG', 'create_server', 'serve', 'ImagePlan', 'ImageSegment', 'load_image_file']
