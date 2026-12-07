# PyInstaller recipe of mlb bureau: one folder dist/mlb/ with mlb.exe (Windows) or mlb (Linux).
# Linux: desktop/linux/build-appimage.sh then packs the folder into mlb-x86_64.AppImage.
# Build: pyinstaller desktop/pyinstaller.spec --noconfirm     (from the root of the clone)
# The folder is then packed by desktop/windows/installer.iss (Inno Setup) into mlb-setup.exe.
import os
import sys

from PyInstaller.utils.hooks import collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
DESKTOP = SPECPATH

a = Analysis(
    [os.path.join(DESKTOP, "mlb_desktop.py")],
    pathex=[ROOT],
    datas=[
        (os.path.join(ROOT, "mlb", "views"), os.path.join("mlb", "views")),
        (os.path.join(ROOT, "mlb", "static"), os.path.join("mlb", "static")),
        (os.path.join(DESKTOP, "views"), "views"),
        (os.path.join(DESKTOP, "linux", "mlb.png"), "."),  # icon for the Linux application menu
    ],
    # Windows: pywebview window (Edge WebView2). Linux: default browser (GTK/Qt cannot travel in the bundle).
    hiddenimports=collect_submodules("serial") + (["webview"] if sys.platform == "win32" else []),
    excludes=["tkinter", "unittest", "pydoc_data"] + ([] if sys.platform == "win32" else ["webview"]),
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="mlb",
    icon=os.path.join(DESKTOP, "mlb.ico"),
    console=False,          # no black window behind the program
    upx=False,              # UPX-packed programs are more often flagged by antivirus software
)
coll = COLLECT(exe, a.binaries, a.datas, name="mlb", upx=False)
