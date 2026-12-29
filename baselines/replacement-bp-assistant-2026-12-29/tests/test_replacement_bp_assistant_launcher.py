"""Tests for connecting the unchanged assistant baseline to the app's Piper."""

import os
import py_compile
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tools import replacement_bp_assistant_test as launcher


class ReplacementAssistantLauncherTests(unittest.TestCase):
    def test_selects_the_baseline_voice_from_app_discovery(self):
        voices = [
            {"model": "other.onnx", "executable": "other-piper"},
            {"model": "en_GB-cori-high.onnx", "executable": "app-piper"},
        ]
        with patch.object(launcher, "discover_piper_voices", return_value=(voices, None)):
            self.assertEqual(
                launcher.find_baseline_voice(),
                (Path("app-piper"), Path("en_GB-cori-high.onnx")),
            )

    def test_prefers_the_installed_app_piper_before_other_app_folders(self):
        source = Path("source-piper")
        installed = Path("local-app-data") / "Programs" / "Mea Tabula Beta" / "_internal" / "bp_app" / "piper"
        voice = {"model": str(installed / "en_GB-cori-high.onnx"), "executable": str(installed / "piper.exe")}
        with (
            patch.dict(launcher.os.environ, {"LOCALAPPDATA": "local-app-data"}),
            patch.object(launcher, "piper_search_folders", return_value=[source]),
            patch.object(launcher, "discover_piper_voices", return_value=([voice], None)) as discover,
        ):
            self.assertEqual(launcher.find_baseline_voice(), (Path(voice["executable"]), Path(voice["model"])))
        discover.assert_called_once_with([installed, source])

    def test_missing_baseline_voice_is_reported(self):
        with patch.object(launcher, "discover_piper_voices", return_value=([], None)):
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

        class BaselineWindow:
            def show(self):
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
        ):
            self.assertEqual(launcher.main(), 0)
        self.assertEqual(shown, [(executable, model)])


if __name__ == "__main__":
    unittest.main()
