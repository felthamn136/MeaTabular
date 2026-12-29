"""Launch the unchanged replacement assistant using the app's Piper installation.

Run from the repository root:
    python .\\tools\\replacement_bp_assistant_test.py

The verified baseline is read from Downloads by default. Use --baseline to
select it elsewhere. This standalone test does not launch the existing app.
It requires PySide6 and the app's Piper installation with the Cori high voice.
The locally installed beta's Piper is preferred when available.
"""

import argparse
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bp_app.appearance import APPROVED_BACKGROUND, APPROVED_BLUE
from bp_app.prompted_bp_assistant import apply_approved_theme, find_baseline_voice


BASELINE_NAME = "MT001-08-01-Replacement-BP-Assistant-Verified-Baseline.py"
def load_baseline(path):
    if not path.is_file():
        raise FileNotFoundError(f"Replacement assistant baseline not found: {path}")
    spec = importlib.util.spec_from_file_location("replacement_bp_assistant_baseline", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load the replacement assistant baseline: {path}")
    module = importlib.util.module_from_spec(spec)
    code = compile(path.read_bytes(), str(path), "exec", dont_inherit=True)
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        exec(code, module.__dict__)
    finally:
        sys.dont_write_bytecode = previous
    return module


def create_window(baseline, executable, model):
    window = baseline.Window()
    window.piper_exe = executable
    window.piper_model = model
    return window


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, default=Path.home() / "Downloads" / BASELINE_NAME)
    args = parser.parse_args()
    try:
        executable, model = find_baseline_voice()
        baseline = load_baseline(args.baseline)
    except (OSError, RuntimeError) as exc:
        parser.exit(1, f"Could not start the replacement assistant test: {exc}\n")

    print(f"Using app Piper: {executable}", flush=True)
    app = baseline.QApplication([sys.argv[0]])
    window = create_window(baseline, executable, model)
    apply_approved_theme(window)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
