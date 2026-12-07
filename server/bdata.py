"""Optional BD.db writer for Grafana (mlb serveur only), compatible with the former bdata.py.

Every period seconds (300, aligned on the clock: :00, :05...) it inserts one BData row per pack
and updates NbCycles, exactly like bdata.py: one UTC timestamp for the cycle, columns in the
order of decoder42(). Disabled unless mlb-collector.py is given --bdata-db.
"""

import logging
import sqlite3

from mlb import db as mlb_db
from mlb.collector import Sink

log = logging.getLogger("mlb_collector")


class BDataSink(Sink):
    name = "BD.db"

    def __init__(self, path, period=300):
        self.path = path
        self.period = period
        self.name = f"BD.db ({path})"

    def write(self, collector, values_by_pack):
        """Insert one BData row per pack and update NbCycles, exactly like bdata.py."""
        if not values_by_pack:
            return
        dtm = mlb_db.utc_now()
        try:
            conn = sqlite3.connect(self.path, timeout=30)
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
            mlb_db.set_status(collector.db, last_bdata=dtm)
        except sqlite3.Error as e:
            log.error(f"BD.db write failed ({self.path}): {e}")
            mlb_db.set_status(collector.db, last_bdata_error=f"{dtm} {e}")
        collector.db.commit()
