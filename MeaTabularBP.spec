# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from importlib.util import find_spec
from runpy import run_path
import sys
import tempfile

from PyInstaller.config import CONF

root = Path(SPECPATH)
sys.path.insert(0, str(root))
from bp_app.paths import verify_empty_database
from bp_app.schema import initialize_database

omblepy = root / "omblepy"
if not all(path.is_file() for path in (
    omblepy / "omblepy.py",
    omblepy / "sharedDriver.py",
    omblepy / "deviceSpecific" / "hem-7600t.py",
)):
    raise SystemExit("Initialize the Omblepy submodule before building.")

guide_dir = Path(CONF["workpath"]) / "help"
guide_dir.mkdir(parents=True, exist_ok=True)
guide_pdf = guide_dir / "user_guide.pdf"
guide_zip = guide_dir / "user_guide.zip"
run_path(str(root / "tools" / "update_user_guide.py"))["update"](
    root / "user_guides" / "Mea_Tabula_User_Guide_Sections_1-15_Updated.pdf",
    root / "user_guides" / "help_updates.md",
    guide_pdf,
)
run_path(str(root / "tools" / "build_help.py"))["build"](guide_pdf, guide_zip)

omblepy_data = [
    (str(omblepy / "omblepy.py"), "omblepy"),
    (str(omblepy / "sharedDriver.py"), "omblepy"),
]
omblepy_data.extend(
    (str(driver), str(Path("omblepy") / "deviceSpecific"))
    for driver in sorted((omblepy / "deviceSpecific").glob("*.py"))
)
app_assets = [
    (str(root / "bp_app" / "assets" / name), str(Path("bp_app") / "assets"))
    for name in (
        "report_logo.png", "arm.png", "heart.png", "audiocheck.net_pinknoise.wav", "reading_chime.wav",
        "mea_tabula_dashboard.png", "mea_tabula_application_icon.png", "app_version.txt",
    )
]
app_assets.append((str(guide_zip), str(Path("bp_app") / "assets")))
seed_folder = tempfile.TemporaryDirectory(prefix="mea-empty-database-")
seed_database = Path(seed_folder.name) / "empty-readings.sqlite3"
initialize_database(seed_database)
verify_empty_database(seed_database)
app_assets.append((str(seed_database), str(Path("bp_app") / "assets")))
# The verified assistant requires the offline Piper runtime and Cori high voice.
piper_root = root / "bp_app" / "piper"
required_piper_files = (
    "piper.exe", "piper_phonemize.dll", "espeak-ng.dll", "onnxruntime.dll",
    "onnxruntime_providers_shared.dll", r"espeak-ng-data\en_dict",
    r"espeak-ng-data\intonations", r"espeak-ng-data\phondata",
    r"espeak-ng-data\phonindex", r"espeak-ng-data\phontab", r"espeak-ng-data\lang\gmw\en",
)
missing_piper = [name for name in required_piper_files if not (piper_root / name).is_file()]
if missing_piper:
    raise SystemExit(
        "Piper runtime files are missing from bp_app/piper: " + ", ".join(missing_piper)
        + "; see bp_app/piper/README.md."
    )
if not any(
    model.with_name(model.name + ".json").is_file()
    for model in piper_root.rglob("en_GB-cori-high.onnx")
):
    raise SystemExit("Install the Cori high voice and its JSON configuration in bp_app/piper before building.")
qt_spec = find_spec("PySide6")
if qt_spec is None or qt_spec.origin is None:
    raise SystemExit("PySide6 is required to build the Prompted BP Assistant.")
qt_root = Path(qt_spec.origin).parent
runtime_names = ("MSVCP140.dll", "VCRUNTIME140.dll", "VCRUNTIME140_1.dll")
missing_runtime = [name for name in runtime_names if not (qt_root / name).is_file()]
if missing_runtime:
    raise SystemExit("PySide6 Microsoft runtime files are missing: " + ", ".join(missing_runtime))
piper_files = [
    path for path in sorted(piper_root.rglob("*"))
    if path.is_file() and path.name != "README.md"
    and not (path.parent == piper_root and path.name.casefold() in {name.casefold() for name in runtime_names})
]
app_assets.extend(
    (str(path), str(Path("bp_app") / "piper" / path.relative_to(piper_root).parent))
    for path in piper_files
)
app_assets.extend((str(qt_root / name), str(Path("bp_app") / "piper")) for name in runtime_names)

app = Analysis(
    [str(root / "bp_test_display.py")],
    pathex=[str(root)],
    datas=omblepy_data + app_assets,
)
worker = Analysis(
    [str(root / "bp_omblepy_worker.py")],
    pathex=[str(root)],
    hiddenimports=["bleak", "terminaltables", "sqlite3"],
)

app_exe = EXE(
    PYZ(app.pure),
    app.scripts,
    [],
    exclude_binaries=True,
    name="MeaTabularBP",
    console=False,
    icon=str(root / "bp_app" / "assets" / "mea_tabula_application_icon.ico"),
)
worker_exe = EXE(
    PYZ(worker.pure),
    worker.scripts,
    [],
    exclude_binaries=True,
    name="OmblepyWorker",
    console=True,
)
collection = COLLECT(
    app_exe,
    worker_exe,
    app.binaries,
    worker.binaries,
    app.datas,
    worker.datas,
    name="MeaTabularBP",
)
