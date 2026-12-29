"""Launch the verified Qt assistant independently of the Tk event loop."""

import ctypes
import os
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

from .palette import (
    APPROVED_BACKGROUND, APPROVED_BLUE, APPROVED_BORDER, APPROVED_HOVER,
    APPROVED_MUTED, APPROVED_SELECTED, APPROVED_SURFACE, APPROVED_TEXT,
)
from .piper_tts import discover_piper_voices, piper_search_folders


VOICE_NAME = "en_GB-cori-high.onnx"
ASSISTANT_ARGUMENT = "--prompted-bp-assistant"


def find_baseline_voice():
    folders = piper_search_folders()
    localappdata = os.environ.get("LOCALAPPDATA")
    if localappdata and not getattr(sys, "frozen", False):
        folders.insert(
            0, Path(localappdata) / "Programs" / "Mea Tabula Beta" / "_internal" / "bp_app" / "piper"
        )
    errors = []
    for folder in folders:
        voices, error = discover_piper_voices([folder])
        if error:
            errors.append(error)
        for voice in voices:
            if Path(voice["model"]).name.casefold() == VOICE_NAME.casefold():
                return Path(voice["executable"]), Path(voice["model"])
    detail = f" {'; '.join(errors)}" if errors else ""
    raise RuntimeError(f"The app's Piper installation does not contain {VOICE_NAME}.{detail}")


def _add_metric_icon(window, heading_text, icon_name, accessible_name, pixmap):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

    heading = next(
        (label for label in window.findChildren(QLabel) if label.text() == heading_text),
        None,
    )
    if heading is None:
        raise RuntimeError(f"Could not locate the assistant's {heading_text} heading.")

    container = QWidget(window)
    if window.layout().replaceWidget(heading, container) is None:
        raise RuntimeError(f"Could not position the assistant's {heading_text} icon.")
    row = QHBoxLayout(container)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(5)
    row.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon = QLabel(container)
    icon.setObjectName(icon_name)
    icon.setPixmap(pixmap)
    icon.setAccessibleName(accessible_name)
    row.addWidget(icon)
    row.addWidget(heading)


def add_session_stopwatch(window):
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QPainter, QPen, QPixmap

    pixmap = QPixmap(36, 36)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(APPROVED_MUTED), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawEllipse(QRectF(2.5, 4, 13, 13))
    painter.drawLine(QPointF(7, 1.5), QPointF(11, 1.5))
    painter.drawLine(QPointF(9, 1.5), QPointF(9, 4))
    painter.drawLine(QPointF(14, 4), QPointF(15, 3))
    painter.drawLine(QPointF(9, 7), QPointF(9, 10.5))
    painter.drawLine(QPointF(9, 10.5), QPointF(12, 12))
    painter.end()
    _add_metric_icon(window, "Session left", "sessionStopwatchIcon", "Stopwatch", pixmap)


def add_breathing_icon(window):
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap

    pixmap = QPixmap(36, 36)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(APPROVED_MUTED), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(9, 2), QPointF(9, 7))
    painter.drawLine(QPointF(9, 7), QPointF(6.5, 9))
    painter.drawLine(QPointF(9, 7), QPointF(11.5, 9))
    left = QPainterPath(QPointF(7, 6))
    left.cubicTo(4, 5, 2, 9, 2, 12.5)
    left.cubicTo(2, 15.5, 4, 16, 6, 15)
    left.cubicTo(7.5, 14.3, 7.5, 10, 7, 6)
    painter.drawPath(left)
    right = QPainterPath(QPointF(11, 6))
    right.cubicTo(14, 5, 16, 9, 16, 12.5)
    right.cubicTo(16, 15.5, 14, 16, 12, 15)
    right.cubicTo(10.5, 14.3, 10.5, 10, 11, 6)
    painter.drawPath(right)
    painter.end()
    _add_metric_icon(window, "Breathing rate", "breathingRateIcon", "Breathing", pixmap)


def add_cycles_icon(window):
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QPainter, QPen, QPixmap

    pixmap = QPixmap(36, 36)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(APPROVED_MUTED), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawArc(QRectF(3, 3, 12, 12), 30 * 16, 140 * 16)
    painter.drawArc(QRectF(3, 3, 12, 12), 210 * 16, 140 * 16)
    painter.drawLine(QPointF(3.1, 8), QPointF(2, 5.5))
    painter.drawLine(QPointF(3.1, 8), QPointF(5.5, 7))
    painter.drawLine(QPointF(14.9, 10), QPointF(16, 12.5))
    painter.drawLine(QPointF(14.9, 10), QPointF(12.5, 11))
    painter.end()
    _add_metric_icon(window, "Cycles", "cyclesIcon", "Cycles", pixmap)


def apply_approved_theme(window):
    from PySide6.QtWidgets import QFrame, QLabel

    # Polish the baseline stylesheet first so Qt refreshes it before the window is shown.
    window.ensurePolished()
    window.setObjectName("replacementAssistantTest")
    window.begin_button.setObjectName("assistantPrimary")
    window.setStyleSheet(f"""
        QWidget#replacementAssistantTest, QWidget#assistantContent {{
            background: {APPROVED_BACKGROUND}; color: {APPROVED_TEXT};
            font-family: "Segoe UI", Arial;
        }}
        QLabel {{ background: transparent; color: {APPROVED_TEXT}; }}
        QLabel#muted {{ color: {APPROVED_MUTED}; }}
        QPushButton {{
            background: {APPROVED_SURFACE}; color: {APPROVED_TEXT};
            border: 1px solid {APPROVED_BORDER}; border-radius: 4px; padding: 10px;
        }}
        QPushButton:hover {{ background: {APPROVED_HOVER}; border-color: #87ace3; }}
        QPushButton:checked {{
            background: {APPROVED_SELECTED}; color: {APPROVED_BLUE}; font-weight: bold;
        }}
        QPushButton:disabled {{ background: #edf1f5; color: #707880; }}
        QPushButton#assistantPrimary {{
            background: {APPROVED_BLUE}; color: white; border-color: {APPROVED_BLUE};
        }}
        QPushButton#assistantPrimary:hover {{ background: #0057c8; border-color: #0057c8; }}
        QPushButton#assistantPrimary:disabled {{
            background: #a9bdda; border-color: #a9bdda; color: white;
        }}
        QCheckBox {{ background: transparent; color: {APPROVED_TEXT}; spacing: 10px; }}
    """)
    heading = QLabel("Prompted BP Assistant", window)
    heading.setStyleSheet(f"font-size: 14pt; font-weight: bold; color: {APPROVED_TEXT};")
    window.layout().itemAt(0).layout().insertWidget(0, heading)
    note = QLabel(
        "IMPORTANT: The app cannot detect when you take a reading. Ensure actual readings are at least "
        "one minute apart; if you miss a prompt, restart or follow your clinician’s advice. "
        "The timer sequence is a prompting aid, not a NICE requirement.",
        window,
    )
    note.setWordWrap(True)
    note.setStyleSheet("background: #fff9ee; color: #5a4a2d; padding: 10px;")
    window.layout().addWidget(note)
    window.prompt_title.setStyleSheet(f"font-size: 17px; color: {APPROVED_BLUE}; font-weight: bold;")
    window.prompt_label.setStyleSheet(
        f"background: {APPROVED_SURFACE}; color: {APPROVED_TEXT}; "
        f"border: 1px solid {APPROVED_BORDER}; border-radius: 6px; padding: 10px; font-size: 15px;"
    )
    for metric in (window.session, window.rate, window.cycles):
        metric.setStyleSheet(f"font-size: 19px; font-weight: 600; color: {APPROVED_TEXT};")
    add_session_stopwatch(window)
    add_breathing_icon(window)
    add_cycles_icon(window)
    for frame in window.findChildren(QFrame):
        if frame.frameShape() == QFrame.Shape.HLine:
            frame.setStyleSheet(f"color: {APPROVED_BORDER};")


def fit_assistant_to_screen(window, available_geometry):
    from PySide6.QtWidgets import QFrame, QScrollArea, QVBoxLayout, QWidget

    content = QWidget()
    content.setObjectName("assistantContent")
    content_layout = window.layout()
    content.setLayout(content_layout)
    content_layout.setContentsMargins(18, 14, 18, 18)
    content_layout.setSpacing(4)
    window.canvas.setMinimumHeight(220)

    scroll = QScrollArea(window)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setWidgetResizable(True)
    scroll.setWidget(content)
    root = QVBoxLayout(window)
    root.setContentsMargins(0, 0, 0, 0)
    root.addWidget(scroll)
    window.setMinimumWidth(min(540, max(1, available_geometry.width() - 16)))
    window.resize(
        min(780, max(1, available_geometry.width() - 16)),
        min(content.sizeHint().height(), max(1, available_geometry.height() - 64)),
    )


class _MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


def _windows_api():
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetAncestor.argtypes = (wintypes.HWND, wintypes.UINT)
    user32.GetAncestor.restype = wintypes.HWND
    user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    user32.GetWindowRect.restype = wintypes.BOOL
    user32.SetWindowPos.argtypes = (
        wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, wintypes.UINT,
    )
    user32.SetWindowPos.restype = wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.IsWindowVisible.argtypes = (wintypes.HWND,)
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.ShowWindow.argtypes = (wintypes.HWND, ctypes.c_int)
    user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
    user32.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    user32.PostMessageW.restype = wintypes.BOOL
    user32.MonitorFromWindow.argtypes = (wintypes.HWND, wintypes.DWORD)
    user32.MonitorFromWindow.restype = wintypes.HANDLE
    user32.GetMonitorInfoW.argtypes = (wintypes.HANDLE, ctypes.POINTER(_MonitorInfo))
    user32.GetMonitorInfoW.restype = wintypes.BOOL
    return user32


def _process_window(process_id):
    user32 = _windows_api()
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    found = []

    @callback_type
    def collect(hwnd, _parameter):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == process_id and user32.IsWindowVisible(hwnd):
            found.append(hwnd)
            return False
        return True

    user32.EnumWindows.argtypes = (callback_type, wintypes.LPARAM)
    user32.EnumWindows(collect, 0)
    return found[0] if found else None


def _center_on_parent(window, parent_id):
    user32 = _windows_api()
    parent = user32.GetAncestor(parent_id, 2)
    child = user32.GetAncestor(int(window.winId()), 2)
    parent_rect, child_rect = wintypes.RECT(), wintypes.RECT()
    if not parent or not child:
        raise OSError("Could not locate the application or assistant window.")
    if not user32.GetWindowRect(parent, ctypes.byref(parent_rect)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not user32.GetWindowRect(child, ctypes.byref(child_rect)):
        raise ctypes.WinError(ctypes.get_last_error())
    x = parent_rect.left + (parent_rect.right - parent_rect.left - child_rect.right + child_rect.left) // 2
    y = parent_rect.top + (parent_rect.bottom - parent_rect.top - child_rect.bottom + child_rect.top) // 2
    monitor = user32.MonitorFromWindow(parent, 2)
    info = _MonitorInfo()
    info.cbSize = ctypes.sizeof(info)
    if not monitor or not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        raise ctypes.WinError(ctypes.get_last_error())
    width = child_rect.right - child_rect.left
    height = child_rect.bottom - child_rect.top
    x = max(info.rcWork.left, min(x, info.rcWork.right - width))
    y = max(info.rcWork.top, min(y, info.rcWork.bottom - height))
    if not user32.SetWindowPos(child, None, x, y, 0, 0, 0x0001 | 0x0004 | 0x0010):
        raise ctypes.WinError(ctypes.get_last_error())


def run_assistant(parent_id, executable, model, ready_file):
    from PySide6.QtCore import QEvent, QObject, QProcess, QTimer
    from PySide6.QtGui import QWindow
    from PySide6.QtWidgets import QApplication

    from . import replacement_bp_baseline

    app = QApplication([sys.argv[0]])
    window = replacement_bp_baseline.Window()
    window.piper_exe = Path(executable)
    window.piper_model = Path(model)
    window.setWindowTitle("Prompted BP Assistant")
    apply_approved_theme(window)

    user32 = _windows_api()
    parent = user32.GetAncestor(parent_id, 2)
    if not parent:
        raise OSError("Could not locate the application window.")
    foreign_parent = QWindow.fromWinId(parent)
    if foreign_parent is None:
        raise RuntimeError("Could not attach the assistant to the application window.")
    window.winId()
    window.windowHandle().setTransientParent(foreign_parent)
    screen = foreign_parent.screen() or app.primaryScreen()
    if screen is None:
        raise RuntimeError("Could not locate a screen for the assistant window.")
    fit_assistant_to_screen(window, screen.availableGeometry())
    window.show()
    _center_on_parent(window, parent_id)

    def stop_speech():
        process = window.piper_process
        window.stop_speech()
        if process is not None and process.state() != QProcess.ProcessState.NotRunning:
            process.waitForFinished(3000)

    class CloseWatcher(QObject):
        def eventFilter(self, watched, event):
            if watched is window and event.type() == QEvent.Type.Close:
                QTimer.singleShot(0, app.quit)
            return False

    close_watcher = CloseWatcher(window)
    window.installEventFilter(close_watcher)
    app.aboutToQuit.connect(stop_speech)
    parent_check = QTimer(window)
    parent_check.setInterval(500)
    user32.IsWindow.argtypes = (wintypes.HWND,)
    user32.IsWindow.restype = wintypes.BOOL
    parent_check.timeout.connect(lambda: window.close() if not user32.IsWindow(parent) else None)
    parent_check.start()
    Path(ready_file).write_text("ready", encoding="utf-8")
    return app.exec()


class PromptedAssistantProcess:
    def __init__(self, parent, on_error):
        executable, model = find_baseline_voice()
        command = [sys.executable]
        if not getattr(sys, "frozen", False):
            command.append(str(Path(__file__).resolve().parent.parent / "bp_test_display.py"))
        self.parent = parent
        self.on_error = on_error
        self.closing = False
        self.error_folder = tempfile.TemporaryDirectory(prefix="mea_assistant_error_")
        self.error_file = Path(self.error_folder.name) / "error.txt"
        self.ready_file = Path(self.error_folder.name) / "ready"
        command.extend((ASSISTANT_ARGUMENT, str(parent.winfo_id()), str(executable), str(model),
                        str(self.error_file)))
        try:
            self.process = subprocess.Popen(command, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError:
            self.error_folder.cleanup()
            raise
        self.watch_job = parent.after(250, self._watch)

    def _watch(self):
        self.watch_job = None
        code = self.process.poll()
        if code is None:
            self.watch_job = self.parent.after(250, self._watch)
        else:
            detail = ""
            if code != 0 and not self.closing:
                try:
                    detail = self.error_file.read_text(encoding="utf-8") if self.error_file.is_file() else ""
                except (OSError, UnicodeError) as exc:
                    detail = f"Could not read the error details: {exc}"
            self.error_folder.cleanup()
            if code != 0 and not self.closing:
                self.on_error(f"The Prompted BP Assistant exited unexpectedly (code {code}).\n{detail}".strip())

    def winfo_exists(self):
        return self.process.poll() is None

    def lift(self):
        hwnd = _process_window(self.process.pid)
        if hwnd:
            user32 = _windows_api()
            user32.ShowWindow(hwnd, 9)
            user32.SetForegroundWindow(hwnd)

    def close(self):
        if self.closing:
            return False
        self.closing = True
        if self.watch_job is not None:
            self.parent.after_cancel(self.watch_job)
            self.watch_job = None
        if self.winfo_exists():
            hwnd = _process_window(self.process.pid)
            if hwnd and self.ready_file.is_file():
                if not _windows_api().PostMessageW(hwnd, 0x0010, 0, 0):
                    self.on_error("Could not close the Prompted BP Assistant.")
                    self.closing = False
                    self.watch_job = self.parent.after(250, self._watch)
                    return False
            else:
                self.process.terminate()
            deadline = time.monotonic() + 5
            while self.process.poll() is None and time.monotonic() < deadline:
                self.parent.update()
                time.sleep(0.02)
            if self.process.poll() is None:
                self.on_error("The Prompted BP Assistant did not close. Please close it and try again.")
                self.closing = False
                self.watch_job = self.parent.after(250, self._watch)
                return False
        self.error_folder.cleanup()
        return True
