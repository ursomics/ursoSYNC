# dmgbuild settings for the ursoSYNC installer window (used by sign_and_dmg.sh).
#   dmgbuild -s packaging/macos/dmg_settings.py -D app=dist/ursoSYNC.app -D here=packaging/macos "ursoSYNC 0.5.0" ursoSYNC.dmg
# One window: the logo and name on top, then the app icon (left), an arrow, and the Applications folder (right).
# The picture is dmg-background.png (dmg-background@2x.png on Retina screens); the brand mark in it is brand artwork
# and is NOT under the MIT license.
import os.path

app = defines.get("app", "dist/ursoSYNC.app")  # noqa: F821  (dmgbuild provides `defines`)
here = defines.get("here", "packaging/macos")  # noqa: F821
appname = os.path.basename(app)

format = "UDZO"
filesystem = "HFS+"
size = None
files = [app]
symlinks = {"Applications": "/Applications"}
hide_extensions = [appname]
icon_locations = {appname: (170, 196), "Applications": (490, 196)}

_icns = os.path.join(here, "ursoSYNC.icns")
if os.path.exists(_icns):
    icon = _icns

background = defines.get("background", os.path.join(here, "dmg-background.png"))  # noqa: F821
window_rect = ((200, 160), (660, 388))  # 360 px picture + the title bar
default_view = "icon-view"
show_status_bar = False
show_tab_view = False
show_toolbar = False
show_pathbar = False
show_sidebar = False
icon_size = 100
text_size = 13
arrange_by = None
