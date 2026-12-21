"""Web UI: the same app in a browser tab (standard library only).

    python3 -m ursosync --web                  open http://127.0.0.1:8765 on this computer
    python3 -m ursosync --web --host 0.0.0.0   reachable from other computers (e.g. a server)

Every start makes a fresh secret link (it contains a one-time token). Only people who have that link can
use the page. The server shares ``Controller`` with the desktop app, so both behave the same. For remote
use, put it behind SSH (``ssh -L 8765:127.0.0.1:8765 you@server``) or a VPN; it does not use HTTPS itself.
"""

from __future__ import annotations

import json
import mimetypes
import os
import secrets
import socket
import sys
import threading
import time
import webbrowser
from dataclasses import asdict, fields
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from . import __version__, brand, controller as ct, core, osdep

WEB_DIR = Path(__file__).resolve().parent / "webui"
COOKIE = "ursosync_token"
EDITABLE = {f.name: f.type for f in fields(core.Config)}
READONLY = {"known_users", "known_hosts"}
MAX_BODY = 64 * 1024
MAX_EVENTS = 4000


class App:
    """Shared state behind the HTTP handlers."""

    def __init__(self) -> None:
        self.token = secrets.token_urlsafe(24)
        self.lock = threading.Lock()
        self.events: List[Tuple[int, str, object]] = []
        self.seq = 0
        self.hosts: List[str] = []
        self.status = "Ready"
        self.ctl = ct.Controller(self.post)

    # called from worker threads by the Controller
    def post(self, kind: str, payload: object) -> None:
        with self.lock:
            self.seq += 1
            self.events.append((self.seq, kind, payload))
            if len(self.events) > MAX_EVENTS:
                del self.events[: len(self.events) - MAX_EVENTS]
            if kind == "status":
                self.status = str(payload)
            elif kind == "hosts" and isinstance(payload, list):
                self.hosts = [str(h) for h in payload]

    def events_since(self, since: int) -> dict:
        with self.lock:
            items = [{"i": i, "kind": k, "data": p} for i, k, p in self.events if i > since]
            return {"events": items, "last": self.seq}

    # ---- views of the state
    def state(self) -> dict:
        c = self.ctl
        cfg = asdict(c.cfg)
        return {
            "version": __version__,
            "config": cfg,
            "problems": c.problems(),
            "busy": c.busy,
            "status": self.status,
            "hosts": self.hosts,
            "volumes": core.list_volumes(),
            "schedules": core.SCHEDULES,
            "modes": core.MODES,
            "folder_modes": core.FOLDER_MODES,
            "engine": core.engine_name(c.cfg),
            "platform": osdep.system(),
            "home": str(Path.home()),
            "last": self.seq,
            "assist": {"ready": c.assist_ready()[0], "message": c.assist_ready()[1], "busy": c.assist_busy},
            "confirm_delete": c.needs_delete_confirmation(),
        }

    def update_config(self, data: dict) -> List[str]:
        cfg = self.ctl.cfg
        for key, value in data.items():
            if key not in EDITABLE or key in READONLY:
                continue
            old = getattr(cfg, key)
            if isinstance(old, bool):
                setattr(cfg, key, bool(value))
            elif isinstance(old, str):
                setattr(cfg, key, str(value).strip() if key != "external_subfolder" else str(value))
        if isinstance(data.get("folders"), list):
            cfg.set_folders(data["folders"])
        elif "source" in data or "mirror_deletions" in data:  # an older page: one folder, one mirror switch
            cfg.folders = []
        return self.ctl.commit()


_SKIP_DIRS = {"Library", "Applications", "node_modules", "__pycache__", "Pictures Library.photoslibrary"}


def find_folders(name: str, roots: Optional[List[Path]] = None, max_depth: int = 4, limit: int = 12,
                 budget: float = 2.5) -> List[str]:
    """Folders called ``name`` under the home folder (a few levels deep, hidden folders skipped).

    A browser never tells the page where a dropped folder lives, only its name, so the page asks here.
    """
    name = (name or "").strip()
    if not name or "/" in name or "\\" in name or name in (".", ".."):
        return []
    deadline = time.monotonic() + budget
    found: List[str] = []
    queue = [(Path(r), 0) for r in (roots or [Path.home()])]
    while queue and len(found) < limit and time.monotonic() < deadline:
        folder, depth = queue.pop(0)
        try:
            entries = sorted(os.scandir(folder), key=lambda e: e.name.lower())
        except OSError:
            continue
        for e in entries:
            if e.name.startswith(".") or e.name in _SKIP_DIRS:
                continue
            try:
                if not e.is_dir(follow_symlinks=False):
                    continue
            except OSError:
                continue
            if e.name == name:
                found.append(e.path)
            if depth + 1 < max_depth:
                queue.append((Path(e.path), depth + 1))
    return found


def list_dir(path: str) -> dict:
    """Sub-folders of ``path`` (for the folder picker). Hidden folders are skipped."""
    p = Path(path or Path.home()).expanduser()
    try:
        p = p.resolve()
    except OSError:
        p = Path.home()
    if not p.is_dir():
        p = p.parent if p.parent.is_dir() else Path.home()
    names: List[str] = []
    try:
        for entry in os.scandir(p):
            if entry.name.startswith("."):
                continue
            try:
                if entry.is_dir(follow_symlinks=True):
                    names.append(entry.name)
            except OSError:
                continue
    except OSError:
        pass
    parent = str(p.parent) if p.parent != p else ""
    return {"path": str(p), "parent": parent, "dirs": sorted(names, key=str.lower), "sep": os.sep}


def make_handler(app: App, allowed_hosts: Optional[set]):
    class Handler(BaseHTTPRequestHandler):
        server_version = "ursoSYNC"
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args) -> None:  # keep the terminal quiet
            pass

        # ---- helpers
        def _send(self, code: int, body: bytes, ctype: str, extra: Optional[dict] = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                             "script-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj: object, code: int = 200) -> None:
            self._send(code, json.dumps(obj).encode("utf-8"), "application/json; charset=utf-8")

        def _fail(self, code: int, message: str) -> None:
            self._json({"error": message}, code)

        def _cookie_token(self) -> str:
            for part in self.headers.get("Cookie", "").split(";"):
                name, _, value = part.strip().partition("=")
                if name == COOKIE:
                    return value
            return ""

        def _host_ok(self) -> bool:
            if allowed_hosts is None:  # reachable from other computers: the token is the protection
                return True
            return self.headers.get("Host", "").lower() in allowed_hosts

        def _authed(self) -> bool:
            token = self._cookie_token() or self.headers.get("X-Token", "")
            return bool(token) and secrets.compare_digest(token, app.token)

        # ---- GET
        def do_GET(self) -> None:  # noqa: N802
            if not self._host_ok():
                return self._fail(HTTPStatus.FORBIDDEN, "Unexpected host name.")
            url = urlparse(self.path)
            query = parse_qs(url.query)
            if url.path == "/" and "token" in query:  # the secret link: set the cookie, hide the token
                given = query["token"][0]
                if secrets.compare_digest(given, app.token):
                    cookie = f"{COOKIE}={app.token}; Path=/; HttpOnly; SameSite=Strict"
                    return self._send(HTTPStatus.FOUND, b"", "text/plain", {"Location": "/", "Set-Cookie": cookie})
                return self._fail(HTTPStatus.FORBIDDEN, "Wrong link.")
            if url.path == "/":
                if not self._authed():
                    return self._send(HTTPStatus.FORBIDDEN, LOCKED.encode("utf-8"), "text/html; charset=utf-8")
                html = (WEB_DIR / "index.html").read_text(encoding="utf-8").replace("{{VERSION}}", __version__)
                return self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")
            if url.path.startswith("/assets/"):
                return self._asset(url.path[len("/assets/"):])
            if not self._authed():
                return self._fail(HTTPStatus.FORBIDDEN, "Open the link printed in the terminal.")
            if url.path == "/api/state":
                return self._json(app.state())
            if url.path == "/api/events":
                try:
                    since = int(query.get("since", ["0"])[0])
                except ValueError:
                    since = 0
                return self._json(app.events_since(since))
            if url.path == "/api/ls":
                return self._json(list_dir(query.get("path", [""])[0]))
            return self._fail(HTTPStatus.NOT_FOUND, "Not found.")

        def _asset(self, rel: str) -> None:
            base = Path(brand.ASSETS).resolve()
            target = (base / rel).resolve()
            ok = target.is_file() and base in target.parents and target.suffix.lower() in (".png", ".ico", ".svg")
            if not ok:
                return self._fail(HTTPStatus.NOT_FOUND, "Not found.")
            ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
            self._send(200, target.read_bytes(), ctype)

        # ---- POST
        def do_POST(self) -> None:  # noqa: N802
            if not self._host_ok():
                return self._fail(HTTPStatus.FORBIDDEN, "Unexpected host name.")
            if not self._authed():
                return self._fail(HTTPStatus.FORBIDDEN, "Open the link printed in the terminal.")
            if self.headers.get("X-Requested-With") != "ursosync":
                return self._fail(HTTPStatus.FORBIDDEN, "Missing header.")
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = 0
            if length > MAX_BODY:
                return self._fail(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Too much data.")
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except ValueError:
                return self._fail(HTTPStatus.BAD_REQUEST, "Bad request.")
            path = urlparse(self.path).path
            ctl = app.ctl
            if path == "/api/config":
                return self._json({"problems": app.update_config(data), "confirm_delete": ctl.needs_delete_confirmation()})
            if path == "/api/run":
                if ctl.needs_delete_confirmation() and not data.get("dry") and not data.get("confirm"):
                    return self._json({"started": False, "needs_confirm": True})
                return self._json({"started": ctl.run(bool(data.get("dry")))})
            if path == "/api/add_folders":  # folders chosen in the picker or dropped on the page
                paths = [str(x) for x in data.get("paths", []) if isinstance(x, str)][:200]
                added, skipped = [], []
                for p in paths:
                    (added if os.path.isdir(p) and ctl.cfg.add_folder(p) else skipped).append(p)
                problems = ctl.commit()
                return self._json({"added": added, "skipped": skipped,
                                   "config": asdict(ctl.cfg), "problems": problems,
                                   "confirm_delete": ctl.needs_delete_confirmation()})
            if path == "/api/add_target":   # + Other computer / + External drive on a folder
                folders = ctl.cfg.folder_list()
                i, kind = data.get("index"), str(data.get("kind", ""))
                if isinstance(i, int) and 0 <= i < len(folders) and kind in (core.REMOTE, core.DRIVE):
                    same = [x for f in [folders[i]] + folders for x in f["targets"] if x["kind"] == kind]
                    folders[i]["targets"].append(core.suggest_target(ctl.cfg, kind, folders[i]["path"],
                                                                     like=same[-1] if same else None))
                    ctl.cfg.set_folders(folders)
                problems = ctl.commit()
                return self._json({"config": asdict(ctl.cfg), "problems": problems,
                                   "confirm_delete": ctl.needs_delete_confirmation()})
            if path == "/api/find_folder":
                return self._json({"matches": find_folders(str(data.get("name", "")))})
            if path == "/api/stop":
                ctl.stop()
                return self._json({"ok": True})
            if path == "/api/scan":
                ctl.scan()
                return self._json({"ok": True})
            if path == "/api/rls":
                try:
                    return self._json(ctl.remote_dirs(str(data.get("path", "")), str(data.get("user", "")),
                                                    str(data.get("host", ""))))
                except RuntimeError as exc:
                    return self._fail(HTTPStatus.BAD_REQUEST, str(exc))
            if path == "/api/test":
                ctl.test_connection(str(data.get("user", "")), str(data.get("host", "")))
                return self._json({"ok": True})
            if path == "/api/setup_key":
                ctl.setup_key(str(data.get("password", "")), str(data.get("user", "")), str(data.get("host", "")))
                return self._json({"ok": True})
            if path == "/api/schedule":
                if data.get("schedule") in core.SCHEDULES:
                    ctl.cfg.schedule = data["schedule"]
                ctl.apply_schedule()
                return self._json({"ok": True})
            if path == "/api/assist":
                action = data.get("action")
                if action == "run":
                    return self._json({"started": ctl.assist_run(str(data.get("prompt", "")), bool(data.get("resume")))})
                if action == "stop":
                    ctl.assist_stop()
                elif action == "undo":
                    ctl.assist_undo()
                return self._json({"ok": True})
            return self._fail(HTTPStatus.NOT_FOUND, "Not found.")

    return Handler


LOCKED = """<!doctype html><meta charset="utf-8"><title>ursoSYNC</title>
<body style="font:16px system-ui;background:#1b1b1b;color:#f6efe6;display:grid;place-items:center;height:100vh;margin:0">
<div style="max-width:30em;padding:2em"><h2 style="color:#4b8bf5">ursoSYNC&trade;</h2>
<p>This page needs the private link that ursoSYNC printed in the terminal when it started
(it begins with <code>http://</code> and ends with <code>?token=&hellip;</code>). Open that link instead.</p></div>"""


def _is_loopback(host: str) -> bool:
    return host in ("127.0.0.1", "localhost", "::1")


class _Server6(ThreadingHTTPServer):
    address_family = socket.AF_INET6


def create_server(host: str = "127.0.0.1", port: int = 8765, app: Optional[App] = None) -> Tuple[ThreadingHTTPServer, App]:
    app = app or App()
    if _is_loopback(host):
        httpd = (_Server6 if host == "::1" else ThreadingHTTPServer)((host, port), BaseHTTPRequestHandler)
        actual = httpd.server_address[1]
        allowed = {f"127.0.0.1:{actual}", f"localhost:{actual}", f"[::1]:{actual}"}
    else:
        httpd = ThreadingHTTPServer((host, port), BaseHTTPRequestHandler)
        allowed = None
    httpd.RequestHandlerClass = make_handler(app, allowed)
    return httpd, app


def _say(text: str) -> None:
    """print() that also works in the packaged app (it has no console, so stdout may be missing)."""
    if sys.stdout is not None:
        print(text, flush=True)


def _save_link(link: str) -> None:
    """Keep the private link in a file only you can read (useful when there is no console)."""
    try:
        path = core.config_dir() / "web_link.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(link + "\n", encoding="utf-8")
        os.chmod(path, 0o600)
    except OSError:
        pass


def serve(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True) -> int:
    try:
        httpd, app = create_server(host, port)
    except OSError as exc:
        _say(f"Could not start the web page on {host}:{port}: {exc}\nTry another port: --port 8800")
        return 1
    actual = httpd.server_address[1]
    shown = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    link = f"http://{shown}:{actual}/?token={app.token}"
    _say(f"ursoSYNC {__version__} web page is running.\n\n  Open this link:  {link}\n")
    if not _is_loopback(host):
        _say("  Reachable from other computers. Anyone with this link can use it; use SSH or a VPN, not the open internet.\n")
    _say("  Press Ctrl+C to stop.")
    _save_link(link)
    if open_browser and _is_loopback(host):
        threading.Timer(0.4, lambda: webbrowser.open(link)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        _say("\nStopped.")
    finally:
        httpd.server_close()
    return 0
