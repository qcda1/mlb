#!/usr/bin/env python3
"""MapleLeaf BMS collector: the only program that talks to the battery bank.

It replaces bdata.py on rasp02 (an RS485 bus allows a single master):
- every --interval seconds (30): live values (42H) and alarms (44H) of every pack -> mlb.db
- every --bdata-interval seconds (300, aligned on the clock): the same rows bdata.py wrote
  into BD.db (tables BData and NbCycles, UTC time), so Grafana keeps working unchanged
- at start and every --param-interval seconds (6 h): parameters and identification -> mlb.db
- at start and every --history-interval seconds (1 h): history of pack 0 -> mlb.db
- every hour: scan the bus again for packs added or removed

Usage: python3 mlb_collector.py [--device /dev/ttyUSB0] [--db mlb.db] [--bdata-db BD.db]
       python3 mlb_collector.py --once      (one cycle, then stop: for tests)
"""

import argparse
import logging
import signal
import sqlite3
import time

from serial.tools import list_ports

import mlb_db
from MapleLeafBeaver import MapleLeafBeaver

log = logging.getLogger("mlb_collector")

ALARM_KINDS = (("Status", "state"), ("Alarms", "alarm"), ("Protections", "protection"), ("Faults", "fault"))


def get_usb_device(name):
    """Serial port of the USB-RS485 adapter, found by its description (as bdata.py does)."""
    for port in list_ports.comports(include_links=True):
        if name in port.description:
            return port.device
    return None


def alarm_set(alarms):
    """Set of (kind, text) active in a get_alarms() result, for change detection."""
    active = set()
    if not alarms:
        return active
    for key, kind in ALARM_KINDS:
        active.update((kind, t) for t in alarms.get(key, []))
    active.update(("cell", f"Cell {k[9:]}: {v}") for k, v in alarms.items()
                  if k.startswith("CellState") and v != "normal")
    active.update(("temp", f"Sensor {k[9:]}: {v}") for k, v in alarms.items()
                  if k.startswith("TempState") and v != "normal")
    return active


class Collector:
    def __init__(self, args):
        self.args = args
        self.bms = MapleLeafBeaver(args.device, args.baudrate)
        self.db = mlb_db.connect(args.db)
        self.packs = []
        self.prev_alarms = {}   # pack -> set of (kind, text)
        self.online = {}        # pack -> bool
        self.next_scan = 0
        self.next_params = 0
        self.next_history = 0
        self.next_bdata = self.aligned(time.time(), args.bdata_interval) if args.bdata_db else None
        self.history_done_once = False
        self.running = True

    @staticmethod
    def aligned(now, period):
        return (int(now) // period + 1) * period

    # ---- bus jobs ---------------------------------------------------------

    def scan(self):
        found = self.bms.scan_packs(0, self.args.last)
        if found != self.packs:
            log.info(f"Packs on the bus: {found} (before: {self.packs})")
        self.packs = found
        dtm = mlb_db.utc_now()
        for p in found:
            mlb_db.pack_seen(self.db, p, dtm)
        mlb_db.set_status(self.db, packs=found, last_scan=dtm)
        self.db.commit()

    def live(self):
        """Read 42H and 44H of every pack. Returns {pack: values} for the BD.db rows."""
        dtm = mlb_db.utc_now()
        values_by_pack = {}
        for p in self.packs:
            values = self.bms.get_values(p)
            alarms = self.bms.get_alarms(p)
            if not values or "Error-" in values:
                self.set_online(p, False, dtm)
                continue
            self.set_online(p, True, dtm)
            values["dtm"] = dtm
            if alarms and "Error-" not in alarms:
                alarms["dtm"] = dtm
                self.track_alarms(p, alarms, dtm)
            else:
                alarms = None
            mlb_db.save_latest(self.db, p, dtm, values, alarms)
            mlb_db.save_reading(self.db, p, dtm, values)
            values_by_pack[p] = values
        mlb_db.set_status(self.db, last_live=dtm, packs_answering=sorted(values_by_pack))
        self.db.commit()
        return values_by_pack

    def set_online(self, pack, ok, dtm):
        if self.online.get(pack) == ok:
            return
        if pack in self.online or not ok:  # no event for the first successful read
            mlb_db.add_event(self.db, dtm, pack, "link", "Pack not answering", not ok)
            (log.info if ok else log.warning)(f"Pack {pack} {'answering again' if ok else 'not answering'}")
        self.online[pack] = ok
        mlb_db.pack_seen(self.db, pack, dtm, online=ok)

    def track_alarms(self, pack, alarms, dtm):
        now = alarm_set(alarms)
        before = self.prev_alarms.get(pack)
        if before is None:  # first reading: record what is already active, except normal states
            for kind, text in sorted(now):
                if kind != "state":
                    mlb_db.add_event(self.db, dtm, pack, kind, text, True)
        else:
            for kind, text in sorted(now - before):
                mlb_db.add_event(self.db, dtm, pack, kind, text, True)
                if kind not in ("state",):
                    log.warning(f"Pack {pack}: {kind} started: {text}")
            for kind, text in sorted(before - now):
                mlb_db.add_event(self.db, dtm, pack, kind, text, False)
                if kind not in ("state",):
                    log.info(f"Pack {pack}: {kind} ended: {text}")
        self.prev_alarms[pack] = now

    def params(self):
        # In a daisy chain only the master (address 0) answers Topband commands for real:
        # for addresses 1-4 it answers with its own data. Read identification and parameters from pack 0 only.
        dtm = mlb_db.utc_now()
        if 0 in self.packs:
            info = self.bms.get_device_info(0)
            if info and "Error-" not in info:
                mlb_db.save_json(self.db, "device_info", 0, dtm, info)
            par = self.bms.get_parameters(0)
            if par and "Error-" not in par:
                mlb_db.save_json(self.db, "parameters", 0, dtm, par)
        mlb_db.set_status(self.db, last_params=dtm)
        self.db.commit()

    def history(self):
        if 0 not in self.packs:
            return
        dtm = mlb_db.utc_now()
        # First run: everything. Then the 10 newest; if all are new, read everything again.
        count = None if not self.history_done_once else 10
        records = self.bms.get_history(0, count)
        if records is None:
            return
        new = mlb_db.save_history(self.db, 0, records, dtm)
        if count is not None and new == len(records) and records:
            log.info("History: more than 10 new records, reading all")
            new += mlb_db.save_history(self.db, 0, self.bms.get_history(0) or [], dtm)
        self.history_done_once = True
        mlb_db.set_status(self.db, last_history=dtm, history_new=new)
        self.db.commit()
        if new:
            log.info(f"History of pack 0: {new} new record(s)")

    # ---- BD.db for Grafana (same rows as bdata.py) ------------------------

    def write_bdata(self, values_by_pack):
        """Insert one BData row per pack and update NbCycles, exactly like bdata.py:
        one UTC timestamp for the cycle, columns in the order of decoder42()."""
        if not values_by_pack:
            return
        dtm = mlb_db.utc_now()
        try:
            conn = sqlite3.connect(self.args.bdata_db, timeout=30)
            cur = conn.cursor()
            for p in sorted(values_by_pack):
                v = dict(values_by_pack[p])
                v["dtm"] = dtm
                row = tuple(v.values())
                cur.execute(f"INSERT INTO BData VALUES ({', '.join(['?'] * len(row))})", row)
                month, npack, cycles = dtm[0:7], v["NPack"], v["NbCycles"]
                cur.execute("SELECT cycdeb, cycfin FROM NbCycles WHERE mois = ? AND NPack = ?", (month, npack))
                if cur.fetchone() is None:
                    cur.execute("INSERT INTO NbCycles (mois, NPack, cycdeb, cycfin) VALUES (?, ?, ?, ?)",
                                (month, npack, cycles, cycles))
                else:
                    cur.execute("UPDATE NbCycles SET cycfin = ? WHERE mois = ? AND NPack = ?", (cycles, month, npack))
            conn.commit()
            conn.close()
            log.debug(f"BD.db: {len(values_by_pack)} BData rows at {dtm}")
            mlb_db.set_status(self.db, last_bdata=dtm)
        except sqlite3.Error as e:
            log.error(f"BD.db write failed ({self.args.bdata_db}): {e}")
            mlb_db.set_status(self.db, last_bdata_error=f"{dtm} {e}")
        self.db.commit()

    # ---- main loop ----------------------------------------------------------

    def run(self):
        a = self.args
        log.info(f"Collector started on {a.device}, db={a.db}, bdata_db={a.bdata_db or 'off'}, interval={a.interval}s")
        mlb_db.set_status(self.db, started=mlb_db.utc_now(), device=a.device, interval=a.interval)
        self.db.commit()
        last_purge = 0
        while self.running:
            t0 = time.time()
            try:
                if t0 >= self.next_scan or not self.packs:
                    self.scan()
                    self.next_scan = t0 + 3600
                values = self.live() if self.packs else {}
                if self.next_bdata is not None and time.time() >= self.next_bdata:
                    self.write_bdata(values)
                    self.next_bdata = self.aligned(time.time(), a.bdata_interval)
                if self.packs and time.time() >= self.next_params:
                    self.params()
                    self.next_params = time.time() + a.param_interval
                if self.packs and time.time() >= self.next_history:
                    self.history()
                    self.next_history = time.time() + a.history_interval
                if time.time() - last_purge > 86400:
                    mlb_db.purge(self.db)
                    self.db.commit()
                    last_purge = time.time()
                mlb_db.set_status(self.db, heartbeat=mlb_db.utc_now(), cycle_s=round(time.time() - t0, 1))
                self.db.commit()
            except Exception:
                log.exception("Cycle failed")
            if a.once:
                break
            # Sleep until the next cycle, but wake up for the BD.db slot
            wake = t0 + a.interval
            if self.next_bdata is not None:
                wake = min(wake, self.next_bdata)
            while self.running and time.time() < wake:
                time.sleep(min(1, wake - time.time()))
        log.info("Collector stopped")

    def stop(self, *_):
        self.running = False


def main():
    p = argparse.ArgumentParser(description="MapleLeaf BMS collector")
    p.add_argument("--device", help="serial device (default: adapter named USB2.0-Serial)")
    p.add_argument("--baudrate", type=int, default=9600)
    p.add_argument("--db", default="mlb.db", help="application database (default mlb.db)")
    p.add_argument("--bdata-db", default="BD.db", help="bdata.py database for Grafana, or '' to disable")
    p.add_argument("--interval", type=int, default=30, help="live reading period, s (default 30)")
    p.add_argument("--bdata-interval", type=int, default=300, help="BD.db period, s (default 300)")
    p.add_argument("--param-interval", type=int, default=6 * 3600, help="parameters period, s (default 6 h)")
    p.add_argument("--history-interval", type=int, default=3600, help="history period, s (default 1 h)")
    p.add_argument("--last", type=int, default=MapleLeafBeaver.NBPACK, help="highest pack address to scan")
    p.add_argument("--log-level", default="INFO")
    p.add_argument("--once", action="store_true", help="one cycle (BD.db written at once), then stop")
    a = p.parse_args()

    logging.basicConfig(level=a.log_level.upper(),
                        format="%(asctime)s %(levelname)-7s %(module)s:%(lineno)d %(message)s")
    if not a.device:
        a.device = get_usb_device("USB2.0-Serial")
        if not a.device:
            log.error("USB-RS485 adapter not found; use --device")
            raise SystemExit(1)

    c = Collector(a)
    if a.once and c.next_bdata is not None:
        c.next_bdata = 0  # write BD.db during the single cycle
    signal.signal(signal.SIGTERM, c.stop)
    signal.signal(signal.SIGINT, c.stop)
    c.run()


if __name__ == "__main__":
    main()
