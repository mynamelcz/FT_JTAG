import logging

jtag_log = logging.getLogger("JTAG_LOG")
jtag_log.setLevel(logging.ERROR)
win_hd = logging.StreamHandler()
formatter = logging.Formatter(
    fmt='JTAG %(asctime)s <%(filename)s[%(lineno)s]> %(levelname)s: %(message)s',
    datefmt="%X"
)

win_hd.setFormatter(formatter)
jtag_log.addHandler(win_hd)

# jtag_log.setLevel(logging.DEBUG)


def LOG_HEX(msg, dat, row_byte=16):
    print(msg, end=' ')
    for index, i in enumerate(dat):
        if ((index % row_byte) == 0):
            print("\n0x%04x | " % index, end=' ')
        # if((index%128)==0):
        #     print()
        print("0x%02X," % i, end=' ')
    print('')


if __name__ == '__main__':
    jtag_log.debug("aaaaa")
