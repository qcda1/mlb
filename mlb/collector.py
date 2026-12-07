"""MapleLeaf BMS collector: the only part of mlb that talks to the battery bank.

An RS485 bus allows a single master, so only one collector may run at a time.
- every interval seconds (30): live values (42H) and alarms (44H) of every pack -> mlb.db
- at start and every param_interval seconds (6 h): parameters and identification -> mlb.db
- at start and every history_interval seconds (1 h): history of pack 0 -> mlb.db
- every hour: scan the bus again for packs added or removed
- optional sinks receive the live values on their own clock-aligned period
  (mlb serveur uses one to write BD.db for Grafana, see server/bdata.py)

The core knows nothing of systemd or Grafana: everything comes from Config and the sinks.

Usage: python3 -m mlb.collector [--device /dev/ttyUSB0] [--db mlb.db]
       python3 -m mlb.collector --once      (one cycle, then stop: for tests)
(mlb serveur runs it through server/mlb-collector.py, which adds the BD.db option)
"""

import argparse
import logging
import signal
import time
from dataclasses import dataclass

from serial.tools import list_ports

from . import db as mlb_db
from MapleLeafBeaver import MapleLeafBeaver

log = logging.getLogger("mlb_collector")

USB_ADAPTER_NAME = "USB2.0-Serial"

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


@dataclass
class Config:
    """Collector settings. Periods in seconds."""
    device: str
    db: str = "mlb.db"
    baudrate: int = 9600
    interval: int = 30
    param_interval: int = 6 * 3600
    history_interval: int = 3600
    last: int = MapleLeafBeaver.NBPACK  # highest pack address to scan
    once: bool = False                  # one cycle (sinks written at once), then stop
    retention_days: int = mlb_db.RETENTION_DAYS  # live readings kept this many days


class Sink:
    """Receives the live values of every cycle-aligned period (e.g. BD.db for Grafana).
    write() gets the collector (for its mlb.db connection) and {pack: values of 42H}."""
    name = "sink"
    period = 300

    def write(self, collector, values_by_pack):
        raise NotImplementedError


class Collector:
    def __init__(self, args, sinks=()):
        self.args = args
        self.sinks = list(sinks)
        self.bms = MapleLeafBeaver(args.device, args.baudrate)
        self.db = mlb_db.connect(args.db)
        self.packs = []
        self.prev_alarms = {}   # pack -> set of (kind, text)
        self.online = {}        # pack -> bool
        self.next_scan = 0
        self.next_params = 0
        self.next_history = 0
        self.next_sink = {id(k): self.aligned(time.time(), k.period) for k in self.sinks}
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
        """Read 42H and 44H of every pack. Returns {pack: values} for the sinks."""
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

    # ---- main loop ----------------------------------------------------------

    def run(self):
        a = self.args
        sinks = ", ".join(k.name for k in self.sinks) or "none"
        log.info(f"Collector started on {a.device}, db={a.db}, sinks={sinks}, interval={a.interval}s")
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
                for k in self.sinks:
                    if time.time() >= self.next_sink[id(k)]:
                        self.write_sink(k, values)
                        self.next_sink[id(k)] = self.aligned(time.time(), k.period)
                if self.packs and time.time() >= self.next_params:
                    self.params()
                    self.next_params = time.time() + a.param_interval
                if self.packs and time.time() >= self.next_history:
                    self.history()
                    self.next_history = time.time() + a.history_interval
                if time.time() - last_purge > 86400:
                    mlb_db.purge(self.db, a.retention_days)
                    self.db.commit()
                    last_purge = time.time()
                mlb_db.set_status(self.db, heartbeat=mlb_db.utc_now(), cycle_s=round(time.time() - t0, 1))
                self.db.commit()
            except Exception:
                log.exception("Cycle failed")
            if a.once:
                break
            # Sleep until the next cycle, but wake up for the slot of a sink
            wake = min([t0 + a.interval] + list(self.next_sink.values()))
            while self.running and time.time() < wake:
                time.sleep(min(1, wake - time.time()))
        log.info("Collector stopped")

    def write_sink(self, sink, values_by_pack):
        try:
            sink.write(self, values_by_pack)
        except Exception:
            log.exception(f"Sink {sink.name} failed")

    def stop(self, *_):
        self.running = False


def add_arguments(p):
    """Command-line options of the collector core (also used by server/mlb-collector.py)."""
    p.add_argument("--device", help=f"serial device (default: adapter named {USB_ADAPTER_NAME})")
    p.add_argument("--baudrate", type=int, default=9600)
    p.add_argument("--db", default="mlb.db", help="application database (default mlb.db)")
    p.add_argument("--interval", type=int, default=30, help="live reading period, s (default 30)")
    p.add_argument("--param-interval", type=int, default=6 * 3600, help="parameters period, s (default 6 h)")
    p.add_argument("--history-interval", type=int, default=3600, help="history period, s (default 1 h)")
    p.add_argument("--last", type=int, default=MapleLeafBeaver.NBPACK, help="highest pack address to scan")
    p.add_argument("--log-level", default="INFO")
    p.add_argument("--once", action="store_true", help="one cycle (sinks written at once), then stop")


def config_from_args(a):
    """Config from parsed options; finds the USB-RS485 adapter when --device is not given."""
    device = a.device or get_usb_device(USB_ADAPTER_NAME)
    if not device:
        log.error("USB-RS485 adapter not found; use --device")
        raise SystemExit(1)
    return Config(device=device, db=a.db, baudrate=a.baudrate, interval=a.interval,
                  param_interval=a.param_interval, history_interval=a.history_interval,
                  last=a.last, once=a.once)


def setup_logging(level):
    logging.basicConfig(level=level.upper(),
                        format="%(asctime)s %(levelname)-7s %(module)s:%(lineno)d %(message)s")


def run(config, sinks=()):
    """Run the collector until SIGTERM or SIGINT (or one cycle with config.once)."""
    c = Collector(config, sinks)
    if config.once:
        c.next_sink = {k: 0 for k in c.next_sink}  # write the sinks during the single cycle
    signal.signal(signal.SIGTERM, c.stop)
    signal.signal(signal.SIGINT, c.stop)
    c.run()


def main(argv=None):
    p = argparse.ArgumentParser(description="MapleLeaf BMS collector")
    add_arguments(p)
    a = p.parse_args(argv)
    setup_logging(a.log_level)
    run(config_from_args(a))


if __name__ == "__main__":
    main()
