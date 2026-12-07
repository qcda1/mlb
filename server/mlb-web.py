#!/usr/bin/env python3
"""mlb serveur: web server service (mlb.db -> http://<host>:8080), read-only on mlb.db.

Usage: mlb-web.py [--db mlb.db] [--host 0.0.0.0] [--port 8080]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # mlb, when run from the clone

from mlb import web  # noqa: E402

if __name__ == "__main__":
    web.main()
