"""Operating-system specific pieces: paths, drives, network discovery, schedulers.

Everything takes an optional ``plat`` ("mac", "linux" or "windows") so it can be unit-tested
on any machine.
"""

from __future__ import annotations

import os
import shlex
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple

APP_NAME = "ursoSYNC"
CRON_MARK = "# ursoSYNC"
TASK_NAME = "ursoSYNC"


def system(plat: Optional[str] = None) -> str:
    if plat:
        return plat
    if sys.platform == "darwin":
        return "mac"
    if sys.platform.startswith("win"):
        return "windows"
    return "linux"


def system_label(plat: Optional[str] = None) -> str:
    return {"mac": "macOS", "linux": "Linux", "windows": "Windows"}[system(plat)]


# --------------------------------------------------------------------------- paths


def config_dir(plat: Optional[str] = None, env: Optional[dict] = None, home: Optional[Path] = None) -> Path:
    plat, env, home = system(plat), env if env is not None else os.environ, home or Path.home()
    if plat == "mac":
        return home / "Library" / "Application Support" / APP_NAME
    if plat == "windows":
        return Path(env.get("APPDATA") or home / "AppData" / "Roaming") / APP_NAME
    return Path(env.get("XDG_CONFIG_HOME") or home / ".config") / "ursosync"


def log_path(plat: Optional[str] = None, home: Optional[Path] = None, **kw) -> Path:
    plat, home = system(plat), home or Path.home()
    if plat == "mac":
        return home / "Library" / "Logs" / f"{APP_NAME}.log"
    return config_dir(plat, home=home, **kw) / ("ursoSYNC.log" if plat == "windows" else "ursosync.log")


# --------------------------------------------------------------------------- names


def _run_quiet(cmd: List[str], timeout: float = 5.0) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def computer_name() -> str:
    """Friendly name, e.g. "Jay's MacBook Pro 16" (macOS), else the host name."""
    if system() == "mac":
        out = _run_quiet(["scutil", "--get", "ComputerName"])
        if out:
            return out
    return socket.gethostname()


def host_name() -> str:
    """Network name without domain, e.g. Jays-MacBook-Pro-16."""
    if system() == "mac":
        out = _run_quiet(["scutil", "--get", "LocalHostName"])
        if out:
            return out
    return socket.gethostname().split(".")[0]


def remote_login_hint(plat: Optional[str] = None) -> str:
    """How to allow incoming SSH on the *other* computer (shown in the UI)."""
    return ("On the other computer: macOS → System Settings → General → Sharing → Remote Login; "
            "Linux → install and start openssh-server (sshd).")


# --------------------------------------------------------------------------- drives


def _windows_drives() -> List[str]:
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        mask = kernel32.GetLogicalDrives()
        system_drive = os.environ.get("SystemDrive", "C:").upper()
        out = []
        for i in range(26):
            if mask & (1 << i):
                root = f"{chr(65 + i)}:\\"
                kind = kernel32.GetDriveTypeW(root)  # 2 removable, 3 fixed
                if kind in (2, 3) and root[:2] != system_drive:
                    out.append(root)
        return out
    except Exception:
        return []


def volume_roots(plat: Optional[str] = None, user: Optional[str] = None) -> List[str]:
    plat = system(plat)
    if plat == "mac":
        return ["/Volumes"]
    if plat == "linux":
        u = user or os.environ.get("USER") or os.environ.get("LOGNAME") or ""
        return [f"/media/{u}", f"/run/media/{u}", "/mnt", "/media"]
    return []


def list_volumes(volumes_dir: Optional[str] = None, plat: Optional[str] = None,
                 user: Optional[str] = None) -> List[str]:
    """Mounted external volumes / drives (the system disk is excluded)."""
    plat = system(plat)
    if volumes_dir is not None:
        roots = [volumes_dir]
    elif plat == "windows":
        return _windows_drives()
    else:
        roots = volume_roots(plat, user)
    out: List[str] = []
    for root in roots:
        try:
            entries = sorted(os.listdir(root))
        except OSError:
            continue
        for name in entries:
            p = os.path.join(root, name)
            if name.startswith(".") or os.path.realpath(p) == "/" or not os.path.isdir(p):
                continue
            if p not in out:
                out.append(p)
    return out


# --------------------------------------------------------------------------- discovery (Linux)


def parse_avahi_browse(text: str) -> List[str]:
    """Parse ``avahi-browse -rpt _ssh._tcp``: '=;eth0;IPv4;name;_ssh._tcp;local;host.local;1.2.3.4;22;'."""
    hosts: List[str] = []
    for line in text.splitlines():
        f = line.split(";")
        if len(f) >= 9 and f[0] == "=" and f[2] == "IPv4":
            host = f[6].strip() or f[7].strip()
            if host and host not in hosts:
                hosts.append(host)
    return hosts


def discover_avahi(timeout: float = 4.0) -> List[str]:
    if not shutil.which("avahi-browse"):
        return []
    try:
        r = subprocess.run(["avahi-browse", "-rpt", "_ssh._tcp"], capture_output=True, text=True,
                           timeout=timeout)
        out = r.stdout
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
    except OSError:
        return []
    me = host_name().lower()
    return [h for h in parse_avahi_browse(out) if h.lower().removesuffix(".local") != me]


# --------------------------------------------------------------------------- schedules

SCHEDULES = ["Off", "Every hour", "Every 6 hours", "Daily at 2:00 AM", "At login"]


def _frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def program_arguments() -> List[str]:
    if _frozen():  # packaged app
        return [sys.executable, "--run"]
    return [sys.executable, "-m", "ursosync", "--run"]


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def cron_command(log: Path) -> str:
    q = shlex.quote
    if _frozen():
        return f"{q(sys.executable)} --run >> {q(str(log))} 2>&1"
    root = str(project_root())
    return f"cd {q(root)} && PYTHONPATH={q(root)} {q(sys.executable)} -m ursosync --run >> {q(str(log))} 2>&1"


def cron_entry(schedule: str, command: str) -> Optional[str]:
    spec = {"Every hour": "0 * * * *", "Every 6 hours": "0 */6 * * *",
            "Daily at 2:00 AM": "0 2 * * *", "At login": "@reboot"}.get(schedule)
    return f"{spec} {command} {CRON_MARK}" if spec else None


def merge_crontab(existing: str, entry: Optional[str]) -> str:
    """Remove our old line and add the new one; every other cron line is kept untouched."""
    lines = [ln for ln in existing.splitlines() if CRON_MARK not in ln]
    if entry:
        lines.append(entry)
    return ("\n".join(lines) + "\n") if lines else ""


def apply_cron(schedule: str, log: Path) -> Tuple[bool, str]:
    if not shutil.which("crontab"):
        return False, "crontab was not found. Install cron (e.g. `sudo apt install cron`) and try again."
    cur = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    existing = cur.stdout if cur.returncode == 0 else ""
    new = merge_crontab(existing, cron_entry(schedule, cron_command(log)))
    r = subprocess.run(["crontab", "-"], input=new, text=True, capture_output=True)
    if r.returncode != 0:
        return False, (r.stderr or "crontab failed").strip()
    return True, "Schedule turned off." if schedule == "Off" else (
        f"Schedule set: {schedule}." + (" (cron runs it at boot.)" if schedule == "At login" else ""))


def windows_batch_text(log: Path) -> str:
    root = project_root()
    if _frozen():
        run = f'"{sys.executable}" --run'
    else:
        run = f'set "PYTHONPATH={root}"\r\n"{sys.executable}" -m ursosync --run'
    prefix = "" if _frozen() else f'cd /d "{root}"\r\n'
    return f'@echo off\r\n{prefix}{run} >> "{log}" 2>&1\r\n'


def schtasks_create_args(schedule: str, batch: Path) -> Optional[List[str]]:
    sc = {"Every hour": ["/SC", "HOURLY"], "Every 6 hours": ["/SC", "HOURLY", "/MO", "6"],
          "Daily at 2:00 AM": ["/SC", "DAILY", "/ST", "02:00"], "At login": ["/SC", "ONLOGON"]}.get(schedule)
    if sc is None:
        return None
    return ["schtasks", "/Create", "/TN", TASK_NAME, "/TR", f'"{batch}"', *sc, "/F"]


def apply_schtasks(schedule: str, config: Path, log: Path) -> Tuple[bool, str]:
    subprocess.run(["schtasks", "/Delete", "/TN", TASK_NAME, "/F"], capture_output=True)
    args = schtasks_create_args(schedule, config / "run-ursosync.bat")
    if args is None:
        return True, "Schedule turned off."
    config.mkdir(parents=True, exist_ok=True)
    (config / "run-ursosync.bat").write_bytes(windows_batch_text(log).encode("utf-8"))
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        return False, (r.stderr or r.stdout or "schtasks failed").strip()
    return True, f"Schedule set: {schedule}."
