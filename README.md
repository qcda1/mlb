# mlb: MapleLeaf BMS monitor

Monitoring of a bank of **Maple Leaf Beaver 48V 100Ah** LiFePO4 batteries (also RUiXU RX-LFP48100-H,
same Shenzhen Topband BMS) from a Raspberry Pi, with web pages in English and French.

It replaces the vendor's Windows tool (BMS_TOOL V3.36) with two small Python services:

```
batteries ──RS485── mlb_collector.py ──┬── mlb.db ──► mlb_web.py ──► http://<pi>:8080
                                       └── BD.db  ──► Grafana (optional, bdata.py compatible rows)
```

- **`mlb_collector.py`** is the only program that talks to the battery bank (an RS485 bus has one master).
  Every 30 s it reads live values (Pylontech 42H) and alarms (44H) of every pack; every 6 h the 128 BMS
  parameters and the identification (Topband protocol); every hour the BMS history of pack 0.
  It also logs every alarm, protection, fault or lost pack it sees, for all packs.
  Optionally it writes, every 5 min, the same `BData`/`NbCycles` rows as the former `bdata.py` script,
  so an existing Grafana dashboard keeps working.
- **`mlb_web.py`** (Bottle) only reads `mlb.db` and serves four pages: bank overview, pack detail
  (16 cells, 7 temperatures, states, alarms, identification), parameters (read-only) and history.
  Active alarms are shown on every page. Light or dark mode follows the browser; every page prints on
  US Letter (or saves as PDF). JSON under `/api/` and CSV exports under `/export/`.

The protocol knowledge comes from reverse engineering the vendor tool; the protocol module is
[MapleLeafBeaver](https://github.com/qcda1/MapleLeafBeaver) (a copy is included here).

## Files

| File | Role |
|---|---|
| `mlb_collector.py` | Collector service (bus → `mlb.db`, and `BD.db` for Grafana) |
| `mlb_db.py` | `mlb.db` schema and access |
| `mlb_web.py`, `views/`, `static/` | Web server and pages |
| `mlb_i18n.py` | French texts (pages, BMS alarms and history events) |
| `MapleLeafBeaver.py` | Protocol module (copy of the MapleLeafBeaver `develop` branch) |
| `mlb-collector.service`, `mlb-web.service` | systemd units |

## Installation (Raspberry Pi OS / Debian)

```
sudo apt install python3-serial python3-bottle
sudo mkdir -p /usr/local/bin/mlb && sudo chown $USER /usr/local/bin/mlb
cp -r * /usr/local/bin/mlb/
```

Edit the paths and options in the two `.service` files (`--bdata-db ''` disables the Grafana rows), then:

```
sudo cp mlb-collector.service mlb-web.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now mlb-collector mlb-web
journalctl -u mlb-collector -f
```

Open `http://<pi>:8080`. The USB-RS485 adapter is found by its description "USB2.0-Serial", or set
`--device /dev/ttyUSB0`. The user running the services must be in the `dialout` group.

Connect the adapter to the **Link IN** port of the master battery (the one with the M/S LED on):
pins 1/8 RS485-B, 2/7 RS485-A, 3/6 GND. Battery addresses are given automatically along the
daisy chain (master = 0); DIP switch 1 must stay OFF (9600 baud).

## Notes

- Only pack 0 answers history requests on a multi-pack bus: the history shown is pack 0's own.
- All packs of a bank may report the same serial numbers; `MapleLeafBeaver.py --set-info` writes one
  identification field into a pack (with confirmation and read-back check).
- Missing or corrupted frames (line noise) are retried once automatically.

More details in French: [README.fr.md](README.fr.md).

## License

MIT, see [LICENSE](LICENSE).
