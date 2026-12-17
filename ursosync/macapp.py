"""macOS only: build ~/Applications/ursoSYNC.app, a tiny native launcher that runs this Python inside its own process.

Why: a plain ``python3 -m ursosync`` shows "python3.14" under its Dock icon. Started through this launcher, the Dock and
the menu bar show "ursoSYNC" with the ursoSYNC icon (a shell script that runs python would still show "python3").
Needs the Xcode command line tools (``xcode-select --install``) once, for the C compiler. Not used by the installed
.app/.dmg (those already have their own name and icon) and not used on Linux or Windows.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

from . import __version__, brand

APP_REV = "1"  # bump when the launcher program changes, so an older app is rebuilt

LAUNCHER_C = r'''
#include <Python.h>
#include <stdlib.h>
#include <string.h>
/* Runs `python -m ursosync` in this process. Any other arguments are passed to Python unchanged. */
int main(int argc, char **argv) {
    setenv("PYTHONHOME", PREFIX, 1);
    setenv("PYTHONEXECUTABLE", PYEXE, 1);   /* sys.executable stays the real python, for subprocesses */
    setenv("PYTHONPATH", PYPATH, 1);        /* the folder that holds the ursosync package */
    setenv("URSOSYNC_IN_APP", "1", 1);      /* inside the app, start the window here instead of opening the app again */
    int user_args = argc > 1 && strncmp(argv[1], "-psn", 4) != 0;
    if (user_args) return Py_BytesMain(argc, argv);
    char *args[] = {argv[0], "-m", "ursosync", NULL};
    return Py_BytesMain(3, args);
}
'''

PLIST = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>ursoSYNC</string>
  <key>CFBundleDisplayName</key><string>ursoSYNC</string>
  <key>CFBundleIdentifier</key><string>com.ursosoft.ursosync.launcher</string>
  <key>CFBundleExecutable</key><string>ursoSYNC</string>
  <key>CFBundleIconFile</key><string>ursoSYNC</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>{version}</string>
  <key>CFBundleVersion</key><string>{version}</string>
  <key>LSMinimumSystemVersion</key><string>11.0</string>
  <key>NSHighResolutionCapable</key><true/>
</dict></plist>
"""


def app_path() -> Path:
    return Path.home() / "Applications" / "ursoSYNC.app"


def source_dir() -> str:
    """The folder that contains the ``ursosync`` package (what PYTHONPATH must point at)."""
    return str(Path(__file__).resolve().parent.parent)


def _stamp() -> str:
    return "|".join([APP_REV, __version__, sys.prefix, source_dir()])


def _icns(png: Path, out: Path) -> None:
    with tempfile.TemporaryDirectory() as td:
        iconset = Path(td) / "ursoSYNC.iconset"
        iconset.mkdir()
        for s in (16, 32, 128, 256, 512):
            for k, suffix in ((1, ""), (2, "@2x")):
                subprocess.run(["sips", "-z", str(s * k), str(s * k), str(png), "--out",
                                str(iconset / f"icon_{s}x{s}{suffix}.png")], check=True, capture_output=True)
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(out)], check=True)


def make_app() -> Path:
    if sys.platform != "darwin":
        raise RuntimeError("The launcher app is for macOS only.")
    cc = shutil.which("clang") or shutil.which("cc")
    if not cc:
        raise RuntimeError("No C compiler found. Install the Xcode command line tools: xcode-select --install")
    app = app_path()
    macos, res = app / "Contents" / "MacOS", app / "Contents" / "Resources"
    macos.mkdir(parents=True, exist_ok=True)
    res.mkdir(parents=True, exist_ok=True)
    (app / "Contents" / "Info.plist").write_text(PLIST.format(version=__version__), encoding="utf-8")
    _icns(Path(brand.mark(big=True)), res / "ursoSYNC.icns")
    base = sys.base_prefix
    libdir = sysconfig.get_config_var("LIBDIR") or str(Path(base) / "lib")
    ver = f"{sys.version_info.major}.{sys.version_info.minor}"
    pypath = os.pathsep.join(dict.fromkeys([source_dir(), sysconfig.get_paths()["purelib"],
                                            sysconfig.get_paths()["platlib"]]))
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "launcher.c"
        src.write_text(LAUNCHER_C, encoding="utf-8")
        subprocess.run([cc, "-O2", str(src), "-o", str(macos / "ursoSYNC"),
                        f"-I{sysconfig.get_paths()['include']}", f"-L{libdir}", f"-lpython{ver}",
                        f"-Wl,-rpath,{libdir}", f'-DPREFIX="{base}"', f'-DPYEXE="{sys.executable}"',
                        f'-DPYPATH="{pypath}"'], check=True, capture_output=True)
    (res / "launcher_stamp").write_text(_stamp(), encoding="utf-8")
    subprocess.run(["touch", str(app)])  # Finder and the Dock pick up the new icon
    return app


def open_in_app(args=()) -> bool:
    """Start the window through ursoSYNC.app (building or updating it first). False = run in this process instead."""
    if sys.platform != "darwin" or getattr(sys, "frozen", False):
        return False
    if os.environ.get("URSOSYNC_IN_APP") or os.environ.get("URSOSYNC_NO_APP"):
        return False
    app = app_path()
    stamp = app / "Contents" / "Resources" / "launcher_stamp"
    try:
        if not stamp.exists() or stamp.read_text(encoding="utf-8").strip() != _stamp():
            print("Building ~/Applications/ursoSYNC.app (one time) …")
            make_app()
        subprocess.run(["open", str(app), *(["--args", *args] if args else [])], check=True)
        return True
    except Exception as exc:  # noqa: BLE001  no compiler, sandbox, ...: run here instead
        print(f"Could not start ursoSYNC.app ({exc}); starting here instead.")
        return False
