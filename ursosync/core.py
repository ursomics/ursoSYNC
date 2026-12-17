"""Core logic for ursoSYNC. No GUI code here, so everything is unit-testable.

Folders are copied to
  * another computer (macOS or Linux) over SSH with key-based login set up from the app, and/or
  * a mounted external drive.

The copying is done by the system ``rsync`` when available, otherwise by the built-in
engine (``engine.py``), which only needs Python and ssh - this is what Windows uses.
Operating-system specifics (paths, drives, discovery, schedulers) live in ``osdep.py``.
"""

from __future__ import annotations

import getpass
import hashlib
import json
import os
import plistlib
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
from dataclasses import asdict, dataclass, field, fields
from datetime import datetime
from pathlib import Path
from functools import lru_cache
from pathlib import PurePosixPath
from typing import Callable, Iterable, List, Optional, Tuple

from . import osdep

APP_NAME = "ursoSYNC"
LAUNCHD_LABEL = "com.ursomics.ursosync"

LogFn = Callable[[str], None]

# --------------------------------------------------------------------------- paths


def config_dir() -> Path:
    return osdep.config_dir()


def config_path() -> Path:
    return config_dir() / "config.json"


def log_path() -> Path:
    return osdep.log_path()


def key_path() -> Path:
    """Dedicated key so we never touch the user's other SSH keys."""
    return Path.home() / ".ssh" / "id_ursosync"


def plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LAUNCHD_LABEL}.plist"


# --------------------------------------------------------------------------- config

MODES = ["One-way", "Two-way"]
ONE_WAY, TWO_WAY = MODES
SCHEDULES = osdep.SCHEDULES
ENGINES = ["auto", "rsync", "python"]


@dataclass
class Config:
    source: str = ""
    # other computer
    remote_enabled: bool = False
    remote_user: str = ""
    remote_host: str = ""
    remote_dest: str = ""
    remote_mode: str = "One-way"
    # external drive
    external_enabled: bool = False
    external_volume: str = ""
    external_subfolder: str = "ursoSYNC Backup"
    external_mode: str = "One-way"
    # options
    mirror_deletions: bool = False
    engine: str = "auto"  # auto | rsync | python
    exfat: bool = False
    schedule: str = "Off"
    # appearance (optional images shown in the window header)
    logo_path: str = ""
    banner_path: str = ""
    # remembered for dropdowns
    known_users: List[str] = field(default_factory=list)
    known_hosts: List[str] = field(default_factory=list)

    @classmethod
    def load(cls, path: Optional[Path] = None) -> "Config":
        path = path or config_path()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        allowed = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in allowed})

    def save(self, path: Optional[Path] = None) -> None:
        path = path or config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")

    def remember(self) -> None:
        """Add the current user/host to the dropdown history."""
        for value, bucket in ((self.remote_user, self.known_users), (self.remote_host, self.known_hosts)):
            if value and value not in bucket:
                bucket.insert(0, value)
            del bucket[10:]


# --------------------------------------------------------------------------- names


def local_username() -> str:
    return getpass.getuser()


def local_computer_name() -> str:
    """Friendly name, e.g. "Jay's MacBook Pro 16" (macOS), else the host name."""
    return osdep.computer_name()


def local_hostname() -> str:
    """Network name without domain, e.g. Jays-MacBook-Pro-16."""
    return osdep.host_name()


_IPV4 = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")


def normalize_host(text: str) -> str:
    """Turn what a person types into something SSH can reach.

    "Jay's MacBook Pro 14"  -> "Jays-MacBook-Pro-14.local"   (a Mac's friendly name)
    "192.168.1.20" / "host.example.com" / "x.local" / "nas" are kept as they are.
    """
    text = (text or "").strip()
    if not text or _IPV4.match(text):
        return text
    if re.fullmatch(r"[A-Za-z0-9._-]+", text):
        return text
    name = text.replace("\u2019", "").replace("'", "").replace("`", "")
    name = re.sub(r"\s+", "-", name)
    name = re.sub(r"[^A-Za-z0-9-]", "", name).strip("-")
    return f"{name}.local" if name else ""


@lru_cache(maxsize=64)
def resolve_host(host: str) -> str:
    """A bare name like "jays-macbook-pro-14" is tried as typed, then with ".local" (Bonjour)."""
    import socket
    if not host or "." in host or ":" in host:
        return host
    for candidate in (host, host + ".local"):
        try:
            socket.getaddrinfo(candidate, 22)
            return candidate
        except OSError:
            continue
    return host


def remote_target(cfg: "Config") -> str:
    """user@host as ssh should be called."""
    return f"{cfg.remote_user}@{resolve_host(cfg.remote_host)}"


# --------------------------------------------------------------------------- discovery


def parse_dnssd_browse(text: str) -> List[str]:
    """Parse ``dns-sd -B _ssh._tcp local.`` output into service instance names."""
    names: List[str] = []
    for line in text.splitlines():
        if not re.search(r"\sAdd\s", line):
            continue
        m = re.search(r"_ssh\._tcp\.\s+(.+?)\s*$", line)
        if m and m.group(1) not in names:
            names.append(m.group(1))
    return names


def parse_dnssd_resolve(text: str) -> Optional[Tuple[str, int]]:
    """Parse ``dns-sd -L`` output: 'can be reached at host.local.:22'."""
    m = re.search(r"can be reached at\s+(\S+?)\.?:(\d+)", text)
    if not m:
        return None
    return m.group(1).rstrip("."), int(m.group(2))


def _dnssd(args: List[str], timeout: float) -> str:
    try:
        proc = subprocess.run(
            ["dns-sd", *args], capture_output=True, timeout=timeout, text=False
        )
        out = proc.stdout
    except subprocess.TimeoutExpired as exc:  # dns-sd never exits on its own
        out = exc.stdout or b""
    except OSError:
        return ""
    return out.decode("utf-8", "replace") if isinstance(out, bytes) else (out or "")


def discover_macs(timeout: float = 3.0) -> List[str]:
    """Find computers on the local network that offer SSH (macOS: Bonjour, Linux: Avahi)."""
    plat = osdep.system()
    if plat == "linux":
        return osdep.discover_avahi(timeout)
    if plat != "mac" or not shutil.which("dns-sd"):
        return []
    me = local_hostname().lower()
    hosts: List[str] = []
    for name in parse_dnssd_browse(_dnssd(["-B", "_ssh._tcp", "local."], timeout)):
        resolved = parse_dnssd_resolve(_dnssd(["-L", name, "_ssh._tcp", "local."], timeout))
        host = resolved[0] if resolved else normalize_host(name)
        if host.lower().removesuffix(".local") == me:
            continue  # that's this computer
        if host not in hosts:
            hosts.append(host)
    return hosts


discover_computers = discover_macs


def list_volumes(volumes_dir: Optional[str] = None) -> List[str]:
    """Mounted external volumes / drives (the system disk is excluded)."""
    return osdep.list_volumes(volumes_dir)


# --------------------------------------------------------------------------- validation


def _ensure_slash(p: str) -> str:
    return p if p.endswith("/") else p + "/"


def _depth(p: str, posix: bool = False) -> int:
    path = PurePosixPath(p) if posix else Path(p)
    return len(path.parts) - (1 if path.anchor else 0)


def external_dest(cfg: Config) -> str:
    return _ensure_slash(os.path.join(cfg.external_volume, cfg.external_subfolder.strip("/")))


def validate(cfg: Config) -> List[str]:
    """Return human-readable problems; an empty list means OK."""
    problems: List[str] = []
    if not cfg.source:
        problems.append("Choose the folder to back up.")
    elif not os.path.isdir(cfg.source):
        problems.append(f"The source folder does not exist: {cfg.source}")
    elif _depth(cfg.source) < 2:
        problems.append("Pick a specific folder, not your whole disk or home folder root.")

    if not (cfg.remote_enabled or cfg.external_enabled):
        problems.append("Turn on at least one backup target.")

    if cfg.remote_enabled:
        if not cfg.remote_user:
            problems.append("Enter the username on the other computer.")
        if not cfg.remote_host:
            problems.append("Choose or enter the other computer.")
        if not cfg.remote_dest:
            problems.append("Enter the folder on the other computer.")
        elif not cfg.remote_dest.startswith("/"):
            problems.append("The folder on the other computer must be a full path starting with /.")
        elif _depth(cfg.remote_dest, posix=True) < 2:
            problems.append("The folder on the other computer is too shallow (for safety).")

    if cfg.external_enabled:
        if not cfg.external_volume:
            problems.append("Choose the external drive.")
        elif not cfg.external_subfolder.strip("/"):
            problems.append("Enter a folder name on the external drive.")
        elif cfg.source and os.path.realpath(external_dest(cfg)) == os.path.realpath(cfg.source):
            problems.append("The backup folder cannot be the same as the source folder.")
    return problems


# --------------------------------------------------------------------------- rsync


def ssh_command(extra: Iterable[str] = ()) -> List[str]:
    return [
        "ssh",
        "-i", str(key_path()),
        "-o", "IdentitiesOnly=yes",
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=8",
        "-o", "StrictHostKeyChecking=accept-new",
        *extra,
    ]


def rsync_base(cfg: Config, dry_run: bool) -> List[str]:
    cmd = ["rsync", "-avh", "--exclude", ".DS_Store", "--exclude", ".Trashes",
           "--exclude", ".Spotlight-V100", "--exclude", ".fseventsd"]
    if cfg.mirror_deletions:
        cmd.append("--delete")
    if dry_run:
        cmd.append("--dry-run")
    return cmd


def build_remote_cmd(cfg: Config, dry_run: bool = False) -> List[str]:
    cmd = rsync_base(cfg, dry_run)
    cmd += ["-e", " ".join(shlex.quote(a) for a in ssh_command())]
    cmd += [_ensure_slash(cfg.source),
            f"{remote_target(cfg)}:{shlex.quote(_ensure_slash(cfg.remote_dest))}"]
    return cmd


def build_external_cmd(cfg: Config, dry_run: bool = False) -> List[str]:
    cmd = rsync_base(cfg, dry_run)
    if cfg.exfat:
        cmd += ["--no-perms", "--no-owner", "--no-group"]
    cmd += [_ensure_slash(cfg.source), external_dest(cfg)]
    return cmd


def engine_name(cfg: Config) -> str:
    """"rsync" or "python". Auto = rsync when installed (not on Windows), else the built-in engine."""
    choice = os.environ.get("URSOSYNC_ENGINE") or cfg.engine or "auto"
    if choice in ("rsync", "python"):
        return choice
    if osdep.system() == "windows" or not shutil.which("rsync"):
        return "python"
    return "rsync"


def _rsync_env() -> dict:
    env = dict(os.environ)
    env["RSYNC_OLD_ARGS"] = "1"  # rsync >= 3.2.4: keep classic remote-path quoting
    return env


def _stream(cmd: List[str], log: LogFn, stop: Optional[threading.Event]) -> int:
    log("$ " + " ".join(shlex.quote(c) for c in cmd))
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace", env=_rsync_env())
    except OSError as exc:
        log(f"ERROR: could not start {cmd[0]}: {exc}")
        return 127
    assert proc.stdout is not None
    for line in proc.stdout:
        log(line.rstrip("\n"))
        if stop is not None and stop.is_set():
            proc.terminate()
            log("Stopped by user.")
            break
    return proc.wait()


def _one_way(cfg: Config, target: str, log: LogFn, dry_run: bool, stop: Optional[threading.Event]) -> bool:
    if engine_name(cfg) == "python":
        from . import engine
        log("(built-in copy engine)")
        return engine.sync_one_way(cfg, target, log, dry_run, stop)
    cmd = build_remote_cmd(cfg, dry_run) if target == "remote" else build_external_cmd(cfg, dry_run)
    return _stream(cmd, log, stop) in (0, 24)


def run_backup(cfg: Config, log: LogFn, dry_run: bool = False,
               stop: Optional[threading.Event] = None) -> bool:
    """Run all enabled targets. Returns True if everything succeeded."""
    problems = validate(cfg)
    if problems:
        for p in problems:
            log("ERROR: " + p)
        return False

    mode = "PREVIEW (nothing is copied)" if dry_run else "BACKUP"
    log(f"=== {mode} started {datetime.now():%Y-%m-%d %H:%M:%S} : {cfg.source} ===")
    ok = True

    if cfg.remote_enabled:
        log(f"--- Other computer: {cfg.remote_user}@{cfg.remote_host} ---")
        if not key_path().exists():
            log("ERROR: secure login is not set up yet. Click 'Set up secure login'.")
            ok = False
        else:
            test_ok, msg = test_connection(cfg)
            if not test_ok:
                log("ERROR: cannot reach the other computer: " + msg)
                ok = False
            else:
                if not dry_run:
                    _remote_mkdir(cfg)
                if cfg.remote_mode == TWO_WAY:
                    ok &= sync_two_way(cfg, "remote", log, dry_run, stop)
                else:
                    ok &= _one_way(cfg, "remote", log, dry_run, stop)

    if cfg.external_enabled and not (stop and stop.is_set()):
        log(f"--- External drive: {cfg.external_volume} ---")
        if not os.path.ismount(cfg.external_volume) and not os.path.isdir(cfg.external_volume):
            log("ERROR: external drive is not connected. Skipped.")
            ok = False
        else:
            if not dry_run:
                os.makedirs(external_dest(cfg), exist_ok=True)
            if cfg.external_mode == TWO_WAY:
                ok &= sync_two_way(cfg, "external", log, dry_run, stop)
            else:
                ok &= _one_way(cfg, "external", log, dry_run, stop)

    log("=== " + ("finished OK" if ok else "finished WITH PROBLEMS") + " ===")
    return ok



# --------------------------------------------------------------------------- two-way sync
#
# rsync only copies one way, so two-way sync is done in three steps:
#   1. list both sides (path -> (size, mtime)),
#   2. compare against the state saved after the last successful sync to decide
#      which side changed, and
#   3. copy each side's changes to the other with rsync --files-from.
# Deletions are never propagated (a file deleted on one side comes back from the
# other). If the same file changed on both sides, the newer version wins and the
# older one is kept next to it as "<name>.conflict-<timestamp>".

Meta = Tuple[int, int]  # (size, mtime in whole seconds)
_EXCLUDED = {".DS_Store", ".Trashes", ".Spotlight-V100", ".fseventsd"}
_MTIME_TOLERANCE = 2  # seconds (FAT/exFAT store 2 s resolution)


def same_meta(a: Meta, b: Meta) -> bool:
    return a[0] == b[0] and abs(a[1] - b[1]) <= _MTIME_TOLERANCE


@dataclass
class TwoWayPlan:
    a_to_b: List[str] = field(default_factory=list)
    b_to_a: List[str] = field(default_factory=list)
    conflicts_a_wins: List[str] = field(default_factory=list)  # A newer: A->B, old B copy kept
    conflicts_b_wins: List[str] = field(default_factory=list)  # B newer: B->A, old A copy kept

    def empty(self) -> bool:
        return not (self.a_to_b or self.b_to_a or self.conflicts_a_wins or self.conflicts_b_wins)


def plan_two_way(a: dict, b: dict, last: dict) -> TwoWayPlan:
    """Decide what to copy where. ``last`` is the state after the previous sync."""
    plan = TwoWayPlan()
    for path in sorted(set(a) | set(b)):
        A, B, L = a.get(path), b.get(path), last.get(path)
        if A is not None and B is None:
            plan.a_to_b.append(path)
        elif B is not None and A is None:
            plan.b_to_a.append(path)
        elif A is not None and B is not None and not same_meta(A, B):
            changed_a = L is None or not same_meta(A, L)
            changed_b = L is None or not same_meta(B, L)
            if changed_a and not changed_b:
                plan.a_to_b.append(path)
            elif changed_b and not changed_a:
                plan.b_to_a.append(path)
            elif A[1] >= B[1]:
                plan.conflicts_a_wins.append(path)
            else:
                plan.conflicts_b_wins.append(path)
    return plan


def _excluded(rel: str) -> bool:
    return any(part in _EXCLUDED for part in rel.split("/"))


def list_local(root: str) -> dict:
    out: dict = {}
    root = root.rstrip("/") or "/"
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in _EXCLUDED]
        for name in filenames:
            full = os.path.join(dirpath, name)
            if name in _EXCLUDED or os.path.islink(full):
                continue
            try:
                st = os.stat(full)
            except OSError:
                continue
            out[os.path.relpath(full, root).replace(os.sep, "/")] = (st.st_size, int(st.st_mtime))
    return out


_REMOTE_LIST = (
    "cd {d} 2>/dev/null || exit 0; "
    'if [ "$(uname)" = Darwin ]; then '
    "find . -type f -exec stat -f '%m %z %N' {{}} + ; "
    "else find . -type f -exec stat -c '%Y %s %n' {{}} + ; fi"
)


def parse_remote_listing(text: str) -> dict:
    out: dict = {}
    for line in text.splitlines():
        parts = line.split(" ", 2)
        if len(parts) != 3 or not (parts[0].isdigit() and parts[1].isdigit()):
            continue
        rel = parts[2][2:] if parts[2].startswith("./") else parts[2]
        if rel and not _excluded(rel):
            out[rel] = (int(parts[1]), int(parts[0]))
    return out


def list_remote(cfg: Config, path: str) -> dict:
    r = subprocess.run(
        ssh_command() + [remote_target(cfg), _REMOTE_LIST.format(d=shlex.quote(path))],
        capture_output=True, text=True, errors="replace", timeout=600,
    )
    if r.returncode != 0:
        raise RuntimeError((r.stderr or "could not list the folder on the other computer").strip())
    return parse_remote_listing(r.stdout)


def _state_file(key: str) -> Path:
    return config_dir() / "state" / (hashlib.sha1(key.encode()).hexdigest()[:16] + ".json")


def load_state(key: str) -> dict:
    try:
        data = json.loads(_state_file(key).read_text(encoding="utf-8"))
        return {p: (int(v[0]), int(v[1])) for p, v in data.items()}
    except (OSError, ValueError, TypeError, IndexError):
        return {}


def save_state(key: str, state: dict) -> None:
    f = _state_file(key)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({p: list(v) for p, v in state.items()}), encoding="utf-8")


def _copy_files(cfg: Config, target: str, direction: str, files: List[str], log: LogFn,
                stop: Optional[threading.Event], conflict_suffix: Optional[str] = None) -> bool:
    """rsync a list of relative paths. direction: 'a2b' (this computer -> target) or 'b2a'."""
    if not files:
        return True
    if engine_name(cfg) == "python":
        from . import engine
        return engine.transfer(cfg, target, direction, files, log, stop, conflict_suffix)
    local = _ensure_slash(cfg.source)
    if target == "remote":
        other = f"{remote_target(cfg)}:{shlex.quote(_ensure_slash(cfg.remote_dest))}"
    else:
        other = external_dest(cfg)
    src, dest = (local, other) if direction == "a2b" else (other, local)
    cmd = ["rsync", "-avh"]
    if target == "remote":
        cmd += ["-e", " ".join(shlex.quote(a) for a in ssh_command())]
    elif cfg.exfat:
        cmd += ["--no-perms", "--no-owner", "--no-group"]
    if conflict_suffix:
        cmd += ["--backup", f"--suffix={conflict_suffix}"]
    fd, listfile = tempfile.mkstemp(prefix="ursosync-files-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("\n".join(files) + "\n")
        cmd += [f"--files-from={listfile}", src, dest]
        return _stream(cmd, log, stop) in (0, 24)
    finally:
        try:
            os.unlink(listfile)
        except OSError:
            pass


def sync_two_way(cfg: Config, target: str, log: LogFn, dry_run: bool = False,
                 stop: Optional[threading.Event] = None) -> bool:
    """Two-way sync between cfg.source and the remote/external folder. See notes above."""
    if target == "remote":
        other_id = f"{cfg.remote_user}@{cfg.remote_host}:{cfg.remote_dest}"
    else:
        other_id = external_dest(cfg)
    key = f"{os.path.realpath(cfg.source)}|{other_id}"
    log("Two-way sync (deletions are not propagated; older version kept on conflicts)")
    if cfg.mirror_deletions:
        log("Note: 'Mirror deletions' is ignored for two-way targets.")
    try:
        a = list_local(cfg.source)
        b = list_remote(cfg, cfg.remote_dest) if target == "remote" else list_local(external_dest(cfg))
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        log(f"ERROR: could not list folders: {exc}")
        return False
    plan = plan_two_way(a, b, load_state(key))
    log(f"This computer: {len(a)} files, other side: {len(b)} files. "
        f"To other side: {len(plan.a_to_b)}, from other side: {len(plan.b_to_a)}, "
        f"conflicts: {len(plan.conflicts_a_wins) + len(plan.conflicts_b_wins)}")
    for label, items in (("-> other side", plan.a_to_b), ("<- from other side", plan.b_to_a),
                         ("CONFLICT (this computer newer)", plan.conflicts_a_wins),
                         ("CONFLICT (other side newer)", plan.conflicts_b_wins)):
        for p in items[:200]:
            log(f"  {label}: {p}")
        if len(items) > 200:
            log(f"  {label}: ... and {len(items) - 200} more")
    if dry_run or plan.empty():
        if not dry_run:
            save_state(key, {p: a[p] for p in a if p in b and same_meta(a[p], b[p])})
        return True

    stamp = ".conflict-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    ok = True
    ok &= _copy_files(cfg, target, "a2b", plan.a_to_b, log, stop)
    ok &= _copy_files(cfg, target, "b2a", plan.b_to_a, log, stop)
    ok &= _copy_files(cfg, target, "a2b", plan.conflicts_a_wins, log, stop, stamp)
    ok &= _copy_files(cfg, target, "b2a", plan.conflicts_b_wins, log, stop, stamp)
    if plan.conflicts_a_wins or plan.conflicts_b_wins:
        log(f"Older versions were kept as '*{stamp}' files and will be shared on the next sync.")

    try:  # record what is now identical on both sides
        a2 = list_local(cfg.source)
        b2 = list_remote(cfg, cfg.remote_dest) if target == "remote" else list_local(external_dest(cfg))
        save_state(key, {p: a2[p] for p in a2 if p in b2 and same_meta(a2[p], b2[p])})
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        log(f"WARNING: could not save sync state: {exc}")
        ok = False
    return ok

# --------------------------------------------------------------------------- SSH setup


def _run_quiet(cmd: List[str], timeout: float = 5.0) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


_INSTALL_SCRIPT = (
    "umask 077; mkdir -p ~/.ssh; touch ~/.ssh/authorized_keys; "
    "chmod 700 ~/.ssh; chmod 600 ~/.ssh/authorized_keys; "
    'k=$(cat); grep -qxF "$k" ~/.ssh/authorized_keys || printf \'%s\\n\' "$k" >> ~/.ssh/authorized_keys; '
    "echo ursosync-installed"
)


def ensure_key(log: LogFn = lambda s: None) -> Path:
    """Create the dedicated passphrase-less key if it does not exist."""
    key = key_path()
    if key.exists():
        return key
    key.parent.mkdir(mode=0o700, exist_ok=True)
    subprocess.run(
        ["ssh-keygen", "-t", "ed25519", "-f", str(key), "-N", "", "-q",
         "-C", f"ursosync@{local_hostname() or 'computer'}"],
        check=True,
    )
    log(f"Created key {key}")
    return key


def install_key(user: str, host: str, password: str, log: LogFn = lambda s: None) -> Tuple[bool, str]:
    """Copy our public key to user@host using the account password (never stored).

    The password goes to ssh through a temporary SSH_ASKPASS helper via an
    environment variable; it is not placed on any command line or written to disk.
    """
    key = ensure_key(log)
    pub = Path(str(key) + ".pub").read_text().strip()
    host = resolve_host(host)
    if osdep.system() == "windows" or os.environ.get("URSOSYNC_KEYINSTALL") == "paramiko":
        return _install_key_paramiko(user, host, password, pub)
    remote_script = _INSTALL_SCRIPT
    fd, helper = tempfile.mkstemp(prefix="ursosync-askpass-")
    try:
        with os.fdopen(fd, "w") as fh:
            fh.write('#!/bin/sh\nprintf \'%s\\n\' "$URSOSYNC_PW"\n')
        os.chmod(helper, stat.S_IRWXU)
        env = dict(os.environ, SSH_ASKPASS=helper, SSH_ASKPASS_REQUIRE="force",
                   URSOSYNC_PW=password, DISPLAY=os.environ.get("DISPLAY", "ursosync"))
        cmd = ["ssh", "-o", "PubkeyAuthentication=no",
               "-o", "PreferredAuthentications=password,keyboard-interactive",
               "-o", "NumberOfPasswordPrompts=1", "-o", "ConnectTimeout=10",
               "-o", "StrictHostKeyChecking=accept-new",
               f"{user}@{host}", remote_script]
        r = subprocess.run(cmd, input=pub + "\n", capture_output=True, text=True,
                           env=env, timeout=40)
    except subprocess.TimeoutExpired:
        return False, "Timed out. Is the SSH server (Remote Login) turned on, and is the other computer awake?"
    except OSError as exc:
        return False, str(exc)
    finally:
        try:
            os.unlink(helper)
        except OSError:
            pass
    if "ursosync-installed" in r.stdout:
        return True, "Secure login set up."
    err = (r.stderr or r.stdout).strip().splitlines()
    hint = err[-1] if err else "unknown error"
    if "Permission denied" in hint:
        hint += " (wrong username or password?)"
    return False, hint


def _install_key_paramiko(user: str, host: str, password: str, pub: str) -> Tuple[bool, str]:
    """Same job as install_key, for Windows (no SSH_ASKPASS there). Needs ``pip install paramiko``."""
    try:
        import paramiko
    except ImportError:
        return False, "Windows needs the 'paramiko' package for this step: run  pip install paramiko"
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(host, username=user, password=password, timeout=10, auth_timeout=15,
                       look_for_keys=False, allow_agent=False)
        stdin, stdout, _stderr = client.exec_command(_INSTALL_SCRIPT, timeout=20)
        stdin.write(pub + "\n")
        stdin.channel.shutdown_write()
        out = stdout.read().decode("utf-8", "replace")
    except paramiko.AuthenticationException:
        return False, "Permission denied (wrong username or password?)"
    except Exception as exc:  # network errors, timeouts, no SSH server
        return False, f"{exc} (is Remote Login / the SSH server turned on?)"
    finally:
        client.close()
    if "ursosync-installed" in out:
        return True, "Secure login set up."
    return False, "The other computer did not accept the key."


def test_connection(cfg: Config) -> Tuple[bool, str]:
    if not key_path().exists():
        return False, "secure login is not set up yet"
    try:
        r = subprocess.run(
            ssh_command() + [remote_target(cfg), "echo ursosync-ok"],
            capture_output=True, text=True, timeout=25,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    if "ursosync-ok" in r.stdout:
        return True, "Connected."
    err = (r.stderr or "").strip().splitlines()
    return False, err[-1] if err else "connection failed"


_REMOTE_DIRS = (
    'cd -- {d} 2>/dev/null || cd "$HOME"; pwd -P; ls -1p 2>/dev/null | grep "/$" || true'
)


def list_remote_dirs(cfg: Config, path: str) -> dict:
    """Sub-folders of ``path`` on the other computer (for the folder picker). Empty path = its home folder."""
    if not key_path().exists():
        raise RuntimeError("Set up the secure login first: press \"Set up secure login…\" and enter that computer's password once.")
    target = (path or "").strip() or "$HOME"
    arg = target if target == "$HOME" else shlex.quote(target)
    try:
        r = subprocess.run(ssh_command() + [remote_target(cfg), _REMOTE_DIRS.format(d=arg)],
                           capture_output=True, text=True, errors="replace", timeout=25)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(str(exc)) from exc
    lines = r.stdout.splitlines()
    if r.returncode != 0 or not lines:
        err = (r.stderr or "").strip().splitlines()
        raise RuntimeError(err[-1] if err else "could not read the other computer")
    here = lines[0]
    dirs = sorted((x.rstrip("/") for x in lines[1:] if x.endswith("/")), key=str.lower)
    parent = here.rsplit("/", 1)[0] or "/" if here != "/" else ""
    return {"path": here, "parent": parent, "dirs": dirs, "sep": "/"}


def _remote_mkdir(cfg: Config) -> None:
    subprocess.run(
        ssh_command() + [remote_target(cfg),
                         "mkdir -p " + shlex.quote(cfg.remote_dest)],
        capture_output=True, timeout=25,
    )


# --------------------------------------------------------------------------- schedule


def program_arguments() -> List[str]:
    return osdep.program_arguments()


def build_plist(schedule: str) -> Optional[dict]:
    if schedule == "Off" or schedule not in SCHEDULES:
        return None
    plist: dict = {
        "Label": LAUNCHD_LABEL,
        "ProgramArguments": program_arguments(),
        "StandardOutPath": str(log_path()),
        "StandardErrorPath": str(log_path()),
    }
    if not getattr(sys, "frozen", False):
        plist["EnvironmentVariables"] = {"PYTHONPATH": str(Path(__file__).resolve().parent.parent)}
    if schedule == "Every hour":
        plist["StartInterval"] = 3600
    elif schedule == "Every 6 hours":
        plist["StartInterval"] = 6 * 3600
    elif schedule == "Daily at 2:00 AM":
        plist["StartCalendarInterval"] = {"Hour": 2, "Minute": 0}
    elif schedule == "At login":
        plist["RunAtLoad"] = True
    return plist


def apply_schedule(schedule: str) -> Tuple[bool, str]:
    """Install/replace/remove the scheduled job: launchd (macOS), cron (Linux), Task Scheduler (Windows)."""
    plat = osdep.system()
    if plat == "linux":
        return osdep.apply_cron(schedule, log_path())
    if plat == "windows":
        return osdep.apply_schtasks(schedule, config_dir(), log_path())
    return _apply_launchd(schedule)


def _apply_launchd(schedule: str) -> Tuple[bool, str]:
    if sys.platform != "darwin":
        return False, "launchd is only available on macOS."
    target = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", target, str(plist_path())], capture_output=True)
    plist = build_plist(schedule)
    if plist is None:
        try:
            plist_path().unlink()
        except FileNotFoundError:
            pass
        return True, "Schedule turned off."
    plist_path().parent.mkdir(parents=True, exist_ok=True)
    with open(plist_path(), "wb") as fh:
        plistlib.dump(plist, fh)
    r = subprocess.run(["launchctl", "bootstrap", target, str(plist_path())],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return False, (r.stderr or "launchctl failed").strip()
    return True, f"Schedule set: {schedule}."
