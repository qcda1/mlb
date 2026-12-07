#!/usr/bin/env python3
"""Wide address scan: which RS485 address does a pack answer at?

Read-only. Sends the Pylontech 42H request to every address from --first to --last
(0x00 to 0xFF by default) and lists those that answer. For the addresses 0-15 that answer,
it also reads the pack serial number with Topband BDH.

Use with the collector stopped:
  sudo systemctl stop mlb-collector
  python3 addr_scan.py                 # 256 addresses, about 1 min 30 s
  python3 addr_scan.py --last 0x1F     # quicker
"""
import argparse
import logging

from MapleLeafBeaver import MapleLeafBeaver as MLB


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--device", default="/dev/ttyUSB2")
    p.add_argument("--baudrate", type=int, default=9600)
    p.add_argument("--first", type=lambda s: int(s, 0), default=0)
    p.add_argument("--last", type=lambda s: int(s, 0), default=0xFF)
    p.add_argument("--timeout", type=float, default=0.3)
    a = p.parse_args()
    logging.basicConfig(level=logging.WARNING)

    found = []
    for adr in range(a.first, a.last + 1):
        cmd = MLB.VER + f"{adr:02X}" + MLB.CID1 + "42" + MLB.LENGTH + MLB.INFO
        rsp = MLB.snd_cmd(cmd, a.device, a.baudrate, timeout=a.timeout, quiet=True, retries=0)
        if rsp is not None:
            found.append(adr)
            print(f"0x{adr:02X} ({adr}): answers 42H")
        print(f"0x{adr:02X} ({adr}): no answer")
    print(f"Addresses answering 42H: {[f'0x{x:02X}' for x in found] or 'none'}")

    bms = MLB(a.device, a.baudrate)
    for adr in (x for x in found if x <= MLB.NBPACK):
        info = bms.get_device_info(adr)
        print(f"0x{adr:02X}: PackSerialNumber = {info.get('PackSerialNumber')}")


if __name__ == "__main__":
    main()
