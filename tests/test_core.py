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
    assert any("no target yet" in p for p in core.validate(make_cfg(tmp_path, external_enabled=False)))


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
    cfg.set_folders(cfg.folder_list())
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


def test_old_single_folder_settings_become_a_folder_list(tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"source": "/Users/me/Projects", "mirror_deletions": true, "remote_mode": "Two-way", '
                    '"remote_enabled": true, "remote_user": "me", "remote_host": "mac.local", '
                    '"remote_dest": "/Users/me/Projects", "external_enabled": true, "external_volume": "/Volumes/D", '
                    '"external_subfolder": "Backup"}')
    cfg = core.Config.load(path)
    assert cfg.folders == [{"path": "/Users/me/Projects", "targets": [   # same places, same behaviour as before
        {"kind": "remote", "rule": "Two-way", "user": "me", "host": "mac.local", "to": "/Users/me/Projects"},
        {"kind": "drive", "rule": "Mirror", "volume": "/Volumes/D", "to": "Backup"}]}]


def test_folders_of_the_0_5_preview_become_target_lists():
    cfg = core.Config(remote_enabled=True, remote_user="me", remote_host="mac.local", remote_dest="/Users/me/B",
                      external_enabled=True, external_volume="/Volumes/D", external_subfolder="Copies")
    cfg.set_folders([{"path": "/x/a", "into": "a", "remote": "two-way", "external": "Mirror"},
                     {"path": "/x/b", "into": "b", "mode": "Mirror", "remote_to": "/Users/me/Docs/b"}])
    a, b = cfg.folders
    assert a["targets"][0] == {"kind": "remote", "rule": "Two-way", "user": "me", "host": "mac.local",
                               "to": "/Users/me/B/a"}
    assert a["targets"][1] == {"kind": "drive", "rule": "Mirror", "volume": "/Volumes/D", "to": "Copies/a"}
    assert [t["rule"] for t in b["targets"]] == ["Mirror", "Mirror"] and b["targets"][0]["to"] == "/Users/me/Docs/b"


def test_add_folder_suggests_targets_like_the_folder_before(tmp_path):
    cfg = core.Config(external_enabled=True, external_volume="/Volumes/D", external_subfolder="B")
    assert cfg.add_folder("/new/Empty") and cfg.folder_list()[-1]["targets"] == []   # targets are picked after
    cfg.set_folders(cfg.folder_list()[:-1])
    assert cfg.add_folder("/a/x/Data", suggest=True)
    assert cfg.folders[0]["targets"] == [{"kind": "drive", "rule": "Backup", "volume": "/Volumes/D", "to": "B/Data"}]
    cfg.folders[0]["targets"].append({"kind": "remote", "user": "me", "host": "m.local", "to": "/Users/me/Copies/Data"})
    assert cfg.add_folder("/b/y/Pics/", core.MIRROR, suggest=True)
    assert not cfg.add_folder("/a/x/Data", suggest=True)
    assert [core.target_where(t).replace("\\", "/") for t in cfg.folders[1]["targets"]] == ["/Volumes/D/B/Pics", "me@m.local:/Users/me/Copies/Pics"]
    assert {t["rule"] for t in cfg.folders[1]["targets"]} == {"Mirror"}
    assert cfg.source == "/a/x/Data"


def test_validate_folder_list(tmp_path):
    a, b = tmp_path / "Projects" / "a", tmp_path / "Projects" / "b"
    a.mkdir(parents=True)
    b.mkdir()
    vol = str(tmp_path / "Vol")

    def drive(to):
        return {"kind": "drive", "volume": vol, "to": to}

    cfg = core.Config()
    cfg.set_folders([{"path": str(a), "targets": [drive("B")]}, {"path": str(b), "targets": [drive("B/b")]}])
    assert any("inside the copy of 'a' on Vol" in p for p in core.validate(cfg))   # b would land inside a's copy
    cfg.set_folders([{"path": str(a), "targets": [drive("Same")]}, {"path": str(b), "targets": [drive("same")]}])
    assert any("go to the same folder" in p for p in core.validate(cfg))
    cfg.set_folders([{"path": str(a), "targets": [drive("../up")]}, {"path": str(b), "targets": []}])
    problems = core.validate(cfg)
    assert any("stay on the drive" in p for p in problems) and any("'b' has no target" in p for p in problems)
    cfg.set_folders([{"path": str(a), "targets": [drive("B/a"), {"kind": "remote", "user": "me", "host": "m",
                                                                 "to": "/Users/me/a"}]},
                     {"path": str(b), "targets": [drive("B/b")]}])
    assert core.validate(cfg) == []
    cfg.folders[0]["targets"][1]["to"] = "Users/me/a"
    assert any("full path" in p for p in core.validate(cfg))
    cfg.folders[0]["targets"][1].update(to="/Users", host="")
    assert any("too shallow" in p for p in core.validate(cfg)) and any("Choose the other computer" in p
                                                                       for p in core.validate(cfg))
    cfg.set_folders([])
    assert any("at least one folder" in p for p in core.validate(cfg))


def test_one_folder_can_go_to_two_computers_and_a_drive(tmp_path):
    a = tmp_path / "Projects" / "a"
    a.mkdir(parents=True)
    cfg = core.Config()
    cfg.set_folders([{"path": str(a), "targets": [
        {"kind": "remote", "rule": "Two-way", "user": "me", "host": "one.local", "to": "/Users/me/a"},
        {"kind": "remote", "rule": "Backup", "user": "me", "host": "two.local", "to": "/Users/me/a"},
        {"kind": "drive", "rule": "Mirror", "volume": str(tmp_path / "Vol"), "to": "B/a"}]}])
    assert core.validate(cfg) == []     # same folder on two different computers is fine
    jobs = [core.job_config(cfg, cfg.folders[0], t) for t in cfg.folders[0]["targets"]]
    assert [(j.remote_host, j.remote_mode) for j in jobs[:2]] == [("one.local", core.TWO_WAY), ("two.local", core.ONE_WAY)]
    assert jobs[0].remote_enabled and not jobs[0].external_enabled
    assert jobs[2].external_enabled and not jobs[2].remote_enabled and jobs[2].mirror_deletions
    assert core.external_dest(jobs[2]).replace("\\", "/").endswith("Vol/B/a/")
    cfg.folders[0]["targets"][1]["host"] = "one.local"   # now twice to the same place
    assert any("same folder on me@one.local twice" in p for p in core.validate(cfg))


def test_run_backup_with_two_folders_backup_and_mirror(tmp_path, monkeypatch):
    monkeypatch.setenv("URSOSYNC_ENGINE", "python")
    keep, mirror = tmp_path / "src" / "keep", tmp_path / "src" / "mirror"
    for d in (keep, mirror):
        d.mkdir(parents=True)
        (d / "old.txt").write_text("old")
    drive = tmp_path / "drive"
    drive.mkdir()
    cfg = core.Config(external_enabled=True, external_volume=str(drive), external_subfolder="B")
    cfg.add_folder(str(keep), suggest=True)
    cfg.add_folder(str(mirror), core.MIRROR, suggest=True)
    assert core.run_backup(cfg, lambda s: None)
    (keep / "old.txt").unlink()
    (mirror / "old.txt").unlink()
    assert core.run_backup(cfg, lambda s: None)
    assert (drive / "B" / "keep" / "old.txt").exists()          # Backup keeps deleted files
    assert not (drive / "B" / "mirror" / "old.txt").exists()    # Mirror follows the deletion


def test_run_backup_mixes_mirror_and_two_way(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "config_dir", lambda: tmp_path / "cfg")
    one, two = tmp_path / "src" / "one", tmp_path / "src" / "two"
    for d in (one, two):
        d.mkdir(parents=True)
        (d / "a.txt").write_text("a")
    drive = tmp_path / "drive"
    drive.mkdir()
    cfg = core.Config(external_enabled=True, external_volume=str(drive), external_subfolder="B")
    cfg.add_folder(str(one), core.MIRROR, suggest=True)
    cfg.add_folder(str(two), core.SYNC, suggest=True)
    assert core.run_backup(cfg, lambda s: None)
    (drive / "B" / "one" / "extra.txt").write_text("x")   # only in the backup
    (drive / "B" / "two" / "new.txt").write_text("n")     # made on the drive
    (one / "a.txt").unlink()
    (two / "a.txt").unlink()
    assert core.run_backup(cfg, lambda s: None)
    assert not (drive / "B" / "one" / "a.txt").exists() and not (drive / "B" / "one" / "extra.txt").exists()
    assert (two / "new.txt").read_text() == "n"      # two-way brought the new file back here
    assert (two / "a.txt").exists()                  # and never propagates a deletion


def test_parse_denied():
    err = ("find: ./UrsoPICK/BalanceFlow 2027/BalanceFlow_Refined_Icons: Permission denied\n"
           "find: ‘./x/y’: Permission denied\n")
    assert core.parse_denied(err) == (["UrsoPICK/BalanceFlow 2027/BalanceFlow_Refined_Icons", "x/y"], [])
    assert core.parse_denied("ssh: connect to host x: timed out")[1]


@pytest.mark.skipif(sys.platform.startswith("win") or not hasattr(__import__("os"), "geteuid")
                    or __import__("os").geteuid() == 0, reason="needs a non-root POSIX user")
def test_unreadable_folder_is_skipped_not_mirrored_away(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "config_dir", lambda: tmp_path / "cfg")
    monkeypatch.setenv("URSOSYNC_ENGINE", "python")
    src = tmp_path / "src" / "data"
    (src / "locked").mkdir(parents=True)
    (src / "locked" / "f.txt").write_text("f")
    (src / "ok.txt").write_text("o")
    drive = tmp_path / "drive"
    drive.mkdir()
    cfg = core.Config(external_enabled=True, external_volume=str(drive), external_subfolder="B")
    cfg.add_folder(str(src), core.MIRROR, suggest=True)
    assert core.run_backup(cfg, lambda s: None)
    (src / "locked").chmod(0)
    try:
        lines = []
        assert core.run_backup(cfg, lines.append)
        assert any(line.startswith("WARNING: no permission to read locked") for line in lines)
        assert (drive / "B" / "data" / "locked" / "f.txt").exists()   # not deleted from the backup
    finally:
        (src / "locked").chmod(0o755)
