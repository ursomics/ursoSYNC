import sys
import shutil

import pytest

from ursosync import core

SAMPLE_BROWSE = """\
Browsing for _ssh._tcp.local.
DATE: ---Wed 04 Nov 2026---
10:00:00.000  ...STARTING...
Timestamp     A/R    Flags  if Domain               Service Type         Instance Name
10:00:00.123  Add        3   4 local.               _ssh._tcp.           Jay’s MacBook Pro 14
10:00:00.124  Add        2   4 local.               _ssh._tcp.           Office iMac
10:00:00.125  Rmv        0   4 local.               _ssh._tcp.           Old Mac
"""

SAMPLE_RESOLVE = """\
Lookup Jay’s MacBook Pro 14._ssh._tcp.local.
10:00:01.000  Jay’s\\032MacBook\\032Pro\\03214._ssh._tcp.local. can be reached at Jays-MacBook-Pro-14.local.:22 (interface 4)
"""


@pytest.mark.parametrize("typed,expected", [
    ("Jay’s MacBook Pro 14", "Jays-MacBook-Pro-14.local"),
    ("Jay's MacBook Pro 14", "Jays-MacBook-Pro-14.local"),
    ("jays-macbook-pro-14", "jays-macbook-pro-14"),
    ("Jays-MacBook-Pro-14.local", "Jays-MacBook-Pro-14.local"),
    ("192.168.1.20", "192.168.1.20"),
    ("host.example.com", "host.example.com"),
    ("  ", ""),
])
def test_normalize_host(typed, expected):
    assert core.normalize_host(typed) == expected


def test_parse_dnssd():
    assert core.parse_dnssd_browse(SAMPLE_BROWSE) == ["Jay’s MacBook Pro 14", "Office iMac"]
    assert core.parse_dnssd_resolve(SAMPLE_RESOLVE) == ("Jays-MacBook-Pro-14.local", 22)
    assert core.parse_dnssd_resolve("nothing") is None


def make_cfg(tmp_path, **kw):
    src = tmp_path / "Projects" / "data"
    src.mkdir(parents=True, exist_ok=True)
    (src / "a.txt").write_text("a")
    vol = tmp_path / "Volumes" / "Drive"
    vol.mkdir(parents=True, exist_ok=True)
    base = dict(source=str(src), remote_user="Ursus", remote_host="mac.local",
                remote_dest="/Users/Ursus/Projects", external_volume=str(vol),
                external_subfolder="Backup Folder", external_enabled=True)
    base.update(kw)
    return core.Config(**base)


def test_validate_ok_and_problems(tmp_path):
    assert core.validate(make_cfg(tmp_path)) == []
    assert core.validate(core.Config())  # empty config has problems
    assert any("shallow" in p for p in core.validate(
        make_cfg(tmp_path, remote_enabled=True, remote_dest="/Users")))
    assert any("full path" in p for p in core.validate(
        make_cfg(tmp_path, remote_enabled=True, remote_dest="Projects")))
    assert any("at least one" in p for p in core.validate(make_cfg(tmp_path, external_enabled=False)))


def test_validate_rejects_root_source(tmp_path):
    cfg = make_cfg(tmp_path, source="/")
    assert core.validate(cfg)


def test_remote_command_quoting(tmp_path):
    cfg = make_cfg(tmp_path, remote_enabled=True, remote_dest="/Users/Ursus/My Backup",
                   mirror_deletions=True)
    cmd = core.build_remote_cmd(cfg, dry_run=True)
    assert "--delete" in cmd and "--dry-run" in cmd
    assert cmd[-2].endswith("/")  # source gets trailing slash
    assert cmd[-1] == "Ursus@mac.local:'/Users/Ursus/My Backup/'"
    assert "IdentitiesOnly=yes" in cmd[cmd.index("-e") + 1]


def test_external_command_exfat(tmp_path):
    cfg = make_cfg(tmp_path, exfat=True)
    cmd = core.build_external_cmd(cfg)
    assert "--no-perms" in cmd and "--delete" not in cmd
    assert cmd[-1].endswith("Backup Folder/")


def test_config_roundtrip(tmp_path):
    p = tmp_path / "c.json"
    cfg = make_cfg(tmp_path, remote_enabled=True)
    cfg.remember()
    cfg.save(p)
    loaded = core.Config.load(p)
    assert loaded == cfg
    assert loaded.known_users == ["Ursus"] and loaded.known_hosts == ["mac.local"]
    assert core.Config.load(tmp_path / "missing.json") == core.Config()


def test_plist_schedules():
    assert core.build_plist("Off") is None
    assert core.build_plist("Every hour")["StartInterval"] == 3600
    assert core.build_plist("Every 6 hours")["StartInterval"] == 21600
    assert core.build_plist("Daily at 2:00 AM")["StartCalendarInterval"] == {"Hour": 2, "Minute": 0}
    assert core.build_plist("At login")["RunAtLoad"] is True
    assert core.build_plist("Every hour")["ProgramArguments"][-1] == "--run"


def test_list_volumes_excludes_boot(tmp_path):
    (tmp_path / "Drive").mkdir()
    (tmp_path / "Macintosh HD").symlink_to("/")
    assert core.list_volumes(str(tmp_path)) == [str(tmp_path / "Drive")]


@pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync not installed")
def test_external_backup_end_to_end(tmp_path):
    cfg = make_cfg(tmp_path, mirror_deletions=True)
    lines = []
    assert core.run_backup(cfg, lines.append)
    dest = tmp_path / "Volumes" / "Drive" / "Backup Folder"
    assert (dest / "a.txt").read_text() == "a"

    # a file removed from the source is removed from the mirror
    (tmp_path / "Projects" / "data" / "a.txt").unlink()
    (tmp_path / "Projects" / "data" / "b.txt").write_text("b")
    assert core.run_backup(cfg, lines.append)
    assert not (dest / "a.txt").exists() and (dest / "b.txt").exists()


@pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync not installed")
def test_dry_run_copies_nothing(tmp_path):
    cfg = make_cfg(tmp_path)
    assert core.run_backup(cfg, lambda s: None, dry_run=True)
    assert not (tmp_path / "Volumes" / "Drive" / "Backup Folder").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="uses a shell-script stand-in that Windows cannot run")
def test_list_remote_dirs_through_fake_ssh(tmp_path, monkeypatch):
    fake = tmp_path / "fakessh"
    fake.write_text('#!/bin/sh\nshift\nexec sh -c "$1"\n')
    fake.chmod(0o755)
    key = tmp_path / "key"
    key.write_text("k")
    monkeypatch.setattr(core, "ssh_command", lambda extra=(): [str(fake)])
    monkeypatch.setattr(core, "key_path", lambda: key)
    root = tmp_path / "remote home"
    (root / "Backups").mkdir(parents=True)
    (root / "Zeta").mkdir()
    (root / ".hidden").mkdir()
    (root / "file.txt").write_text("x")
    cfg = make_cfg(tmp_path)
    res = core.list_remote_dirs(cfg, str(root))
    assert res["path"] == str(root.resolve()) and res["dirs"] == ["Backups", "Zeta"]
    assert res["parent"] == str(root.resolve().parent)
    # a missing folder falls back to the home folder instead of failing
    assert core.list_remote_dirs(cfg, str(root / "nope"))["path"]
    monkeypatch.setattr(core, "key_path", lambda: tmp_path / "nokey")
    with pytest.raises(RuntimeError):
        core.list_remote_dirs(cfg, "")
