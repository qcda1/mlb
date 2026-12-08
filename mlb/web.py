"""MapleLeaf BMS web server: shows the battery bank from mlb.db (read-only).

It never talks to the batteries: the collector (mlb.collector) fills mlb.db, this server only reads it.
Pages: / (bank overview), /pack/<n>, /parameters, /history; JSON under /api/; CSV under /export/.

Usage: python3 -m mlb.web [--db mlb.db] [--host 0.0.0.0] [--port 8080]
(mlb serveur runs it through server/mlb-web.py)
"""

import argparse
import calendar
import contextlib
import csv
import io
import json
import os
import sqlite3
import time

import bottle
from MapleLeafBeaver import MapleLeafBeaver
from . import i18n as mlb_i18n
from bottle import abort, redirect, request, response, route, static_file, template

HERE = os.path.dirname(os.path.abspath(__file__))
bottle.TEMPLATE_PATH.insert(0, os.path.join(HERE, "views"))
DB = "mlb.db"
DESKTOP = False  # mlb bureau: "window" or "browser" (Settings page in the menu, no systemctl hint; Quit button in a browser)
NOMINAL_V = 51.2

# Order of the 7 temperatures in the 42H frame, checked against the vendor tool screen
TEMP_LABELS = ["Cell 1", "Cell 2", "Cell 3", "Cell 4", "Balancing", "Ambient", "MOSFET"]
# States shown on the pack page, in this order
STATES = ["Charge MOSFET on", "Discharge MOSFET on", "Charging", "Discharging",
          "Charge current limit on", "Heater on", "Charger connected", "Fully charged"]


# ---- database ---------------------------------------------------------------

def db():
    """Read-only connection to mlb.db, closed at the end of the with block."""
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=5)
    conn.row_factory = sqlite3.Row
    return contextlib.closing(conn)


def status(conn):
    st = {r["key"]: json.loads(r["value"]) for r in conn.execute("SELECT key, value FROM collector")}
    hb = st.get("heartbeat")
    age = None
    if hb:
        age = time.time() - calendar.timegm(time.strptime(hb, "%Y-%m-%d %H:%M:%S"))
    st["age_s"] = age
    st["stale"] = age is None or age > 3 * max(30, st.get("interval", 30))
    return st


def local(utc):
    """UTC 'YYYY-MM-DD HH:MM:SS' -> local time string."""
    if not utc:
        return "—"
    t = time.strptime(utc, "%Y-%m-%d %H:%M:%S")
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(calendar.timegm(t)))


def latest_all(conn):
    packs = []
    for r in conn.execute("SELECT l.pack, l.dtm, l.values_json, l.alarms_json, p.online "
                          "FROM latest l LEFT JOIN packs p ON p.pack = l.pack ORDER BY l.pack"):
        v = json.loads(r["values_json"]) if r["values_json"] else None
        a = json.loads(r["alarms_json"]) if r["alarms_json"] else None
        packs.append(summarize(r["pack"], r["dtm"], v, a, r["online"]))
    return packs


def summarize(pack, dtm, v, a, online=1):
    s = {"pack": pack, "dtm": dtm, "time": local(dtm), "online": bool(online), "values": v, "alarms": a}
    if v:
        cells = [v[f"VCell{i}"] for i in range(1, v.get("NbCell", 16) + 1) if f"VCell{i}" in v]
        temps = [v.get(f"T{i}") for i in range(1, v.get("NbT", 7) + 1)]
        s.update(
            soc=round(v["RemCap"] * 100 / v["TotCap"], 1) if v.get("TotCap") else None,
            volt=v["BatVolt"], current=v["Current"], remcap=v["RemCap"], totcap=v["TotCap"],
            cycles=v["NbCycles"], soh=v["SOH"], cells=cells,
            cell_max=max(cells), cell_min=min(cells), cell_diff=max(cells) - min(cells),
            temps=temps, temp_min=min(temps), temp_max=max(temps))
    if a:
        s["status"] = a.get("Status", [])
        s["problems"] = a.get("Alarms", []) + a.get("Protections", []) + a.get("Faults", [])
        s["bad_cells"] = [k[9:] for k, x in a.items() if k.startswith("CellState") and x != "normal"]
        s["bad_temps"] = [k[9:] for k, x in a.items() if k.startswith("TempState") and x != "normal"]
    return s


def bank(packs):
    ok = [p for p in packs if p.get("values")]
    if not ok:
        return None
    rem = sum(p["remcap"] for p in ok)
    tot = sum(p["totcap"] for p in ok)
    volt = sum(p["volt"] for p in ok) / len(ok)
    cur = sum(p["current"] for p in ok)
    problems = sum(len(p.get("problems", [])) for p in ok)
    return {"packs": len(ok), "remcap": rem, "totcap": tot, "soc": round(rem * 100 / tot, 1) if tot else None,
            "kwh": rem * NOMINAL_V / 1000, "volt": volt, "spread": max(p["volt"] for p in ok) - min(p["volt"] for p in ok),
            "current": cur, "power": volt * cur, "problems": problems}

# Parameter tables of the /parameters page: (label, alarm, alarm recovery, protection, protection recovery, delay)
def _row(label, pre, prot="Protection", rec=True):
    return (label, pre + "Alarm" if rec is not None else None, pre + "AlarmRecovery" if rec is not None else None,
            pre + prot, pre + "ProtectionRecovery" if rec else None, pre + prot + "Delay")


PARAM_GROUPS = [
    ("Voltage", [_row("Cell over", "CellOvervoltage"), _row("Cell under", "CellUndervoltage"),
                 _row("Pack over", "PackOvervoltage"), _row("Pack under", "PackUndervoltage")]),
    ("Current", [_row("Charge over", "ChargeOvercurrent", "Protection1", rec=False),
                 ("Charge over, level 2", None, None, "ChargeOvercurrentProtection2", None, "ChargeOvercurrentProtection2Delay"),
                 _row("Discharge over", "DischargeOvercurrent", "Protection1", rec=False),
                 ("Discharge over, level 2", None, None, "DischargeOvercurrentProtection2", None, "DischargeOvercurrentProtection2Delay")]),
    ("Cell temperature", [_row("Charge, low", "CellChargeUnderTemperature"), _row("Charge, high", "CellChargeOverTemperature"),
                          _row("Discharge, low", "CellDischargeUnderTemperature"), _row("Discharge, high", "CellDischargeOverTemperature")]),
    ("Ambient, MOSFET, balancing temperature", [
        _row("Ambient charge, low", "AmbientChargeUnderTemperature"), _row("Ambient charge, high", "AmbientChargeOverTemperature"),
        _row("Ambient discharge, low", "AmbientDischargeUnderTemperature"), _row("Ambient discharge, high", "AmbientDischargeOverTemperature"),
        _row("MOSFET, high", "MosfetOverTemperature"), _row("Balancing, high", "BalancingOverTemperature")]),
]
PARAM_MISC = [
    ("Balancing start / stop", "BalancingStartVoltage", "BalancingStopVoltage"),
    ("Balancing spread start / stop", "BalancingStartVoltageDifference", "BalancingStopVoltageDifference"),
    ("Heater on / off", "HeaterOnTemperature", "HeaterOffTemperature"),
    ("Heater charge-enable voltage", "HeaterChargeEnableVoltage", None),
    ("Charge / float voltage per cell", "BatteryEqualizationBoostChargeVoltage", "BatteryFloatChargeVoltage"),
    ("Design capacity", "DesignCapacity", None),
    ("Low capacity alarm / recovery", "LowCapacityAlarm", "LowCapacityAlarmRecovery"),
    ("Smart intermittent charge", "SmartIntermittentChargeCapacity", None),
    ("Charge protection auto-recovery", "ChargeProtectionAutoRecoveryCount", "ChargeProtectionReleaseInterval"),
    ("Discharge protection auto-recovery", "DischargeProtectionAutoRecoveryCount", "DischargeProtectionReleaseInterval"),
    ("Short-circuit auto-recovery", "ShortCircuitProtectionAutoRecoveryCount", "ShortCircuitProtectionReleaseInterval"),
    ("Cell failure spread / recovery", "CellFailureVoltageDifference", "CellFailureVoltageDifferenceRecovery"),
    ("MOSFET failure cell voltage, charge / discharge", "ChargeMosfetFailureCellVoltage", "DischargeMosfetFailureCellVoltage"),
    ("MOSFET failure pack voltage, charge / discharge", "ChargeMosfetFailurePackVoltage", "DischargeMosfetFailurePackVoltage"),
    ("Charge current limit", "ChargeCurrentLimit", None),
    ("Function config 1 / 2", "FunctionConfig1", "FunctionConfig2"),
]
UNITS = {k: u for k, u, d in MapleLeafBeaver.TB_PARAMS.values()}


def fmt_signed(x, digits=2):
    return f"{x:+.{digits}f}".replace("+", "+" if x > 0 else "").replace("-", "−")


common = {"fs": fmt_signed}


def page_lang():
    """Language: ?lang=fr|en (remembered in a cookie), else cookie, else the browser's language."""
    q = request.query.get("lang")
    if q in ("fr", "en"):
        response.set_cookie("lang", q, max_age=3 * 365 * 86400, path="/")
        return q
    c = request.get_cookie("lang")
    if c in ("fr", "en"):
        return c
    return "fr" if request.headers.get("Accept-Language", "").lower().startswith("fr") else "en"


def active_alerts(packs):
    """(pack, kind, text) of every alarm, protection, fault and silent pack, for the banner."""
    out = []
    for p in packs:
        if not p["online"]:
            out.append((p["pack"], "link", "Pack not answering"))
        a = p.get("alarms") or {}
        for key, kind in (("Faults", "fault"), ("Protections", "protection"), ("Alarms", "alarm")):
            out += [(p["pack"], kind, x) for x in a.get(key, [])]
        out += [(p["pack"], "cell", f"Cell {c}: {a['CellState' + c]}") for c in p.get("bad_cells", [])]
        out += [(p["pack"], "temp", f"Sensor {c}: {a['TempState' + c]}") for c in p.get("bad_temps", [])]
    return out


def render(name, conn, **kw):
    """Render a page with the shared values: language, translations, alarm banner, collector status."""
    lang = page_lang()
    if "packs" not in kw:
        kw["packs"] = latest_all(conn)
    if "st" not in kw:
        kw["st"] = status(conn)
    other = "en" if lang == "fr" else "fr"
    q = {k: v for k, v in request.query.items() if k != "lang"}
    q["lang"] = other
    lang_url = request.path + "?" + "&".join(f"{k}={v}" for k, v in q.items())
    return template(name, lang=lang, other_lang=other, lang_url=lang_url, t=mlb_i18n.make_t(lang), tr=mlb_i18n.make_tr(lang),
                    alerts=active_alerts(kw["packs"]), local=local, path=request.path, desktop=DESKTOP,
                    printed=time.strftime("%Y-%m-%d %H:%M"), **common, **kw)


# ---- pages ------------------------------------------------------------------

@route("/static/<path:path>")
def static(path):
    return static_file(path, root=os.path.join(HERE, "static"))


@route("/")
def overview():
    with db() as conn:
        packs = latest_all(conn)
        return render("overview", conn, packs=packs, bank=bank(packs), active="overview")


@route("/pack")
def pack_default():
    redirect("/pack/0")


@route("/pack/<n:int>")
def pack_page(n):
    with db() as conn:
        packs = latest_all(conn)
        p = next((x for x in packs if x["pack"] == n), None)
        if p is None:
            abort(404, f"Pack {n} not found")
        # Topband identification and parameters are only readable from the master (pack 0)
        info = conn.execute("SELECT dtm, info_json FROM device_info WHERE pack = 0").fetchone() if n == 0 else None
        par = conn.execute("SELECT params_json FROM parameters WHERE pack = 0").fetchone()
        events = conn.execute("SELECT * FROM events WHERE pack = ? AND kind != 'state' ORDER BY id DESC LIMIT 8",
                              (n,)).fetchall()
        return render("pack", conn, packs=packs, p=p, info=json.loads(info["info_json"]) if info else None,
                      par=json.loads(par["params_json"]) if par else {}, events=events, label=pack_labels().get(n, {}),
                      temp_labels=TEMP_LABELS, states=STATES, active="pack", pack_n=n)


def pack_labels():
    """Optional packs.json next to the database: {"1": {"serial": "CCW...", "label": "Maple Leaf, left"}}.
    Physical identification of the slave packs, which cannot be read over RS485 in a chain."""
    path = os.path.join(os.path.dirname(os.path.abspath(DB)), "packs.json")
    try:
        with open(path) as f:
            return {int(k): v for k, v in json.load(f).items()}
    except (OSError, ValueError):
        return {}


def param_sets(conn):
    rows = conn.execute("SELECT pack, dtm, params_json FROM parameters ORDER BY pack").fetchall()
    sets = {r["pack"]: json.loads(r["params_json"]) for r in rows}
    dtm = max((r["dtm"] for r in rows), default=None)
    return sets, dtm


@route("/parameters")
def parameters():
    with db() as conn:
        sets, dtm = param_sets(conn)
        return parameters_page(conn, sets, dtm)


def parameters_page(conn, sets, dtm):
    keys = [k for k in (next(iter(sets.values())) if sets else {}) if k not in ("dtm", "NPack")]
    diff = {k for k in keys if len({json.dumps(s.get(k)) for s in sets.values()}) > 1}
    ref = sets.get(0) or (next(iter(sets.values())) if sets else {})

    def val(k):
        if k is None or k not in ref:
            return "—"
        v = ref[k]
        if v is None:
            return "not set"
        u = UNITS.get(k, "")
        return f"{v} {u}" if u in ("ms", "min") else str(v)

    def unit_of(row):
        return next((UNITS[k] for k in row[1:5] if k and UNITS.get(k)), "")

    def per_pack(keys):
        return "; ".join(f"pack {n}: " + ", ".join(str(s.get(k)) for k in keys) for n, s in sorted(sets.items()))

    return render("parameters", conn, sets=sets, ref=ref, diff=diff, read=local(dtm),
                  groups=PARAM_GROUPS, misc=PARAM_MISC, units=UNITS, val=val, unit_of=unit_of, per_pack=per_pack,
                  active="parameters")


@route("/history")
def history():
    kind = request.query.get("kind", "all")
    tab = request.query.get("tab", "bms")
    with db() as conn:
        recs = [json.loads(r["record_json"]) for r in conn.execute(
            "SELECT record_json FROM history WHERE pack = 0 ORDER BY time DESC")]
        events = conn.execute("SELECT * FROM events WHERE kind != 'state' ORDER BY id DESC LIMIT 300").fetchall()
        for r in recs:
            r["kind"] = event_kind(r["Event"])
        counts = {k: sum(1 for r in recs if k == "all" or r["kind"] == k) for k in ("all", "prot", "alarm", "rec", "info")}
        shown = [r for r in recs if kind == "all" or r["kind"] == kind]
        return render("history", conn, recs=shown, counts=counts, kind=kind, tab=tab, events=events, active="history")


def event_kind(text):
    t = text.lower()
    if "recovery" in t or "stopped" in t or "ended" in t:
        return "rec"
    if "protection" in t or "fault" in t:
        return "prot"
    if "alarm" in t:
        return "alarm"
    return "info"


# ---- JSON and CSV -------------------------------------------------------------

@route("/api/bank")
def api_bank():
    with db() as conn:
        packs = latest_all(conn)
        st = status(conn)
    return {"status": st, "bank": bank(packs), "packs": packs}


@route("/api/pack/<n:int>")
def api_pack(n):
    with db() as conn:
        p = next((x for x in latest_all(conn) if x["pack"] == n), None)
    if p is None:
        abort(404)
    return p


@route("/api/events")
def api_events():
    with db() as conn:
        return {"events": [dict(r) for r in conn.execute("SELECT * FROM events ORDER BY id DESC LIMIT 500")]}


def csv_response(name, header, rows):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(rows)
    response.content_type = "text/csv; charset=utf-8"
    response.set_header("Content-Disposition", f'attachment; filename="{name}"')
    return buf.getvalue()


@route("/export/parameters.csv")
def export_parameters():
    with db() as conn:
        sets, _ = param_sets(conn)
    packs = sorted(sets)
    keys = [k for k in (sets[packs[0]] if packs else {}) if k not in ("dtm", "NPack")]
    return csv_response("parameters.csv", ["parameter"] + [f"pack {p}" for p in packs],
                        [[k] + [sets[p].get(k) for p in packs] for k in keys])


@route("/export/history.csv")
def export_history():
    with db() as conn:
        recs = [json.loads(r["record_json"]) for r in conn.execute(
            "SELECT record_json FROM history WHERE pack = 0 ORDER BY time DESC")]
    cols = ["Time", "Event", "PackVolt", "Current", "RemCap", "TotCap", "SOC", "VCellMax", "VCellMin", "VCellDiff"]
    return csv_response("history-pack0.csv", cols, [[r.get(c) for c in cols] for r in recs])


@route("/export/events.csv")
def export_events():
    with db() as conn:
        rows = conn.execute("SELECT dtm, pack, kind, text, active FROM events ORDER BY id").fetchall()
    return csv_response("events.csv", ["utc", "pack", "kind", "text", "active"], [tuple(r) for r in rows])


def serve(db_path, host="0.0.0.0", port=8080):
    """Serve the pages from db_path (read-only) until stopped."""
    global DB
    DB = db_path
    bottle.run(host=host, port=port, quiet=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="MapleLeaf BMS web server")
    ap.add_argument("--db", default="mlb.db")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8080)
    a = ap.parse_args(argv)
    serve(a.db, a.host, a.port)


if __name__ == "__main__":
    main()
