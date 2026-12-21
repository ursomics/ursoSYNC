"""Smoke tests for the PySide6 window. Skipped when PySide6 is not installed."""
import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from ursosync import core  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    return app


def pump(app, seconds=0.3):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


@pytest.fixture
def win(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(core, "config_dir", lambda: tmp_path / "cfg")
    monkeypatch.setattr(core, "list_volumes", lambda *a, **k: [])
    QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, str(tmp_path / "qs"))
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "qs"))
    from ursosync import gui_qt
    w = gui_qt.Workbench()
    w.show()
    pump(qapp)
    yield w
    w.close()


def test_starts_on_folder_step_with_all_pages(win):
    from ursosync import gui_qt
    assert win.stack.currentWidget() is win.pages["folder"]
    assert set(win.pages) == set(gui_qt.PAGE_IDS) | {"targets"}   # "targets" is part of page 1 now
    assert win.steps_list.count() == 4 and win.tools_list.count() == 4


def test_commands_switch_pages(win):
    win.run_command("step_targets")
    assert win.stack.currentWidget() is win.pages["folder"] is win.pages["targets"]
    win.run_command("open_help")
    assert win.stack.currentWidget() is win.pages["guide"]
    win.run_command("tab_terminal")
    assert win.stack.currentWidget() is win.pages["terminal"]


def test_toggle_sidebar(win):
    win.run_command("sidebar")
    assert win.lay.sidebar_visible is False and not win.sidebar_scroll.isVisible()
    win.run_command("sidebar")
    assert win.lay.sidebar_visible is True and win.sidebar_scroll.isVisible()


def test_theme_and_text_size_are_remembered(win, qapp):
    from ursosync import gui_qt
    win.run_command("theme_light")
    assert win.theme == "light" and win.appearance == "light"
    assert "#f4f5f8" in qapp.styleSheet()
    win.run_command("text_bigger")
    assert win.fscale == 1.2
    w2 = gui_qt.Workbench()
    assert w2.appearance == "light" and w2.fscale == 1.2
    w2.close()


def test_log_text_survives_theme_change(win):
    win._log_print("ERROR: something")
    win.run_command("theme_dark")
    win.run_command("theme_light")
    assert "ERROR: something" in win.log.toPlainText()


def test_terminal_runs_command(win, qapp):
    win.run_command("tab_terminal")
    win.term_in.setText("echo hi-from-terminal")
    win._term_enter()
    pump(qapp, 1.5)
    assert "hi-from-terminal" in win.term_out.toPlainText()


def test_settings_flow_into_config_and_problems(win, qapp):
    win.cfg.set_folders([{"path": "/definitely/not/here", "targets": [{"kind": "drive", "to": "B"}]}])
    win._render_folders()
    win._commit()
    pump(qapp)
    assert win.cfg.source == "/definitely/not/here"
    assert "Choose the external drive" in win.problems_view.toPlainText()
    assert "does not exist" in win.problems_view.toPlainText()
    assert win.tools_list.item(1).data(0x100)[0].startswith("Problems (")
    assert win.steps_list.item(0).data(0x101) == "bad"   # step 1: a target is on but incomplete


def test_run_button_states_follow_busy(win):
    win.on_event("busy", True)
    assert not win.btn_run.isEnabled() and win.btn_stop.isEnabled() and not win.btn_side_run.isEnabled()
    win.on_event("busy", False)
    win.on_event("done", True)
    assert win.btn_run.isEnabled() and win.steps_list.item(3).data(0x101) == "done"


def test_palette_filter_and_run(win, qapp):
    win.palette()
    pump(qapp, 0.2)
    from PySide6.QtWidgets import QLineEdit, QListWidget
    dlg = win._palette
    entry, lw = dlg.findChild(QLineEdit), dlg.findChild(QListWidget)
    entry.setText("go to: guide")
    assert lw.count() == 1
    lw.itemActivated.emit(lw.item(0))
    pump(qapp, 0.4)
    assert win.stack.currentWidget() is win.pages["guide"]


def test_dropped_folders_are_added_with_their_own_rule(win, qapp, tmp_path):
    from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
    from PySide6.QtGui import QDropEvent
    a, b = tmp_path / "Projects" / "Alpha", tmp_path / "Projects" / "Beta"
    a.mkdir(parents=True)
    b.mkdir()
    (tmp_path / "note.txt").write_text("x")
    md = QMimeData()
    md.setUrls([QUrl.fromLocalFile(str(p)) for p in (a, b, tmp_path / "note.txt")])
    win.dropEvent(QDropEvent(QPointF(5, 5), Qt.CopyAction, md, Qt.LeftButton, Qt.NoModifier))
    pump(qapp, 0.3)
    assert [os.path.normpath(f["path"]) for f in win.cfg.folders] == [str(a), str(b)]   # the file was skipped
    assert "note.txt" in win.sb_msg.text()
    win._add_target(1, core.REMOTE)
    win._add_target(1, core.DRIVE)
    win._set_target(1, 0, "rule", "Two-way")
    win._set_target(1, 1, "rule", "Mirror")
    win._remove_folder(0)
    win._commit()
    f = core.Config.load().folders[0]
    assert os.path.normpath(f["path"]) == str(b) and [(t["kind"], t["rule"]) for t in f["targets"]] == [("remote", "Two-way"),
                                                                                      ("drive", "Mirror")]


def test_mouse_wheel_never_changes_a_drop_down(win, qapp):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    box = win.cb_sched
    box.setCurrentIndex(0)
    box.setFocus()
    ev = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, -120), Qt.NoButton, Qt.NoModifier,
                     Qt.NoScrollPhase, False)
    box.wheelEvent(ev)
    assert box.currentIndex() == 0 and not ev.isAccepted()


def test_targets_can_be_added_and_removed_per_folder(win, qapp, tmp_path):
    from PySide6.QtWidgets import QComboBox, QLineEdit
    a = tmp_path / "Docs" / "Alpha"
    a.mkdir(parents=True)
    win.cfg.set_folders([{"path": str(a), "targets": [
        {"kind": "remote", "user": "me", "host": "one.local", "to": "/Users/me/Backups/Alpha"}]}])
    win._render_folders()
    win._add_target(0, core.REMOTE)            # a second computer for the same folder
    pump(qapp, 0.2)
    second = win.findChild(QLineEdit, "to_0_1")
    assert second.text() == "/Users/me/Backups/Alpha 2"   # suggested next to the first one, not on top of it
    win.findChild(QComboBox, "host_0_1").setEditText("two.local")
    second.setText("/Users/me/Copies/Alpha")
    win._commit()
    t = core.Config.load().folders[0]["targets"]
    assert [(x["host"], x["to"]) for x in t] == [("one.local", "/Users/me/Backups/Alpha"),
                                                 ("two.local", "/Users/me/Copies/Alpha")]
    win._remove_target(0, 0)
    win._commit()
    assert [x["host"] for x in core.Config.load().folders[0]["targets"]] == ["two.local"]
