"""Ask Claude: let Claude Code (the ``claude`` command-line tool) change ursoSYNC itself.

You type a request ("make the sidebar wider", "add a dark red theme"). ursoSYNC

1. checks that it is running from its editable source folder and that Claude Code is installed,
2. saves a snapshot of the code so the change can be undone,
3. runs ``claude -p`` in that folder (it uses the login you already have for Claude Code),
   allowed to read and edit files only - no shell commands,
4. streams what Claude says and which files it touches, then
5. checks that every Python file still compiles, and offers to restart the app.

No GUI code here; both front ends use it through ``Controller``.
"""

from __future__ import annotations

import glob
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Callable, List, Optional, Set, Tuple

from . import core, osdep

Emit = Callable[[str, str], None]  # (kind, text); kind: text | tool | info | error | done

KEEP_SNAPSHOTS = 10
SNAPSHOT_DIRS = ("ursosync", "tests")
ALLOWED_TOOLS = "Read,Edit,Write,Glob,Grep"

SYSTEM_NOTE = (
    "You are modifying ursoSYNC, a small desktop backup/sync app (Python). The working directory is its "
    "source folder. Layout: ursosync/core.py and engine.py and osdep.py (logic, no GUI), controller.py "
    "(GUI-independent app logic: layout, command palette, terminal), palette.py (log colors), "
    "gui_qt.py (the PySide6 window: THEMES holds the Light/Dark colors, PAGE_IDS the pages), web.py and webui/index.html (the browser version), brand.py (brand images and colors), "
    "tests/ (pytest). Only edit files inside this folder. Keep the desktop window and the web page consistent when a change affects both. Do not alter files in assets/brand (they are protected brand artwork). "
    "Keep changes small and focused, keep existing tests meaningful (update a test only if the requested "
    "change makes it wrong), and do not touch the user's settings, keys or backup data. "
    "Finish with two or three plain sentences saying what you changed and that the app must be restarted "
    "to see it. The user is not a programmer: avoid jargon."
)


# --------------------------------------------------------------------------- locating things


def find_claude() -> Optional[str]:
    """Path of the Claude Code program, or None. URSOSYNC_CLAUDE overrides (used by tests)."""
    override = os.environ.get("URSOSYNC_CLAUDE")
    if override:
        return override if os.path.exists(override) else None
    found = shutil.which("claude")
    if found:
        return found
    home = Path.home()
    candidates = [home / ".claude" / "local" / "claude", home / ".claude" / "local" / "claude.exe",
                  home / ".local" / "bin" / "claude", Path("/usr/local/bin/claude"),
                  Path("/opt/homebrew/bin/claude")]
    appdata = os.environ.get("APPDATA")
    if appdata:
        candidates.append(Path(appdata) / "npm" / "claude.cmd")
    for c in candidates:
        if c.exists():
            return str(c)
    # the VS Code extension ships its own copy
    pattern = str(home / ".vscode" / "extensions" / "anthropic.claude-code-*" / "resources" / "native-binary" / "claude*")
    hits = sorted(glob.glob(pattern))
    return hits[-1] if hits else None


def app_dir() -> Path:
    """The folder that contains the ``ursosync`` package (the editable source)."""
    return osdep.project_root()


def check_ready() -> Tuple[bool, str]:
    """(ok, message) - can Ask Claude work right now?"""
    if getattr(sys, "frozen", False):
        return False, ("Ask Claude changes the program's source files, so it needs the source version "
                       "(run it with: python3 -m ursosync), not the packaged app.")
    root = app_dir()
    if not (root / "ursosync" / "__init__.py").exists() or "site-packages" in root.parts:
        return False, "Ask Claude needs the ursoSYNC source folder (git clone), not a pip-installed copy."
    if not os.access(root / "ursosync", os.W_OK):
        return False, f"The source folder is read-only: {root}"
    if not find_claude():
        return False, ("Claude Code was not found. Install it (https://claude.com/claude-code), run "
                       "'claude' once in a terminal to sign in, then try again.")
    return True, f"Ready. Claude Code will edit: {root}"


# --------------------------------------------------------------------------- snapshots (undo)


def snapshots_dir() -> Path:
    return core.config_dir() / "snapshots"


def list_snapshots() -> List[Path]:
    d = snapshots_dir()
    return sorted(p for p in d.iterdir() if p.is_dir()) if d.is_dir() else []


def make_snapshot() -> Path:
    root = app_dir()
    snap = snapshots_dir() / time.strftime("%Y%m%d-%H%M%S")
    n = 1
    while snap.exists():
        n += 1
        snap = snapshots_dir() / f"{time.strftime('%Y%m%d-%H%M%S')}-{n}"
    for name in SNAPSHOT_DIRS:
        src = root / name
        if src.is_dir():
            shutil.copytree(src, snap / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for old in list_snapshots()[:-KEEP_SNAPSHOTS]:
        shutil.rmtree(old, ignore_errors=True)
    return snap


def undo_last() -> Tuple[bool, str]:
    """Restore the code from before the most recent request, then discard that snapshot."""
    snaps = list_snapshots()
    if not snaps:
        return False, "Nothing to undo."
    snap = snaps[-1]
    root = app_dir()
    try:
        for name in SNAPSHOT_DIRS:
            saved = snap / name
            if saved.is_dir():
                target = root / name
                if target.exists():
                    shutil.rmtree(target)
                shutil.copytree(saved, target)
        shutil.rmtree(snap, ignore_errors=True)
    except OSError as exc:
        return False, f"Could not restore: {exc}"
    left = len(list_snapshots())
    return True, "Restored the code from before your last request. Restart the app to see it." + (
        f" ({left} earlier undo step(s) left.)" if left else "")


# --------------------------------------------------------------------------- talking to Claude Code


def build_command(claude: str, resume: bool = False) -> List[str]:
    """The prompt itself is sent on stdin (no quoting problems on any OS)."""
    cmd = [claude, "-p", "--output-format", "stream-json", "--verbose",
           "--permission-mode", "acceptEdits", "--allowedTools", ALLOWED_TOOLS,
           "--append-system-prompt", SYSTEM_NOTE]
    if resume:
        cmd.append("--continue")
    return cmd


def _describe_tool(name: str, args: dict) -> str:
    target = args.get("file_path") or args.get("path") or args.get("pattern") or ""
    base = os.path.basename(str(target)) if name in ("Read", "Edit", "Write") else str(target)
    verb = {"Read": "Reading", "Edit": "Editing", "Write": "Writing", "Glob": "Looking for files",
            "Grep": "Searching for"}.get(name, name)
    return f"{verb} {base}".strip()


def parse_stream_line(line: str) -> List[Tuple[str, str]]:
    """One line of ``--output-format stream-json`` -> [(kind, text)]. Unknown lines are shown as-is."""
    line = line.strip()
    if not line:
        return []
    try:
        obj = json.loads(line)
    except ValueError:
        return [("text", line)]
    if not isinstance(obj, dict):
        return [("text", line)]
    kind = obj.get("type")
    out: List[Tuple[str, str]] = []
    if kind == "assistant":
        content = (obj.get("message") or {}).get("content") or []
        if isinstance(content, str):
            content = [{"type": "text", "text": content}]
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text" and block.get("text", "").strip():
                out.append(("text", block["text"].strip()))
            elif block.get("type") == "tool_use":
                args = block.get("input") or {}
                out.append(("tool", _describe_tool(str(block.get("name", "")), args if isinstance(args, dict) else {})))
    elif kind == "result":
        if obj.get("is_error"):
            out.append(("error", str(obj.get("result") or "Claude Code reported an error.")))
        else:
            secs = obj.get("duration_ms")
            out.append(("done", f"Finished in {secs / 1000:.0f} s." if isinstance(secs, (int, float)) else "Finished."))
    return out


def edited_files(line: str) -> Set[str]:
    """Names of files an Edit/Write tool call in this stream line touches."""
    try:
        obj = json.loads(line)
    except ValueError:
        return set()
    names: Set[str] = set()
    if isinstance(obj, dict) and obj.get("type") == "assistant":
        for block in (obj.get("message") or {}).get("content") or []:
            if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") in ("Edit", "Write"):
                fp = (block.get("input") or {}).get("file_path")
                if fp:
                    names.add(os.path.relpath(fp, app_dir()) if os.path.isabs(fp) else str(fp))
    return names


def compile_errors() -> List[str]:
    """Python files in the source folder that no longer compile."""
    bad: List[str] = []
    for name in SNAPSHOT_DIRS:
        for f in sorted((app_dir() / name).rglob("*.py")):
            try:
                compile(f.read_bytes(), str(f), "exec")
            except (SyntaxError, ValueError) as exc:
                bad.append(f"{f.name}: {exc}")
    return bad


def run(prompt: str, emit: Emit, stop: Optional[threading.Event] = None, resume: bool = False,
        proc_holder: Optional[list] = None) -> bool:
    """Run one request. Returns True on success. ``emit(kind, text)`` receives progress."""
    prompt = prompt.strip()
    if not prompt:
        emit("error", "Type what you want changed first.")
        return False
    ok, msg = check_ready()
    if not ok:
        emit("error", msg)
        return False
    claude = find_claude()
    assert claude
    try:
        snap = make_snapshot()
    except OSError as exc:
        emit("error", f"Could not save a backup of the code first, so nothing was changed: {exc}")
        return False
    emit("info", f"Saved a restore point ({snap.name}). Asking Claude Code…")
    try:
        proc = subprocess.Popen(build_command(claude, resume), cwd=str(app_dir()), stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                encoding="utf-8", errors="replace")
    except OSError as exc:
        emit("error", f"Could not start Claude Code: {exc}")
        return False
    if proc_holder is not None:
        proc_holder[:] = [proc]
    assert proc.stdin and proc.stdout
    try:
        proc.stdin.write(prompt + "\n")
        proc.stdin.close()
    except OSError:
        pass
    changed: Set[str] = set()
    failed = False
    for raw in proc.stdout:
        if stop is not None and stop.is_set():
            proc.terminate()
            emit("info", "Stopped. Click 'Undo last change' if files were already changed.")
            failed = True
            break
        changed |= edited_files(raw)
        for kind, text in parse_stream_line(raw):
            if kind == "error":
                failed = True
            emit(kind, text)
    code = proc.wait()
    if code != 0 and not failed:
        emit("error", f"Claude Code stopped with exit code {code}. If it asked you to sign in, run "
                      "'claude' once in a terminal first.")
        failed = True
    if changed:
        emit("info", "Files changed: " + ", ".join(sorted(changed)))
    bad = compile_errors()
    if bad:
        for b in bad:
            emit("error", "Broken after the change: " + b)
        emit("error", "Click 'Undo last change' to go back to the working version.")
        return False
    if not failed and changed:
        emit("info", "Checked: all files still load. Click 'Restart app' to see the change.")
    elif not failed:
        emit("info", "No files were changed.")
    return not failed
