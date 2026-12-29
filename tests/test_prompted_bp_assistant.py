import ctypes
import hashlib
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, patch

from bp_app import prompted_bp_assistant as assistant


class PromptedAssistantTests(unittest.TestCase):
    def test_application_contains_the_verified_script_unchanged(self):
        baseline = Path(assistant.__file__).with_name("replacement_bp_baseline.py")
        self.assertEqual(
            hashlib.sha256(baseline.read_bytes()).hexdigest(),
            "e49b4323d5208208dd2d0ca2464907dd873f8f52c9b4823cd3a2d21535e0be03",
        )

    def test_assistant_dispatch_does_not_import_main_application(self):
        stub = ModuleType("bp_app.prompted_bp_assistant")
        stub.run_assistant = Mock(return_value=0)
        entry = Path(assistant.__file__).resolve().parent.parent / "bp_test_display.py"
        with tempfile.TemporaryDirectory() as folder:
            error_file = Path(folder) / "error.txt"
            arguments = [str(entry), assistant.ASSISTANT_ARGUMENT, "1234", "piper", "voice", str(error_file)]
            with (
                patch.object(sys, "argv", arguments),
                patch.dict(sys.modules, {"bp_app.prompted_bp_assistant": stub}),
                patch("builtins.__import__", wraps=__import__) as imports,
                self.assertRaises(SystemExit) as exit_code,
            ):
                runpy.run_path(str(entry), run_name="__main__")
            self.assertEqual(exit_code.exception.code, 0)
            stub.run_assistant.assert_called_once_with(1234, "piper", "voice", error_file.with_name("ready"))
            self.assertNotIn("bp_app.display", [call.args[0] for call in imports.call_args_list])

    def test_assistant_dispatch_still_reports_startup_failure(self):
        stub = ModuleType("bp_app.prompted_bp_assistant")
        stub.run_assistant = Mock(side_effect=RuntimeError("startup failed"))
        entry = Path(assistant.__file__).resolve().parent.parent / "bp_test_display.py"
        with tempfile.TemporaryDirectory() as folder:
            error_file = Path(folder) / "error.txt"
            arguments = [str(entry), assistant.ASSISTANT_ARGUMENT, "1234", "piper", "voice", str(error_file)]
            with (
                patch.object(sys, "argv", arguments),
                patch.dict(sys.modules, {"bp_app.prompted_bp_assistant": stub}),
                self.assertRaisesRegex(RuntimeError, "startup failed"),
            ):
                runpy.run_path(str(entry), run_name="__main__")
            self.assertEqual(error_file.read_text(encoding="utf-8"), "RuntimeError: startup failed")

    def test_assistant_integration_import_does_not_load_tk_or_pillow(self):
        result = subprocess.run(
            [sys.executable, "-c", (
                "import sys; import bp_app.prompted_bp_assistant; "
                "assert 'tkinter' not in sys.modules and 'PIL' not in sys.modules"
            )],
            cwd=Path(assistant.__file__).resolve().parent.parent,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_source_launch_passes_parent_and_discovered_voice(self):
        parent = Mock()
        parent.winfo_id.return_value = 1234
        process = Mock(pid=5678)
        process.poll.return_value = 0
        with (
            patch.object(assistant, "find_baseline_voice", return_value=(Path("piper.exe"), Path("cori.onnx"))),
            patch.object(assistant.subprocess, "Popen", return_value=process) as launch,
        ):
            window = assistant.PromptedAssistantProcess(parent, Mock())
            command = launch.call_args.args[0]
            self.assertEqual(command[0], sys.executable)
            self.assertEqual(Path(command[1]).name, "bp_test_display.py")
            self.assertEqual(command[2:6], [assistant.ASSISTANT_ARGUMENT, "1234", "piper.exe", "cori.onnx"])
            self.assertEqual(command[6], str(window.error_file))
            self.assertTrue(window.close())

    def test_frozen_launch_uses_the_application_executable(self):
        parent = Mock()
        parent.winfo_id.return_value = 1234
        process = Mock(pid=5678)
        process.poll.return_value = 0
        with (
            patch.object(assistant.sys, "frozen", True, create=True),
            patch.object(assistant, "find_baseline_voice", return_value=(Path("piper.exe"), Path("cori.onnx"))),
            patch.object(assistant.subprocess, "Popen", return_value=process) as launch,
        ):
            window = assistant.PromptedAssistantProcess(parent, Mock())
            self.assertEqual(launch.call_args.args[0][:3], [sys.executable, assistant.ASSISTANT_ARGUMENT, "1234"])
            self.assertTrue(window.close())

    def test_failed_child_reports_startup_error(self):
        parent = Mock()
        process = Mock(pid=5678)
        process.poll.return_value = 1
        on_error = Mock()
        with (
            patch.object(assistant, "find_baseline_voice", return_value=(Path("piper.exe"), Path("cori.onnx"))),
            patch.object(assistant.subprocess, "Popen", return_value=process),
        ):
            window = assistant.PromptedAssistantProcess(parent, on_error)
            window.error_file.write_text("RuntimeError: missing component", encoding="utf-8")
            window._watch()
        self.assertIn("RuntimeError: missing component", on_error.call_args.args[0])
        self.assertFalse(window.error_file.exists())

    def test_ready_child_receives_close_and_parent_processes_events(self):
        parent = Mock()
        process = Mock(pid=5678)
        process.poll.side_effect = [None, None, 0, 0]
        user32 = Mock()
        user32.PostMessageW.return_value = True
        with (
            patch.object(assistant, "find_baseline_voice", return_value=(Path("piper.exe"), Path("cori.onnx"))),
            patch.object(assistant.subprocess, "Popen", return_value=process),
            patch.object(assistant, "_process_window", return_value=4321),
            patch.object(assistant, "_windows_api", return_value=user32),
            patch.object(assistant.time, "sleep"),
        ):
            window = assistant.PromptedAssistantProcess(parent, Mock())
            window.ready_file.write_text("ready", encoding="utf-8")
            self.assertTrue(window.close())
        user32.PostMessageW.assert_called_once_with(4321, 0x0010, 0, 0)
        parent.update.assert_called_once()

    def test_close_while_starting_terminates_only_the_child(self):
        parent = Mock()
        process = Mock(pid=5678)
        process.poll.side_effect = [None, 0, 0]
        with (
            patch.object(assistant, "find_baseline_voice", return_value=(Path("piper.exe"), Path("cori.onnx"))),
            patch.object(assistant.subprocess, "Popen", return_value=process),
            patch.object(assistant, "_process_window", return_value=None),
        ):
            window = assistant.PromptedAssistantProcess(parent, Mock())
            self.assertTrue(window.close())
        process.terminate.assert_called_once()

    def test_center_uses_both_native_window_rectangles(self):
        user32 = Mock()
        user32.GetAncestor.side_effect = [100, 200]

        def rectangle(hwnd, pointer):
            rect = ctypes.cast(pointer, ctypes.POINTER(assistant.wintypes.RECT)).contents
            rect.left, rect.top, rect.right, rect.bottom = (
                (-1300, 100, -200, 900) if hwnd == 100 else (50, 50, 850, 1000)
            )
            return True

        user32.GetWindowRect.side_effect = rectangle
        user32.MonitorFromWindow.return_value = 300

        def monitor_info(_monitor, pointer):
            info = ctypes.cast(pointer, ctypes.POINTER(assistant._MonitorInfo)).contents
            info.rcWork.left, info.rcWork.top, info.rcWork.right, info.rcWork.bottom = (-1400, 0, 0, 1000)
            return True

        user32.GetMonitorInfoW.side_effect = monitor_info
        user32.SetWindowPos.return_value = True
        window = Mock()
        window.winId.return_value = 200
        with patch.object(assistant, "_windows_api", return_value=user32):
            assistant._center_on_parent(window, 100)
        user32.SetWindowPos.assert_called_once_with(200, None, -1150, 25, 0, 0, 0x0015)

    def test_center_clamps_window_to_monitor_work_area(self):
        user32 = Mock()
        user32.GetAncestor.side_effect = [100, 200]

        def rectangle(hwnd, pointer):
            rect = ctypes.cast(pointer, ctypes.POINTER(assistant.wintypes.RECT)).contents
            rect.left, rect.top, rect.right, rect.bottom = (
                (-1200, 0, -200, 768) if hwnd == 100 else (0, 0, 780, 700)
            )
            return True

        def monitor_info(_monitor, pointer):
            info = ctypes.cast(pointer, ctypes.POINTER(assistant._MonitorInfo)).contents
            info.rcWork.left, info.rcWork.top, info.rcWork.right, info.rcWork.bottom = (-1366, 0, 0, 728)
            return True

        user32.GetWindowRect.side_effect = rectangle
        user32.MonitorFromWindow.return_value = 300
        user32.GetMonitorInfoW.side_effect = monitor_info
        user32.SetWindowPos.return_value = True
        window = Mock()
        window.winId.return_value = 200
        with patch.object(assistant, "_windows_api", return_value=user32):
            assistant._center_on_parent(window, 100)
        user32.SetWindowPos.assert_called_once_with(200, None, -1090, 28, 0, 0, 0x0015)


@unittest.skipUnless(find_spec("PySide6") is not None, "PySide6 is required")
class AssistantWindowSizingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        if QApplication.instance() is None and "QT_QPA_PLATFORM" not in os.environ:
            platform = patch.dict(os.environ, {"QT_QPA_PLATFORM": "offscreen"})
            platform.start()
            cls.addClassCleanup(platform.stop)
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from bp_app import replacement_bp_baseline

        audio = patch.object(replacement_bp_baseline, "Audio")
        audio.start()
        self.addCleanup(audio.stop)
        self.window = replacement_bp_baseline.Window()
        self.addCleanup(self.window.close)
        assistant.apply_approved_theme(self.window)

    def test_laptop_window_fits_and_preserves_baseline(self):
        from PySide6.QtCore import QRect
        from PySide6.QtWidgets import QScrollArea
        from bp_app import replacement_bp_baseline

        window = self.window
        stages = tuple(window.STAGES)
        assistant.fit_assistant_to_screen(window, QRect(0, 0, 1366, 728))
        window.show()
        self.app.processEvents()
        self.assertLessEqual(window.height(), 728 - 64)
        self.assertEqual(tuple(window.STAGES), stages)
        self.assertIs(window.canvas.paintEvent.__func__, replacement_bp_baseline.PacerCanvas.paintEvent)
        self.assertIs(window.show_stage.__func__, replacement_bp_baseline.Window.show_stage)
        scroll = window.findChild(QScrollArea)
        self.assertEqual(scroll.verticalScrollBar().maximum(), 0)
        self.assertEqual(window.grab().toImage().pixelColor(2, 2).name(), assistant.APPROVED_BACKGROUND)
        self.assertTrue(window.begin_button.isVisible())
        self.assertTrue(window.audio_toggle.isVisible())
        with patch.object(window, "start_piper_speech"):
            window.show_stage(12)
        self.app.processEvents()
        self.assertEqual(window.prompt_label.text(), stages[12][1])
        self.assertLessEqual(window.height(), 728 - 64)
        scroll.ensureWidgetVisible(window.prompt_label)
        self.assertTrue(window.prompt_label.isVisible())

    def test_small_screen_keeps_all_content_accessible_by_scrolling(self):
        from PySide6.QtCore import QRect
        from PySide6.QtWidgets import QScrollArea

        window = self.window
        assistant.fit_assistant_to_screen(window, QRect(0, 0, 1024, 500))
        window.show()
        self.app.processEvents()
        scroll = window.findChild(QScrollArea)
        self.assertLessEqual(window.height(), 500 - 64)
        self.assertGreater(scroll.verticalScrollBar().maximum(), 0)
        scroll.ensureWidgetVisible(window.audio_toggle)
        self.assertGreater(scroll.verticalScrollBar().value(), 0)

    def test_metric_icons_are_visible_left_of_their_headings(self):
        from PySide6.QtCore import QRect
        from PySide6.QtWidgets import QLabel

        window = self.window
        assistant.fit_assistant_to_screen(window, QRect(0, 0, 1366, 728))
        window.show()
        self.app.processEvents()
        for object_name, heading_text, accessible_name in (
            ("sessionStopwatchIcon", "Session left", "Stopwatch"),
            ("breathingRateIcon", "Breathing rate", "Breathing"),
            ("cyclesIcon", "Cycles", "Cycles"),
        ):
            with self.subTest(heading=heading_text):
                icon = window.findChild(QLabel, object_name)
                heading = next(label for label in window.findChildren(QLabel) if label.text() == heading_text)
                self.assertTrue(icon.isVisible())
                self.assertFalse(icon.pixmap().isNull())
                image = icon.pixmap().toImage()
                self.assertTrue(any(
                    image.pixelColor(x, y).alpha() > 0
                    for x in range(image.width()) for y in range(image.height())
                ))
                self.assertIs(icon.parentWidget(), heading.parentWidget())
                self.assertLess(icon.geometry().right(), heading.geometry().left())
                self.assertEqual(icon.accessibleName(), accessible_name)
