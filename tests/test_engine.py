"""The built-in copy engine (used on Windows / without rsync), tested on an 'external drive'."""

import os

import pytest

from ursosync import core, engine


@pytest.fixture
def pair(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "config_dir", lambda: tmp_path / "cfg")
    monkeypatch.setenv("URSOSYNC_ENGINE", "python")
    src = tmp_path / "A" / "proj"
    src.mkdir(parents=True)
    vol = tmp_path / "Volumes" / "Drive"
    vol.mkdir(parents=True)
    cfg = core.Config(source=str(src), external_enabled=True, external_volume=str(vol),
                      external_subfolder="Backup Folder")
    return cfg, src, vol / "Backup Folder"


def test_engine_is_selected(pair):
    cfg, _, _ = pair
    assert core.engine_name(cfg) == "python"


def test_one_way_copies_and_preserves_mtime(pair):
    cfg, A, B = pair
    (A / "a.txt").write_text("hello")
    (A / "sub dir").mkdir()
    (A / "sub dir" / "b.txt").write_text("deep")
    os.utime(A / "a.txt", (1_600_000_000, 1_600_000_000))
    log = []
    assert core.run_backup(cfg, log.append)
    assert (B / "a.txt").read_text() == "hello"
    assert (B / "sub dir" / "b.txt").read_text() == "deep"
    assert int((B / "a.txt").stat().st_mtime) == 1_600_000_000
    # second run has nothing to do
    log2 = []
    assert core.run_backup(cfg, log2.append)
    assert "0 to copy" in " ".join(log2)


def test_one_way_dry_run_copies_nothing(pair):
    cfg, A, B = pair
    (A / "a.txt").write_text("x")
    log = []
    assert core.run_backup(cfg, log.append, dry_run=True)
    assert not (B / "a.txt").exists()
    assert any("would copy: a.txt" in line for line in log)


def test_mirror_deletions(pair):
    cfg, A, B = pair
    (A / "keep.txt").write_text("k")
    B.mkdir(parents=True)
    (B / "old.txt").write_text("o")
    (B / "gone").mkdir()
    (B / "gone" / "x.txt").write_text("x")
    assert core.run_backup(cfg, lambda s: None)
    assert (B / "old.txt").exists()  # not mirrored by default
    cfg.mirror_deletions = True
    assert core.run_backup(cfg, lambda s: None)
    assert not (B / "old.txt").exists()
    assert not (B / "gone").exists()
    assert (B / "keep.txt").exists()


def test_two_way_with_conflict(pair):
    cfg, A, B = pair
    cfg.external_mode = core.TWO_WAY
    B.mkdir(parents=True)
    (A / "only_a.txt").write_text("a")
    (B / "only_b.txt").write_text("b")
    (A / "both.txt").write_text("base")
    assert core.run_backup(cfg, lambda s: None)
    assert (B / "only_a.txt").read_text() == "a"
    assert (A / "only_b.txt").read_text() == "b"
    (A / "both.txt").write_text("from A!")
    (B / "both.txt").write_text("from B")
    os.utime(A / "both.txt", (2_000_000_000, 2_000_000_000))
    os.utime(B / "both.txt", (1_900_000_000, 1_900_000_000))
    assert core.run_backup(cfg, lambda s: None)
    assert (B / "both.txt").read_text() == "from A!"
    assert any(p.name.startswith("both.txt.conflict-") and p.read_text() == "from B"
               for p in B.iterdir())


def test_unsafe_names_are_ignored(pair):
    cfg, A, B = pair
    assert engine.transfer(cfg, "external", "a2b", ["../evil.txt", "/abs"], lambda s: None)
    assert not (B.parent / "evil.txt").exists()
