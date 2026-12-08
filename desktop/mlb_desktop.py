#!/usr/bin/env python3
"""mlb bureau: one program that reads the battery bank and shows the dashboard.

- the collector (mlb.collector) runs in a thread, on the serial port found automatically
  (every port is tried with a 42H reading of pack 0) or chosen on the Settings page;
- the web pages (mlb.web) are served on 127.0.0.1 only, on a free port;
- a native window (pywebview) shows them; without pywebview, the default browser does.

Read-only: nothing is ever written to the BMS. Only one copy runs at a time (lock file):
an RS485 bus allows a single master. Starting it again brings the running window to the front.

Data, settings and log: %LOCALAPPDATA%\\mlb (Windows), ~/.local/share/mlb (Linux).

Usage: python desktop/mlb_desktop.py [--browser] [--data-dir DIR] [--log-level DEBUG]
       mlb.exe --self-test    (starts without window in a temporary folder, reads every page, exit code 0 if OK)
"""

import argparse
import json
import logging
import logging.handlers
import os
import signal
import socketserver
import sys
import threading
import time
import urllib.request
import webbrowser
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

FROZEN = getattr(sys, "frozen", False)  # the Windows program built by PyInstaller
HERE = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
if not FROZEN:
    sys.path.insert(0, os.path.dirname(HERE))  # the mlb package, when run from the clone

import bottle  # noqa: E402
from bottle import abort, redirect, request, route  # noqa: E402
from serial.tools import list_ports  # noqa: E402

import mlb  # noqa: E402
from mlb import collector as mlb_collector  # noqa: E402
from mlb import db as mlb_db  # noqa: E402
from mlb import web  # noqa: E402
from MapleLeafBeaver import MapleLeafBeaver  # noqa: E402

log = logging.getLogger("mlb_desktop")

APP_NAME = "mlb"
TITLE = "MapleLeaf BMS"
PREFERRED_PORT = 8581        # tried first so the page address (and language cookie) stays the same
DEFAULTS = {"device": "auto", "retention_days": 90, "interval": 30}
RETRY_S = 30                 # new search for the battery bank when none was found
LOST_S = 300                 # automatic mode: search again after this long without any answer
IDLE_S = 180                 # browser mode: stop after this long without any open page (background tabs ping once a minute)
NO_PAGE_S = 300              # browser mode: stop if no page was ever opened (the browser did not start)
FTDI_VID, CH340_VID = 0x0403, 0x1A86

bottle.TEMPLATE_PATH.insert(0, os.path.join(HERE, "views"))


# ---- folders and settings -------------------------------------------------------

def data_dir():
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, APP_NAME)


class Settings:
    """settings.json in the data folder."""

    def __init__(self, folder):
        self.path = os.path.join(folder, "settings.json")
        self.values = dict(DEFAULTS)
        try:
            with open(self.path, encoding="utf-8") as f:
                self.values.update({k: v for k, v in json.load(f).items() if k in DEFAULTS})
        except (OSError, ValueError):
            pass

    def __getitem__(self, key):
        return self.values[key]

    def save(self, **kv):
        self.values.update(kv)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.values, f, indent=2)
        os.replace(tmp, self.path)


# ---- single instance ------------------------------------------------------------

class InstanceLock:
    """Lock file held while mlb runs; url file tells a second copy where the first one is."""

    def __init__(self, folder):
        self.path = os.path.join(folder, "mlb.lock")
        self.url_path = os.path.join(folder, "mlb.url")
        self.f = None

    def acquire(self):
        f = open(self.path, "a+")
        try:
            if sys.platform == "win32":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.close()
            return False
        self.f = f
        return True

    def publish(self, url):
        with open(self.url_path, "w") as f:
            f.write(url)

    def running_url(self):
        try:
            with open(self.url_path) as f:
                return f.read().strip()
        except OSError:
            return None

    def release(self):
        if self.f:
            try:
                os.remove(self.url_path)
            except OSError:
                pass
            self.f.close()  # releases the lock
            self.f = None


# ---- serial port detection ------------------------------------------------------

def list_serial_ports():
    """[(device, description)] of the serial ports, likeliest adapters first."""
    def rank(p):
        if p.vid == FTDI_VID:
            return 0
        if p.vid == CH340_VID:
            return 1
        if p.vid is not None:  # other USB adapters
            return 2
        return 3
    ports = [p for p in list_ports.comports() if "bluetooth" not in (p.description or "").lower()]
    ports.sort(key=lambda p: (rank(p), p.device))
    return [(p.device, p.description or p.device) for p in ports]


def port_present(device):
    """False once the serial port has disappeared (USB adapter unplugged)."""
    try:
        return any(p.device == device for p in list_ports.comports())
    except Exception:
        return True


def answers(device, baudrate=9600):
    """True if pack 0 answers a 42H reading on this port."""
    try:
        return MapleLeafBeaver(device, baudrate).scan_packs(0, 0) == [0]
    except Exception as e:  # a port that cannot be opened is simply not the right one
        log.debug(f"{device}: {e}")
        return False


def detect(ports=None, baudrate=9600):
    """Serial port where pack 0 answers, or None. Returns (device, ports tried)."""
    ports = [d for d, _ in list_serial_ports()] if ports is None else ports
    proto_log = logging.getLogger("MapleLeafBeaver")
    level = proto_log.level
    proto_log.setLevel(logging.CRITICAL)  # a wrong or busy port is expected here: no error in the log
    try:
        for device in ports:
            log.debug(f"Trying {device}")
            if answers(device, baudrate):
                log.info(f"Battery bank found on {device}")
                detect.last_msg = None
                return device, ports
    finally:
        proto_log.setLevel(level)
    # Logged once per change of the port list, not every 30 s (the log would grow all day without the adapter)
    msg = f"No battery bank found on {ports or 'no serial port'}; trying again every {RETRY_S} s"
    if msg != getattr(detect, "last_msg", None):
        log.info(msg)
        detect.last_msg = msg
    return None, ports


# ---- Linux: serial port access and application menu --------------------------------

def blocked_ports(ports=None):
    """Linux: [(device, group)] of USB serial ports this account cannot open (not in the dialout group)."""
    if not sys.platform.startswith("linux"):
        return []
    import grp
    out = []
    devices = [p.device for p in list_ports.comports() if p.vid is not None] if ports is None else ports
    for d in devices:
        if os.path.exists(d) and not os.access(d, os.R_OK | os.W_OK):
            try:
                group = grp.getgrgid(os.stat(d).st_gid).gr_name
            except (KeyError, OSError):
                group = "dialout"
            out.append((d, group))
    return out


def in_group_not_active(group):
    """True when the account was added to group but this session started before (log out and in again)."""
    import getpass
    import grp
    try:
        g = grp.getgrnam(group)
    except KeyError:
        return False
    return getpass.getuser() in g.gr_mem and g.gr_gid not in os.getgroups()


def grant_access(group):
    """Add this account to group with pkexec (the system asks for the password). Returns (ok, message)."""
    import getpass
    import subprocess
    try:
        r = subprocess.run(["pkexec", "usermod", "-aG", group, getpass.getuser()], capture_output=True, text=True,
                           timeout=300, env=child_env())
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)
    if r.returncode == 0:
        log.info(f"Account added to the {group} group")
        return True, ""
    return False, (r.stderr or r.stdout or f"pkexec: code {r.returncode}").strip()


def child_env():
    """Environment for other programs (browser, pkexec): without the libraries of the PyInstaller bundle."""
    env = dict(os.environ)
    for var in ("LD_LIBRARY_PATH",):
        orig = env.pop(var + "_ORIG", None)
        if orig is not None:
            env[var] = orig
        elif FROZEN:
            env.pop(var, None)
    return env


def integrate_appimage():
    """AppImage: put MapleLeaf BMS in the application menu (~/.local/share/applications), once per location."""
    appimage = os.environ.get("APPIMAGE")
    if not appimage or not sys.platform.startswith("linux"):
        return
    share = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    icon_dir = os.path.join(share, "icons", "hicolor", "256x256", "apps")
    app_dir = os.path.join(share, "applications")
    desktop = (
        "[Desktop Entry]\nType=Application\nName=MapleLeaf BMS\n"
        "Comment=Battery bank monitoring (Maple Leaf Beaver, Topband BMS)\n"
        "Comment[fr]=Surveillance de la banque de batteries (Maple Leaf Beaver, BMS Topband)\n"
        f'Exec="{appimage}"\nIcon=mlb\nTerminal=false\nCategories=Utility;Monitor;\n'
        "StartupWMClass=mlb\n")
    path = os.path.join(app_dir, "mlb.desktop")
    try:
        with open(path, encoding="utf-8") as f:
            if f.read() == desktop:
                return
    except OSError:
        pass
    try:
        import shutil
        os.makedirs(icon_dir, exist_ok=True)
        os.makedirs(app_dir, exist_ok=True)
        shutil.copyfile(os.path.join(HERE, "mlb.png"), os.path.join(icon_dir, "mlb.png"))
        with open(path, "w", encoding="utf-8") as f:
            f.write(desktop)
        log.info(f"Added to the application menu: {path}")
    except OSError as e:
        log.warning(f"Could not add to the application menu: {e}")


def open_browser(url):
    """Default browser, started with a clean environment (the bundle's libraries can break it)."""
    if FROZEN and sys.platform.startswith("linux"):
        import subprocess
        try:
            subprocess.Popen(["xdg-open", url], env=child_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        except OSError:
            pass
    webbrowser.open(url)


# ---- collector in a thread ------------------------------------------------------

class DesktopCollector(mlb_collector.Collector):
    """Collector that gives up after LOST_S without any answer (automatic mode),
    so that the port can be searched again (adapter moved to another USB socket)."""

    def __init__(self, config, auto):
        super().__init__(config)
        self.auto = auto
        self.last_ok = time.time()

    def check(self, ok):
        if ok:
            self.last_ok = time.time()
        elif self.auto and not port_present(self.args.device):
            log.warning(f"{self.args.device} is gone (adapter unplugged): searching again")
            self.running = False
        elif self.auto and time.time() - self.last_ok > LOST_S:
            log.warning(f"No answer on {self.args.device} for {LOST_S} s: searching again")
            self.running = False

    def scan(self):
        super().scan()
        self.check(bool(self.packs))

    def live(self):
        values = super().live()
        self.check(bool(values))
        return values


class Runner:
    """Runs the collector in a thread: finds the port, reads, starts again after a settings change."""

    def __init__(self, settings, db_path):
        self.settings = settings
        self.db_path = db_path
        self.collector = None
        self.stopping = False
        self.wake = threading.Event()
        self.state = {"phase": "searching", "device": None, "tried": []}
        self.thread = threading.Thread(target=self.loop, name="collector", daemon=True)

    def start(self):
        self.thread.start()

    def loop(self):
        while not self.stopping:
            self.wake.clear()
            device = self.settings["device"]
            auto = device == "auto"
            if auto:
                self.state = {"phase": "searching", "device": None, "tried": self.state.get("tried", [])}
                device, tried = detect()
                if not device:
                    blocked = blocked_ports()
                    phase = "no_access" if blocked else "not_found"
                    self.state = {"phase": phase, "device": None, "tried": tried, "blocked": blocked}
                    self.wake.wait(RETRY_S)
                    continue
            blocked = blocked_ports([device])
            if blocked:  # chosen port that this account cannot open
                self.state = {"phase": "no_access", "device": device, "tried": [device], "blocked": blocked}
                self.wake.wait(RETRY_S)
                continue
            self.state = {"phase": "running", "device": device, "tried": []}
            config = mlb_collector.Config(device=device, db=self.db_path, interval=int(self.settings["interval"]),
                                          retention_days=int(self.settings["retention_days"]))
            try:
                self.collector = DesktopCollector(config, auto)
                self.collector.run()
            except Exception:
                log.exception("Collector failed")
                self.wake.wait(RETRY_S)
            finally:
                if self.collector:
                    self.collector.db.close()
                self.collector = None

    def restart(self):
        """Read the settings again (port, period): stop the current collector, the loop starts a new one."""
        c = self.collector
        if c:
            c.stop()
        self.wake.set()

    def stop(self):
        self.stopping = True
        self.restart()
        self.thread.join(timeout=10)


# ---- web server -----------------------------------------------------------------

class ThreadingServer(socketserver.ThreadingMixIn, WSGIServer):
    daemon_threads = True
    allow_reuse_address = sys.platform != "win32"  # on Windows it would let two programs share the port


class QuietHandler(WSGIRequestHandler):
    def log_message(self, fmt, *args):
        log.debug("web: " + fmt % args)


def start_web(db_path):
    """Serve the pages on 127.0.0.1, PREFERRED_PORT if free, else any free port. Returns (server, url)."""
    web.DB = db_path
    web.DESKTOP = "window"
    app = bottle.default_app()
    for port in (PREFERRED_PORT, 0):
        try:
            server = make_server("127.0.0.1", port, app, server_class=ThreadingServer, handler_class=QuietHandler)
            break
        except OSError:
            continue
    url = f"http://127.0.0.1:{server.server_port}/"
    threading.Thread(target=server.serve_forever, name="web", daemon=True).start()
    log.info(f"Pages on {url}")
    return server, url


class App:
    """What the extra routes need: settings, collector, window."""
    settings = None
    runner = None
    folder = None
    window = None
    browser_mode = False
    quit = threading.Event()
    stop_reason = "window closed"  # written in the log at the end
    last_seen = None  # browser mode: time of the last request from a page
    access = None  # result of the last "give access" button: (ok, message)


def same_origin():
    """Refuse a form posted by another web site (the pages are on 127.0.0.1, any site could try)."""
    origin = request.headers.get("Origin") or request.headers.get("Referer") or ""
    host = request.headers.get("Host", "")
    if origin and origin.split("://", 1)[-1].split("/", 1)[0] != host:
        abort(403, "Forbidden")


@route("/settings")
def settings_page():
    with web.db() as conn:
        st = web.status(conn)
        return web.render("settings", conn, active="settings", st=st, state=App.runner.state,
                          settings=App.settings.values, ports=list_serial_ports(), folder=App.folder,
                          version=mlb.__version__, browser_mode=App.browser_mode,
                          saved=request.query.get("saved"), retry_s=RETRY_S, idle_min=IDLE_S // 60,
                          log_path=os.path.join(App.folder, "mlb.log"), access=App.access,
                          relogin=any(in_group_not_active(g) for _, g in App.runner.state.get("blocked") or []))


@route("/settings", method="POST")
def settings_save():
    same_origin()
    f = request.forms
    device = f.get("device") or "auto"
    try:
        retention = min(max(int(f.get("retention_days", DEFAULTS["retention_days"])), 1), 3650)
        interval = min(max(int(f.get("interval", DEFAULTS["interval"])), 10), 3600)
    except ValueError:
        abort(400, "Bad value")
    App.settings.save(device=device, retention_days=retention, interval=interval)
    App.runner.restart()  # the collector starts again with the new settings
    redirect("/settings?saved=1")


@route("/settings/search", method="POST")
def settings_search():
    same_origin()
    App.runner.restart()
    time.sleep(0.5)
    redirect("/settings")


@route("/settings/access", method="POST")
def settings_access():
    """Linux: add this account to the group of the serial port (dialout), with the system's password prompt."""
    same_origin()
    blocked = App.runner.state.get("blocked") or blocked_ports()
    group = blocked[0][1] if blocked else "dialout"
    App.access = grant_access(group)
    redirect("/settings")


@route("/quit", method="POST")
def quit_app():
    same_origin()
    App.stop_reason = "Quit button"
    App.quit.set()
    text = web.mlb_i18n.make_t(web.page_lang())("mlb is stopped. You can close this page.")
    return f'<!doctype html><meta charset="utf-8"><title>{TITLE}</title><p style="font:16px sans-serif;margin:40px">{text}</p>'


@bottle.hook("before_request")
def page_seen():
    App.last_seen = time.time()


@route("/_alive", method="POST")
def alive():
    """Sent every 20 s by the pages in browser mode (see base.tpl)."""
    return "ok"


@route("/settings/log")
def show_log():
    """Last lines of mlb.log, newest at the end."""
    try:
        with open(os.path.join(App.folder, "mlb.log"), encoding="utf-8", errors="replace") as f:
            lines = f.readlines()[-400:]
    except OSError as e:
        lines = [str(e)]
    bottle.response.content_type = "text/plain; charset=utf-8"
    return "".join(lines)


@route("/_raise", method="POST")
def raise_window():
    """A second copy was started: bring the window to the front."""
    if App.window:
        try:
            App.window.restore()
            App.window.show()
            App.window.on_top = True
            App.window.on_top = False
        except Exception:
            log.debug("raise failed", exc_info=True)
        return "window"
    return "browser"


# ---- start ----------------------------------------------------------------------

def setup_logging(folder, level):
    handlers = [logging.handlers.RotatingFileHandler(os.path.join(folder, "mlb.log"), maxBytes=1_000_000,
                                                     backupCount=3, encoding="utf-8")]
    if sys.stderr is not None:  # no console in the Windows program
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=level.upper(), handlers=handlers,
                        format="%(asctime)s %(levelname)-7s %(threadName)s %(module)s:%(lineno)d %(message)s")


def show_running(lock):
    """Another copy runs: bring its window up, or open its page in the browser."""
    url = lock.running_url()
    if not url:
        return
    try:
        req = urllib.request.Request(url + "_raise", data=b"", method="POST")
        with urllib.request.urlopen(req, timeout=3) as r:
            if r.read() == b"window":
                return
    except OSError:
        pass
    open_browser(url)


def open_window(url, folder):
    """Native window; returns False when pywebview is missing or cannot start."""
    try:
        import webview
    except ImportError:
        log.info("pywebview not installed: using the browser")
        return False
    try:
        App.window = webview.create_window(TITLE, url, width=1280, height=860, min_size=(760, 560))
        webview.start(private_mode=False, storage_path=os.path.join(folder, "webview"))
        return True
    except Exception:
        log.exception("Window failed: using the browser")
        App.window = None
        return False


def self_test():
    """Check the built program without a battery bank or a window (used by the GitHub Action)."""
    import tempfile
    ok = True
    if sys.platform == "win32":
        try:
            import webview  # noqa: F401  (the Windows program must have its window)
            log.info(f"self-test: pywebview {getattr(webview, '__version__', '?')}")
        except Exception as e:
            log.error(f"self-test: pywebview missing: {e}")
            ok = not FROZEN
    if FROZEN and sys.platform.startswith("linux") and not os.path.exists(os.path.join(HERE, "mlb.png")):
        log.error("self-test: mlb.png missing")
        ok = False
    with tempfile.TemporaryDirectory() as folder:
        db_path = os.path.join(folder, "mlb.db")
        mlb_db.connect(db_path).close()
        App.folder, App.settings = folder, Settings(folder)
        App.runner = Runner(App.settings, db_path)
        App.runner.start()
        server, url = start_web(db_path)
        time.sleep(1)
        for page in ("", "settings", "parameters", "history", "api/bank", "settings?lang=fr", "static/style.css"):
            try:
                with urllib.request.urlopen(url + page, timeout=10) as r:
                    good = r.status == 200
            except OSError as e:
                log.error(f"self-test: /{page}: {e}")
                good = False
            log.info(f"self-test: /{page} {'OK' if good else 'FAILED'}")
            ok &= good
        App.runner.stop()
        server.shutdown()
        server.server_close()
        logging.shutdown()
    return 0 if ok else 1


def wait_in_browser_mode():
    """Browser mode: run until Quit, or until no page has been open for IDLE_S (closing the browser stops mlb,
    like closing the window does on Windows)."""
    start = time.time()
    App.stop_reason = "Quit button"
    while not App.quit.wait(5):
        now = time.time()
        if App.last_seen is None:
            if now - start > NO_PAGE_S:
                App.stop_reason = f"no page opened in {NO_PAGE_S} s"
                return
        elif now - App.last_seen > IDLE_S:
            App.stop_reason = f"no page open for {IDLE_S} s"
            return


def main(argv=None):
    ap = argparse.ArgumentParser(description="mlb bureau: battery bank monitoring on this computer")
    ap.add_argument("--browser", action="store_true", help="use the default browser instead of a window")
    ap.add_argument("--data-dir", default=None, help="data folder (default: %%LOCALAPPDATA%%\\mlb or ~/.local/share/mlb)")
    ap.add_argument("--log-level", default="INFO")
    ap.add_argument("--self-test", action="store_true", help="check the program without a window, then stop")
    a = ap.parse_args(argv)

    folder = a.data_dir or data_dir()
    os.makedirs(folder, exist_ok=True)
    setup_logging(folder, a.log_level)
    if a.self_test:
        return self_test()

    lock = InstanceLock(folder)
    if not lock.acquire():
        log.info("mlb is already running")
        show_running(lock)
        return 0

    db_path = os.path.join(folder, "mlb.db")
    mlb_db.connect(db_path).close()  # create the database so the pages work before the first reading
    App.folder = folder
    App.settings = Settings(folder)
    App.runner = Runner(App.settings, db_path)
    log.info(f"=== mlb bureau {mlb.__version__} started (data in {folder}, process {os.getpid()})")
    integrate_appimage()
    server, url = start_web(db_path)
    lock.publish(url)
    App.runner.start()
    if hasattr(signal, "SIGTERM"):
        def on_sigterm(*_):  # kill, logout: stop cleanly
            App.stop_reason = "SIGTERM (kill or logout)"
            App.quit.set()
        signal.signal(signal.SIGTERM, on_sigterm)
    try:
        if a.browser or not open_window(url, folder):
            App.browser_mode = True
            web.DESKTOP = "browser"  # Quit button and "page open" signal in the pages
            open_browser(url)
            wait_in_browser_mode()
    except KeyboardInterrupt:
        App.stop_reason = "Ctrl+C"
    finally:
        log.info(f"Stopping: {App.stop_reason}")
        App.runner.stop()
        server.shutdown()
        server.server_close()
        lock.release()
        log.info(f"=== mlb bureau {mlb.__version__} stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
