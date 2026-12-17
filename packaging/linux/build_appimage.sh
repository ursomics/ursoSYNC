#!/usr/bin/env bash
# Makes ursoSYNC-<version>-linux-<arch>.AppImage from the PyInstaller folder dist/ursoSYNC.
# An AppImage is one file: download it, make it executable (chmod +x) and run it. No install needed.
# Usage: packaging/linux/build_appimage.sh <version>      (run from the repository folder)
set -euo pipefail
VERSION="${1:?usage: build_appimage.sh <version>}"
ARCH="$(uname -m)"
OUT=dist-installers
mkdir -p "$OUT"
test -x dist/ursoSYNC/ursoSYNC

A=$(mktemp -d)/ursoSYNC.AppDir
mkdir -p "$A/usr/lib"
cp -R dist/ursoSYNC "$A/usr/lib/ursoSYNC"
cp packaging/icons/ursosync.png "$A/ursosync.png"
ln -s ursosync.png "$A/.DirIcon"

cat > "$A/ursosync.desktop" <<'DESK'
[Desktop Entry]
Type=Application
Name=ursoSYNC
Comment=Back up and sync folders between computers and drives
Exec=ursoSYNC
Icon=ursosync
Terminal=false
Categories=Utility;System;Archiving;
StartupWMClass=ursoSYNC
DESK

cat > "$A/AppRun" <<'RUN'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/lib/ursoSYNC/ursoSYNC" "$@"
RUN
chmod +x "$A/AppRun"

TOOL="$(mktemp -d)/appimagetool"
curl -fsSL -o "$TOOL" "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${ARCH}.AppImage"
chmod +x "$TOOL"
# --appimage-extract-and-run: works on machines without FUSE (such as the GitHub build machines)
ARCH="$ARCH" "$TOOL" --appimage-extract-and-run --no-appstream "$A" "$OUT/ursoSYNC-${VERSION}-linux-${ARCH}.AppImage"
ls -la "$OUT"
