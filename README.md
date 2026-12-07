# mlb: MapleLeaf BMS monitor

Monitoring of a bank of **Maple Leaf Beaver 48V 100Ah** LiFePO4 batteries (also RUiXU RX-LFP48100-H,
same Shenzhen Topband BMS) from a Raspberry Pi, with web pages in English and French.

It replaces the vendor's Windows tool (BMS_TOOL V3.36). Two ways to use it, from the same core:

| | For | Form |
|---|---|---|
| **mlb serveur** (`server/`) | a Raspberry Pi or Linux server near the batteries | two systemd services, `mlb-collector` and `mlb-web` |
| **mlb bureau** (`desktop/`) | a Windows or Linux computer only | one program: `mlb-setup.exe` (Windows) or `mlb-x86_64.AppImage` (Linux), reads the bank and shows the dashboard, see [desktop/README.md](desktop/README.md) |

```
batteries ──RS485── collector ──┬── mlb.db ──► web ──► http://<pi>:8080
                                └── BD.db  ──► Grafana (mlb serveur option, bdata.py compatible rows)
```

- **The collector** (`mlb/collector.py`) is the only program that talks to the battery bank (an RS485 bus has one master).
  Every 30 s it reads live values (Pylontech 42H) and alarms (44H) of every pack; every 6 h the 128 BMS
  parameters and the identification (Topband protocol); every hour the BMS history of pack 0.
  It also logs every alarm, protection, fault or lost pack it sees, for all packs.
  With mlb serveur, it can also write every 5 min the same `BData`/`NbCycles` rows as the former `bdata.py`
  script (`--bdata-db`, off by default), so an existing Grafana dashboard keeps working.
- **The web server** (`mlb/web.py`, Bottle) only reads `mlb.db` and serves four pages: bank overview, pack detail
  (16 cells, 7 temperatures, states, alarms, identification), parameters (read-only) and history.
  Active alarms are shown on every page. Light or dark mode follows the browser; every page prints on
  US Letter (or saves as PDF). JSON under `/api/` and CSV exports under `/export/`.

The protocol knowledge comes from reverse engineering the vendor tool, the use of its debug files and Wireshark traces; the protocol module is
[MapleLeafBeaver](https://github.com/qcda1/MapleLeafBeaver), installed as a dependency at a fixed version
(git tag in `pyproject.toml`).

## Repository

| Path | Role |
|---|---|
| `mlb/` | Common core (Python package): `collector.py` (bus → `mlb.db`), `db.py` (schema), `web.py` + `views/` + `static/` (pages), `i18n.py` (French) |
| `server/` | mlb serveur: `mlb-collector.py`, `mlb-web.py`, `bdata.py` (BD.db for Grafana, optional), `systemd/` units, `install.sh` |
| `desktop/` | mlb bureau: `mlb_desktop.py` (collector thread + local web + window), `views/settings.tpl`, `pyinstaller.spec`, `windows/installer.iss`, `linux/` (AppImage); built by `.github/workflows/desktop-windows.yml` and `desktop-linux.yml` |
| `tools/` | Diagnostic tools (`addr_scan.py`...) |
| `docs/` | [README.fr.md](docs/README.fr.md) (details in French), [bus-can.md](docs/bus-can.md), [migration-rasp02.md](docs/migration-rasp02.md) |
| `pyproject.toml` | Package and dependencies (`bottle`, `pyserial`, `MapleLeafBeaver`) |

The core knows nothing of systemd, Grafana or a particular installation: paths, serial port and options come
from the command line (or, for mlb bureau, its settings). `mlb.db` and `packs.json` belong to each installation
and stay out of the repository.

## Installation of mlb serveur (Raspberry Pi OS / Debian)

```
sudo apt install git python3-venv python3-serial python3-bottle
sudo mkdir -p /usr/local/bin/mlb && sudo chown $USER /usr/local/bin/mlb
git clone https://github.com/qcda1/mlb /usr/local/bin/mlb
sh /usr/local/bin/mlb/server/install.sh            # add --bdata-db /path/to/BD.db for Grafana
sudo systemctl enable --now mlb-collector mlb-web
journalctl -u mlb-collector -f
```

`install.sh` creates a virtual environment in `.venv/` (it uses the apt packages), installs `mlb` and
MapleLeafBeaver in it, then installs the two units from `server/systemd/` with the clone's path and the
current user. It starts nothing.

Open `http://<pi>:8080`. The USB-RS485 adapter is found by its description "USB2.0-Serial", or set
`--device /dev/ttyUSB0`. The user running the services must be in the `dialout` group.

Update: `git pull`, then `sh server/install.sh` again (needed when the MapleLeafBeaver version changes)
and `sudo systemctl restart mlb-collector mlb-web`.

Connect the adapter to the **Link IN** port of the master battery (the one with the M/S LED on):
pins 1/8 RS485-B, 2/7 RS485-A, 3/6 GND. Battery addresses are given automatically along the
daisy chain (master = 0); DIP switch 1 must stay OFF (9600 baud).

## Notes

- In a daisy chain, only the master (address 0) really answers the Topband commands (identification,
  parameters, history, writes): it answers reads sent to addresses 1-4 with its own data, and ignores
  writes to them. The collector therefore reads those from pack 0 only. The Pylontech values and alarms
  (42H/44H) are truly per pack.
- To identify the slave packs on the pack page, add an optional `packs.json` next to the database:
  `{"1": {"serial": "CCW20240605010175", "label": "Maple Leaf, 2nd from left"}}`.
- To write a serial number into a slave pack, connect to that pack alone (it is then address 0) and run
  `.venv/bin/mapleleafbeaver --set-info 0 PackSerialNumber <serial>` with the collector stopped.
- Missing or corrupted frames (line noise) are retried once automatically.

More details in French: [docs/README.fr.md](docs/README.fr.md).

## Periodic maintenance (2-3 times a year)

In a Link daisy chain only the master answers the Topband commands. To read the settings, identification and history
of the slave packs, connect to them one at a time, alone. Their live values and alarms are read continuously anyway.

1. `sudo systemctl stop mlb-collector`
2. For each pack, RS485 cable on its Link IN, other Link cables unplugged (the pack is then address 0):
   `.venv/bin/mapleleafbeaver --last 0` and `.venv/bin/mapleleafbeaver --last 0 --history 200 --history-pack 0`, output saved to a dated file.
   Check that `PackSerialNumber` is the expected one.
3. Compare the settings with the previous run and review the history for alarms or protections.
4. The history is stamped by the BMS clock: if it drifts, set it with BMS_TOOL ("RTC = system time") on the isolated pack.
5. Restore the chain, then `sudo systemctl start mlb-collector`.

Do not change DIP switches 2-5: they are not addresses (switch 5 triggers a factory/test mode).

## License

MIT, see [LICENSE](LICENSE).
