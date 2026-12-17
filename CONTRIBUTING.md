# Contributing to ursoSYNC

Thank you for helping. Code is MIT-licensed; the logo and artwork are not (see docs/branding/README.md).

1. Fork the repository and make a branch.
2. Install: `pip install -e ".[dev]"` (or `pip install PySide6 pytest` and `pip install -e .`).
3. Run the tests: `QT_QPA_PLATFORM=offscreen python -m pytest -q`.
4. Keep all logic in `controller.py`, `core.py`, `engine.py` and `osdep.py`; `gui_qt.py` and `webui/index.html` only show and collect.
   A change that affects both the window and the web page should be made in both.
5. Do not edit anything in `ursosync/assets/brand`, and never commit keys, passwords or personal paths.
6. Open a pull request with a short description and, for visible changes, a screenshot.
