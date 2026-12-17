"""ursoSYNC window, PySide6 (Qt): the same step-by-step layout as the other urso tools (ursoUMAP, ursoDATA).

  sidebar                         | page (one at a time, scrolls)
    brand header                  |   title + short description
    STEPS 1-5  (numbered list)    |   "About this step" card
    "Back up now" button          |   Settings card(s) with help text under every option
    TOOLS (Terminal, Problems,    |   buttons + Previous / Next
           Ask Claude, Guide)     |
    text size · Light/Auto/Dark   |
  status bar

All behavior lives in controller.py; this file only builds and updates widgets.
Install:  pip install PySide6
"""

from __future__ import annotations

import sys
from typing import Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QObject, QPoint, QRect, QRectF, QSettings, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QAction, QColor, QFont, QIcon, QKeySequence, QPainter, QPen, QPixmap, QTextCharFormat,
                           QTextCursor)
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame,
                               QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy,
                               QSplitter, QSplitterHandle, QStackedWidget, QStyle, QStyledItemDelegate, QTreeWidgetItem, QVBoxLayout, QWidget)

from . import __version__, brand, core
from .controller import Command, Controller, Layout, filter_commands
from . import palette as P  # only log_tag() is used from here

MAC = sys.platform == "darwin"
MODL = "Cmd" if MAC else "Ctrl"
MONO_FAMILY = "Menlo" if MAC else "Consolas" if sys.platform.startswith("win") else "DejaVu Sans Mono"
BLUE = brand.BLUE

# --------------------------------------------------------------------------------------------- themes
THEMES: Dict[str, Dict[str, str]] = {
    "dark": dict(bg="#1b1c1f", side="#151618", card="#232428", border="#34363b", input="#17181b", fg="#dcdde0",
                 bright="#ffffff", dim="#8b8e96", accent="#4B8BF5", btn="#3B79E0", btn_hover="#5189EA",
                 on_btn="#ffffff", btn2="#2d2f34", btn2_hover="#383b41", sel="#2a4372", hover="#26282d",
                 term="#141517", ok="#6fcf8a", err="#f27f6e", warn="#e0b341", head="#79a8f7",
                 disabled_bg="#2a2b2f", disabled_fg="#6b6e75"),
    "light": dict(bg="#f4f5f8", side="#e9ebf0", card="#ffffff", border="#d3d7de", input="#ffffff", fg="#22262d",
                  bright="#000000", dim="#667085", accent="#2E63CD", btn="#2E63CD", btn_hover="#3D73DD",
                  on_btn="#ffffff", btn2="#e3e6ec", btn2_hover="#d7dbe3", sel="#cfdcf6", hover="#dfe3ea",
                  term="#ffffff", ok="#1d8a3f", err="#c0392b", warn="#9a6b00", head="#2E63CD",
                  disabled_bg="#e6e8ec", disabled_fg="#9aa0aa"),
}
LOG_KEYS = {"err": "err", "ok": "ok", "head": "head", "warn": "warn", "dim": "dim", "": "fg"}
FONT_SCALES = (("A", 0.9), ("A", 1.0), ("A", 1.2))

STEPS = [
    ("folder", "Folder", "Choose what to back up"),
    ("targets", "Targets", "Other computer, external drive"),
    ("options", "Options", "Deletions, drive type, look"),
    ("schedule", "Schedule", "Run it automatically"),
    ("run", "Back up", "Preview, run, watch the log"),
]
TOOLS = [
    ("terminal", "Terminal", "Run a shell command"),
    ("problems", "Problems", "Check the settings"),
    ("assist", "Ask Claude", "Change this app with Claude Code"),
    ("guide", "Guide", "Quick start and shortcuts"),
]
PAGE_IDS = [s[0] for s in STEPS] + [t[0] for t in TOOLS]

GUIDE = """\
ursoSYNC guide

1. On the receiving computer turn on its SSH server: Mac = System Settings > General >
   Sharing > Remote Login; Linux = install and start openssh-server. (Windows can be
   this computer, but not the receiving one.)
2. Step 1 Folder: choose the folder to back up.
3. Step 2 Targets: tick "Other computer", pick it (Scan, or type its name), enter its
   username and folder, then click "Set up secure login..." once. For an external drive,
   tick "External drive" and pick the drive.
4. Pick the mode for each target:
     One-way  - a backup; this computer is the master.
     Two-way  - changes sync both ways; deletions are never propagated; if both sides
                changed a file the older version is kept as name.ext.conflict-<time>.
5. Step 5 Back up: run "Preview (dry run)", read the log, then "Back up now".
6. Step 4 Schedule runs it automatically (hourly, every 6 hours, daily, at login).

Tools
  TERMINAL     type shell commands (whoami, ls, ssh user@host true, rsync -avhn ...)
  PROBLEMS     anything wrong with the current settings
  ASK CLAUDE   describe a change to the app ("make the text bigger") and press Enter. Needs the
               source version (python3 -m ursosync) and Claude Code installed and signed in.
               A restore point is saved first; "Undo last change" goes back and "Restart app"
               shows the result.

Shortcuts (Cmd on a Mac, Ctrl on Windows/Linux)
  Cmd+Shift+P  command palette        Cmd+B  show/hide sidebar
  Cmd+R        back up now            Cmd+Shift+R  preview (dry run)
  Cmd+.        stop                   Cmd+S  save settings
  Ctrl+`       open the terminal

Drag the divider between the sidebar and the page to resize it. Your layout, text size and
Light/Dark choice are remembered between launches.
""".replace("Cmd", MODL)

ABOUT = {
    "folder": ("Pick the folder whose contents you want to keep safe.",
               ("The folder", "Choose a folder", "Its copy"),
               ("Everything inside the folder is copied, including sub-folders. Nothing is changed in the original.",
                "Choose a folder you can recognize, for example Documents/Projects.")),
    "targets": ("Say where the copy goes: another computer, an external drive, or both.",
                ("Source folder", "Copy over SSH / to a drive", "Backup folder"),
                ("One-way makes a backup (this computer is the master). Two-way keeps both sides equal and never "
                 "deletes anything; if both sides changed a file the older one is kept as .conflict.",
                 "Turn on Remote Login (SSH) on the other computer first, then set up the secure login once.")),
    "options": ("Safety and look. Most people keep the defaults.",
                ("Backup", "Rules", "Same backup"),
                ("Mirror deletions makes a one-way backup an exact copy; it is OFF by default so nothing is lost "
                 "by accident. The exFAT option skips file permissions that those drives cannot store.",
                 "Run a Preview first when you turn mirror deletions on.")),
    "schedule": ("Let your computer run the backup for you.",
                 ("Saved settings", "Timer", "Automatic backup"),
                 ("A background job runs the saved settings every hour, 6 hours, day, or at login, even when this "
                  "window is closed. Choose Off to remove it.",
                  "Use Preview once before you turn the schedule on.")),
    "run": ("Check what will happen, then do it.",
            ("Your settings", "rsync / built-in engine", "Backup + log"),
            ("Preview (dry run) lists what would be copied and changes nothing. Back up now does the real copy. "
             "The log shows every file as it goes.",
             "Read the Preview log first. Stop cancels a running backup safely.")),
}


# --------------------------------------------------------------------------------------------- drawing helpers
_CHECK_CACHE: Dict[str, Dict[str, str]] = {}


def check_images(theme: str) -> Dict[str, str]:
    """Draw the check box pictures (rounded box, blue when ticked, white check mark) once per theme as PNG files."""
    if theme in _CHECK_CACHE:
        return _CHECK_CACHE[theme]
    import tempfile
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QImage
    t = THEMES[theme]
    folder = tempfile.mkdtemp(prefix="ursosync-check-")
    specs = {"off": (t["input"], t["dim"], ""), "off_hover": (t["input"], t["fg"], ""),
             "off_dis": (t["disabled_bg"], t["border"], ""), "on": (t["btn"], t["btn"], "#ffffff"),
             "on_hover": (t["btn_hover"], t["btn_hover"], "#ffffff"),
             "on_dis": (t["disabled_bg"], t["border"], t["disabled_fg"])}
    out: Dict[str, str] = {}
    for name, (fill, edge, check) in specs.items():
        for scale, suffix in ((1, ""), (2, "@2x")):
            n = 16 * scale
            img = QImage(n, n, QImage.Format_ARGB32_Premultiplied)
            img.fill(Qt.transparent)
            q = QPainter(img)
            q.setRenderHint(QPainter.Antialiasing)
            q.setPen(QPen(QColor(edge), scale))
            q.setBrush(QColor(fill))
            q.drawRoundedRect(QRectF(scale * 0.5 + 0.5, scale * 0.5 + 0.5, n - scale - 1, n - scale - 1),
                              3.2 * scale, 3.2 * scale)
            if check:
                pen = QPen(QColor(check), 2.0 * scale)
                pen.setCapStyle(Qt.RoundCap)
                pen.setJoinStyle(Qt.RoundJoin)
                q.setPen(pen)
                q.setBrush(Qt.NoBrush)
                q.drawPolyline([QPointF(n * 0.26, n * 0.53), QPointF(n * 0.43, n * 0.70), QPointF(n * 0.76, n * 0.31)])
            q.end()
            img.save(f"{folder}/{name}{suffix}.png")
        out[name] = f"{folder}/{name}.png".replace("\\", "/")
    img = QImage(24, 24, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    q = QPainter(img)
    q.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(t["dim"]), 2.4)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    q.setPen(pen)
    q.drawPolyline([QPointF(6, 9), QPointF(12, 15), QPointF(18, 9)])
    q.end()
    img.save(f"{folder}/chev.png")
    out["chev"] = f"{folder}/chev.png".replace("\\", "/")
    _CHECK_CACHE[theme] = out
    return out


def stylesheet(theme: str, fscale: float) -> str:
    t = THEMES[theme]
    ck = check_images(theme)
    fs = max(10, round(13 * fscale))
    return f"""
* {{ font-size: {fs}px; }}
QWidget {{ background: {t['bg']}; color: {t['fg']}; }}
QMainWindow, QDialog {{ background: {t['bg']}; }}
QScrollArea, QStackedWidget {{ border: none; }}
QFrame#sidebar, QFrame#sidebar QWidget {{ background: {t['side']}; }}
QFrame#sidebar QLabel {{ background: transparent; }}
QFrame#sidebar QPushButton {{ background: {t['btn2']}; }}
QFrame#sidebar QPushButton#primary {{ background: {t['btn']}; color: {t['on_btn']}; }}
QFrame#sidebar QPushButton#primary:hover {{ background: {t['btn_hover']}; }}
QFrame#sidebar QPushButton#primary:disabled {{ background: {t['disabled_bg']}; color: {t['disabled_fg']}; }}
QFrame#sidebar QFrame#seg {{ background: {t['btn2']}; }}
QFrame#sidebar QFrame#seg QPushButton {{ background: transparent; }}
QFrame#sidebar QFrame#seg QPushButton:checked {{ background: {t['accent']}; color: #ffffff; }}
QFrame#sidebar QFrame#seg QPushButton:hover:!checked {{ background: {t['btn2_hover']}; }}
QWidget#plain {{ background: transparent; }}
QLabel {{ background: transparent; }}
QLabel#h1 {{ color: {t['bright']}; font-size: {round(fs * 1.9)}px; font-weight: 700; }}
QLabel#h2 {{ color: {t['bright']}; font-size: {round(fs * 1.15)}px; font-weight: 700; }}
QLabel#dim, QLabel#hint {{ color: {t['dim']}; }}
QLabel#brand {{ color: {t['bright']}; font-size: {round(fs * 1.5)}px; }}
QLabel#sect {{ color: {t['dim']}; font-size: {max(9, fs - 2)}px; font-weight: 700; letter-spacing: 1px; }}
QLabel#flow {{ color: {t['accent']}; font-weight: 600; }}
QFrame#card {{ background: {t['card']}; border: 1px solid {t['border']}; border-radius: 10px; }}
QFrame#about {{ background: {t['card']}; border: 1px solid {t['border']}; border-left: 3px solid {t['accent']};
    border-radius: 8px; }}
QFrame#seg {{ background: {t['btn2']}; border-radius: 7px; }}
QFrame#seg QPushButton {{ background: transparent; border-radius: 6px; padding: 4px 8px; color: {t['dim']}; }}
QFrame#seg QPushButton:checked {{ background: {t['accent']}; color: #ffffff; }}
QFrame#seg QPushButton:hover:!checked {{ background: {t['btn2_hover']}; }}
QLineEdit, QComboBox, QSpinBox {{ background: {t['input']}; border: 1px solid {t['border']}; border-radius: 6px;
    padding: 6px 8px; color: {t['fg']}; selection-background-color: {t['sel']}; selection-color: {t['bright']}; }}
QLineEdit:focus, QComboBox:focus {{ border: 1px solid {t['accent']}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox::down-arrow {{ image: url({ck['chev']}); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{ background: {t['card']}; color: {t['fg']}; selection-background-color: {t['sel']};
    selection-color: {t['bright']}; border: 1px solid {t['border']}; outline: none; }}
QPushButton {{ background: {t['btn2']}; color: {t['fg']}; border: none; border-radius: 7px; padding: 7px 14px; }}
QPushButton:hover {{ background: {t['btn2_hover']}; }}
QPushButton:disabled {{ background: {t['disabled_bg']}; color: {t['disabled_fg']}; }}
QPushButton#primary {{ background: {t['btn']}; color: {t['on_btn']}; font-weight: 700; padding: 8px 16px; }}
QPushButton#primary:hover {{ background: {t['btn_hover']}; }}
QPushButton#primary:disabled {{ background: {t['disabled_bg']}; color: {t['disabled_fg']}; }}
QPushButton#flat {{ background: transparent; color: {t['accent']}; padding: 2px 4px; }}
QPushButton#flat:hover {{ background: {t['hover']}; }}
QCheckBox {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator {{ width: 16px; height: 16px; background: transparent; image: url({ck['off']}); }}
QCheckBox::indicator:hover {{ image: url({ck['off_hover']}); }}
QCheckBox::indicator:checked {{ image: url({ck['on']}); }}
QCheckBox::indicator:checked:hover {{ image: url({ck['on_hover']}); }}
QCheckBox::indicator:disabled {{ image: url({ck['off_dis']}); }}
QCheckBox::indicator:checked:disabled {{ image: url({ck['on_dis']}); }}
QPlainTextEdit {{ background: {t['term']}; border: 1px solid {t['border']}; border-radius: 8px;
    selection-background-color: {t['sel']}; selection-color: {t['bright']}; padding: 6px; }}
QListWidget {{ background: transparent; border: none; outline: none; }}
QTreeWidget {{ background: {t['input']}; border: 1px solid {t['border']}; border-radius: 8px; outline: none; padding: 4px; }}
QTreeWidget::item {{ padding: 3px 2px; }}
QTreeWidget::item:selected {{ background: {t['sel']}; color: {t['bright']}; border-radius: 4px; }}
QTreeWidget::item:hover:!selected {{ background: {t['hover']}; border-radius: 4px; }}
QSplitter::handle {{ background: {t['bg']}; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {t['border']}; min-height: 24px; border-radius: 4px; margin: 2px; }}
QScrollBar::handle:vertical:hover {{ background: {t['dim']}; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {t['border']}; min-width: 24px; border-radius: 4px; margin: 2px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QMenuBar {{ background: {t['side']}; color: {t['fg']}; }}
QMenuBar::item:selected {{ background: {t['hover']}; }}
QMenu {{ background: {t['card']}; color: {t['fg']}; border: 1px solid {t['border']}; }}
QMenu::item {{ padding: 5px 24px; }}
QMenu::item:selected {{ background: {t['sel']}; color: {t['bright']}; }}
QMenu::separator {{ height: 1px; background: {t['border']}; margin: 4px 0; }}
QStatusBar {{ background: {t['side']}; color: {t['dim']}; }}
QStatusBar QLabel {{ background: transparent; color: {t['dim']}; padding: 0 8px; }}
QFrame#palette {{ background: {t['card']}; border: 1px solid {t['border']}; }}
QFrame#palette QListWidget::item {{ padding: 5px 8px; }}
QFrame#palette QListWidget::item:selected {{ background: {t['sel']}; color: {t['bright']}; }}
QToolTip {{ background: {t['card']}; color: {t['fg']}; border: 1px solid {t['border']}; }}
"""


class Bridge(QObject):
    event = Signal(str, object)


class TermLine(QLineEdit):
    """Command line with shell-style history on Up/Down."""
    history_step = Signal(int)

    def keyPressEvent(self, e) -> None:  # noqa: N802
        if e.key() == Qt.Key_Up:
            self.history_step.emit(-1)
        elif e.key() == Qt.Key_Down:
            self.history_step.emit(1)
        else:
            super().keyPressEvent(e)


class NoWheel(QComboBox):
    """A drop-down that ignores the mouse wheel unless it has focus (so scrolling a page never changes a setting)."""

    def wheelEvent(self, e) -> None:  # noqa: N802
        if self.hasFocus():
            super().wheelEvent(e)
        else:
            e.ignore()


class GripHandle(QSplitterHandle):
    """Splitter handle with three small dots so people can see it can be dragged."""

    def paintEvent(self, _e) -> None:  # noqa: N802
        p = QPainter(self)
        t = THEMES[self.window().property("theme") or "dark"] if self.window() else THEMES["dark"]
        p.fillRect(self.rect(), QColor(t["bg"]))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t["border"]))
        cx, cy = self.width() // 2, self.height() // 2
        for dy in (-8, 0, 8):
            p.drawEllipse(QPoint(cx, cy + dy), 1, 1)


class GripSplitter(QSplitter):
    def createHandle(self) -> QSplitterHandle:  # noqa: N802
        return GripHandle(self.orientation(), self)


class NavDelegate(QStyledItemDelegate):
    """One row of the sidebar: numbered circle (blue = open, green = done, red = needs attention), title, subtitle."""

    def __init__(self, win: "Workbench", numbered: bool) -> None:
        super().__init__(win)
        self.win, self.numbered = win, numbered

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        return QSize(option.rect.width(), round(46 * self.win.fscale))

    def paint(self, p: QPainter, option, index) -> None:
        t = THEMES[self.win.theme]
        title, sub = index.data(Qt.UserRole)
        state = index.data(Qt.UserRole + 1) or ""
        sel = bool(index.data(Qt.UserRole + 2))
        hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = option.rect.adjusted(2, 1, -2, -1)
        if sel or hover:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t["sel"] if sel else t["hover"]))
            p.drawRoundedRect(r, 8, 8)
        d = round(24 * self.win.fscale)
        circle = QRect(r.left() + 8, r.center().y() - d // 2, d, d)
        col = {"done": t["ok"], "bad": t["err"]}.get(state, t["accent"] if sel else t["dim"])
        p.setPen(QPen(QColor(col), 1.6))
        p.setBrush(QColor(col) if (sel or state) and self.numbered else Qt.NoBrush)
        if not self.numbered:
            p.setBrush(Qt.NoBrush)
        p.drawEllipse(circle)
        f = QFont(option.font)
        f.setBold(True)
        f.setPixelSize(max(9, round(11 * self.win.fscale)))
        p.setFont(f)
        glyph = {"done": "✓", "bad": "!"}.get(state) or (str(index.row() + 1) if self.numbered else title[:1])
        p.setPen(QColor("#ffffff") if ((sel or state) and self.numbered) else QColor(col))
        p.drawText(circle, Qt.AlignCenter, glyph)
        x = circle.right() + 10
        f2 = QFont(option.font)
        f2.setBold(True)
        f2.setPixelSize(max(10, round(13 * self.win.fscale)))
        p.setFont(f2)
        p.setPen(QColor(t["bright"] if sel else t["fg"]))
        p.drawText(QRect(x, r.top() + 4, r.right() - x - 4, r.height() // 2), Qt.AlignLeft | Qt.AlignVCenter, title)
        f3 = QFont(option.font)
        f3.setPixelSize(max(9, round(11 * self.win.fscale)))
        p.setFont(f3)
        p.setPen(QColor(t["dim"]))
        fm = p.fontMetrics()
        p.drawText(QRect(x, r.top() + r.height() // 2, r.right() - x - 4, r.height() // 2 - 2),
                   Qt.AlignLeft | Qt.AlignVCenter, fm.elidedText(sub, Qt.ElideRight, r.right() - x - 4))
        p.restore()


class RemoteFolderDialog(QDialog):
    """Folder tree of the other computer (like a Finder / Explorer sidebar): click the arrows to open folders.

    Folders are read over the saved secure login, one level at a time, only when you open them.
    """
    loaded = Signal(str, object)

    def __init__(self, parent: QWidget, ctl: Controller, start: str) -> None:
        super().__init__(parent)
        from PySide6.QtWidgets import QTreeWidget
        self.ctl, self.chosen, self._pending = ctl, "", []
        self.setWindowTitle("Choose the folder on the other computer")
        self.resize(600, 520)
        v = QVBoxLayout(self)
        self.path_lbl = QLabel("Connecting…")
        self.path_lbl.setObjectName("flow")
        self.path_lbl.setWordWrap(True)
        v.addWidget(self.path_lbl)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setAnimated(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setIndentation(18)
        self.tree.itemExpanded.connect(self._expanded)
        self.tree.currentItemChanged.connect(self._selected)
        v.addWidget(self.tree, 1)
        self.msg = QLabel("")
        self.msg.setObjectName("dim")
        self.msg.setWordWrap(True)
        v.addWidget(self.msg)
        row = QHBoxLayout()
        self.new = QPushButton("New folder…")
        self.new.clicked.connect(self.new_folder)
        self.login = QPushButton("Set up secure login…")
        self.login.clicked.connect(self._login)
        self.retry = QPushButton("Try again")
        self.retry.clicked.connect(self._start)
        row.addWidget(self.new)
        row.addWidget(self.login)
        row.addWidget(self.retry)
        self.login.hide()
        self.retry.hide()
        row.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        self.ok = QPushButton("Use this folder")
        self.ok.setObjectName("primary")
        self.ok.clicked.connect(self.accept_here)
        row.addWidget(cancel)
        row.addWidget(self.ok)
        v.addLayout(row)
        self._start_path = start
        self.loaded.connect(self._got)
        self._start()

    # --- loading
    def _icon(self):
        return self.style().standardIcon(self.style().StandardPixmap.SP_DirIcon)

    def _fetch(self, path: str) -> None:
        import threading

        def work() -> None:
            try:
                self.loaded.emit(path, self.ctl.remote_dirs(path))
            except Exception as exc:  # noqa: BLE001
                self.loaded.emit(path, str(exc))

        self.setCursor(Qt.BusyCursor)
        threading.Thread(target=work, daemon=True).start()

    def _start(self) -> None:
        self.tree.clear()
        self.retry.hide()
        self.login.hide()
        self.msg.setText("Reading…")
        for b in (self.new, self.ok):
            b.setEnabled(False)
        self._first = True
        self._fetch(self._start_path)      # resolves the starting folder (empty = home) to a full path

    def _make(self, parent, name: str, path: str):
        it = QTreeWidgetItem(parent, [name])
        it.setIcon(0, self._icon())
        it.setData(0, Qt.UserRole, path)
        it.setData(0, Qt.UserRole + 1, False)
        QTreeWidgetItem(it, ["…"])         # placeholder so the arrow is shown
        return it

    def _got(self, asked: str, res) -> None:
        self.unsetCursor()
        if isinstance(res, str):
            self.msg.setText(res if "secure login" in res else "Could not read the other computer: " + res)
            self.path_lbl.setText("Not connected")
            self.login.setVisible("secure login" in res)
            self.retry.show()
            return
        if self._first:                    # first answer: build the root and open down to the start folder
            self._first = False
            here = res["path"]
            self._pending = [c for c in here.split("/") if c]
            root = self._make(self.tree.invisibleRootItem(), "/ (this computer's disk)", "/")
            self.tree.expandItem(root)     # loads "/" through _expanded
            self._goal = here
            return
        item = self._find(asked)
        if item is None:
            return
        item.takeChildren()
        item.setData(0, Qt.UserRole + 1, True)
        base = asked.rstrip("/")
        for d in res["dirs"]:
            self._make(item, d, f"{base}/{d}")
        self.msg.setText("" if self.tree.currentItem() else "Click a folder, then press Use this folder.")
        self.new.setEnabled(True)
        self.ok.setEnabled(True)
        if self._pending:                  # keep opening towards the start folder
            nxt = self._pending.pop(0)
            for i in range(item.childCount()):
                c = item.child(i)
                if c.text(0) == nxt:
                    if self._pending:
                        self.tree.expandItem(c)
                    else:
                        self.tree.setCurrentItem(c)
                        self.tree.scrollToItem(c)
                    break

    def _find(self, path: str):
        from PySide6.QtWidgets import QTreeWidgetItemIterator
        it = QTreeWidgetItemIterator(self.tree)
        while it.value():
            if it.value().data(0, Qt.UserRole) == path:
                return it.value()
            it += 1
        return None

    def _expanded(self, item) -> None:
        if not item.data(0, Qt.UserRole + 1):
            self.msg.setText("Reading…")
            self._fetch(item.data(0, Qt.UserRole))

    def _selected(self, cur, _prev) -> None:
        self.path_lbl.setText(cur.data(0, Qt.UserRole) if cur else "")

    # --- choosing
    def _chosen_path(self) -> str:
        cur = self.tree.currentItem()
        return cur.data(0, Qt.UserRole) if cur else ""

    def _login(self) -> None:
        win = self.parent()
        self.reject()
        win.setup_login()

    def new_folder(self) -> None:
        base = self._chosen_path()
        if not base:
            self.msg.setText("Click the folder where the new folder should go first.")
            return
        name, ok = QInputDialog.getText(self, "New folder", f"Name of the new folder inside {base}\n"
                                        "(it is created during the backup):")
        name = name.strip().strip("/")
        if ok and name and "/" not in name:
            self.chosen = base.rstrip("/") + "/" + name
            self.accept()

    def accept_here(self) -> None:
        p = self._chosen_path()
        if p:
            self.chosen = p
            self.accept()
        else:
            self.msg.setText("Click a folder first.")


# --------------------------------------------------------------------------------------------- window
class Workbench(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.bridge = Bridge()
        self.ctl = Controller(lambda kind, payload: self.bridge.event.emit(kind, payload))
        self.bridge.event.connect(self.on_event)
        self.cfg = self.ctl.cfg
        self.lay = self.ctl.layout
        self.qs = QSettings("ursoSOFT", "ursoSYNC")
        self.appearance = str(self.qs.value("appearance", "auto"))
        if self.appearance not in ("light", "auto", "dark"):
            self.appearance = "auto"
        try:
            self.fscale = float(self.qs.value("fscale", 1.0))
        except (TypeError, ValueError):
            self.fscale = 1.0
        if self.fscale not in [s for _, s in FONT_SCALES]:
            self.fscale = 1.0
        self.theme = self._resolve_theme()
        self.setProperty("theme", self.theme)
        self._loading = True
        self._hist_pos = 0
        self._ran_ok = False
        self._problem_count = 0
        self._text_hist: Dict[int, List[Tuple[str, str]]] = {}
        self._commit_timer = QTimer(self, singleShot=True, interval=250)
        self._commit_timer.timeout.connect(self._commit)
        self.commands = self._command_table()

        self.setWindowTitle(f"ursoSYNC {__version__}")
        self.resize(self.lay.width, self.lay.height)
        self.setMinimumSize(860, 580)
        self.mono = QFont(MONO_FAMILY)
        self.mono.setPixelSize(12)
        self._build()
        self._menus()
        self._load()
        self._loading = False
        self._apply_style()
        self._summary()
        self._term_print("ursoSYNC terminal. Type 'help'.", "dim")
        self._refresh_volumes()
        self._apply_custom_images()
        last = str(self.qs.value("page", "folder"))
        self.go(last if last in PAGE_IDS else "folder")
        QTimer.singleShot(50, self._restore_sizes)

    # ------------------------------------------------------------------ appearance
    def _resolve_theme(self) -> str:
        if self.appearance in ("light", "dark"):
            return self.appearance
        try:
            scheme = QApplication.styleHints().colorScheme()
            return "light" if scheme == Qt.ColorScheme.Light else "dark"
        except Exception:  # noqa: BLE001  (older Qt)
            return "dark"

    def _apply_style(self) -> None:
        self.theme = self._resolve_theme()
        self.setProperty("theme", self.theme)
        app = QApplication.instance()
        app.setStyleSheet(stylesheet(self.theme, self.fscale))
        self._rerender_texts()
        for lst in (self.steps_list, self.tools_list):
            lst.setFixedHeight(round(46 * self.fscale) * lst.count() + 6)
            lst.viewport().update()
        for b, name in self._seg_buttons.items():
            b.setChecked(name == self.appearance)
        for b, s in self._font_buttons.items():
            b.setChecked(s == self.fscale)
        self.hsplit.update()
        for h in range(self.hsplit.count()):
            if self.hsplit.handle(h):
                self.hsplit.handle(h).update()

    def set_appearance(self, mode: str) -> None:
        self.appearance = mode
        self.qs.setValue("appearance", mode)
        self._apply_style()

    def set_fscale(self, scale: float) -> None:
        self.fscale = scale
        self.qs.setValue("fscale", scale)
        self._apply_style()

    # ------------------------------------------------------------------ small widget factories
    def _label(self, text: str, name: str = "", wrap: bool = False) -> QLabel:
        lab = QLabel(text)
        if name:
            lab.setObjectName(name)
        if wrap:
            lab.setWordWrap(True)
        return lab

    def _combo(self, editable: bool = False, items: Optional[List[str]] = None) -> QComboBox:
        c = NoWheel()
        c.setEditable(editable)
        c.setInsertPolicy(QComboBox.NoInsert)
        c.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        if items:
            c.addItems(items)
        return c

    def _row(self, *widgets: QWidget) -> QWidget:
        w = QWidget()
        w.setObjectName("plain")
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        for i, x in enumerate(widgets):
            h.addWidget(x, 1 if i == 0 else 0)
        return w

    def _card(self, title: str = "", name: str = "card") -> Tuple[QFrame, QVBoxLayout]:
        f = QFrame()
        f.setObjectName(name)
        v = QVBoxLayout(f)
        v.setContentsMargins(18, 14, 18, 16)
        v.setSpacing(8)
        if title:
            v.addWidget(self._label(title, "h2"))
        return f, v

    def _field(self, lay: QVBoxLayout, label: str, widget: QWidget, help_text: str = "") -> None:
        """Label above, the control, and help text under it (the same pattern in every urso tool)."""
        if label:
            lay.addWidget(QLabel(f"<b>{label}</b>"))
        lay.addWidget(widget)
        if help_text:
            lay.addWidget(self._label(help_text, "dim", wrap=True))
        lay.addSpacing(6)

    def _check(self, text: str, help_text: str = "") -> Tuple[QCheckBox, QWidget]:
        box = QWidget()
        box.setObjectName("plain")
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        c = QCheckBox(text)
        v.addWidget(c)
        if help_text:
            h = self._label(help_text, "dim", wrap=True)
            h.setContentsMargins(24, 0, 0, 0)
            v.addWidget(h)
        return c, box

    def _segment(self, labels: List[Tuple[str, str]], on_click: Callable[[str], None]) -> Tuple[QFrame, Dict[QPushButton, str]]:
        f = QFrame()
        f.setObjectName("seg")
        h = QHBoxLayout(f)
        h.setContentsMargins(3, 3, 3, 3)
        h.setSpacing(2)
        group = QButtonGroup(f)
        group.setExclusive(True)
        buttons: Dict[QPushButton, str] = {}
        for text, key in labels:
            b = QPushButton(text)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: on_click(k))
            group.addButton(b)
            h.addWidget(b, 1)
            buttons[b] = key
        return f, buttons

    def _text_view(self, mono: bool = True) -> QPlainTextEdit:
        t = QPlainTextEdit()
        t.setReadOnly(True)
        t.setLineWrapMode(QPlainTextEdit.NoWrap)
        t.setMaximumBlockCount(5000)
        if mono:
            t.setFont(self.mono)
        return t

    def _page(self, pid: str, title: str, subtitle: str) -> Tuple[QVBoxLayout, QWidget]:
        """A scrolling page with the title, the dim subtitle and room for cards; returns (layout, scroll area)."""
        body = QWidget()
        v = QVBoxLayout(body)
        v.setContentsMargins(32, 26, 32, 24)
        v.setSpacing(14)
        v.addWidget(self._label(title, "h1"))
        v.addWidget(self._label(subtitle, "dim", wrap=True))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(body)
        self.pages[pid] = scroll
        self.stack.addWidget(scroll)
        return v, scroll

    def _about_card(self, lay: QVBoxLayout, pid: str) -> None:
        text, flow, (what, check) = ABOUT[pid]
        card, v = self._card(name="about")
        head = QHBoxLayout()
        head.addWidget(self._label("About this step", "h2"))
        head.addStretch(1)
        more = QPushButton("Hide")
        more.setObjectName("flat")
        more.setCursor(Qt.PointingHandCursor)
        head.addWidget(more)
        v.addLayout(head)
        body = QWidget()
        body.setObjectName("plain")
        bv = QVBoxLayout(body)
        bv.setContentsMargins(0, 0, 0, 0)
        bv.setSpacing(6)
        bv.addWidget(self._label(text, wrap=True))
        bv.addWidget(self._label("  →  ".join(flow), "flow"))
        bv.addWidget(self._label(f"<b>What it does.</b> {what}", wrap=True))
        bv.addWidget(self._label(f"<b>What to check.</b> {check}", wrap=True))
        v.addWidget(body)
        more.clicked.connect(lambda: (body.setVisible(not body.isVisible()),
                                      more.setText("Hide" if body.isVisible() else "Show")))
        lay.addWidget(card)

    def _nav_buttons(self, lay: QVBoxLayout, pid: str) -> None:
        i = PAGE_IDS.index(pid)
        row = QHBoxLayout()
        if i > 0:
            b = QPushButton("← Previous")
            b.clicked.connect(lambda: self.go(PAGE_IDS[i - 1]))
            row.addWidget(b)
        row.addStretch(1)
        if i < len(STEPS) - 1:
            b = QPushButton(f"Next: {STEPS[i + 1][1]} →")
            b.setObjectName("primary")
            b.clicked.connect(lambda: self.go(PAGE_IDS[i + 1]))
            row.addWidget(b)
        lay.addLayout(row)
        lay.addStretch(1)

    # ------------------------------------------------------------------ building
    def _build(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.hsplit = GripSplitter(Qt.Horizontal)
        self.hsplit.setChildrenCollapsible(False)
        self.hsplit.setHandleWidth(9)
        root.addWidget(self.hsplit)

        self.pages: Dict[str, QWidget] = {}
        self.stack = QStackedWidget()
        self._build_sidebar()
        self.hsplit.addWidget(self.sidebar_scroll)
        self.hsplit.addWidget(self.stack)
        self.hsplit.setStretchFactor(0, 0)
        self.hsplit.setStretchFactor(1, 1)
        self._build_pages()

        sb = self.statusBar()
        sb.setSizeGripEnabled(False)
        self.sb_left = QLabel()
        self.sb_problems = QLabel()
        self.sb_problems.setCursor(Qt.PointingHandCursor)
        self.sb_problems.mousePressEvent = lambda e: self.go("problems")  # type: ignore[method-assign]
        self.sb_msg = QLabel("Ready")
        sb.addWidget(self.sb_left)
        sb.addWidget(self.sb_problems)
        sb.addPermanentWidget(self.sb_msg)

    def _build_sidebar(self) -> None:
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        v = QVBoxLayout(self.sidebar)
        v.setContentsMargins(14, 16, 14, 12)
        v.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(10)
        self.brand_mark = QLabel()
        self.brand_mark.setFixedSize(44, 44)
        head.addWidget(self.brand_mark)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.brand_name = self._label("", "brand")
        self.brand_name.setTextFormat(Qt.RichText)
        col.addWidget(self.brand_name)
        col.addWidget(self._label("Back up & sync folders", "dim"))
        head.addLayout(col, 1)
        v.addLayout(head)
        v.addSpacing(10)

        v.addWidget(self._label("STEPS", "sect"))
        self.steps_list = self._nav_list(STEPS, True)
        v.addWidget(self.steps_list)
        self.btn_side_run = QPushButton("▶  Back up now")
        self.btn_side_run.setObjectName("primary")
        self.btn_side_run.setCursor(Qt.PointingHandCursor)
        self.btn_side_run.clicked.connect(lambda: self.run(False))
        v.addWidget(self.btn_side_run)
        v.addSpacing(10)
        v.addWidget(self._label("TOOLS", "sect"))
        self.tools_list = self._nav_list(TOOLS, False)
        v.addWidget(self.tools_list)
        v.addStretch(1)

        v.addWidget(self._label("TEXT SIZE", "sect"))
        seg, fb = self._segment([("A", "s"), ("A", "m"), ("A", "l")], lambda k: self.set_fscale({"s": 0.9, "m": 1.0, "l": 1.2}[k]))
        self._font_buttons: Dict[QPushButton, float] = {}
        for (b, key), px in zip(fb.items(), (11, 13, 16)):
            b.setStyleSheet(f"font-size: {px}px;")
            b.setToolTip({"s": "Smaller text", "m": "Normal text", "l": "Bigger text"}[key])
            self._font_buttons[b] = {"s": 0.9, "m": 1.0, "l": 1.2}[key]
        v.addWidget(seg)
        v.addWidget(self._label("APPEARANCE", "sect"))
        seg2, self._seg_buttons = self._segment([("☀ Light", "light"), ("Auto", "auto"), ("☾ Dark", "dark")],
                                                self.set_appearance)
        v.addWidget(seg2)
        v.addSpacing(4)
        v.addWidget(self._label(f"ursoSYNC {__version__} · MIT\n© 2026 Ursus (@ursomics)", "dim"))

        self.sidebar_scroll = QScrollArea()
        self.sidebar_scroll.setWidgetResizable(True)
        self.sidebar_scroll.setFrameShape(QFrame.NoFrame)
        self.sidebar_scroll.setWidget(self.sidebar)
        self.sidebar_scroll.setMinimumWidth(230)
        self.sidebar_scroll.setObjectName("sidebar_scroll")
        self.sidebar_scroll.setStyleSheet("QScrollArea#sidebar_scroll { border: none; }")
        self.sidebar_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

    def _nav_list(self, rows, numbered: bool) -> QListWidget:
        lst = QListWidget()
        lst.setItemDelegate(NavDelegate(self, numbered))
        lst.setMouseTracking(True)
        lst.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        lst.setFocusPolicy(Qt.NoFocus)
        lst.setSelectionMode(QListWidget.SingleSelection)
        for pid, title, sub in rows:
            it = QListWidgetItem()
            it.setData(Qt.UserRole, (title, sub))
            it.setData(Qt.UserRole + 1, "")
            it.setData(Qt.UserRole + 3, pid)
            lst.addItem(it)
        lst.itemClicked.connect(lambda it: self.go(it.data(Qt.UserRole + 3)))
        return lst

    def _build_pages(self) -> None:
        # 1 Folder
        v, _ = self._page("folder", "1 · Folder", "Choose the folder you want to back up.")
        self._about_card(v, "folder")
        card, cv = self._card("Settings")
        self.e_source = QLineEdit()
        self.e_source.setPlaceholderText("e.g. /Users/you/Documents/Projects")
        btn = QPushButton("Choose…")
        btn.clicked.connect(self.pick_source)
        self._field(cv, "Folder to back up", self._row(self.e_source, btn),
                    "Everything inside it, including sub-folders, is copied. The original is never changed.")
        v.addWidget(card)
        self._nav_buttons(v, "folder")

        # 2 Targets
        v, _ = self._page("targets", "2 · Targets", "Where should the copy go? Tick one or both.")
        self._about_card(v, "targets")
        card, cv = self._card("Other computer")
        self.chk_remote, box = self._check("Back up to another computer",
                                           "Uses SSH (Remote Login on a Mac, openssh-server on Linux).")
        cv.addWidget(box)
        self.cb_remote_mode = self._combo(items=core.MODES)
        self._field(cv, "Mode", self.cb_remote_mode,
                    "One-way: a backup, this computer is the master. Two-way: both sides stay equal; deletions "
                    "are never propagated.")
        self.cb_host = self._combo(editable=True)
        scan = QPushButton("Scan")
        scan.clicked.connect(self.ctl.scan)
        self._field(cv, "Computer", self._row(self.cb_host, scan),
                    "Pick it from the scan or type its name (for example Jays-MacBook.local).")
        self.cb_user = self._combo(editable=True)
        self._field(cv, "Username", self.cb_user, "The account name on that computer.")
        self.e_rdest = QLineEdit()
        rbrowse = QPushButton("Browse…")
        rbrowse.setToolTip("Look through the folders on the other computer")
        rbrowse.clicked.connect(self.pick_remote)
        self._field(cv, "Folder on that computer (full path)", self._row(self.e_rdest, rbrowse),
                    "Where the copy is stored over there, for example /Users/jay/Backups/Projects. Press Browse… "
                    "to look through that computer (after the secure login is set up).")
        r = QHBoxLayout()
        b = QPushButton("Set up secure login…")
        b.clicked.connect(self.setup_login)
        r.addWidget(b)
        b = QPushButton("Test connection")
        b.clicked.connect(self._test)
        r.addWidget(b)
        r.addStretch(1)
        cv.addLayout(r)
        self.conn_note = self._label("", wrap=True)
        cv.addWidget(self.conn_note)
        self.sum_remote = self._label("", "dim", wrap=True)
        cv.addWidget(self.sum_remote)
        v.addWidget(card)

        card, cv = self._card("External drive")
        self.chk_ext, box = self._check("Back up to an external drive", "A USB or Thunderbolt disk that is plugged in.")
        cv.addWidget(box)
        self.cb_ext_mode = self._combo(items=core.MODES)
        self._field(cv, "Mode", self.cb_ext_mode, "Same meaning as above.")
        self.cb_vol = self._combo(editable=True)
        refresh = QPushButton("↻")
        refresh.setFixedWidth(44)
        refresh.setToolTip("Look for drives again")
        refresh.clicked.connect(self._refresh_volumes)
        vbrowse = QPushButton("Browse…")
        vbrowse.setToolTip("Pick the drive (or any folder) in a file window")
        vbrowse.clicked.connect(self.pick_drive)
        self._field(cv, "Drive", self._row(self.cb_vol, refresh, vbrowse),
                    "Plug the drive in, then press ↻, or press Browse… to pick it in a window.")
        self.e_sub = QLineEdit()
        dbrowse = QPushButton("Browse…")
        dbrowse.setToolTip("Look through the folders on the drive")
        dbrowse.clicked.connect(self.pick_drive_folder)
        self._field(cv, "Folder on drive", self._row(self.e_sub, dbrowse),
                    "A folder name on the drive. It is created if it is missing.")
        self.sum_ext = self._label("", "dim", wrap=True)
        cv.addWidget(self.sum_ext)
        v.addWidget(card)
        self._nav_buttons(v, "targets")

        # 3 Options
        v, _ = self._page("options", "3 · Options", "Safety rules and the look of the app. The defaults are safe.")
        self._about_card(v, "options")
        card, cv = self._card("Backup")
        self.chk_mirror, box = self._check(
            "Mirror deletions (one-way targets only)",
            "Files deleted here are also deleted from the backups. Off by default; run a Preview first.")
        cv.addWidget(box)
        self.chk_exfat, box = self._check(
            "External drive is exFAT/FAT32",
            "Skips file permissions and owners that these drive types cannot store.")
        cv.addWidget(box)
        v.addWidget(card)
        card, cv = self._card("Appearance")
        row = QHBoxLayout()
        for text, fn in (("Choose logo…", lambda: self._pick_image("logo_path")),
                         ("Choose banner…", lambda: self._pick_image("banner_path")),
                         ("Remove both", self._clear_images)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        cv.addLayout(row)
        cv.addWidget(self._label("Your own logo replaces the mark in the sidebar; the banner shows on the Back up "
                                 "page. PNG, JPG, GIF or WebP.", "dim", wrap=True))
        rb = QPushButton("Reset layout")
        rb.clicked.connect(self.reset_layout)
        cv.addWidget(rb, alignment=Qt.AlignLeft)
        v.addWidget(card)
        self._nav_buttons(v, "options")

        # 4 Schedule
        v, _ = self._page("schedule", "4 · Schedule", "Run the saved backup automatically.")
        self._about_card(v, "schedule")
        card, cv = self._card("Settings")
        self.cb_sched = self._combo(items=core.SCHEDULES)
        self._field(cv, "Frequency", self.cb_sched,
                    "Uses launchd on a Mac, cron on Linux and Task Scheduler on Windows. The saved settings run "
                    "even when this window is closed. Choose Off to remove it.")
        b = QPushButton("Apply schedule")
        b.setObjectName("primary")
        b.clicked.connect(lambda: (self._flush(), self.ctl.apply_schedule()))
        cv.addWidget(b, alignment=Qt.AlignLeft)
        v.addWidget(card)
        self._nav_buttons(v, "schedule")

        # 5 Back up
        v, _ = self._page("run", "5 · Back up", "Preview first, then run. Watch the log below.")
        self.banner = QLabel()
        self.banner.setAlignment(Qt.AlignCenter)
        self.banner.hide()
        v.addWidget(self.banner)
        self._about_card(v, "run")
        card, cv = self._card("Your settings")
        self.sum_all = self._label("", wrap=True)
        cv.addWidget(self.sum_all)
        row = QHBoxLayout()
        self.btn_run = QPushButton("Back up now")
        self.btn_run.setObjectName("primary")
        self.btn_run.clicked.connect(lambda: self.run(False))
        self.btn_preview = QPushButton("Preview (dry run)")
        self.btn_preview.clicked.connect(lambda: self.run(True))
        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.ctl.stop)
        for b in (self.btn_run, self.btn_preview, self.btn_stop):
            row.addWidget(b)
        row.addStretch(1)
        cv.addLayout(row)
        cv.addWidget(self._label(f"{MODL}+R run · {MODL}+Shift+R preview · {MODL}+. stop", "dim"))
        v.addWidget(card)
        card, cv = self._card("Log")
        self.log = self._text_view()
        self.log.setMinimumHeight(220)
        cv.addWidget(self.log)
        clear = QPushButton("Clear log")
        clear.clicked.connect(self._clear_log)
        cv.addWidget(clear, alignment=Qt.AlignLeft)
        v.addWidget(card)
        self._nav_buttons(v, "run")

        # tools: Terminal
        v, _ = self._page("terminal", "Terminal", "Run a shell command on this computer (whoami, ls, ssh user@host true …).")
        card, cv = self._card()
        self.term_out = self._text_view()
        self.term_out.setMinimumHeight(300)
        cv.addWidget(self.term_out)
        row = QHBoxLayout()
        self.prompt_lbl = QLabel(self.ctl.prompt())
        self.prompt_lbl.setFont(self.mono)
        self.term_in = TermLine()
        self.term_in.setFont(self.mono)
        self.term_in.returnPressed.connect(self._term_enter)
        self.term_in.history_step.connect(self._term_history)
        row.addWidget(self.prompt_lbl)
        row.addWidget(self.term_in, 1)
        cv.addLayout(row)
        v.addWidget(card)
        v.addStretch(1)

        # tools: Problems
        v, _ = self._page("problems", "Problems", "Anything wrong with the current settings shows up here.")
        card, cv = self._card()
        self.problems_view = self._text_view(mono=False)
        self.problems_view.setMinimumHeight(220)
        cv.addWidget(self.problems_view)
        v.addWidget(card)
        v.addStretch(1)

        # tools: Ask Claude
        v, _ = self._page("assist", "Ask Claude", "Describe a change to this app and Claude Code makes it. A restore point is saved first.")
        card, cv = self._card()
        self.ask_out = self._text_view()
        self.ask_out.setMinimumHeight(260)
        cv.addWidget(self.ask_out)
        self.ask_in = QLineEdit()
        self.ask_in.setPlaceholderText("e.g. make the sidebar wider, or add a dark red theme")
        self.ask_in.returnPressed.connect(self.ask_send)
        cv.addWidget(self.ask_in)
        row = QHBoxLayout()
        self.btn_ask = QPushButton("Send")
        self.btn_ask.setObjectName("primary")
        self.btn_ask.clicked.connect(self.ask_send)
        self.btn_ask_stop = QPushButton("Stop")
        self.btn_ask_stop.setEnabled(False)
        self.btn_ask_stop.clicked.connect(self.ctl.assist_stop)
        self.btn_ask_undo = QPushButton("Undo last change")
        self.btn_ask_undo.clicked.connect(self.ctl.assist_undo)
        self.btn_ask_restart = QPushButton("Restart app")
        self.btn_ask_restart.clicked.connect(self.restart_app)
        self.chk_follow = QCheckBox("follow up on the last change")
        for w in (self.btn_ask, self.btn_ask_stop, self.btn_ask_undo, self.btn_ask_restart, self.chk_follow):
            row.addWidget(w)
        row.addStretch(1)
        cv.addLayout(row)
        v.addWidget(card)
        v.addStretch(1)
        ok, msg = self.ctl.assist_ready()
        self._print(self.ask_out, "Describe a change to this app (shape, colors, layout, wording, features) and "
                                  "Claude Code makes it.", "head")
        self._print(self.ask_out, msg, "dim" if ok else "warn")

        # tools: Guide
        v, _ = self._page("guide", "Guide", "Quick start and keyboard shortcuts.")
        card, cv = self._card()
        guide = self._text_view(mono=False)
        guide.setPlainText(GUIDE)
        guide.setMinimumHeight(420)
        cv.addWidget(guide)
        v.addWidget(card)
        v.addStretch(1)

    # ------------------------------------------------------------------ colored text (re-colored on theme change)
    def _print(self, edit: QPlainTextEdit, text: str, key: str = "fg") -> None:
        key = LOG_KEYS.get(key, key)
        self._text_hist.setdefault(id(edit), []).append((text, key))
        del self._text_hist[id(edit)][:-5000]
        self._emit(edit, text, key)

    def _emit(self, edit: QPlainTextEdit, text: str, key: str) -> None:
        cur = QTextCursor(edit.document())
        cur.movePosition(QTextCursor.End)
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(THEMES[self.theme][key]))
        if edit.document().characterCount() > 1:
            cur.insertBlock()
        cur.insertText(text, fmt)
        edit.setTextCursor(cur)
        edit.ensureCursorVisible()

    def _rerender_texts(self) -> None:
        for edit in (self.log, self.term_out, self.problems_view, self.ask_out):
            hist = self._text_hist.get(id(edit), [])
            edit.clear()
            for text, key in hist:
                self._emit(edit, text, key)
        self.prompt_lbl.setStyleSheet(f"color: {THEMES[self.theme]['head']};")
        pm = QPixmap(brand.mark())
        self._custom_logo_pm = None
        self.brand_name.setText(f"urso<b style='color:{THEMES[self.theme]['accent']}'>SYNC</b>™")
        self._apply_custom_images()

    def _clear_log(self) -> None:
        self.log.clear()
        self._text_hist[id(self.log)] = []

    def ask_send(self) -> None:
        text = self.ask_in.text().strip()
        if text and self.ctl.assist_run(text, resume=self.chk_follow.isChecked()):
            self.ask_in.clear()

    def _ask_event(self, payload) -> None:
        kind, text = payload
        key = {"user": "head", "tool": "dim", "info": "dim", "error": "err", "done": "ok"}.get(kind, "fg")
        prefix = {"user": "› ", "tool": "  · "}.get(kind, "")
        for line in str(text).splitlines() or [""]:
            self._print(self.ask_out, prefix + line, key)

    def about(self) -> None:
        t = THEMES[self.theme]
        box = QMessageBox(self)
        box.setWindowTitle("About ursoSYNC")
        box.setIconPixmap(QPixmap(brand.asset("app_icon_512.png")).scaled(128, 128, Qt.KeepAspectRatio,
                                                                      Qt.SmoothTransformation))
        box.setText(f"<h2>urso<span style='color:{t['accent']}'>SYNC</span>™</h2><p>Version {__version__}</p>"
                    "<p>Back up and sync folders between computers and drives.</p>"
                    f"<p style='color:{t['dim']}'>© 2026 Ursus (@ursomics) · MIT License<br>"
                    "The logo and artwork are not MIT-licensed.</p>")
        box.exec()

    def restart_app(self) -> None:
        import os
        import subprocess
        from . import assist
        env = dict(os.environ, PYTHONPATH=str(assist.app_dir()))
        self.close()
        subprocess.Popen([sys.executable, "-m", "ursosync"], cwd=str(assist.app_dir()), env=env)

    def focus_assist(self) -> None:
        self.go("assist")
        self.ask_in.setFocus()

    def _log_print(self, line: str) -> None:
        self._print(self.log, line, P.log_tag(line))

    def _term_print(self, line: str, key: Optional[str] = None) -> None:
        self._print(self.term_out, line, key or P.log_tag(line))

    # ------------------------------------------------------------------ custom logo / banner
    def _apply_custom_images(self) -> None:
        logo = self.cfg.logo_path if getattr(self.cfg, "logo_path", "") else ""
        pm = QPixmap(logo) if logo else QPixmap()
        if pm.isNull():
            pm = QPixmap(brand.mark())
        self.brand_mark.setPixmap(pm.scaled(44, 44, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        banner = QPixmap(self.cfg.banner_path) if getattr(self.cfg, "banner_path", "") else QPixmap()
        if banner.isNull():
            self.banner.hide()
        else:
            self.banner.setPixmap(banner.scaledToHeight(120, Qt.SmoothTransformation))
            self.banner.show()

    def _pick_image(self, attr: str) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose an image", "",
                                              "Images (*.png *.jpg *.jpeg *.gif *.webp);;All files (*)")
        if path:
            setattr(self.cfg, attr, path)
            self.cfg.save()
            self._apply_custom_images()

    def _clear_images(self) -> None:
        self.cfg.logo_path = self.cfg.banner_path = ""
        self.cfg.save()
        self._apply_custom_images()

    # ------------------------------------------------------------------ config <-> widgets
    def _wire(self) -> None:
        for w in (self.e_source, self.e_rdest, self.e_sub):
            w.textChanged.connect(self._dirty)
        for w in (self.chk_remote, self.chk_ext, self.chk_mirror, self.chk_exfat):
            w.toggled.connect(self._dirty)
        for w in (self.cb_remote_mode, self.cb_ext_mode, self.cb_sched):
            w.currentTextChanged.connect(self._dirty)
        for w in (self.cb_host, self.cb_user, self.cb_vol):
            w.editTextChanged.connect(self._dirty)
        self.cb_host.lineEdit().editingFinished.connect(
            lambda: self.cb_host.setEditText(core.normalize_host(self.cb_host.currentText())))

    def _load(self) -> None:
        self._wire()
        c = self.cfg
        self.e_source.setText(c.source)
        self.chk_remote.setChecked(c.remote_enabled)
        self.cb_remote_mode.setCurrentText(c.remote_mode if c.remote_mode in core.MODES else core.ONE_WAY)
        self.cb_host.addItems(c.known_hosts)
        self.cb_host.setEditText(c.remote_host)
        self.cb_user.addItems(list(dict.fromkeys([core.local_username(), *c.known_users])))
        self.cb_user.setEditText(c.remote_user or core.local_username())
        self.e_rdest.setText(c.remote_dest)
        self.chk_ext.setChecked(c.external_enabled)
        self.cb_ext_mode.setCurrentText(c.external_mode if c.external_mode in core.MODES else core.ONE_WAY)
        self.cb_vol.setEditText(c.external_volume)
        self.e_sub.setText(c.external_subfolder)
        self.chk_mirror.setChecked(c.mirror_deletions)
        self.chk_exfat.setChecked(c.exfat)
        self.cb_sched.setCurrentText(c.schedule if c.schedule in core.SCHEDULES else "Off")

    def _dirty(self, *_a) -> None:
        if not self._loading:
            self._commit_timer.start()

    def _commit(self) -> None:
        c = self.cfg
        c.source = self.e_source.text().strip()
        c.remote_enabled = self.chk_remote.isChecked()
        c.remote_mode = self.cb_remote_mode.currentText()
        c.remote_host = core.normalize_host(self.cb_host.currentText())
        c.remote_user = self.cb_user.currentText().strip()
        c.remote_dest = self.e_rdest.text().strip()
        c.external_enabled = self.chk_ext.isChecked()
        c.external_mode = self.cb_ext_mode.currentText()
        c.external_volume = self.cb_vol.currentText().strip()
        c.external_subfolder = self.e_sub.text().strip()
        c.mirror_deletions = self.chk_mirror.isChecked()
        c.exfat = self.chk_exfat.isChecked()
        c.schedule = self.cb_sched.currentText()
        self.ctl.commit()
        self._summary()

    def _flush(self) -> None:
        if self._commit_timer.isActive():
            self._commit_timer.stop()
            self._commit()

    # ------------------------------------------------------------------ navigation
    def go(self, pid: str) -> None:
        if pid not in self.pages:
            return
        self.stack.setCurrentWidget(self.pages[pid])
        self.qs.setValue("page", pid)
        self._cur = pid
        self._update_nav()

    def _update_nav(self) -> None:
        c = self.cfg
        remote_ok = bool(c.remote_host and c.remote_user and c.remote_dest)
        ext_ok = bool(c.external_volume)
        targets_state = ""
        if (c.remote_enabled and not remote_ok) or (c.external_enabled and not ext_ok):
            targets_state = "bad"
        elif (c.remote_enabled and remote_ok) or (c.external_enabled and ext_ok):
            targets_state = "done"
        states = {"folder": "done" if c.source else "", "targets": targets_state, "options": "done",
                  "schedule": "done" if c.schedule != "Off" else "", "run": "done" if self._ran_ok else ""}
        cur = getattr(self, "_cur", "folder")
        for lst, rows in ((self.steps_list, STEPS), (self.tools_list, TOOLS)):
            for i, (pid, _t, _s) in enumerate(rows):
                it = lst.item(i)
                it.setData(Qt.UserRole + 1, states.get(pid, ""))
                it.setData(Qt.UserRole + 2, pid == cur)
            lst.viewport().update()
        if self._problem_count and self.tools_list.item(1):
            self.tools_list.item(1).setData(Qt.UserRole, (f"Problems ({self._problem_count})", TOOLS[1][2]))
        elif self.tools_list.item(1):
            self.tools_list.item(1).setData(Qt.UserRole, (TOOLS[1][1], TOOLS[1][2]))

    # ------------------------------------------------------------------ commands / menus
    def _command_table(self) -> List[Command]:
        k = lambda s: s.replace("Mod", MODL)  # noqa: E731
        return [
            Command("palette", "Show Command Palette", k("Mod+Shift+P")),
            Command("run", "Run: Back up now", k("Mod+R")),
            Command("preview", "Run: Preview backup (dry run)", k("Mod+Shift+R")),
            Command("stop", "Run: Stop", k("Mod+.")),
            Command("login", "Other computer: Set up secure login"),
            Command("test", "Other computer: Test connection"),
            Command("scan", "Other computer: Scan network for computers"),
            Command("source", "Choose folder to back up"),
            Command("browse_remote", "Other computer: Browse folders on it"),
            Command("save", "Save settings", k("Mod+S")),
            Command("step_folder", "Go to: 1 Folder"),
            Command("step_targets", "Go to: 2 Targets"),
            Command("step_options", "Go to: 3 Options"),
            Command("step_schedule", "Go to: 4 Schedule"),
            Command("step_run", "Go to: 5 Back up (log)"),
            Command("tab_terminal", "Go to: Terminal", "Ctrl+`"),
            Command("tab_problems", "Go to: Problems"),
            Command("tab_assist", "Ask Claude: Change this app with Claude Code"),
            Command("assist_undo", "Ask Claude: Undo last change"),
            Command("assist_restart", "Ask Claude: Restart app"),
            Command("open_help", "Go to: Guide"),
            Command("clear_log", "Clear log"),
            Command("sidebar", "View: Toggle sidebar", k("Mod+B")),
            Command("theme_light", "View: Light theme"),
            Command("theme_auto", "View: Automatic theme"),
            Command("theme_dark", "View: Dark theme"),
            Command("text_bigger", "View: Bigger text"),
            Command("text_smaller", "View: Smaller text"),
            Command("reset_layout", "View: Reset layout"),
            Command("about", "Help: About ursoSYNC"),
            Command("schedule", "Schedule: Apply schedule"),
            Command("quit", "Quit ursoSYNC", k("Mod+Q")),
        ]

    def _bigger(self, d: int) -> None:
        sizes = [s for _, s in FONT_SCALES]
        i = max(0, min(len(sizes) - 1, sizes.index(self.fscale) + d))
        self.set_fscale(sizes[i])

    def run_command(self, cid: str) -> None:
        actions: Dict[str, Callable[[], None]] = {
            "palette": self.palette, "run": lambda: self.run(False), "preview": lambda: self.run(True),
            "stop": self.ctl.stop, "login": self.setup_login, "test": self._test, "scan": self.ctl.scan,
            "source": self.pick_source, "browse_remote": self.pick_remote, "save": self.save,
            "step_folder": lambda: self.go("folder"), "step_targets": lambda: self.go("targets"),
            "step_options": lambda: self.go("options"), "step_schedule": lambda: self.go("schedule"),
            "step_run": lambda: self.go("run"), "tab_terminal": self.focus_terminal,
            "tab_problems": lambda: self.go("problems"), "tab_assist": self.focus_assist,
            "assist_undo": self.ctl.assist_undo, "assist_restart": self.restart_app,
            "open_help": lambda: self.go("guide"), "clear_log": self._clear_log, "sidebar": self.toggle_sidebar,
            "theme_light": lambda: self.set_appearance("light"), "theme_auto": lambda: self.set_appearance("auto"),
            "theme_dark": lambda: self.set_appearance("dark"),
            "text_bigger": lambda: self._bigger(1), "text_smaller": lambda: self._bigger(-1),
            "reset_layout": self.reset_layout, "about": self.about,
            "schedule": lambda: (self._flush(), self.ctl.apply_schedule()), "quit": self.close,
        }
        fn = actions.get(cid)
        if fn:
            fn()

    def _menus(self) -> None:
        keymap = {"palette": "Ctrl+Shift+P", "run": "Ctrl+R", "preview": "Ctrl+Shift+R", "stop": "Ctrl+.",
                  "save": "Ctrl+S", "sidebar": "Ctrl+B", "quit": "Ctrl+Q",
                  "tab_terminal": "Meta+`" if MAC else "Ctrl+`"}
        bar = self.menuBar()

        def menu(label: str, items) -> None:
            m = bar.addMenu(label)
            for item in items:
                if item is None:
                    m.addSeparator()
                    continue
                cid, text = item
                a = QAction(text, self)
                if cid in keymap:
                    a.setShortcut(QKeySequence(keymap[cid]))
                a.triggered.connect(lambda _=False, c=cid: self.run_command(c))
                m.addAction(a)
                self.addAction(a)

        menu("File", [("source", "Choose Folder to Back Up…"), ("save", "Save Settings"), None, ("quit", "Quit")])
        menu("View", [("palette", "Command Palette…"), None, ("step_folder", "1 Folder"), ("step_targets", "2 Targets"),
                      ("step_options", "3 Options"), ("step_schedule", "4 Schedule"), ("step_run", "5 Back up"), None,
                      ("tab_terminal", "Terminal"), ("tab_problems", "Problems"), ("tab_assist", "Ask Claude"), None,
                      ("sidebar", "Toggle Sidebar"), ("theme_light", "Light"), ("theme_auto", "Automatic"),
                      ("theme_dark", "Dark"), ("text_bigger", "Bigger Text"), ("text_smaller", "Smaller Text"), None,
                      ("reset_layout", "Reset Layout")])
        menu("Run", [("run", "Back Up Now"), ("preview", "Preview (Dry Run)"), ("stop", "Stop"), None,
                     ("login", "Set Up Secure Login…"), ("test", "Test Connection"), ("scan", "Scan Network")])
        menu("Help", [("open_help", "Guide"), None, ("about", "About ursoSYNC")])

    def palette(self) -> None:
        t = THEMES[self.theme]
        dlg = QDialog(self, Qt.Popup | Qt.FramelessWindowHint)
        frame = QFrame(dlg)
        frame.setObjectName("palette")
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(frame)
        fl = QVBoxLayout(frame)
        fl.setContentsMargins(8, 8, 8, 8)
        entry = QLineEdit()
        entry.setPlaceholderText("Type a command")
        entry.setStyleSheet(f"QLineEdit {{ font-size: 15px; padding: 7px; border: 1px solid {t['accent']}; }}")
        lw = QListWidget()
        fl.addWidget(entry)
        fl.addWidget(lw)
        width = min(580, self.width() - 80)
        dlg.resize(width, 320)
        dlg.move(self.mapToGlobal(QPoint((self.width() - width) // 2, 50)))
        shown: List[Command] = []

        def refresh() -> None:
            shown[:] = filter_commands(entry.text(), self.commands)
            lw.clear()
            for c in shown:
                lw.addItem(f"{c.title}    {c.keys}" if c.keys else c.title)
            if shown:
                lw.setCurrentRow(0)

        def accept() -> None:
            row = lw.currentRow()
            cid = shown[row].id if 0 <= row < len(shown) else None
            dlg.close()
            if cid and cid != "palette":
                QTimer.singleShot(10, lambda: self.run_command(cid))

        def key(e, orig=entry.keyPressEvent) -> None:
            if e.key() in (Qt.Key_Down, Qt.Key_Up) and shown:
                lw.setCurrentRow(max(0, min(len(shown) - 1, lw.currentRow() + (1 if e.key() == Qt.Key_Down else -1))))
            elif e.key() in (Qt.Key_Return, Qt.Key_Enter):
                accept()
            else:
                orig(e)

        entry.keyPressEvent = key  # type: ignore[method-assign]
        entry.textChanged.connect(refresh)
        lw.itemActivated.connect(lambda _i: accept())
        lw.itemClicked.connect(lambda _i: accept())
        refresh()
        dlg.show()
        entry.setFocus()
        self._palette = dlg

    # ------------------------------------------------------------------ actions
    def pick_source(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Choose the folder to back up")
        if d:
            self.e_source.setText(d)

    def pick_remote(self) -> None:
        self._flush()
        c = self.cfg
        if not (c.remote_user and c.remote_host):
            self.sb_msg.setText("Enter the other computer's name and username first.")
            return
        dlg = RemoteFolderDialog(self, self.ctl, self.e_rdest.text().strip())
        if dlg.exec() and dlg.chosen:
            self.e_rdest.setText(dlg.chosen)

    def pick_drive(self) -> None:
        import os
        start = "/Volumes" if os.path.isdir("/Volumes") else os.path.expanduser("~")
        cur = self.cb_vol.currentText().strip()
        d = QFileDialog.getExistingDirectory(self, "Choose the external drive", cur if os.path.isdir(cur) else start)
        if d:
            self.cb_vol.setEditText(d)

    def pick_drive_folder(self) -> None:
        import os
        vol = self.cb_vol.currentText().strip()
        if not vol or not os.path.isdir(vol):
            self.sb_msg.setText("Choose a plugged-in drive first.")
            return
        start = os.path.join(vol, self.e_sub.text().strip()) if self.e_sub.text().strip() else vol
        d = QFileDialog.getExistingDirectory(self, "Choose the folder on the drive",
                                             start if os.path.isdir(start) else vol)
        if not d:
            return
        rel = os.path.relpath(d, vol)
        if rel.startswith(".."):
            self.sb_msg.setText("Choose a folder on the selected drive.")
        else:
            self.e_sub.setText("" if rel == "." else rel)

    def _refresh_volumes(self) -> None:
        vols = core.list_volumes()
        cur = self.cb_vol.currentText()
        self._loading = True
        self.cb_vol.clear()
        self.cb_vol.addItems(vols)
        self.cb_vol.setEditText(cur or (vols[0] if vols else ""))
        self._loading = False
        if not cur and vols:
            self._dirty()

    def setup_login(self) -> None:
        self._flush()
        c = self.cfg
        if not (c.remote_user and c.remote_host):
            self.sb_msg.setText("Enter the other computer's name and username first (step 2 Targets).")
            self.go("targets")
            return
        pw, ok = QInputDialog.getText(
            self, "Set up secure login",
            f"Enter the login password for {c.remote_user} on {c.remote_host}.\n"
            "It is used once to install a key and is never stored.", QLineEdit.Password)
        if ok and pw:
            self._conn_start("Setting up the secure login…")
            self.ctl.setup_key(pw)

    def _test(self) -> None:
        self._flush()
        self._conn_start("Testing the connection…")
        self.ctl.test_connection()

    def _conn_start(self, text: str) -> None:
        """Show progress under the login buttons (stay on the Targets page; details also go to the Log)."""
        self._conn_wait = True
        self._conn_show(text, "dim")

    def _conn_show(self, text: str, key: str) -> None:
        self.conn_note.setText(text)
        self.conn_note.setStyleSheet(f"color: {THEMES[self.theme][key]}; font-weight: 600;")

    def _conn_line(self, line: str) -> None:
        if not getattr(self, "_conn_wait", False):
            return
        if line.startswith("ERROR"):
            self._conn_wait = False
            self._conn_show("✕ " + line.split(":", 1)[-1].strip() + "  (details: step 5 Back up → Log)", "err")
        elif "Connection test" in line:
            self._conn_wait = False
            self._conn_show("✓ " + line.split(":", 1)[-1].strip() if line.startswith("OK") else "✕ " + line, "ok")

    def save(self) -> None:
        self._flush()
        self.cfg.save()
        self.ctl.save_layout()
        self.sb_msg.setText("Settings saved.")

    def run(self, dry: bool) -> None:
        self._flush()
        if self.ctl.busy:
            return
        if not dry and self.ctl.needs_delete_confirmation():
            r = QMessageBox.question(
                self, "Mirror deletions is ON",
                "Files in one-way backup folders that are not in the source folder will be DELETED.\n\n"
                "Tip: run 'Preview' first.\n\nContinue?")
            if r != QMessageBox.Yes:
                return
        self.go("run")
        self.ctl.run(dry)

    def _term_enter(self) -> None:
        line = self.term_in.text()
        self.term_in.clear()
        self._hist_pos = 0
        self.ctl.terminal_run(line)

    def _term_history(self, step: int) -> None:
        h = self.ctl.history
        if not h:
            return
        self._hist_pos = max(-len(h), min(0, self._hist_pos + step))
        self.term_in.setText(h[self._hist_pos] if self._hist_pos else "")

    def focus_terminal(self) -> None:
        self.go("terminal")
        self.term_in.setFocus()

    # ------------------------------------------------------------------ layout
    def _restore_sizes(self) -> None:
        total = max(self.hsplit.width(), 1000)
        w = min(max(self.lay.sidebar_width, 240), 420)
        self.hsplit.setSizes([w, max(300, total - w)])
        self.sidebar_scroll.setVisible(self.lay.sidebar_visible)

    def toggle_sidebar(self) -> None:
        self.lay.sidebar_visible = not self.lay.sidebar_visible
        self.sidebar_scroll.setVisible(self.lay.sidebar_visible)
        if self.lay.sidebar_visible:
            self._restore_sizes()

    def reset_layout(self) -> None:
        self.lay.sidebar_width = Layout().sidebar_width
        self.lay.sidebar_visible = True
        self._restore_sizes()
        self.sb_msg.setText("Layout reset.")

    def closeEvent(self, event) -> None:  # noqa: N802
        self._flush()
        sizes = self.hsplit.sizes()
        if self.lay.sidebar_visible and sizes and sizes[0] > 50:
            self.lay.sidebar_width = sizes[0]
        self.lay.width, self.lay.height = self.width(), self.height()
        self.ctl.save_layout()
        super().closeEvent(event)

    # ------------------------------------------------------------------ status / events
    def _summary(self) -> None:
        c = self.cfg
        remote = f"{c.remote_user}@{c.remote_host}" if c.remote_user and c.remote_host else "not set up"
        ext = c.external_volume.replace("/Volumes/", "") if c.external_volume else "no drive chosen"
        self.sum_remote.setText(f"Status: {remote}" if c.remote_enabled else "Status: off")
        self.sum_ext.setText(f"Status: {ext}" if c.external_enabled else "Status: off")

        def line(on: bool, mode: str, text: str) -> str:
            return f"{text} ({mode.lower()})" if on else f"{text}: off"

        self.sb_left.setText(f"⇄ {line(c.remote_enabled, c.remote_mode, 'Other')}   "
                             f"▣ {line(c.external_enabled, c.external_mode, 'Drive')}   ◷ {c.schedule}")
        self.sum_all.setText("<br>".join([
            f"<b>Folder:</b> {c.source or 'not chosen yet (step 1)'}",
            f"<b>Other computer:</b> {remote + ' · ' + c.remote_mode if c.remote_enabled else 'off'}",
            f"<b>External drive:</b> {ext + ' · ' + c.external_mode if c.external_enabled else 'off'}",
            f"<b>Schedule:</b> {c.schedule}"]))
        self._update_nav()

    def _show_problems(self, problems: List[str]) -> None:
        self.problems_view.clear()
        self._text_hist[id(self.problems_view)] = []
        if problems:
            for p in problems:
                self._print(self.problems_view, "✕ " + p, "err")
        else:
            self._print(self.problems_view, "✓ No problems found.", "ok")
        self._problem_count = len(problems)
        self.sb_problems.setText(f"⚠ {len(problems)}" if problems else "✓")
        self._update_nav()

    def on_event(self, kind: str, payload: object) -> None:
        if kind == "log":
            self._log_print(str(payload))
            self._conn_line(str(payload))
        elif kind == "term":
            self._term_print(str(payload))
        elif kind == "term_clear":
            self.term_out.clear()
            self._text_hist[id(self.term_out)] = []
        elif kind == "term_ready":
            self.prompt_lbl.setText(self.ctl.prompt())
        elif kind == "status":
            self.sb_msg.setText(str(payload))
        elif kind == "hosts":
            hosts = list(payload)  # type: ignore[arg-type]
            cur = self.cb_host.currentText()
            self._loading = True
            self.cb_host.clear()
            self.cb_host.addItems(list(dict.fromkeys(hosts + self.cfg.known_hosts)))
            self.cb_host.setEditText(cur or (hosts[0] if hosts else ""))
            self._loading = False
            self._dirty()
            self.sb_msg.setText(f"Found {len(hosts)} computer(s) offering SSH." if hosts
                                else "No computers found. Is its SSH server on? Type the name instead.")
        elif kind == "busy":
            busy = bool(payload)
            for b in (self.btn_run, self.btn_preview, self.btn_side_run):
                b.setEnabled(not busy)
            self.btn_stop.setEnabled(busy)
            if busy:
                self.sb_msg.setText("Working…")
        elif kind == "done":
            self._ran_ok = bool(payload)
            self.sb_msg.setText("Finished." if payload else "Finished with problems. See the log.")
            self._update_nav()
        elif kind == "problems":
            self._show_problems(list(payload))  # type: ignore[arg-type]
        elif kind == "assist":
            self._ask_event(payload)
        elif kind == "assist_busy":
            busy = bool(payload)
            self.btn_ask.setEnabled(not busy)
            self.btn_ask_undo.setEnabled(not busy)
            self.btn_ask_stop.setEnabled(busy)
            if busy:
                self.sb_msg.setText("Claude Code is working…")


def _app_icon() -> QIcon:
    """Transparent U-bear mark (like ursoUMAP): used for the Dock and every window."""
    from pathlib import Path
    for name in ("ursoSYNC-mark-1024.png", "ursoSYNC-mark-256.png"):
        f = Path(brand.asset("brand", name))
        if f.exists():
            return QIcon(str(f))
    return QIcon(brand.asset("app_icon.png"))


def _mac_app_name(name: str) -> None:
    """Show `name` instead of "python3" in the macOS Dock and menu bar (a plain python process has no .app bundle).
    Must run before QApplication is created."""
    if sys.platform != "darwin":
        return
    try:
        import ctypes
        import ctypes.util
        objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
        ctypes.cdll.LoadLibrary(ctypes.util.find_library("Foundation"))
        objc.objc_getClass.restype = objc.sel_registerName.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = objc.sel_registerName.argtypes = [ctypes.c_char_p]
        vp = ctypes.c_void_p

        def send(res, *args):
            return ctypes.cast(objc.objc_msgSend, ctypes.CFUNCTYPE(res, vp, vp, *args))

        sel = objc.sel_registerName
        nsstr = lambda t: send(vp, ctypes.c_char_p)(objc.objc_getClass(b"NSString"),  # noqa: E731
                                                    sel(b"stringWithUTF8String:"), t.encode())
        bundle = send(vp)(objc.objc_getClass(b"NSBundle"), sel(b"mainBundle"))
        info = send(vp)(bundle, sel(b"infoDictionary"))
        if info:
            send(None, vp, vp)(info, sel(b"setObject:forKey:"), nsstr(name), nsstr("CFBundleName"))
    except Exception:  # noqa: BLE001  (cosmetic only)
        pass


def main() -> None:
    _mac_app_name("ursoSYNC")
    QApplication.setApplicationName("ursoSYNC")
    QApplication.setApplicationDisplayName("ursoSYNC")
    QApplication.setOrganizationName("ursoSOFT")
    app = QApplication.instance() or QApplication(sys.argv)
    app.setWindowIcon(_app_icon())
    app.setStyle("Fusion")
    win = Workbench()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
