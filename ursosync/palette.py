"""VS Code "Dark+" colors shared by every front end (no GUI imports here)."""

BG = "#1e1e1e"          # editor background
SIDEBAR = "#252526"
ACTIVITY = "#333333"    # activity bar
TAB_INACTIVE = "#2d2d2d"
BORDER = "#3c3c3c"
INPUT = "#3c3c3c"
FG = "#cccccc"
FG_DIM = "#858585"
FG_BRIGHT = "#ffffff"
ACCENT = "#007acc"      # status bar, focus ring
BTN = "#0e639c"         # primary button
BTN_HOVER = "#1177bb"
BTN2 = "#3a3d41"        # secondary button
BTN2_HOVER = "#45494e"
SELECT = "#264f78"
HEADING = "#9cdcfe"
LINK = "#3794ff"

LOG_FG = "#d4d4d4"
LOG_ERR = "#f48771"
LOG_OK = "#89d185"
LOG_HEAD = "#569cd6"
LOG_WARN = "#cca700"


def log_tag(line: str) -> str:
    """Which color class a log line belongs to: err / ok / head / warn / dim / ''."""
    s = line.lstrip()
    if s.startswith("ERROR") or "WITH PROBLEMS" in s:
        return "err"
    if s.startswith("OK") or s.endswith("finished OK ==="):
        return "ok"
    if s.startswith("===") or s.startswith("---"):
        return "head"
    if s.startswith("deleting") or s.startswith("Stopped") or s.startswith("WARNING") or "CONFLICT" in s:
        return "warn"
    if s.startswith("$ "):
        return "dim"
    return ""
