import json
import threading
import time
import urllib.error
import urllib.request

import pytest

from ursosync import core, web


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "config_dir", lambda: tmp_path / "cfg")
    httpd, app = web.create_server("127.0.0.1", 0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    port = httpd.server_address[1]
    yield f"http://127.0.0.1:{port}", app, port
    httpd.shutdown()
    httpd.server_close()


def call(base, path, app=None, body=None, token=True, headers=None):
    h = dict(headers or {})
    if token and app is not None:
        h["Cookie"] = f"{web.COOKIE}={app.token}"
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h.setdefault("Content-Type", "application/json")
        h.setdefault("X-Requested-With", "ursosync")
    req = urllib.request.Request(base + path, data=data, headers=h)
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_needs_token(server):
    base, app, _ = server
    assert call(base, "/api/state", token=False)[0] == 403
    assert call(base, "/", token=False)[0] == 403
    assert call(base, "/api/state", app)[0] == 200


def test_page_and_assets(server):
    base, app, _ = server
    code, body = call(base, "/", app)
    assert code == 200 and b"ursoSYNC" in body and b"{{VERSION}}" not in body
    assert call(base, "/assets/brand/ursoSYNC-mark-256.png", token=False)[0] == 200
    assert call(base, "/assets/../core.py", token=False)[0] == 404
    assert call(base, "/assets/brand/../../core.py", token=False)[0] == 404


def test_post_needs_header_and_host(server):
    base, app, port = server
    code, _ = call(base, "/api/stop", app, body={}, headers={"X-Requested-With": "nope"})
    assert code == 403
    code, _ = call(base, "/api/state", app, headers={"Host": "evil.example"})
    assert code == 403


def test_config_roundtrip_and_ignores_unknown(server, tmp_path):
    base, app, _ = server
    src = tmp_path / "docs" / "proj"
    src.mkdir(parents=True)
    code, body = call(base, "/api/config", app, {"source": str(src), "bogus": "x", "known_hosts": ["evil"]})
    assert code == 200
    st = json.loads(call(base, "/api/state", app)[1])
    assert st["config"]["source"] == str(src) and st["config"]["known_hosts"] == []
    assert "'proj' has no target yet: add another computer or an external drive to it." in st["problems"]


def test_dry_run_and_backup(server, tmp_path):
    base, app, _ = server
    src, dst = tmp_path / "a" / "src", tmp_path / "b" / "dst"
    src.mkdir(parents=True)
    dst.mkdir(parents=True)
    (src / "x.txt").write_text("hello")
    call(base, "/api/config", app, {"source": str(src), "external_enabled": True,
                                    "external_volume": str(dst), "external_subfolder": "bk"})
    st = json.loads(call(base, "/api/state", app)[1])
    assert st["problems"] == [], st["problems"]

    def finish():
        for _ in range(200):
            ev = json.loads(call(base, "/api/events?since=0", app)[1])["events"]
            if any(e["kind"] == "done" for e in ev):
                return ev
            time.sleep(0.05)
        raise AssertionError("no done event")

    assert json.loads(call(base, "/api/run", app, {"dry": True})[1])["started"]
    finish()
    assert not (dst / "bk" / "x.txt").exists()
    time.sleep(0.3)
    assert json.loads(call(base, "/api/run", app, {"dry": False})[1])["started"]
    for _ in range(200):
        if (dst / "bk" / "x.txt").exists():
            break
        time.sleep(0.05)
    assert (dst / "bk" / "x.txt").read_text() == "hello"


def test_delete_needs_confirm(server, tmp_path):
    base, app, _ = server
    src, dst = tmp_path / "a" / "src", tmp_path / "b" / "dst"
    src.mkdir(parents=True)
    dst.mkdir(parents=True)
    call(base, "/api/config", app, {"source": str(src), "external_enabled": True, "external_volume": str(dst),
                                    "mirror_deletions": True})
    r = json.loads(call(base, "/api/run", app, {"dry": False})[1])
    assert r == {"started": False, "needs_confirm": True}


def test_list_dir(tmp_path):
    (tmp_path / "one").mkdir()
    (tmp_path / ".hidden").mkdir()
    (tmp_path / "f.txt").write_text("x")
    d = web.list_dir(str(tmp_path))
    assert d["dirs"] == ["one"] and d["path"] == str(tmp_path.resolve())


def test_find_folders(tmp_path):
    (tmp_path / "a" / "Data").mkdir(parents=True)
    (tmp_path / ".hid" / "Data").mkdir(parents=True)
    (tmp_path / "b" / "c" / "Data").mkdir(parents=True)
    found = web.find_folders("Data", roots=[tmp_path])
    assert sorted(found) == sorted([str(tmp_path / "a" / "Data"), str(tmp_path / "b" / "c" / "Data")])
    assert web.find_folders("../etc", roots=[tmp_path]) == []


def test_add_folders_api(server, tmp_path):
    base, app, _ = server
    a = tmp_path / "x" / "Alpha"
    a.mkdir(parents=True)
    r = json.loads(call(base, "/api/add_folders", app, {"paths": [str(a), str(a), str(tmp_path / "nope")]})[1])
    assert r["added"] == [str(a)] and len(r["skipped"]) == 2
    assert r["config"]["folders"][0]["path"] == str(a)
    call(base, "/api/config", app, {"folders": [{"path": str(a), "targets": [
        {"kind": "remote", "rule": "Two-way", "user": "me", "host": "m.local", "to": "/Users/me/A"},
        {"kind": "drive", "rule": "Mirror", "volume": "/Volumes/D", "to": "A"}]}]})
    f = app.ctl.cfg.folders[0]
    assert [t["rule"] for t in f["targets"]] == ["Two-way", "Mirror"] and app.ctl.cfg.source == str(a)
