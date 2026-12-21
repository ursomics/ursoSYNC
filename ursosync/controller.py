"""GUI-independent application logic shared by the desktop window (gui_qt) and the web page (web).

A front end creates ``Controller(post)`` where ``post(kind, payload)`` hands an event
to the GUI thread. Events sent by the controller:

    "log"        str            one line of backup output
    "term"       str            one line of terminal output
    "term_clear" None           clear the terminal view
    "term_ready" str            command finished; payload is the new working directory
    "status"     str            short message for the status bar
    "hosts"      list[str]      computers found by Scan network
    "busy"       bool           a backup started (True) or ended (False)
    "done"       bool           a backup finished; payload = success
    "problems"   list[str]      current configuration problems
    "assist"     (str, str)     Ask Claude output: (kind, text), kind = text/tool/info/error/done
    "assist_busy" bool          Ask Claude started (True) or finished (False)
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import threading
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Callable, List, Optional

from . import assist, core

Post = Callable[[str, object], None]

VIEWS = ["backup", "targets", "schedule"]
PANEL_TABS = ["log", "terminal", "problems", "assist"]
EDITOR_TABS = ["welcome", "settings", "help"]


# --------------------------------------------------------------------------- layout memory


@dataclass
class Layout:
    sidebar_visible: bool = True
    panel_visible: bool = True
    sidebar_width: int = 300
    panel_height: int = 230
    active_view: str = "backup"
    panel_tab: str = "log"
    open_tabs: List[str] = field(default_factory=lambda: ["welcome"])
    active_tab: str = "welcome"
    width: int = 1180
    height: int = 780

    @classmethod
    def path(cls) -> Path:
        return core.config_dir() / "layout.json"

    @classmethod
    def load(cls) -> "Layout":
        try:
            data = json.loads(cls.path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        allowed = {f.name for f in fields(cls)}
        lay = cls(**{k: v for k, v in data.items() if k in allowed})
        lay.sanitize()
        return lay

    def sanitize(self) -> None:
        if self.active_view not in VIEWS:
            self.active_view = "backup"
        if self.panel_tab not in PANEL_TABS:
            self.panel_tab = "log"
        self.open_tabs = [t for t in self.open_tabs if t in EDITOR_TABS] or ["welcome"]
        if self.active_tab not in self.open_tabs:
            self.active_tab = self.open_tabs[0]
        self.sidebar_width = min(max(int(self.sidebar_width), 180), 700)
        self.panel_height = min(max(int(self.panel_height), 60), 900)
        self.width = min(max(int(self.width), 760), 4000)
        self.height = min(max(int(self.height), 520), 3000)

    def save(self) -> None:
        self.sanitize()
        try:
            p = self.path()
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        except OSError:
            pass


# --------------------------------------------------------------------------- command palette


@dataclass
class Command:
    id: str
    title: str
    keys: str = ""  # display text, e.g. "Ctrl+J" (Cmd on a Mac)


def filter_commands(query: str, commands: List[Command]) -> List[Command]:
    """Case-insensitive match; every word of the query must appear in the title."""
    words = query.lower().split()
    if not words:
        return list(commands)
    scored = []
    for c in commands:
        title = c.title.lower()
        if all(w in title for w in words):
            scored.append((title.find(words[0]), c))
    return [c for _, c in sorted(scored, key=lambda t: t[0])]


# --------------------------------------------------------------------------- controller


class Controller:
    def __init__(self, post: Post) -> None:
        self.post = post
        self.cfg = core.Config.load()
        self.layout = Layout.load()
        self.stop_event = threading.Event()
        self.busy = False
        self.cwd = str(Path.home())
        self.history: List[str] = []
        self._proc: Optional[subprocess.Popen] = None
        self._assist_busy = False
        self._assist_stop = threading.Event()
        self._assist_proc: list = []

    # ---- configuration
    def commit(self) -> List[str]:
        """Call after the GUI changed ``self.cfg``: remember, save, re-validate."""
        self.cfg.remember()
        self.cfg.save()
        problems = self.problems()
        self.post("problems", problems)
        return problems

    def problems(self) -> List[str]:
        return core.validate(self.cfg)

    def save_layout(self) -> None:
        self.layout.save()

    # ---- backup
    def run(self, dry: bool) -> bool:
        if self.busy:
            return False
        problems = self.problems()
        if problems:
            self.post("problems", problems)
            for p in problems:
                self.post("log", "ERROR: " + p)
            self.post("status", "Fix the problems first.")
            return False
        self.cfg.save()
        self.stop_event.clear()
        self.busy = True
        self.post("busy", True)
        cfg = core.Config(**asdict(self.cfg))  # snapshot for the worker

        def work() -> None:
            try:
                ok = core.run_backup(cfg, lambda s: self.post("log", s), dry_run=dry, stop=self.stop_event)
            except Exception as exc:  # never leave the GUI stuck in "busy"
                self.post("log", f"ERROR: {exc}")
                ok = False
            self.busy = False
            self.post("busy", False)
            self.post("done", ok)

        threading.Thread(target=work, daemon=True).start()
        return True

    def stop(self) -> None:
        self.stop_event.set()

    def needs_delete_confirmation(self) -> bool:
        """True when a run could delete files from a backup: a folder with a target set to Mirror."""
        return any(t["rule"] == core.MIRROR for f in self.cfg.folder_list() for t in f["targets"])

    # ---- other computer
    def scan(self) -> None:
        self.post("status", "Scanning the network for computers…")
        threading.Thread(target=lambda: self.post("hosts", core.discover_macs()), daemon=True).start()

    def setup_key(self, password: str, user: str = "", host: str = "") -> None:
        c = core.remote_job(self.cfg, user, host)
        self.post("status", "Setting up secure login…")

        def work() -> None:
            ok, msg = core.install_key(c.remote_user, c.remote_host, password, lambda s: self.post("log", s))
            self.post("log", ("OK: " if ok else "ERROR: ") + msg)
            self.post("status", msg)
            if ok:
                ok2, msg2 = core.test_connection(c)
                self.post("log", ("OK: " if ok2 else "ERROR: ") + "Connection test: " + msg2)

        threading.Thread(target=work, daemon=True).start()

    def remote_dirs(self, path: str, user: str = "", host: str = "") -> dict:
        """Folders on the other computer (blocking; call from a worker thread). Raises RuntimeError."""
        return core.list_remote_dirs(core.remote_job(self.cfg, user, host), path)

    def test_connection(self, user: str = "", host: str = "") -> None:
        c = core.remote_job(self.cfg, user, host)
        self.post("status", "Testing connection…")

        def work() -> None:
            ok, msg = core.test_connection(c)
            self.post("log", ("OK: " if ok else "ERROR: ") + "Connection test: " + msg)
            self.post("status", msg)

        threading.Thread(target=work, daemon=True).start()

    def apply_schedule(self) -> None:
        self.cfg.save()
        if self.cfg.schedule != "Off" and self.problems():
            self.post("status", "Fix the problems before scheduling.")
            self.post("problems", self.problems())
            return
        ok, msg = core.apply_schedule(self.cfg.schedule)
        self.post("log", ("OK: " if ok else "ERROR: ") + msg)
        self.post("status", msg)

    # ---- Ask Claude (Claude Code edits ursoSYNC itself)
    def assist_ready(self) -> tuple:
        return assist.check_ready()

    def assist_run(self, prompt: str, resume: bool = False) -> bool:
        if self._assist_busy:
            return False
        self._assist_busy = True
        self._assist_stop.clear()
        self.post("assist_busy", True)
        self.post("assist", ("user", prompt))

        def work() -> None:
            try:
                assist.run(prompt, lambda k, t: self.post("assist", (k, t)), self._assist_stop, resume,
                           self._assist_proc)
            except Exception as exc:  # never leave the panel stuck
                self.post("assist", ("error", str(exc)))
            self._assist_busy = False
            self.post("assist_busy", False)

        threading.Thread(target=work, daemon=True).start()
        return True

    def assist_stop(self) -> None:
        self._assist_stop.set()

    def assist_undo(self) -> None:
        ok, msg = assist.undo_last()
        self.post("assist", ("info" if ok else "error", msg))

    @property
    def assist_busy(self) -> bool:
        return self._assist_busy

    # ---- terminal
    def prompt(self) -> str:
        home = str(Path.home())
        shown = "~" + self.cwd[len(home):] if self.cwd.startswith(home) else self.cwd
        return f"{shown} $ "

    def terminal_run(self, line: str) -> None:
        """Run one command line (shell syntax). Output arrives as "term" events."""
        line = line.strip()
        self.post("term", self.prompt() + line)
        if not line:
            self.post("term_ready", self.cwd)
            return
        self.history.append(line)
        if line == "clear":
            self.post("term_clear", None)
            self.post("term_ready", self.cwd)
            return
        if line == "help":
            for t in ("Type any shell command, e.g. whoami, ls, rsync -avhn …, ssh user@host.",
                      "Built-ins: cd, clear, help.  Up/Down arrows recall earlier commands.",
                      "Full-screen programs (vim, top) are not supported here."):
                self.post("term", t)
            self.post("term_ready", self.cwd)
            return
        if line == "cd" or line.startswith("cd ") or line.startswith("cd\t"):
            self._cd(line[2:].strip())
            self.post("term_ready", self.cwd)
            return
        threading.Thread(target=self._shell, args=(line,), daemon=True).start()

    def _cd(self, arg: str) -> None:
        try:
            parts = shlex.split(arg, posix=not sys.platform.startswith("win"))
        except ValueError as exc:
            self.post("term", f"cd: {exc}")
            return
        target = os.path.expanduser(parts[0]) if parts else str(Path.home())
        target = os.path.normpath(os.path.join(self.cwd, target))
        if os.path.isdir(target):
            self.cwd = target
        else:
            self.post("term", f"cd: no such directory: {parts[0] if parts else ''}")

    def _shell(self, line: str) -> None:
        env = dict(os.environ, TERM="dumb", RSYNC_OLD_ARGS="1")
        windows = sys.platform.startswith("win")
        argv = line if windows else [os.environ.get("SHELL") or "/bin/sh", "-c", line]
        try:
            proc = subprocess.Popen(argv, shell=windows, cwd=self.cwd, env=env,
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, errors="replace")
        except OSError as exc:
            self.post("term", f"error: {exc}")
            self.post("term_ready", self.cwd)
            return
        self._proc = proc
        assert proc.stdout is not None
        for out in proc.stdout:
            self.post("term", out.rstrip("\n"))
        code = proc.wait()
        self._proc = None
        if code not in (0, -15):
            self.post("term", f"[exit {code}]")
        self.post("term_ready", self.cwd)

    def terminal_interrupt(self) -> None:
        proc = self._proc
        if proc is not None and proc.poll() is None:
            proc.terminate()
            self.post("term", "^C")
