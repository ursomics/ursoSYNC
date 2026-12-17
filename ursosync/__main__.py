"""Entry point.

    python3 -m ursosync              open the window
    python3 -m ursosync --web        the same app as a web page (http://127.0.0.1:8765)
    python3 -m ursosync --run        run the saved backup now (used by the schedule)
    python3 -m ursosync --run --dry-run
"""

import argparse
import sys
from datetime import datetime

from . import __version__, core


def _headless(dry_run: bool) -> int:
    cfg = core.Config.load()
    path = core.log_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    def log(line: str) -> None:
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"{stamp}  {line}\n")
        print(line)

    return 0 if core.run_backup(cfg, log, dry_run=dry_run) else 1


def _gui() -> int:
    """Open the desktop window (PySide6)."""
    from . import macapp
    if macapp.open_in_app():  # macOS: through ursoSYNC.app, so the Dock says "ursoSYNC", not "python3"
        return 0
    try:
        from . import gui_qt
    except ModuleNotFoundError as exc:
        print(f"Could not start the window: {exc}\nRun: pip install PySide6", file=sys.stderr)
        return 1
    gui_qt.main()
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="ursosync", description="One-way folder backup with a simple window.")
    p.add_argument("--run", action="store_true", help="run the saved backup without opening the window")
    p.add_argument("--dry-run", action="store_true", help="with --run: preview only, copy nothing")
    p.add_argument("--web", action="store_true", help="open the web page version in your browser instead of the window")
    p.add_argument("--host", default="127.0.0.1", help="with --web: address to listen on (default 127.0.0.1 = this computer only)")
    p.add_argument("--port", type=int, default=8765, help="with --web: port (default 8765)")
    p.add_argument("--no-browser", action="store_true", help="with --web: do not open the browser automatically")
    p.add_argument("--version", action="version", version=f"ursoSYNC {__version__}")
    args = p.parse_args(argv)
    if args.run:
        return _headless(args.dry_run)
    if args.web:
        from . import web
        return web.serve(args.host, args.port, open_browser=not args.no_browser)
    return _gui()


if __name__ == "__main__":
    sys.exit(main())
