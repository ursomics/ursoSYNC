#!/usr/bin/env bash
# Makes the Linux downloads from the PyInstaller folder dist/ursoSYNC:
#   ursoSYNC-<version>-linux-<arch>.tar.gz   (portable; contains install.sh)
#   ursoSYNC-<version>-linux-<arch>.deb      (Debian / Ubuntu / Mint)
# Usage: packaging/linux/build_linux.sh <version>      (run from the repository folder)
set -euo pipefail
VERSION="${1:?usage: build_linux.sh <version>}"
ARCH_RAW="$(uname -m)"
case "$ARCH_RAW" in x86_64) DEB_ARCH=amd64 ;; aarch64) DEB_ARCH=arm64 ;; *) DEB_ARCH="$ARCH_RAW" ;; esac
OUT=dist-installers
mkdir -p "$OUT"
test -x dist/ursoSYNC/ursoSYNC

DESKTOP='[Desktop Entry]
Type=Application
Name=ursoSYNC
Comment=Back up and sync folders between computers and drives
Exec=ursosync
Icon=ursosync
Terminal=false
Categories=Utility;System;Archiving;
StartupWMClass=ursoSYNC'

# ---- portable tar.gz (with a small installer for the current user)
T=$(mktemp -d)
cp -R dist/ursoSYNC "$T/ursoSYNC"
cp packaging/icons/ursosync.png "$T/ursoSYNC/ursosync.png"
cat > "$T/ursoSYNC/install.sh" <<'INS'
#!/usr/bin/env bash
# Installs ursoSYNC for the current user (no password needed). Remove it with:  rm -rf ~/.local/opt/ursoSYNC ~/.local/bin/ursosync ~/.local/share/applications/ursosync.desktop
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p ~/.local/opt ~/.local/bin ~/.local/share/applications ~/.local/share/icons/hicolor/512x512/apps
rm -rf ~/.local/opt/ursoSYNC && cp -R "$HERE" ~/.local/opt/ursoSYNC
ln -sf ~/.local/opt/ursoSYNC/ursoSYNC ~/.local/bin/ursosync
python3 - <<'PY' 2>/dev/null || true
from PIL import Image
PY
cp "$HERE/ursosync.png" ~/.local/share/icons/hicolor/512x512/apps/ursosync.png
cat > ~/.local/share/applications/ursosync.desktop <<DESK
[Desktop Entry]
Type=Application
Name=ursoSYNC
Comment=Back up and sync folders between computers and drives
Exec=$HOME/.local/opt/ursoSYNC/ursoSYNC
Icon=$HOME/.local/share/icons/hicolor/512x512/apps/ursosync.png
Terminal=false
Categories=Utility;System;Archiving;
DESK
echo "Installed. Find ursoSYNC in your applications menu, or run: ursosync"
INS
chmod +x "$T/ursoSYNC/install.sh"
tar -C "$T" -czf "$OUT/ursoSYNC-${VERSION}-linux-${ARCH_RAW}.tar.gz" ursoSYNC
rm -rf "$T"

# ---- .deb
D=$(mktemp -d)
mkdir -p "$D/DEBIAN" "$D/opt" "$D/usr/bin" "$D/usr/share/applications" "$D/usr/share/icons/hicolor/512x512/apps"
cp -R dist/ursoSYNC "$D/opt/ursoSYNC"
ln -s /opt/ursoSYNC/ursoSYNC "$D/usr/bin/ursosync"
cp packaging/icons/ursosync.png "$D/usr/share/icons/hicolor/512x512/apps/ursosync.png"
printf '%s\n' "$DESKTOP" > "$D/usr/share/applications/ursosync.desktop"
SIZE=$(du -sk "$D/opt" | cut -f1)
cat > "$D/DEBIAN/control" <<CTL
Package: ursosync
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: ${DEB_ARCH}
Installed-Size: ${SIZE}
Maintainer: Ursus (@ursomics) <noreply@ursomics.invalid>
Depends: libc6, libgl1, libxkbcommon-x11-0, libxcb-cursor0
Recommends: rsync, openssh-client
Description: Back up and sync folders between computers and drives
 ursoSYNC copies a folder to another computer over SSH and/or to an external drive
 (one-way backup or two-way sync), with a desktop window and a web page version.
CTL
dpkg-deb --build --root-owner-group "$D" "$OUT/ursoSYNC-${VERSION}-linux-${DEB_ARCH}.deb" >/dev/null
rm -rf "$D"
ls -la "$OUT"
