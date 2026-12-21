import sys
import time

import pytest

from ursosync import controller as ct
from ursosync import core


@pytest.fixture
def ctl(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "config_dir", lambda: tmp_path / "cfg")
    events = []
    c = ct.Controller(lambda kind, payload: events.append((kind, payload)))
    c.events = events
    return c


def wait_for(ctl, kind, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        if any(k == kind for k, _ in ctl.events):
            return
        time.sleep(0.02)
    raise AssertionError(f"no {kind} event; got {ctl.events}")


def lines(ctl, kind):
    return [p for k, p in ctl.events if k == kind]


def test_layout_roundtrip_and_sanitize(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "config_dir", lambda: tmp_path / "cfg")
    lay = ct.Layout(sidebar_width=5000, active_view="nonsense", open_tabs=["help", "bogus"],
                    active_tab="settings", panel_visible=False)
    lay.save()
    loaded = ct.Layout.load()
    assert loaded.sidebar_width == 700 and loaded.active_view == "backup"
    assert loaded.open_tabs == ["help"] and loaded.active_tab == "help"
    assert loaded.panel_visible is False
    assert ct.Layout.load().width >= 760


def test_layout_missing_file_gives_defaults(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "config_dir", lambda: tmp_path / "nothing")
    assert ct.Layout.load() == ct.Layout()


def test_filter_commands():
    cmds = [ct.Command("a", "Run backup now"), ct.Command("b", "Preview backup (dry run)"),
            ct.Command("c", "Toggle bottom panel")]
    assert [c.id for c in ct.filter_commands("", cmds)] == ["a", "b", "c"]
    assert [c.id for c in ct.filter_commands("back", cmds)] == ["a", "b"]
    assert [c.id for c in ct.filter_commands("panel tog", cmds)] == ["c"]
    assert ct.filter_commands("zzz", cmds) == []


def test_terminal_runs_commands_and_cd(ctl, tmp_path):
    ctl.cwd = str(tmp_path)
    (tmp_path / "sub").mkdir()
    ctl.terminal_run("cd sub")
    assert ctl.cwd == str(tmp_path / "sub")
    ctl.terminal_run("cd ..")
    assert ctl.cwd == str(tmp_path)
    ctl.terminal_run("cd does-not-exist")
    assert any("no such directory" in t for t in lines(ctl, "term"))

    ctl.events.clear()
    ctl.terminal_run("echo hello ursosync")
    wait_for(ctl, "term_ready")
    assert "hello ursosync" in lines(ctl, "term")
    assert ctl.history[-1] == "echo hello ursosync"


def test_terminal_clear_help_and_exit_code(ctl):
    ctl.terminal_run("clear")
    assert ("term_clear", None) in ctl.events
    ctl.events.clear()
    ctl.terminal_run("help")
    assert any("shell command" in t for t in lines(ctl, "term"))
    ctl.events.clear()
    ctl.terminal_run("exit 3")
    wait_for(ctl, "term_ready")
    assert "[exit 3]" in lines(ctl, "term")


@pytest.mark.skipif(sys.platform == "win32", reason="uses a shell-script stand-in that Windows cannot run")
def test_terminal_interrupt(ctl):
    ctl.terminal_run("sleep 30")
    time.sleep(0.5)
    ctl.terminal_interrupt()
    wait_for(ctl, "term_ready", timeout=10)


def test_run_refuses_when_config_invalid(ctl):
    assert ctl.run(dry=True) is False
    assert lines(ctl, "problems")[-1]
    assert not ctl.busy


def test_run_dry_with_external_target(ctl, tmp_path):
    src = tmp_path / "Projects" / "data"
    src.mkdir(parents=True)
    (src / "a.txt").write_text("a")
    vol = tmp_path / "Volumes" / "D"
    vol.mkdir(parents=True)
    ctl.cfg.source = str(src)
    ctl.cfg.external_enabled = True
    ctl.cfg.external_volume = str(vol)
    ctl.cfg.external_subfolder = "B"
    assert ctl.commit() == []
    assert ctl.run(dry=True)
    wait_for(ctl, "done")
    assert ("done", True) in ctl.events
    assert ("busy", True) in ctl.events and ("busy", False) in ctl.events
    assert not (vol / "B").exists()  # dry run copies nothing


def test_delete_confirmation_logic(ctl):
    ctl.cfg.set_folders([{"path": "/x/a", "targets": [{"kind": "remote", "rule": "Two-way"}]},
                         {"path": "/x/b", "targets": [{"kind": "drive", "rule": "Backup"}]}])
    assert not ctl.needs_delete_confirmation()
    ctl.cfg.folders[1]["targets"].append({"kind": "drive", "rule": "Mirror", "volume": "/V", "to": "b"})
    assert ctl.needs_delete_confirmation()       # folder b now mirrors to a drive
