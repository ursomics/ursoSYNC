#!/usr/bin/env bash
# Signs dist/ursoSYNC.app (Developer ID + hardened runtime), makes the .dmg, notarizes and staples it.
# Usage:  packaging/macos/sign_and_dmg.sh <label>          label = AppleSilicon or Intel
# Reads from the environment (GitHub secrets, or export them on your Mac):
#   MAC_IDENTITY        optional; default = first "Developer ID Application" certificate in the keychain
#   APPLE_ID, APPLE_TEAM_ID, APPLE_APP_PASSWORD   for notarization (skipped when missing)
# With no certificate in the keychain it falls back to an ad-hoc signature (the .dmg then needs right-click > Open).
set -euo pipefail
cd "$(dirname "$0")/../.."
LABEL="${1:?usage: sign_and_dmg.sh <AppleSilicon|Intel>}"
APP="dist/ursoSYNC.app"
VERSION=$(python -c "from ursosync import __version__ as v; print(v)")
DMG="ursoSYNC-${VERSION}-macOS-${LABEL}.dmg"
ENT="packaging/macos/entitlements.plist"
test -d "$APP"

IDENTITY="${MAC_IDENTITY:-$(security find-identity -v -p codesigning 2>/dev/null | sed -n 's/.*"\(Developer ID Application: [^"]*\)".*/\1/p' | head -1)}"
csign(){ for t in 1 2 3 4 5 6; do codesign --force --timestamp "$@" && return 0; echo "codesign retry $t"; sleep $((t * 5)); done; return 1; }

if [ -n "$IDENTITY" ]; then
  echo "Signing as: $IDENTITY"
  # every Mach-O file inside first, then the bundle itself
  find "$APP/Contents" -type f \( -name '*.so' -o -name '*.dylib' -o -perm -u+x \) -print0 |
    while IFS= read -r -d '' f; do
      if file -b "$f" | grep -q 'Mach-O'; then csign --options runtime --entitlements "$ENT" --sign "$IDENTITY" "$f" >/dev/null; fi
    done
  find "$APP/Contents" -depth -type d -name '*.framework' -print0 |
    while IFS= read -r -d '' f; do codesign --force --timestamp --options runtime --sign "$IDENTITY" "$f" >/dev/null 2>&1 || true; done
  csign --options runtime --entitlements "$ENT" --sign "$IDENTITY" "$APP"
  codesign --verify --deep --strict --verbose=1 "$APP"
else
  echo "No Developer ID certificate: using an ad-hoc signature (not notarized)."
  codesign --force --deep --sign - "$APP"
fi

rm -rf dmg "$DMG"
# Installer window: logo, app icon, an arrow and the Applications folder on one page (packaging/macos/dmg_settings.py).
HERE="packaging/macos"
if python -m pip install -q "dmgbuild>=1.6" && python -m dmgbuild -s "$HERE/dmg_settings.py" -D app="$APP" -D here="$HERE" "ursoSYNC ${VERSION}" "$DMG"; then
  echo "Styled installer window made with dmgbuild"
else
  echo "dmgbuild failed: making a plain dmg instead"
  rm -rf dmg "$DMG"; mkdir dmg
  cp -R "$APP" dmg/
  ln -s /Applications dmg/Applications
  hdiutil create -volname "ursoSYNC ${VERSION}" -srcfolder dmg -ov -format UDZO "$DMG" >/dev/null
fi
[ -n "$IDENTITY" ] && csign --sign "$IDENTITY" "$DMG"

if [ -n "$IDENTITY" ] && [ -n "${APPLE_ID:-}" ] && [ -n "${APPLE_TEAM_ID:-}" ] && [ -n "${APPLE_APP_PASSWORD:-}" ]; then
  echo "Notarizing (Apple usually takes 2-15 minutes)…"
  xcrun notarytool submit "$DMG" --apple-id "$APPLE_ID" --team-id "$APPLE_TEAM_ID" --password "$APPLE_APP_PASSWORD" --wait
  xcrun stapler staple "$DMG"
  spctl -a -t open --context context:primary-signature -v "$DMG" || true
else
  echo "Notarization skipped (no Apple ID secrets)."
fi
echo "Made $DMG"
