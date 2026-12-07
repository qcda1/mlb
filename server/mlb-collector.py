#!/usr/bin/env python3
"""mlb serveur: collector service (battery bank -> mlb.db, and optionally BD.db for Grafana).

Usage: mlb-collector.py [--device /dev/ttyUSB0] [--db mlb.db] [--bdata-db BD.db]
       mlb-collector.py --once      (one cycle, BD.db written at once, then stop: for tests)
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)                    # bdata.py
sys.path.insert(1, os.path.dirname(HERE))   # the mlb package, when run from the clone

from mlb import collector  # noqa: E402
from bdata import BDataSink  # noqa: E402


def main():
    p = argparse.ArgumentParser(description="MapleLeaf BMS collector (mlb serveur)")
    collector.add_arguments(p)
    p.add_argument("--bdata-db", default="", help="bdata.py database for Grafana (default: off)")
    p.add_argument("--bdata-interval", type=int, default=300, help="BD.db period, s (default 300)")
    a = p.parse_args()
    collector.setup_logging(a.log_level)
    sinks = [BDataSink(a.bdata_db, a.bdata_interval)] if a.bdata_db else []
    collector.run(collector.config_from_args(a), sinks)


if __name__ == "__main__":
    main()
