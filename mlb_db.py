"""SQLite storage for the MapleLeaf BMS application (mlb.db).

The collector (mlb_collector.py) is the only writer; the web server only reads.
WAL mode lets the web server read while the collector writes.

Tables
- packs       : one row per pack found on the bus (last seen, online flag)
- latest      : last live reading per pack: values (42H) and alarms (44H), as JSON
- readings    : live readings history (42H summary), kept RETENTION_DAYS days
- events      : alarm/protection/fault/state transitions seen by the collector, all packs
- parameters  : parameter set of the master BMS, pack 0 (Topband 83H), as JSON
- device_info : identification of the master BMS, pack 0 (Topband BDH), as JSON
- history     : event history stored in the BMS of pack 0 (Topband 03H), one row per record
- collector   : key/value status of the collector (heartbeat, cycle time, errors)
"""

import json
import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS packs (
    pack INTEGER PRIMARY KEY,
    first_seen TEXT NOT NULL,
    last_seen TEXT,
    online INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS latest (
    pack INTEGER PRIMARY KEY,
    dtm TEXT NOT NULL,
    values_json TEXT,
    alarms_json TEXT
);
CREATE TABLE IF NOT EXISTS readings (
    dtm TEXT NOT NULL,
    pack INTEGER NOT NULL,
    soc REAL, volt REAL, current REAL, remcap REAL, totcap REAL,
    cell_max INTEGER, cell_min INTEGER, temp_max REAL, temp_min REAL,
    cycles INTEGER, soh INTEGER,
    PRIMARY KEY (dtm, pack)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dtm TEXT NOT NULL,
    pack INTEGER NOT NULL,
    kind TEXT NOT NULL,      -- state, alarm, protection, fault, cell, temp, link
    text TEXT NOT NULL,
    active INTEGER NOT NULL  -- 1 = started, 0 = ended
);
CREATE INDEX IF NOT EXISTS events_dtm ON events (dtm);
CREATE TABLE IF NOT EXISTS parameters (
    pack INTEGER PRIMARY KEY,
    dtm TEXT NOT NULL,
    params_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS device_info (
    pack INTEGER PRIMARY KEY,
    dtm TEXT NOT NULL,
    info_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS history (
    pack INTEGER NOT NULL,
    time TEXT NOT NULL DEFAULT '',  -- '' for records without a valid date
    event_code INTEGER NOT NULL,
    event TEXT NOT NULL,
    record_json TEXT NOT NULL,
    read_dtm TEXT NOT NULL,
    UNIQUE (pack, time, event_code, record_json)
);
CREATE TABLE IF NOT EXISTS collector (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""

RETENTION_DAYS = 30


def utc_now():
    """UTC timestamp, same format as bdata.py (Grafana friendly)."""
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())


def connect(path):
    """Open (and create if needed) mlb.db."""
    conn = sqlite3.connect(path, timeout=10)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.executescript(SCHEMA)
    migrate(conn)
    conn.commit()
    return conn


def migrate(conn):
    """History records without a valid date were stored with time NULL, which escapes the UNIQUE
    constraint (NULLs are never equal in SQLite) and duplicated them at every read.
    Store '' instead and remove the duplicates."""
    if conn.execute("SELECT 1 FROM history WHERE time IS NULL LIMIT 1").fetchone():
        # GROUP BY treats NULLs as equal: remove the duplicates first, then replace NULL by ''
        conn.execute("DELETE FROM history WHERE rowid NOT IN "
                     "(SELECT MIN(rowid) FROM history GROUP BY pack, IFNULL(time, ''), event_code, record_json)")
        conn.execute("UPDATE history SET time = '' WHERE time IS NULL")
    # Identification and parameters read at addresses 1-4 were the master's data: drop them
    for table in ("parameters", "device_info"):
        conn.execute(f"DELETE FROM {table} WHERE pack != 0")


def set_status(conn, **kv):
    conn.executemany("INSERT OR REPLACE INTO collector (key, value) VALUES (?, ?)",
                     [(k, json.dumps(v)) for k, v in kv.items()])


def get_status(conn):
    return {k: json.loads(v) for k, v in conn.execute("SELECT key, value FROM collector")}


def pack_seen(conn, pack, dtm, online=True):
    conn.execute("INSERT OR IGNORE INTO packs (pack, first_seen) VALUES (?, ?)", (pack, dtm))
    if online:
        conn.execute("UPDATE packs SET last_seen = ?, online = 1 WHERE pack = ?", (dtm, pack))
    else:
        conn.execute("UPDATE packs SET online = 0 WHERE pack = ?", (pack,))


def save_latest(conn, pack, dtm, values, alarms):
    conn.execute("INSERT OR REPLACE INTO latest (pack, dtm, values_json, alarms_json) VALUES (?, ?, ?, ?)",
                 (pack, dtm, json.dumps(values) if values else None, json.dumps(alarms) if alarms else None))


def get_latest(conn, pack):
    row = conn.execute("SELECT dtm, values_json, alarms_json FROM latest WHERE pack = ?", (pack,)).fetchone()
    if not row:
        return None
    return {"dtm": row[0],
            "values": json.loads(row[1]) if row[1] else None,
            "alarms": json.loads(row[2]) if row[2] else None}


def save_reading(conn, pack, dtm, v):
    """Append a summary of a 42H reading."""
    cells = [v[k] for k in v if k.startswith("VCell")]
    temps = [v["T" + str(i)] for i in range(1, v.get("NbT", 0) + 1) if "T" + str(i) in v]
    soc = round(v["RemCap"] * 100 / v["TotCap"], 1) if v.get("TotCap") else None
    conn.execute(
        "INSERT OR REPLACE INTO readings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (dtm, pack, soc, v.get("BatVolt"), v.get("Current"), v.get("RemCap"), v.get("TotCap"),
         max(cells) if cells else None, min(cells) if cells else None,
         max(temps) if temps else None, min(temps) if temps else None,
         v.get("NbCycles"), v.get("SOH")))


def purge(conn, days=RETENTION_DAYS):
    limit = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(time.time() - days * 86400))
    conn.execute("DELETE FROM readings WHERE dtm < ?", (limit,))


def add_event(conn, dtm, pack, kind, text, active):
    conn.execute("INSERT INTO events (dtm, pack, kind, text, active) VALUES (?, ?, ?, ?, ?)",
                 (dtm, pack, kind, text, 1 if active else 0))


def save_json(conn, table, pack, dtm, data):
    col = {"parameters": "params_json", "device_info": "info_json"}[table]
    conn.execute(f"INSERT OR REPLACE INTO {table} (pack, dtm, {col}) VALUES (?, ?, ?)",
                 (pack, dtm, json.dumps(data)))


def save_history(conn, pack, records, dtm):
    """Insert history records not stored yet. Returns the number of new records."""
    before = conn.total_changes
    for r in records:
        rec = {k: v for k, v in r.items() if k not in ("Index", "Record")}
        conn.execute("INSERT OR IGNORE INTO history (pack, time, event_code, event, record_json, read_dtm) "
                     "VALUES (?, ?, ?, ?, ?, ?)",
                     (pack, r.get("Time") or "", r["EventCode"], r["Event"], json.dumps(rec, sort_keys=True), dtm))
    return conn.total_changes - before
