"""mlb: monitoring of Maple Leaf Beaver / RUiXU battery banks (Topband BMS).

Common core used by mlb serveur (server/) and, later, mlb bureau (desktop/):
- mlb.collector : the only part that talks to the battery bank (RS485), fills mlb.db
- mlb.db        : mlb.db schema and access
- mlb.web       : Bottle web pages, read-only on mlb.db
- mlb.i18n      : French texts

The core knows nothing of systemd, Grafana or a particular installation: paths, serial port
and options are given by the caller.
"""

__version__ = "0.2.0"
