import json
import tempfile
import unittest
from pathlib import Path

from bp_app.piper_tts import discover_piper_voices


class PiperDiscoveryTests(unittest.TestCase):
    def test_discovers_models_with_configurations(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "piper.exe").write_bytes(b"")
            voices = root / "voices"
            voices.mkdir()
            (voices / "en_GB-alan-medium.onnx").write_bytes(b"")
            (voices / "en_GB-alan-medium.onnx.json").write_text(json.dumps({
                "audio": {"quality": "medium"}, "language": {"code": "en_GB"}, "dataset": "alan",
                "num_speakers": 1, "speaker_id_map": {},
            }), encoding="utf-8")
            (voices / "en_US-libritts-high.onnx").write_bytes(b"")
            (voices / "en_US-libritts-high.onnx.json").write_text(json.dumps({
                "audio": {"quality": "high"}, "language": {"code": "en_US"}, "dataset": "libritts",
                "speaker_id_map": {"p200": 1, "p100": 0},
            }), encoding="utf-8")
            (voices / "orphan.onnx").write_bytes(b"")
            found, error = discover_piper_voices([root, root / "missing"])
        self.assertEqual([(voice["name"], voice.get("speaker")) for voice in found], [
            ("Alan", None), ("Libritts - p100", 0), ("Libritts - p200", 1),
        ])
        self.assertEqual(found[0]["engine"], "piper")
        self.assertEqual(found[0]["quality"], "medium")
        self.assertEqual(found[0]["language"], "en_GB")
        self.assertEqual(Path(found[0]["executable"]).name, "piper.exe")
        self.assertTrue(found[0]["model"].endswith("en_GB-alan-medium.onnx"))
        self.assertIn("orphan.onnx has no matching orphan.onnx.json", error)

    def test_reports_missing_runtime_or_models(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(discover_piper_voices([root]), ([], None))
            (root / "en_GB-alan-medium.onnx").write_bytes(b"")
            voices, error = discover_piper_voices([root])
            self.assertEqual(voices, [])
            self.assertIn("piper.exe was not found", error)
            (root / "en_GB-alan-medium.onnx").unlink()
            (root / "piper.exe").write_bytes(b"")
            voices, error = discover_piper_voices([root])
            self.assertEqual(voices, [])
            self.assertIn("no .onnx voice models were found", error)
