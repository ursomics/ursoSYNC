"""Entry point used by PyInstaller (the installers). Same as `python -m ursosync`."""
from ursosync.__main__ import main

raise SystemExit(main())
