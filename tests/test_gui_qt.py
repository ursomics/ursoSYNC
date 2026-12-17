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
    assert set(win.pages) == set(gui_qt.PAGE_IDS)
    assert win.steps_list.count() == 5 and win.tools_list.count() == 4


def test_commands_switch_pages(win):
    win.run_command("step_targets")
    assert win.stack.currentWidget() is win.pages["targets"]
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
    win.e_source.setText("/definitely/not/here")
    win.chk_ext.setChecked(True)
    win._commit()
    pump(qapp)
    assert win.cfg.source == "/definitely/not/here" and win.cfg.external_enabled
    assert "does not exist" in win.problems_view.toPlainText()
    assert win.tools_list.item(1).data(0x100)[0].startswith("Problems (")
    assert win.steps_list.item(1).data(0x101) == "bad"   # step 2: a target is on but incomplete


def test_run_button_states_follow_busy(win):
    win.on_event("busy", True)
    assert not win.btn_run.isEnabled() and win.btn_stop.isEnabled() and not win.btn_side_run.isEnabled()
    win.on_event("busy", False)
    win.on_event("done", True)
    assert win.btn_run.isEnabled() and win.steps_list.item(4).data(0x101) == "done"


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
