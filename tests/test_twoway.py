import os
import shutil

import pytest

from ursosync import core


def m(size, mtime):
    return (size, mtime)


# ------------------------------------------------------------------ planning (pure logic)

def test_new_files_copy_to_the_other_side():
    plan = core.plan_two_way({"a": m(1, 100)}, {"b": m(2, 100)}, {})
    assert plan.a_to_b == ["a"] and plan.b_to_a == ["b"] and not plan.conflicts_a_wins


def test_identical_files_are_ignored():
    plan = core.plan_two_way({"a": m(1, 100)}, {"a": m(1, 101)}, {"a": m(1, 100)})  # within 2 s
    assert plan.empty()


def test_only_one_side_changed_since_last_sync():
    last = {"x": m(1, 100), "y": m(1, 100)}
    plan = core.plan_two_way({"x": m(5, 200), "y": m(1, 100)}, {"x": m(1, 100), "y": m(9, 300)}, last)
    assert plan.a_to_b == ["x"] and plan.b_to_a == ["y"] and not plan.conflicts_a_wins


def test_both_changed_is_a_conflict_newest_wins():
    last = {"x": m(1, 100), "y": m(1, 100)}
    a = {"x": m(5, 300), "y": m(5, 200)}
    b = {"x": m(6, 250), "y": m(6, 400)}
    plan = core.plan_two_way(a, b, last)
    assert plan.conflicts_a_wins == ["x"] and plan.conflicts_b_wins == ["y"]


def test_no_history_and_different_is_a_conflict():
    plan = core.plan_two_way({"x": m(1, 100)}, {"x": m(2, 200)}, {})
    assert plan.conflicts_b_wins == ["x"]


def test_deleted_files_are_not_propagated():
    # "gone" was synced before, deleted on side A -> comes back from B, never deleted from B
    last = {"gone": m(1, 100)}
    plan = core.plan_two_way({}, {"gone": m(1, 100)}, last)
    assert plan.b_to_a == ["gone"] and not plan.a_to_b


def test_parse_remote_listing():
    text = "1730000000 12 ./a b.txt\n1730000001 5 ./sub/c.txt\n1730000002 1 ./.DS_Store\nnoise\n"
    assert core.parse_remote_listing(text) == {"a b.txt": (12, 1730000000), "sub/c.txt": (5, 1730000001)}


# ------------------------------------------------------------------ end to end (external-drive style, local)

pytestmark_rsync = pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync not installed")


@pytest.fixture
def pair(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "config_dir", lambda: tmp_path / "cfg")
    src = tmp_path / "A" / "proj"
    src.mkdir(parents=True)
    vol = tmp_path / "Volumes" / "Drive"
    vol.mkdir(parents=True)
    cfg = core.Config(source=str(src), external_enabled=True, external_volume=str(vol),
                      external_subfolder="Sync Folder", external_mode=core.TWO_WAY)
    dest = vol / "Sync Folder"
    dest.mkdir()
    return cfg, src, dest


def set_mtime(path, t):
    os.utime(path, (t, t))


@pytestmark_rsync
def test_two_way_end_to_end(pair):
    cfg, A, B = pair
    log = []
    (A / "only_a.txt").write_text("a")
    (B / "only_b.txt").write_text("b")
    (A / "sub").mkdir()
    (A / "sub" / "deep file.txt").write_text("deep")

    assert core.run_backup(cfg, log.append)
    assert (B / "only_a.txt").read_text() == "a"
    assert (A / "only_b.txt").read_text() == "b"
    assert (B / "sub" / "deep file.txt").read_text() == "deep"

    # edit on one side only -> propagates, no conflict file
    (A / "only_a.txt").write_text("a2")
    set_mtime(A / "only_a.txt", 1_800_000_000)
    assert core.run_backup(cfg, log.append)
    assert (B / "only_a.txt").read_text() == "a2"
    assert not list(B.glob("*.conflict-*"))

    # delete on one side -> NOT deleted on the other, and it comes back
    (A / "only_b.txt").unlink()
    assert core.run_backup(cfg, log.append)
    assert (B / "only_b.txt").exists() and (A / "only_b.txt").exists()

    # both sides edited -> newest wins, older kept with a conflict suffix
    (A / "only_a.txt").write_text("from A")
    set_mtime(A / "only_a.txt", 1_800_000_100)
    (B / "only_a.txt").write_text("from B newer")
    set_mtime(B / "only_a.txt", 1_800_000_200)
    assert core.run_backup(cfg, log.append)
    assert (A / "only_a.txt").read_text() == "from B newer"
    assert (B / "only_a.txt").read_text() == "from B newer"
    conflicts = list(A.glob("only_a.txt.conflict-*")) + list(B.glob("only_a.txt.conflict-*"))
    assert conflicts and conflicts[0].read_text() == "from A"
    # the kept copy is shared on the next sync
    assert core.run_backup(cfg, log.append)
    assert list(A.glob("only_a.txt.conflict-*")) and list(B.glob("only_a.txt.conflict-*"))


@pytestmark_rsync
def test_two_way_dry_run_changes_nothing(pair):
    cfg, A, B = pair
    (A / "x.txt").write_text("x")
    assert core.run_backup(cfg, lambda s: None, dry_run=True)
    assert not (B / "x.txt").exists()
