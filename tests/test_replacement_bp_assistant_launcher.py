"""Tests for connecting the unchanged assistant baseline to the app's Piper."""

import os
import py_compile
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from bp_app import prompted_bp_assistant as assistant
from tools import replacement_bp_assistant_test as launcher


class ReplacementAssistantLauncherTests(unittest.TestCase):
    def test_selects_the_baseline_voice_from_app_discovery(self):
        voices = [
            {"model": "other.onnx", "executable": "other-piper"},
            {"model": "en_GB-cori-high.onnx", "executable": "app-piper"},
        ]
        with patch.object(assistant, "discover_piper_voices", return_value=(voices, None)):
            self.assertEqual(
                launcher.find_baseline_voice(),
                (Path("app-piper"), Path("en_GB-cori-high.onnx")),
            )

    def test_prefers_the_installed_app_piper_before_other_app_folders(self):
        source = Path("source-piper")
        installed = Path("local-app-data") / "Programs" / "Mea Tabula Beta" / "_internal" / "bp_app" / "piper"
        voice = {"model": str(installed / "en_GB-cori-high.onnx"), "executable": str(installed / "piper.exe")}
        with (
            patch.dict(assistant.os.environ, {"LOCALAPPDATA": "local-app-data"}),
            patch.object(assistant, "piper_search_folders", return_value=[source]),
            patch.object(assistant, "discover_piper_voices", return_value=([voice], None)) as discover,
        ):
            self.assertEqual(launcher.find_baseline_voice(), (Path(voice["executable"]), Path(voice["model"])))
        discover.assert_called_once_with([installed])

    def test_voice_discovery_falls_back_to_the_next_folder(self):
        first, second = Path("first"), Path("second")
        voice = {"model": "en_GB-cori-high.onnx", "executable": "fallback-piper"}
        with (
            patch.dict(assistant.os.environ, {"LOCALAPPDATA": ""}),
            patch.object(assistant, "piper_search_folders", return_value=[first, second]),
            patch.object(assistant, "discover_piper_voices", side_effect=[([], "missing"), ([voice], None)]) as discover,
        ):
            self.assertEqual(launcher.find_baseline_voice(), (Path("fallback-piper"), Path(voice["model"])))
        self.assertEqual([call.args for call in discover.call_args_list], [([first],), ([second],)])

    def test_voice_discovery_reports_errors_from_all_searched_folders(self):
        with (
            patch.dict(assistant.os.environ, {"LOCALAPPDATA": ""}),
            patch.object(assistant, "piper_search_folders", return_value=[Path("first"), Path("second")]),
            patch.object(assistant, "discover_piper_voices", side_effect=[([], "first error"), ([], "second error")]),
            self.assertRaisesRegex(RuntimeError, "first error; second error"),
        ):
            launcher.find_baseline_voice()

    def test_missing_baseline_voice_is_reported(self):
        with patch.object(assistant, "discover_piper_voices", return_value=([], None)):
            with self.assertRaisesRegex(RuntimeError, "en_GB-cori-high.onnx"):
                launcher.find_baseline_voice()

    def test_missing_baseline_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(FileNotFoundError, "baseline not found"):
                launcher.load_baseline(Path(directory) / "missing.py")

    def test_baseline_module_is_loaded_without_creating_bytecode(self):
        with tempfile.TemporaryDirectory() as directory:
            baseline = Path(directory) / "baseline.py"
            baseline.write_text("value = 42\n", encoding="utf-8")
            before = baseline.read_bytes()
            module = launcher.load_baseline(baseline)
            self.assertEqual(module.value, 42)
            self.assertEqual(baseline.read_bytes(), before)
            self.assertFalse((baseline.parent / "__pycache__").exists())

    def test_baseline_uses_current_source_even_if_bytecode_is_stale(self):
        with tempfile.TemporaryDirectory() as directory:
            baseline = Path(directory) / "baseline.py"
            baseline.write_text("value = 1\n", encoding="utf-8")
            original_stat = baseline.stat()
            py_compile.compile(str(baseline), doraise=True)
            baseline.write_text("value = 2\n", encoding="utf-8")
            os.utime(baseline, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))
            self.assertEqual(launcher.load_baseline(baseline).value, 2)

    def test_window_is_the_original_with_only_piper_paths_configured(self):
        class BaselineWindow:
            pass

        executable = Path("app-piper")
        model = Path("en_GB-cori-high.onnx")
        window = launcher.create_window(SimpleNamespace(Window=BaselineWindow), executable, model)
        self.assertIs(type(window), BaselineWindow)
        self.assertEqual(vars(window), {"piper_exe": executable, "piper_model": model})

    def test_launcher_configures_the_baseline_before_showing_it(self):
        executable = Path("app-piper")
        model = Path("en_GB-cori-high.onnx")
        shown = []
        events = []

        class BaselineWindow:
            def show(self):
                events.append("show")
                shown.append((self.piper_exe, self.piper_model))

        class Application:
            def __init__(self, _args):
                pass

            def exec(self):
                return 0

        baseline = SimpleNamespace(Window=BaselineWindow, QApplication=Application)
        with (
            patch.object(launcher.sys, "argv", ["test"]),
            patch.object(launcher, "find_baseline_voice", return_value=(executable, model)),
            patch.object(launcher, "load_baseline", return_value=baseline),
            patch.object(launcher, "apply_approved_theme", side_effect=lambda _window: events.append("theme")),
        ):
            self.assertEqual(launcher.main(), 0)
        self.assertEqual(shown, [(executable, model)])
        self.assertEqual(events, ["theme", "show"])


BASELINE = (
    launcher.ROOT / "baselines" / "replacement-bp-assistant-2026-12-29" / launcher.BASELINE_NAME
)


@unittest.skipUnless(
    find_spec("PySide6") is not None and BASELINE.is_file(),
    "PySide6 and the saved assistant baseline are required",
)
class ReplacementAssistantThemeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        if QApplication.instance() is None and "QT_QPA_PLATFORM" not in os.environ:
            platform = patch.dict(os.environ, {"QT_QPA_PLATFORM": "offscreen"})
            platform.start()
            cls.addClassCleanup(platform.stop)
        cls.app = QApplication.instance() or QApplication([])
        cls.baseline = launcher.load_baseline(BASELINE)

    def setUp(self):
        audio = patch.object(self.baseline, "Audio")
        audio.start()
        self.addCleanup(audio.stop)
        self.window = self.baseline.Window()
        self.addCleanup(self.window.close)

    def test_theme_preserves_wording_controller_and_speech_gate(self):
        window, baseline = self.window, self.baseline
        controls = [
            widget for widget in window.findChildren(baseline.QWidget)
            if isinstance(widget, (baseline.QLabel, baseline.QPushButton, baseline.QCheckBox))
        ]
        texts = [widget.text() for widget in controls]
        stages = tuple(window.STAGES)
        launcher.apply_approved_theme(window)

        self.assertEqual([widget.text() for widget in controls], texts)
        self.assertEqual(tuple(window.STAGES), stages)
        self.assertIs(type(window), baseline.Window)
        self.assertIs(type(window.canvas), baseline.PacerCanvas)
        for method in ("show_stage", "stage_tick", "speech_finished", "start_piper_speech"):
            self.assertIs(getattr(window, method).__func__, getattr(baseline.Window, method))
        self.assertIs(window.canvas.paintEvent.__func__, baseline.PacerCanvas.paintEvent)

        with patch.object(baseline.Window, "start_piper_speech") as speech:
            window.begin_button.click()
            self.assertEqual(window.stage_index, 1)
            self.assertEqual(window.prompt_label.text(), stages[1][1])
            window.stage_tick()
            self.assertEqual(window.stage_index, 1)
            window.speech_finished(1, window.stage_generation)
            self.assertEqual(window.stage_index, 2)
            self.assertEqual(window.prompt_label.text(), stages[2][1])
            self.assertEqual(speech.call_count, 2)

    def test_theme_renders_approved_background_and_primary_button(self):
        window = self.window
        launcher.apply_approved_theme(window)
        window.show()
        self.app.processEvents()
        background = window.grab().toImage().pixelColor(2, 2).name()
        button = window.begin_button.grab().toImage()
        button_background = button.pixelColor(8, button.height() // 2).name()
        self.assertEqual(background, launcher.APPROVED_BACKGROUND)
        self.assertEqual(button_background, launcher.APPROVED_BLUE)

    def test_heading_is_visible_without_changing_canvas_size(self):
        window = self.window
        launcher.apply_approved_theme(window)
        heading = window.layout().itemAt(0).layout().itemAt(0).widget()
        self.assertEqual(heading.text(), "Prompted BP Assistant")

        for width in (780, 540):
            with self.subTest(width=width):
                window.resize(width, window.height())
                heading.show()
                window.show()
                self.app.processEvents()
                self.assertTrue(heading.isVisible())
                self.assertLess(heading.geometry().right(), window.play_button.geometry().left())
                canvas_size = window.canvas.size()
                heading.hide()
                self.app.processEvents()
                self.assertEqual(window.canvas.size(), canvas_size)

    def test_important_note_is_complete_and_visible_at_the_foot(self):
        window = self.window
        launcher.apply_approved_theme(window)
        note = window.layout().itemAt(window.layout().count() - 1).widget()
        self.assertEqual(
            note.text(),
            "IMPORTANT: The app cannot detect when you take a reading. Ensure actual readings are at least "
            "one minute apart; if you miss a prompt, restart or follow your clinician’s advice. "
            "The timer sequence is a prompting aid, not a NICE requirement.",
        )
        self.assertTrue(note.wordWrap())

        for width in (780, 540):
            with self.subTest(width=width):
                window.resize(width, window.height())
                window.show()
                self.app.processEvents()
                self.assertTrue(note.isVisible())
                self.assertGreaterEqual(note.height(), note.heightForWidth(note.width()))
                self.assertLess(window.audio_toggle.geometry().bottom(), note.geometry().top())
                self.assertGreaterEqual(window.canvas.height(), 360)

    def test_animation_frames_are_identical_before_and_after_theming(self):
        from PySide6.QtGui import QImage

        window, baseline = self.window, self.baseline
        cases = [
            (mode, elapsed, False, 0)
            for mode in baseline.MODES
            for elapsed in (0, 1.5, 4, 5, 7, 9, 12, 16, 19, 299, 300)
        ]
        cases += [("5-5", 300, True, stage) for stage in (8, 9, 10, 11)]

        def render(case):
            mode, elapsed, active, stage = case
            window.mode, window.elapsed = mode, elapsed
            window.running = elapsed not in (0, 300)
            window.sequence_active, window.stage_index = active, stage
            window.stage_started = 995
            window.canvas.resize(760, 400)
            image = QImage(760, 400, QImage.Format.Format_ARGB32)
            image.fill(0)
            window.canvas.render(image)
            self.assertEqual((window.canvas.width(), window.canvas.height()), (760, 400))
            return bytes(image.bits())

        with patch.object(baseline.time, "perf_counter", return_value=1000):
            window.show()
            self.app.processEvents()
            before = [render(case) for case in cases]
            launcher.apply_approved_theme(window)
            self.app.processEvents()
            for case, expected in zip(cases, before):
                with self.subTest(case=case):
                    self.assertEqual(render(case), expected)


if __name__ == "__main__":
    unittest.main()
