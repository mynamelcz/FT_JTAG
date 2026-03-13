import ftd2xx as ftd
import ftd2xx.defines as FTDEF
import time
from FT_JTAG.jtag_log import LOG_HEX
from FT_JTAG.utils import split_list

FTDI_MODE_RESET = 0x00
FTDI_MODE_ASYBC_BITBANG = 0x01
FTDI_MODE_MPSSE = 0x02
FTDI_MODE_SYBC_BITBANG = 0x04
FTDI_MODE_MCU_BUS = 0x08
FTDI_MODE_FAST_OPTO = 0x10
FTDI_MODE_CBUS_BITBANG = 0x20
FTDI_MODE_SINGLE_CHANNEL_SYNC245FIFO = 0x40

FTDI_TIMEOUT = 2000  # Timeout for read/write operations (msec)
FTDI_LATENCY = 2  # Latency for transferring data
FTDI_USB_BUFFER_SIZE = 0x10000

DRIVER_TYPE_LIB_WIN = 0
DRIVER_TYPE_FT_D2XX = 1


def print_run_time(func):
    def wraper(*arg, **kwargs):
        start = time.time()
        res = func(*arg, **kwargs)
        end = time.time()
        print(f"Fun:[{func.__name__}] RUN: {round(end - start, 3)}s")
        return res

    return wraper


class MyFTOP(object):
    def __init__(self, latency_ms=FTDI_LATENCY, usb_buffer_size=FTDI_USB_BUFFER_SIZE):
        self.tx_data_buffer = bytearray()
        self.rx_data_buffer = bytearray()
        self.PORT_TAB = {}
        self.isReady = False
        self.latency_ms = latency_ms
        self.usb_buffer_size = usb_buffer_size

    def configure_transport(self, latency_ms=None, usb_buffer_size=None):
        if latency_ms is not None:
            self.latency_ms = latency_ms
        if usb_buffer_size is not None:
            self.usb_buffer_size = usb_buffer_size

    @staticmethod
    def _coerce_write_buffer(data):
        if isinstance(data, (bytes, bytearray, memoryview)):
            return data
        return bytes(data)

    def open_ftd2xx_device(self, serial=None, description=None):
        try:
            if serial == None and description == None:
                self.ft = ftd.open()
            else:
                if serial:
                    self.ft = ftd.openEx(id_str=serial.encode("utf-8"), flags=FTDEF.OPEN_BY_SERIAL_NUMBER)
                elif description:
                    self.ft = ftd.openEx(id_str=description.encode("utf-8"), flags=FTDEF.OPEN_BY_DESCRIPTION)
                self.ft.resetDevice()
                self.ft.stopInTask()
                self.ft.purge(FTDEF.PURGE_TX | FTDEF.PURGE_RX)
                self.ft.restartInTask()
            self.isReady = True
        except Exception as msg:
            print(msg)
            self.isReady = False

    @staticmethod
    def show_devices():
        try:
            print("FTD2XX:")
            print(ftd.listDevices())
        except:
            pass

    def write_usb(self, data_list):
        self.ft.write(self._coerce_write_buffer(data_list))

    def read_usb(self, rlen):
        if rlen <= 0:
            return bytearray()
        data = self.ft.read(rlen)
        return bytearray(data)

    def write_read_usb(self, data_list, rlen):
        self.ft.write(self._coerce_write_buffer(data_list))
        if rlen <= 0:
            return bytearray()
        data = self.ft.read(rlen)
        return bytearray(data)

    def data_flush(self, tx_data=None):
        if tx_data is not None:
            self.tx_data_buffer.extend(tx_data)
        if self.tx_data_buffer:
            self.write_usb(self.tx_data_buffer)
            self.tx_data_buffer.clear()

    def write_data(self, data, wbuf_flag=1):
        if wbuf_flag:
            self.tx_data_buffer.extend(data)
        else:
            self.data_flush(tx_data=data)

    def read_data(self, nbytes=0):
        if nbytes == 0:
            nbytes = self.ft.getQueueStatus()  # 已经收到的数据长度
        data = self.read_usb(nbytes)
        return data

    def purge(self):
        self.ft.stopInTask()
        self.ft.purge(FTDEF.PURGE_TX | FTDEF.PURGE_RX)
        self.ft.restartInTask()

    def mpsse_setclk(self, hz=100000):
        if hz > 6000000:
            div = int((60000000 / (hz * 2)) - 1)
            div_h = (div >> 8) & 0xff
            div_l = (div >> 0) & 0xff
            self.write_data([
                0x8a,  # disable clk div by 5
                0x86,  # set clk div
                div_l,
                div_h,
            ])
            hz = int(60000000 / (1 + div) / 2)
        else:
            div = int((12000000 / (hz * 2)) - 1)
            div_h = (div >> 8) & 0xff
            div_l = (div >> 0) & 0xff
            self.write_data([
                0x8b,  # enable clk div by 5
                0x86,  # set clk div
                div_l,
                div_h,
            ])
            hz = int(12000000 / (1 + div) / 2)
        self.data_flush()

    def mpss_init(self, latency_ms=None, usb_buffer_size=None):
        self.configure_transport(latency_ms=latency_ms, usb_buffer_size=usb_buffer_size)
        self.ft.setTimeouts(FTDI_TIMEOUT, FTDI_TIMEOUT)
        self.ft.setLatencyTimer(self.latency_ms)
        self.ft.setBitMode(0, 0)
        self.ft.setBitMode(0x0, FTDI_MODE_MPSSE)
        self.ft.purge(FTDEF.PURGE_TX | FTDEF.PURGE_RX)
        self.ft.setUSBParameters(self.usb_buffer_size, self.usb_buffer_size)

    #############################################################################
    def readport_L(self):
        self.write_data([0x81])

    def readport_H(self):
        self.write_data([0x83])

    def setport_L(self, value, dir):
        self.write_data([0x80, value, dir])

    def setport_H(self, value, dir):
        self.write_data([0x82, value, dir])

    def __pins_write_config2fifo(self):
        pin_data = 0
        pin_dir = 0
        for pin in self.PORT_TAB:
            bit_num = self.PORT_TAB[pin]['PIN']
            dir = self.PORT_TAB[pin]['DIR']
            data = self.PORT_TAB[pin]['DAT']
            pin_dir |= (dir << bit_num)
            pin_data |= (data << bit_num)
        self.setport_L(value=pin_data & 0xff, dir=pin_dir & 0xff)
        self.setport_H(value=(pin_data >> 8) & 0xff, dir=(pin_dir >> 8) & 0xff)

    def creat_pin(self, name, pin, dir, odata, write_cfg=False):
        self.PORT_TAB[name] = {
            "PIN": pin,  # 第几个BIT
            "DIR": dir,  # 方向 0： 输入   1：输出
            "DAT": odata,  # 输出的数据
        }
        if write_cfg:
            self.__pins_write_config2fifo()

    def pin_out_mode(self, name, odata, write_cfg):
        '''
        :param name:
        :param odata:
        :param write_cfg:  配置完所有IO后，设置为True
        :return:
        '''
        self.PORT_TAB[name]['DIR'] = 1
        self.PORT_TAB[name]['DAT'] = odata
        if write_cfg:
            self.__pins_write_config2fifo()

    def pin_in_mode(self, name, write_cfg):
        self.PORT_TAB[name]['DIR'] = 0
        self.PORT_TAB[name]['DAT'] = 0
        if write_cfg:
            self.__pins_write_config2fifo()

    def pin_get_out_data(self, pin):
        return self.PORT_TAB[pin]['DAT']

    def flush_port_tab(self):
        pin_data = 0
        pin_dir = 0
        for pin in self.PORT_TAB:
            bit_num = self.PORT_TAB[pin]['PIN']
            dir = self.PORT_TAB[pin]['DIR']
            data = self.PORT_TAB[pin]['DAT']
            pin_dir |= (dir << bit_num)
            pin_data |= (data << bit_num)
        value_l = pin_data & 0xff
        dir_l = pin_dir & 0xff
        value_h = (pin_data >> 8) & 0xff
        dir_h = (pin_dir >> 8) & 0xff
        self.ft.write(bytes([0x80, value_l, dir_l, 0x82, value_h, dir_h]))

    def enable_3phase_data(self):
        self.write_data([0x8c])
        self.data_flush()

    # 上升沿 输出数据
    def clkdata_pOut_bytes_msb(self, dlist):
        lenH = ((len(dlist) - 1) >> 8) & 0xff
        lenL = ((len(dlist) - 1) >> 0) & 0xff
        self.write_data([0x10, lenL, lenH] + dlist)

    # 下降沿 输出数据
    def clkdata_nOut_bytes_msb(self, dlist):
        lenH = ((len(dlist) - 1) >> 8) & 0xff
        lenL = ((len(dlist) - 1) >> 0) & 0xff
        self.write_data([0x11, lenL, lenH] + dlist)

    # 下降沿 输入数据
    def clkdata_nIn_bytes_msb(self, rlen):
        if rlen == 0:
            return
        lenH = ((rlen - 1) >> 8) & 0xff
        lenL = ((rlen - 1) >> 0) & 0xff
        self.write_data([0x24, lenL, lenH])

    # 上升沿 输入数据
    def clkdata_pIn_bytes_msb(self, rlen):
        if rlen == 0:
            return
        lenH = ((rlen - 1) >> 8) & 0xff
        lenL = ((rlen - 1) >> 0) & 0xff
        self.write_data([0x20, lenL, lenH])

    def clkdata_nOut_pIn_bytes_msb(self, odata):
        lenH = ((len(odata) - 1) >> 8) & 0xff
        lenL = ((len(odata) - 1) >> 0) & 0xff
        self.write_data([0x31, lenL, lenH] + odata)

    def clkdata_pOut_nIn_bytes_msb(self, odata):
        lenH = ((len(odata) - 1) >> 8) & 0xff
        lenL = ((len(odata) - 1) >> 0) & 0xff
        self.write_data([0x34, lenL, lenH] + odata)

        # use if CLK starts at "1"

    def clkdata_pOut_bytes_lsb(self, dlist):
        lenH = ((len(dlist) - 1) >> 8) & 0xff
        lenL = ((len(dlist) - 1) >> 0) & 0xff
        self.write_data([0x18, lenL, lenH] + dlist)

        # use if CLK starts at "0"

    def clkdata_nOut_bytes_lsb(self, dlist):
        lenH = ((len(dlist) - 1) >> 8) & 0xff
        lenL = ((len(dlist) - 1) >> 0) & 0xff
        self.write_data([0x19, lenL, lenH] + dlist)

    def clkdata_nIn_bytes_lsb(self, rlen):
        if rlen == 0:
            return
        lenH = ((rlen - 1) >> 8) & 0xff
        lenL = ((rlen - 1) >> 0) & 0xff
        self.write_data([0x2c, lenL, lenH])

    def clkdata_pIn_bytes_lsb(self, rlen):
        if rlen == 0:
            return
        lenH = ((rlen - 1) >> 8) & 0xff
        lenL = ((rlen - 1) >> 0) & 0xff
        self.write_data([0x28, lenL, lenH])

    def clkdata_nOut_pIn_bytes_lsb(self, odata):
        lenH = ((len(odata) - 1) >> 8) & 0xff
        lenL = ((len(odata) - 1) >> 0) & 0xff
        self.write_data([0x39, lenL, lenH] + odata)

    def clkdata_pOut_nIn_bytes_lsb(self, odata):
        lenH = ((len(odata) - 1) >> 8) & 0xff
        lenL = ((len(odata) - 1) >> 0) & 0xff
        self.write_data([0x3c, lenL, lenH] + odata)

        # 上升沿 输出数据

    def clkdata_pOut_bits(self, bit_list):
        blen = len(bit_list)
        if (blen == 0):
            return
        blen -= 1
        tdata = 0
        index = 7
        if len(bit_list) > 8:
            bit_list = bit_list[0:8]
        for bit in bit_list:
            if bit:
                tdata |= (1 << index)
            index -= 1
        self.write_data([0x12, blen, tdata])

        # 下降沿 输出数据

    def clkdata_nOut_bits(self, bit_list):
        blen = len(bit_list)
        if (blen == 0):
            return
        blen -= 1
        tdata = 0
        index = 7
        if len(bit_list) > 8:
            bit_list = bit_list[0:8]
        for bit in bit_list:
            if bit:
                tdata |= (1 << index)
            index -= 1
        self.write_data([0x13, blen, tdata])

    def clkdata_nOut_bits_list(self, bit_list):
        for index, tmp_bits in split_list(bit_list, 8):
            bits_len = len(tmp_bits)
            if not bits_len:
                return
            send_byte = 0
            bit_index = 7
            for bit in tmp_bits:
                if bit:
                    send_byte |= (1 << bit_index)
                bit_index -= 1
            self.write_data([0x13, bits_len - 1, send_byte])

    def clkdata_nOut_pIn_bits_list_msb(self, bit_list):
        for index, tmp_bits in split_list(bit_list, 8):
            bits_len = len(tmp_bits)
            if not bits_len:
                return
            send_byte = 0
            bit_index = 7
            for bit in tmp_bits:
                if bit:
                    send_byte |= (1 << bit_index)
                bit_index -= 1
            self.write_data([0x3b, bits_len - 1, send_byte])

    def clkdata_pIn_bits(self, lbits):
        if (lbits == 0):
            return
        lbits -= 1
        self.write_data([0x22, lbits & 0x7])

    def clkdata_nIn_bits(self, lbits):
        if (lbits == 0):
            return
        lbits -= 1
        self.write_data([0x26, lbits & 0x7])

    def clkdata_nOut_pIn_bits_msb(self, blen, tdata):
        if blen:
            blen -= 1
        self.write_data([0x33, blen, tdata])

    def clkdata_nOut_pIn_bits_lsb(self, blen, tdata):
        if blen:
            blen -= 1
        self.write_data([0x3b, blen, tdata])

    def clkdata_pOut_nIn_bits_msb(self, blen, tdata):
        if blen:
            blen -= 1
        self.write_data([0x36, blen, tdata])

    def clkdata_pOut_nIn_bits_lsb(self, blen, tdata):
        if blen:
            blen -= 1
        self.write_data([0x3e, blen, tdata])

    def clktms_pout_noread(self, length, byte1):
        if length:
            length -= 1
        self.write_data([0x4a, length, byte1])

    def clktms_nout_noread(self, length, byte1):
        if length:
            length -= 1
        self.write_data([0x4b, length, byte1])

    def clktms_pout_pin(self, length, byte1):
        if length:
            length -= 1
        self.write_data([0x6a, length, byte1])

    def clktms_pout_nin(self, length, byte1):
        if length:
            length -= 1
        self.write_data([0x6b, length, byte1])

    def clktms_nout_pin(self, length, byte1):
        if length:
            length -= 1
        self.write_data([0x6e, length, byte1])

    def clktms_nout_nin(self, length, byte1):
        if length:
            length -= 1
        self.write_data([0x6f, length, byte1])

    ################################ Asynchronous Bit-Bang  #######################################
    def Asynchronous_Bit_Bang_init(self, outMsk, bandrate):
        self.ft.setUSBParameters(0x10000, 0x10000)
        self.ft.setChars(False, 0, False, 0)
        self.ft.setTimeouts(5000, 5000)
        self.ft.setLatencyTimer(16)
        self.ft.setBaudRate(baud=int(bandrate))
        self.ft.setFlowControl(FTDEF.FLOW_NONE, 0x11, 0x13)
        self.ft.setBitMode(outMsk, FTDI_MODE_ASYBC_BITBANG)
        self.ft.purge(FTDEF.PURGE_TX | FTDEF.PURGE_RX)

    ################################ Synchronous Bit-Bang  #######################################
    def Synchronous_Bit_Bang_init(self, outMsk, bandrate):
        self.ft.setUSBParameters(0x10000, 0x10000)
        self.ft.setChars(False, 0, False, 0)
        self.ft.setTimeouts(5000, 5000)
        self.ft.setLatencyTimer(16)
        self.ft.setBaudRate(baud=int(bandrate))
        self.ft.setFlowControl(FTDEF.FLOW_NONE, 0x11, 0x13)
        self.ft.setBitMode(outMsk, FTDI_MODE_SYBC_BITBANG)
        self.ft.purge(FTDEF.PURGE_TX | FTDEF.PURGE_RX)

    ################################ JTAG  #######################################
    def tms_in_mode(self):
        self.pin_in_mode("TMS", write_cfg=True)
        # pin_data = 0x1000
        # pin_dir = 0x1803
        # self.write_data([0x80, pin_data & 0xff, pin_dir & 0xff,
        #                  0x82, (pin_data >> 8) & 0xff, (pin_dir >> 8) & 0xf
        #                  ])

    def tms_out_mode(self, bit):
        self.pin_out_mode("TMS", odata=bit, write_cfg=True)

        # pin_data = 0x1000 + (bit << 3)
        # pin_dir = 0x180b
        # self.write_data([0x80, pin_data & 0xff, pin_dir & 0xff,
        #                  0x82, (pin_data >> 8) & 0xff, (pin_dir >> 8) & 0xf])

    ################################  UART #############################################
    def uart_init(self, bandrate):
        self.ft.setDataCharacteristics(wordlen=FTDEF.BITS_8, stopbits=FTDEF.STOP_BITS_1, parity=FTDEF.PARITY_NONE)
        self.ft.setBaudRate(baud=bandrate)
        self.ft.setUSBParameters(0x10000, 0x10000)

    def uart_send(self, data_list):
        self.ft.write(bytes(data_list))

    def uart_read(self, data_len):
        return self.ft.read(data_len)

    ################################  Sync FIFO #############################################
    def sync_fifo_init(self):
        self.ft.setTimeouts(FTDI_TIMEOUT, FTDI_TIMEOUT)
        self.ft.setBitMode(0xff, 0)
        time.sleep(0.1)
        self.ft.purge(FTDEF.PURGE_TX | FTDEF.PURGE_RX)
        self.ft.setLatencyTimer(2)
        self.ft.setBitMode(0xff, FTDI_MODE_SINGLE_CHANNEL_SYNC245FIFO)
        self.ft.setUSBParameters(0x10000, 0x10000)
        self.ft.setFlowControl(FTDEF.FLOW_RTS_CTS, 0, 0)

    ################################  Async FIFO #############################################
    def async_fifo_init(self):
        self.ft.setTimeouts(FTDI_TIMEOUT, FTDI_TIMEOUT)
        self.ft.purge(FTDEF.PURGE_TX | FTDEF.PURGE_RX)
        self.ft.setLatencyTimer(2)
        self.ft.setUSBParameters(0x10000, 0x10000)

    ################################  SPI #############################################
    def spi_mode_init(self, hz=1000000, mode=0):
        self.mpss_init()
        self.__SPI_MODE = mode
        if mode == 0:  # CPOL = 0   CPHA = 0
            self.creat_pin("TCK", pin=0, dir=1, odata=0)
        elif mode == 1:  # CPOL = 0   CPHA = 1
            self.creat_pin("TCK", pin=0, dir=1, odata=0)
            self.enable_3phase_data()
            hz = hz * 1.5
        elif mode == 2:  # CPOL = 1   CPHA = 0
            self.creat_pin("TCK", pin=0, dir=1, odata=1)
        else:  # CPOL = 0   CPHA = 1 CPHA = 1
            self.creat_pin("TCK", pin=0, dir=1, odata=1)
            self.enable_3phase_data()
            hz = hz * 1.5
        self.creat_pin("MOSI", pin=1, dir=1, odata=0)
        self.creat_pin("MISO", pin=2, dir=0, odata=0)
        self.creat_pin("CS", pin=3, dir=1, odata=1, write_cfg=True)
        self.data_flush()
        self.mpsse_setclk(hz)
        time.sleep(0.01)

    def spi_half_duplex_trans_msb(self, tx_data: list = [], rxlen=0, rx_delay_clk=0, flush=1):
        self.pin_out_mode("CS", 0, True)
        if self.__SPI_MODE == 0:
            if len(tx_data):
                self.clkdata_nOut_bytes_msb(tx_data)
            if rxlen:
                if rx_delay_clk:
                    for _ in range(rx_delay_clk):
                        self.pin_out_mode("TCK", 0, write_cfg=1)
                self.clkdata_pIn_bytes_msb(rxlen)
        elif self.__SPI_MODE == 1:
            if len(tx_data):
                self.clkdata_nOut_bytes_msb(tx_data)
            if rxlen:
                if rx_delay_clk:
                    for _ in range(rx_delay_clk):
                        self.pin_out_mode("TCK", 0, write_cfg=1)
                self.clkdata_pIn_bytes_msb(rxlen)
        elif self.__SPI_MODE == 2:
            if len(tx_data):
                self.clkdata_pOut_bytes_msb(tx_data)
            if rxlen:
                if rx_delay_clk:
                    for _ in range(rx_delay_clk):
                        self.pin_out_mode("TCK", 1, write_cfg=1)
                self.clkdata_nIn_bytes_msb(rxlen)
        else:
            if len(tx_data):
                self.clkdata_pOut_bytes_msb(tx_data)
            if rxlen:
                if rx_delay_clk:
                    for _ in range(rx_delay_clk):
                        self.pin_out_mode("TCK", 1, write_cfg=1)
                self.clkdata_pIn_bytes_msb(rxlen)
        self.pin_out_mode("CS", 1, True)
        if flush:
            self.data_flush()
            rx_data = self.read_data(rxlen)
            return rx_data


if __name__ == '__main__':
    MyFTOP.show_devices()
    xm = MyFTOP()
    xm.open_ftd2xx_device(serial="2197T2CD")

    # xm.mpss_init()
    # xm.data_flush()
    # xm.mpsse_setclk(1000)
    # xm.setport_L(0, 0)
    # xm.setport_H(0, 0)
    # xm.data_flush()
    # while True:
    #     xm.readport_L()
    #     xm.readport_H()
    #     xm.data_flush()
    #     data = xm.read_data()
    #     LOG_HEX("DATA", data)
    #     time.sleep(0.5)

# xm.uart_init(460800)
# xm.uart_send([1,2,3,4,5,6,7,8,9])
# # xm.open_lib_win_device("ftdi://ftdi:232h:208IBEUE/1")
# xm.spi_mode_init()
# input('AAAAAAAAAA')
#
# tx_data = [i & 0xff for i in range(100)]
# for _ in range(10):
#     xm.spi_half_duplex_trans_msb(tx_data=tx_data, rxlen=10, flush=0)
# xm.data_flush()
# time.sleep(0.1)
# data = xm.read_data()
