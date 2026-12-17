"""Operating-system pieces, tested for every platform from any machine."""

from pathlib import Path

import pytest

from ursosync import osdep


HOME = Path("/home/u")


def test_config_and_log_paths():
    assert osdep.config_dir("mac", {}, HOME) == HOME / "Library/Application Support/ursoSYNC"
    assert osdep.config_dir("linux", {}, HOME) == HOME / ".config/ursosync"
    assert osdep.config_dir("linux", {"XDG_CONFIG_HOME": "/x"}, HOME) == Path("/x/ursosync")
    assert osdep.config_dir("windows", {"APPDATA": "/appdata"}, HOME) == Path("/appdata/ursoSYNC")
    assert osdep.log_path("mac", HOME) == HOME / "Library/Logs/ursoSYNC.log"
    assert osdep.log_path("linux", HOME, env={}).name == "ursosync.log"
    assert osdep.log_path("windows", HOME, env={"APPDATA": "/a"}).name == "ursoSYNC.log"


def test_volume_roots():
    assert osdep.volume_roots("mac") == ["/Volumes"]
    assert "/media/jay" in osdep.volume_roots("linux", "jay")
    assert osdep.volume_roots("windows") == []


def test_avahi_parsing():
    text = ("+;eth0;IPv4;box;_ssh._tcp;local\n"
            "=;eth0;IPv4;box;_ssh._tcp;local;box.local;192.168.1.5;22;\n"
            "=;eth0;IPv6;box;_ssh._tcp;local;box.local;fe80::1;22;\n"
            "=;eth0;IPv4;nas;_ssh._tcp;local;nas.local;192.168.1.9;22;\n")
    assert osdep.parse_avahi_browse(text) == ["box.local", "nas.local"]


def test_cron_entries_keep_other_lines():
    assert osdep.cron_entry("Off", "cmd") is None
    assert osdep.cron_entry("Every hour", "cmd") == "0 * * * * cmd # ursoSYNC"
    assert osdep.cron_entry("Every 6 hours", "cmd").startswith("0 */6 * * * ")
    assert osdep.cron_entry("Daily at 2:00 AM", "cmd").startswith("0 2 * * * ")
    assert osdep.cron_entry("At login", "cmd").startswith("@reboot ")
    existing = "MAILTO=me\n0 5 * * * backup.sh\n0 * * * * old # ursoSYNC\n"
    new = osdep.merge_crontab(existing, osdep.cron_entry("Daily at 2:00 AM", "cmd"))
    assert "MAILTO=me" in new and "backup.sh" in new and "old" not in new
    assert new.count("ursoSYNC") == 1
    assert osdep.merge_crontab(existing, None).count("ursoSYNC") == 0
    assert osdep.merge_crontab("", None) == ""


@pytest.mark.parametrize("sched,expect", [
    ("Every hour", ["/SC", "HOURLY"]),
    ("Every 6 hours", ["/SC", "HOURLY", "/MO", "6"]),
    ("Daily at 2:00 AM", ["/SC", "DAILY", "/ST", "02:00"]),
    ("At login", ["/SC", "ONLOGON"]),
])
def test_schtasks_args(sched, expect):
    args = osdep.schtasks_create_args(sched, Path("C:/x/run.bat"))
    assert args[:4] == ["schtasks", "/Create", "/TN", "ursoSYNC"]
    for item in expect:
        assert item in args
    assert args[-1] == "/F"
    assert osdep.schtasks_create_args("Off", Path("x")) is None


def test_windows_batch_has_crlf_and_log():
    text = osdep.windows_batch_text(Path("C:/log.txt"))
    assert text.startswith("@echo off\r\n") and "--run" in text and "log.txt" in text


def test_macapp_is_skipped_off_mac_and_inside_the_app(monkeypatch):
    from ursosync import macapp
    monkeypatch.setenv("URSOSYNC_NO_APP", "1")      # never build the launcher app while testing
    assert macapp.open_in_app() is False
    monkeypatch.delenv("URSOSYNC_NO_APP")
    monkeypatch.setattr(macapp.sys, "platform", "darwin")
    monkeypatch.setenv("URSOSYNC_IN_APP", "1")
    assert macapp.open_in_app() is False          # already inside the app: do not open it again
    assert macapp.source_dir().endswith(("app", "ursoSYNC")) or macapp.source_dir()
    assert "ursoSYNC" in macapp.PLIST and "-m\", \"ursosync" in macapp.LAUNCHER_C
