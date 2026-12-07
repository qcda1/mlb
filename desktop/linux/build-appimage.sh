#!/bin/sh
# Packs dist/mlb (made by PyInstaller) into dist/mlb-x86_64.AppImage.
# Usage, from the root of the clone, on Linux x86_64:
#   pyinstaller desktop/pyinstaller.spec --noconfirm --distpath dist --workpath build
#   desktop/linux/build-appimage.sh path/to/appimagetool
# appimagetool: https://github.com/AppImage/appimagetool/releases (the GitHub Action downloads it).
# Built on an old distribution (Ubuntu 22.04 in the GitHub Action), the AppImage runs on newer ones.
set -eu
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
DIST="$ROOT/dist"
APPDIR="$ROOT/build/mlb.AppDir"
TOOL=${1:?usage: build-appimage.sh path/to/appimagetool}

[ -x "$DIST/mlb/mlb" ] || { echo "dist/mlb/mlb missing: run PyInstaller first" >&2; exit 1; }

rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib"
cp -a "$DIST/mlb" "$APPDIR/usr/lib/mlb"
cp "$ROOT/desktop/linux/mlb.png" "$APPDIR/mlb.png"
cp "$ROOT/desktop/linux/mlb.desktop" "$APPDIR/mlb.desktop"
cat > "$APPDIR/AppRun" <<'RUN'
#!/bin/sh
HERE=$(dirname "$(readlink -f "$0")")
exec "$HERE/usr/lib/mlb/mlb" "$@"
RUN
chmod +x "$APPDIR/AppRun"

# The Action has no FUSE: appimagetool runs from its extracted copy
APPIMAGE_EXTRACT_AND_RUN=1 ARCH=x86_64 "$TOOL" --no-appstream "$APPDIR" "$DIST/mlb-x86_64.AppImage"
ls -l "$DIST/mlb-x86_64.AppImage"
