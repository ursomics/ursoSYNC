"""Ask Claude: restore points, Claude Code stream parsing, and a full run against a stand-in `claude`."""

import json
import os
import shutil
import stat
import sys
from pathlib import Path

import pytest

from ursosync import assist, core

FAKE = r'''#!{python}
import json, os, sys
prompt = sys.stdin.read()
print(json.dumps({{"type": "system", "subtype": "init"}}))
print(json.dumps({{"type": "assistant", "message": {{"content": [{{"type": "text", "text": "Sure, changing it."}}]}}}}))
target = os.path.join(os.getcwd(), "ursosync", "palette.py")
print(json.dumps({{"type": "assistant", "message": {{"content": [
    {{"type": "tool_use", "name": "Edit", "input": {{"file_path": target}}}}]}}}}))
with open(target, "a") as fh:
    fh.write("\n" + ("def broken(:\n" if "break" in prompt else "# edited by fake claude\n"))
print(json.dumps({{"type": "result", "is_error": False, "result": "done", "duration_ms": 1500}}))
'''


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "config_dir", lambda: tmp_path / "cfg")
    src = tmp_path / "app"
    shutil.copytree(Path(assist.__file__).parent, src / "ursosync",
                    ignore=shutil.ignore_patterns("__pycache__"))
    (src / "tests").mkdir()
    (src / "tests" / "test_x.py").write_text("def test_x():\n    assert True\n")
    monkeypatch.setattr(assist, "app_dir", lambda: src)
    fake = tmp_path / "fake_claude"
    fake.write_text(FAKE.format(python=sys.executable))
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("URSOSYNC_CLAUDE", str(fake))
    return src


def collect():
    events = []
    return events, lambda kind, text: events.append((kind, text))


def test_parse_stream_lines():
    text = json.dumps({"type": "assistant", "message": {"content": [
        {"type": "text", "text": "Hello"},
        {"type": "tool_use", "name": "Edit", "input": {"file_path": "/a/b/gui_qt.py"}}]}})
    assert assist.parse_stream_line(text) == [("text", "Hello"), ("tool", "Editing gui_qt.py")]
    assert assist.parse_stream_line(json.dumps({"type": "result", "is_error": True, "result": "bad"})) == [("error", "bad")]
    assert assist.parse_stream_line(json.dumps({"type": "result", "duration_ms": 2000})) == [("done", "Finished in 2 s.")]
    assert assist.parse_stream_line(json.dumps({"type": "system"})) == []
    assert assist.parse_stream_line("plain words") == [("text", "plain words")]
    assert assist.parse_stream_line("   ") == []


def test_command_is_restricted_to_file_tools():
    cmd = assist.build_command("claude", resume=True)
    assert cmd[:2] == ["claude", "-p"] and "--continue" in cmd
    assert cmd[cmd.index("--allowedTools") + 1] == "Read,Edit,Write,Glob,Grep"
    assert "Bash" not in " ".join(cmd[: cmd.index("--append-system-prompt")])


def test_not_ready_without_claude(env, monkeypatch):
    monkeypatch.setenv("URSOSYNC_CLAUDE", "/nonexistent/claude")
    ok, msg = assist.check_ready()
    assert not ok and "Claude Code was not found" in msg
    events, emit = collect()
    assert assist.run("do something", emit) is False
    assert events[0][0] == "error"


def test_empty_request(env):
    events, emit = collect()
    assert assist.run("   ", emit) is False and events[0][0] == "error"


@pytest.mark.skipif(sys.platform == "win32", reason="uses a shell-script stand-in that Windows cannot run")
def test_run_edits_then_undo(env):
    palette = env / "ursosync" / "palette.py"
    before = palette.read_text()
    events, emit = collect()
    assert assist.run("make it nicer", emit) is True
    assert palette.read_text() != before and "edited by fake claude" in palette.read_text()
    kinds = [k for k, _ in events]
    assert "tool" in kinds and "done" in kinds
    assert any("Files changed: ursosync/palette.py" in t or "Files changed: ursosync\\palette.py" in t
               for k, t in events)
    assert len(assist.list_snapshots()) == 1
    ok, msg = assist.undo_last()
    assert ok and palette.read_text() == before
    assert assist.list_snapshots() == []
    assert assist.undo_last() == (False, "Nothing to undo.")


@pytest.mark.skipif(sys.platform == "win32", reason="uses a shell-script stand-in that Windows cannot run")
def test_broken_code_is_reported(env):
    events, emit = collect()
    assert assist.run("please break it", emit) is False
    assert any(k == "error" and "Broken after the change" in t for k, t in events)
    ok, _ = assist.undo_last()
    assert ok and assist.compile_errors() == []


@pytest.mark.skipif(sys.platform == "win32", reason="uses a shell-script stand-in that Windows cannot run")
def test_stop_flag(env):
    import threading
    stop = threading.Event()
    stop.set()
    events, emit = collect()
    assert assist.run("anything", emit, stop) is False
    assert any("Stopped" in t for _, t in events)


def test_old_snapshots_are_pruned(env):
    for i in range(assist.KEEP_SNAPSHOTS + 3):
        d = assist.snapshots_dir() / f"2020010{i:02d}-000000"
        (d / "ursosync").mkdir(parents=True)
    assist.make_snapshot()
    assert len(assist.list_snapshots()) == assist.KEEP_SNAPSHOTS


def test_packaged_app_is_refused(env, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    ok, msg = assist.check_ready()
    assert not ok and "source version" in msg
