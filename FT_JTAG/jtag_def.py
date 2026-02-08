################# Ddebug Module Debug Bus Registers  w########################
RISCV_DM_DATA0 = 0x04  # Abstract Data 0 (data0)
RISCV_DM_DATA1 = 0x05
RISCV_DM_DATA2 = 0x06
RISCV_DM_DATA3 = 0x07
RISCV_DM_DATA4 = 0x08
RISCV_DM_DATA5 = 0x09
RISCV_DM_DATA6 = 0x0a
RISCV_DM_DATA7 = 0x0b
RISCV_DM_DATA8 = 0x0c
RISCV_DM_DATA9 = 0x0d
RISCV_DM_DATA10 = 0x0e
RISCV_DM_DATA11 = 0x0f  # Abstract Data 11 (data11)

RISCV_DM_CONTROL = 0x10  # Debug Module Control (dmcontrol)
RISCV_DM_STATUS = 0x11  # Debug Module Status (dmstatus)
RISCV_DM_HART_INFO = 0x12  # Hart Info (hartinfo)
RISCV_DM_HART_SUM1 = 0x13  # Halt Summary 1 (haltsum1)
RISCV_DM_HA_WINDOW_SEL = 0x14  # Hart Array Window Select (hawindowsel)
RISCV_DM_HA_WINDOW = 0x15  # Hart Array Window (hawindow)
RISCV_DM_ABSTRACT_CS = 0x16  # Abstract Control and Status (abstractcs)
RISCV_DM_ABSTRACT_CMD = 0x17  # Abstract Command (command)
RISCV_DM_ABSTRACT_AUTO = 0x18  # Abstract Command Autoexec (abstractauto)
RISCV_DM_CONF_STR_PTR0 = 0x19  # Configuration String Pointer 0 (confstrptr0)
RISCV_DM_CONF_STR_PTR1 = 0x1a
RISCV_DM_CONF_STR_PTR2 = 0x1b
RISCV_DM_CONF_STR_PTR3 = 0x1c  # Configuration String Pointer 3 (confstrptr3)
RISCV_DM_NEXT = 0x1d  # Next Debug Module (nextdm)

RISCV_DM_PROG_BUF0 = 0x20  # Program Buffer 0 (progbuf0)
RISCV_DM_PROG_BUF1 = 0x21
RISCV_DM_PROG_BUF2 = 0x22
RISCV_DM_PROG_BUF3 = 0x23
RISCV_DM_PROG_BUF4 = 0x24
RISCV_DM_PROG_BUF5 = 0x25
RISCV_DM_PROG_BUF6 = 0x26
RISCV_DM_PROG_BUF7 = 0x27
RISCV_DM_PROG_BUF8 = 0x28
RISCV_DM_PROG_BUF9 = 0x29
RISCV_DM_PROG_BUF10 = 0x2a
RISCV_DM_PROG_BUF11 = 0x2b
RISCV_DM_PROG_BUF12 = 0x2c
RISCV_DM_PROG_BUF13 = 0x2d
RISCV_DM_PROG_BUF14 = 0x2e
RISCV_DM_PROG_BUF15 = 0x2f  # Program Buffer 15 (progbuf15)

RISCV_DM_AUTH_DATA = 0x30  # Authentication Data (authdata)
RISCV_DM_HALT_SUM2 = 0x34  # Halt Summary 2 (haltsum2)
RISCV_DM_HALT_SUM3 = 0x35  # Halt Summary 3 (haltsum3)
RISCV_DM_SB_ADDR3 = 0x37  # System Bus Address 127:96 (sbaddress3)
RISCV_DM_SB_CS = 0x38  # System Bus Access Control and Status (sbcs)
RISCV_DM_SB_ADDR0 = 0x39  # System Bus Address 31:0 (sbaddress0)
RISCV_DM_SB_ADDR1 = 0x3a  # System Bus Address 63:32 (sbaddress1)
RISCV_DM_SB_ADDR2 = 0x3b  # System Bus Address 95:64 (sbaddress2)

RISCV_DM_SB_DATA0 = 0x3c  # System Bus Data 31:0 (sbdata0)
RISCV_DM_SB_DATA1 = 0x3d
RISCV_DM_SB_DATA2 = 0x3e
RISCV_DM_SB_DATA3 = 0x3f  # System Bus Data 127:96 (sbdata3)

RISCV_DM_HAL_SUM0 = 0x40  # Halt Summary 0 (haltsum0)
