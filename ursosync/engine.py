"""Built-in copy engine: copies files without rsync.

Used automatically on Windows (which has no rsync) or whenever rsync is not installed.
It only needs Python and the ``ssh`` program:

* local folder  <-> local folder (external drive): plain file copies,
* this computer <-> other computer: a tar stream through ssh. Python's ``tarfile`` makes /
  reads the archive on this side, the other computer runs ``tar`` (every macOS and Linux
  machine has it).

Deletions on the other side use a small shell loop over ssh. The other computer must
therefore be macOS or Linux (a POSIX shell); Windows is supported as *this* computer.
"""

from __future__ import annotations

import os
import posixpath
import shlex
import shutil
import subprocess
import tarfile
import threading
from typing import Callable, List, Optional

from . import core

LogFn = Callable[[str], None]


def _stopped(stop: Optional[threading.Event]) -> bool:
    return stop is not None and stop.is_set()


def _other_root(cfg: core.Config, target: str) -> str:
    return cfg.remote_dest if target == "remote" else core.external_dest(cfg)


# --------------------------------------------------------------------------- ssh helpers


def _ssh_cmd(cfg: core.Config, remote_command: str) -> List[str]:
    return core.ssh_command() + [core.remote_target(cfg), remote_command]


def _collect(stream, sink: list) -> threading.Thread:
    def work() -> None:
        for raw in iter(stream.readline, b""):
            sink.append(raw.decode("utf-8", "replace").rstrip())
    t = threading.Thread(target=work, daemon=True)
    t.start()
    return t


def _ssh_script(cfg: core.Config, script: str, names: List[str], timeout: float = 3600) -> tuple:
    """Run a shell script on the other computer; ``names`` are fed on stdin, one per line."""
    data = ("\n".join(names) + "\n").encode("utf-8") if names else b""
    r = subprocess.run(_ssh_cmd(cfg, script), input=data, capture_output=True, timeout=timeout)
    return r.returncode, r.stderr.decode("utf-8", "replace").strip()


def _safe_rel(rel: str) -> bool:
    parts = rel.split("/")
    return bool(rel) and not rel.startswith("/") and ".." not in parts and "\n" not in rel


# --------------------------------------------------------------------------- local copies


def _copy_local_file(src: str, dst: str) -> None:
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".ursosync-part"
    shutil.copyfile(src, tmp)
    st = os.stat(src)
    os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
    os.replace(tmp, dst)


def _prune_empty_dirs(root: str) -> None:
    for dirpath, _dirs, _files in os.walk(root, topdown=False):
        if dirpath != root:
            try:
                os.rmdir(dirpath)  # only succeeds when empty
            except OSError:
                pass


def _local_transfer(src_root: str, dst_root: str, files: List[str], log: LogFn,
                    stop: Optional[threading.Event], suffix: Optional[str]) -> bool:
    ok = True
    for rel in files:
        if _stopped(stop):
            log("Stopped by user.")
            return False
        src, dst = os.path.join(src_root, rel), os.path.join(dst_root, rel)
        try:
            if suffix and os.path.exists(dst):
                os.replace(dst, dst + suffix)
            _copy_local_file(src, dst)
            log(rel)
        except OSError as exc:
            log(f"ERROR: {rel}: {exc}")
            ok = False
    return ok


# --------------------------------------------------------------------------- tar over ssh


def _push(cfg: core.Config, files: List[str], log: LogFn, stop: Optional[threading.Event],
          suffix: Optional[str]) -> bool:
    dest = cfg.remote_dest
    q = shlex.quote
    if suffix:
        script = (f"cd {q(dest)} 2>/dev/null || exit 0; while IFS= read -r f; do "
                  f'[ -e "$f" ] && mv -f -- "$f" "$f"{q(suffix)}; done; exit 0')
        _ssh_script(cfg, script, files)
    proc = subprocess.Popen(_ssh_cmd(cfg, f"mkdir -p {q(dest)} && tar -xf - -C {q(dest)}"),
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin and proc.stderr and proc.stdout
    errors: list = []
    reader = _collect(proc.stderr, errors)
    ok = True
    try:
        with tarfile.open(fileobj=proc.stdin, mode="w|", format=tarfile.PAX_FORMAT) as tf:
            for rel in files:
                if _stopped(stop):
                    log("Stopped by user.")
                    ok = False
                    break
                full = os.path.join(cfg.source, rel)
                try:
                    info = tf.gettarinfo(full, arcname=rel)
                    info.uid = info.gid = 0
                    info.uname = info.gname = ""
                    with open(full, "rb") as fh:
                        tf.addfile(info, fh)
                    log(rel)
                except OSError as exc:
                    log(f"ERROR: {rel}: {exc}")
                    ok = False
    except (BrokenPipeError, OSError) as exc:
        log(f"ERROR: connection lost while sending: {exc}")
        ok = False
    try:
        proc.stdin.close()
    except OSError:
        pass
    code = proc.wait()
    reader.join(2)
    if code != 0:
        log("ERROR: " + (errors[-1] if errors else f"the other computer reported exit code {code}"))
        ok = False
    return ok


def _pull(cfg: core.Config, files: List[str], log: LogFn, stop: Optional[threading.Event],
          suffix: Optional[str]) -> bool:
    q = shlex.quote
    proc = subprocess.Popen(_ssh_cmd(cfg, f"export COPYFILE_DISABLE=1; cd {q(cfg.remote_dest)} && tar -cf - -T -"),
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin and proc.stderr and proc.stdout
    errors: list = []
    reader = _collect(proc.stderr, errors)

    def feed() -> None:
        try:
            proc.stdin.write(("\n".join(files) + "\n").encode("utf-8"))  # type: ignore[union-attr]
            proc.stdin.close()  # type: ignore[union-attr]
        except OSError:
            pass

    threading.Thread(target=feed, daemon=True).start()
    ok = True
    try:
        with tarfile.open(fileobj=proc.stdout, mode="r|") as tf:
            for member in tf:
                if _stopped(stop):
                    log("Stopped by user.")
                    proc.terminate()
                    ok = False
                    break
                rel = member.name[2:] if member.name.startswith("./") else member.name
                if not member.isreg() or not _safe_rel(rel):
                    continue
                dst = os.path.join(cfg.source, *rel.split("/"))
                try:
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    if suffix and os.path.exists(dst):
                        os.replace(dst, dst + suffix)
                    tmp = dst + ".ursosync-part"
                    src = tf.extractfile(member)
                    assert src is not None
                    with open(tmp, "wb") as out:
                        shutil.copyfileobj(src, out)
                    ns = int(member.mtime) * 1_000_000_000
                    os.utime(tmp, ns=(ns, ns))
                    os.replace(tmp, dst)
                    log(rel)
                except OSError as exc:
                    log(f"ERROR: {rel}: {exc}")
                    ok = False
    except (tarfile.TarError, OSError) as exc:
        log(f"ERROR: could not read what the other computer sent: {exc}")
        ok = False
    code = proc.wait()
    reader.join(2)
    if code != 0 and ok:
        log("ERROR: " + (errors[-1] if errors else f"the other computer reported exit code {code}"))
        ok = False
    return ok


# --------------------------------------------------------------------------- public API


def transfer(cfg: core.Config, target: str, direction: str, files: List[str], log: LogFn,
             stop: Optional[threading.Event] = None, conflict_suffix: Optional[str] = None) -> bool:
    """Copy relative paths. direction 'a2b': this computer -> target; 'b2a': target -> this computer."""
    files = [f for f in files if _safe_rel(f)]
    if not files:
        return True
    if target == "external":
        other = core.external_dest(cfg)
        src, dst = (cfg.source, other) if direction == "a2b" else (other, cfg.source)
        return _local_transfer(src, dst, files, log, stop, conflict_suffix)
    if direction == "a2b":
        return _push(cfg, files, log, stop, conflict_suffix)
    return _pull(cfg, files, log, stop, conflict_suffix)


def _delete_other(cfg: core.Config, target: str, extra: List[str], log: LogFn) -> bool:
    if not extra:
        return True
    for rel in extra:
        log(f"deleting {rel}")
    if target == "external":
        root = core.external_dest(cfg)
        ok = True
        for rel in extra:
            try:
                os.remove(os.path.join(root, rel))
            except OSError as exc:
                log(f"ERROR: could not delete {rel}: {exc}")
                ok = False
        _prune_empty_dirs(root.rstrip("/\\"))
        return ok
    q = shlex.quote
    script = (f"cd {q(cfg.remote_dest)} || exit 1; while IFS= read -r f; do rm -f -- \"$f\"; done; "
              "find . -mindepth 1 -depth -type d -empty -delete 2>/dev/null; exit 0")
    code, err = _ssh_script(cfg, script, extra)
    if code != 0:
        log("ERROR: " + (err or "could not delete files on the other computer"))
        return False
    return True


def sync_one_way(cfg: core.Config, target: str, log: LogFn, dry_run: bool = False,
                 stop: Optional[threading.Event] = None) -> bool:
    """Make the target folder match the source (copy new/changed files; optionally delete extras)."""
    try:  # folders either side may not read are left out of both lists: never copied, never mirrored away
        a, b, skipped = core.list_both(cfg, target)
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        log(f"ERROR: could not list folders: {exc}")
        return False
    for side, rel in skipped[:50]:
        log(f"WARNING: no permission to read {rel or 'the folder'} on {side}; skipped")
    to_copy = [p for p in sorted(a) if p not in b or not core.same_meta(a[p], b[p])]
    extra = [p for p in sorted(b) if p not in a] if cfg.mirror_deletions else []
    log(f"{len(a)} files in the source; {len(to_copy)} to copy"
        + (f", {len(extra)} to delete" if cfg.mirror_deletions else ""))
    if dry_run:
        for p in to_copy[:200]:
            log(f"  would copy: {p}")
        for p in extra[:200]:
            log(f"  would delete: {p}")
        if len(to_copy) > 200:
            log(f"  ... and {len(to_copy) - 200} more to copy")
        return True
    ok = transfer(cfg, target, "a2b", to_copy, log, stop)
    if ok and not _stopped(stop):
        ok &= _delete_other(cfg, target, extra, log)
    return ok
