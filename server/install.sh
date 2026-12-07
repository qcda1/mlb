#!/bin/sh
# mlb serveur: prepare the Python environment of this clone and install the systemd units.
# Run from anywhere, as the user that runs the services (sudo is asked for the units only):
#   sh server/install.sh [--bdata-db /path/to/BD.db]
# --bdata-db: the collector also writes the bdata.py rows into that BD.db, for Grafana (off by default).
# It does not start or restart anything. Data files (mlb.db, packs.json) are not touched.
set -e
BDATA=""
if [ "$1" = "--bdata-db" ] && [ -n "$2" ]; then
    BDATA=" --bdata-db $2"
elif [ -n "$1" ]; then
    echo "Usage: sh server/install.sh [--bdata-db /path/to/BD.db]" >&2
    exit 2
fi
REPO=$(cd "$(dirname "$0")/.." && pwd)
VENV="$REPO/.venv"

# Debian / Raspberry Pi OS: pyserial and bottle can come from apt (python3-serial, python3-bottle);
# --system-site-packages lets the virtual env use them. MapleLeafBeaver is installed from GitHub.
if [ ! -x "$VENV/bin/python" ]; then
    python3 -m venv --system-site-packages "$VENV"
fi
"$VENV/bin/pip" install --quiet --editable "$REPO"
"$VENV/bin/python" -c "import mlb, MapleLeafBeaver, bottle, serial; print('mlb', mlb.__version__, 'OK in', '$VENV')"

# systemd units, with this clone's path and the current user
for unit in mlb-collector mlb-web; do
    sed -e "s#/usr/local/bin/mlb#$REPO#g" -e "s#^User=.*#User=$(id -un)#" \
        -e "/^ExecStart=.*mlb-collector.py/s#\$#$BDATA#" \
        "$REPO/server/systemd/$unit.service" > "/tmp/$unit.service"
    sudo cp "/tmp/$unit.service" /etc/systemd/system/
    rm -f "/tmp/$unit.service"
done
sudo systemctl daemon-reload
echo "Units installed in /etc/systemd/system (collector options:${BDATA:- no BD.db}). Then:"
echo "  sudo systemctl enable --now mlb-collector mlb-web     (first install)"
echo "  sudo systemctl restart mlb-collector mlb-web          (update)"
