"""Discovery of Piper text-to-speech voices and the script that speaks with them.

Piper is an optional, offline neural text-to-speech engine. It is not bundled
in the repository: place the Piper release (``piper.exe`` with its
``espeak-ng-data`` folder) and one or more voice models (``*.onnx`` with the
matching ``*.onnx.json``) in any of the folders returned by
:func:`piper_search_folders`.
"""

import json
import os
import sys
from pathlib import Path

PIPER_EXECUTABLE = "piper.exe" if sys.platform == "win32" else "piper"


def piper_search_folders():
    folders = [Path(__file__).resolve().parent / "piper"]
    if getattr(sys, "frozen", False):
        folders.append(Path(sys.executable).resolve().parent / "piper")
    local_appdata = os.environ.get("LOCALAPPDATA")
    if local_appdata:
        folders.extend(Path(local_appdata) / name / "piper" for name in ("MeaTabularBP", "MeaTabularBP-Beta"))
    unique = []
    for folder in folders:
        if folder not in unique:
            unique.append(folder)
    return unique


def find_piper_executable(folder):
    direct = folder / PIPER_EXECUTABLE
    if direct.is_file():
        return direct
    return next((path for path in sorted(folder.rglob(PIPER_EXECUTABLE)) if path.is_file()), None)


def _quality_from_stem(stem):
    parts = stem.split("-")
    return parts[2] if len(parts) >= 3 else ""


def _name_from_stem(stem):
    parts = stem.split("-")
    return parts[1] if len(parts) >= 2 else stem


def read_voice_model(model, executable):
    config = model.with_name(model.name + ".json")
    if not config.is_file():
        raise FileNotFoundError(f"{model.name} has no matching {config.name} file")
    with config.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{config.name} is not a Piper voice configuration")
    stem = model.stem
    dataset = data.get("dataset")
    name = dataset if isinstance(dataset, str) and dataset else _name_from_stem(stem)
    audio = data.get("audio") if isinstance(data.get("audio"), dict) else {}
    quality = audio.get("quality") if isinstance(audio.get("quality"), str) else _quality_from_stem(stem)
    language_data = data.get("language") if isinstance(data.get("language"), dict) else {}
    language = language_data.get("code") if isinstance(language_data.get("code"), str) else stem.split("-")[0]
    base = {
        "name": name.replace("_", " ").title(),
        "quality": quality,
        "language": language,
        "gender": "NotSet",
        "engine": "piper",
        "model": str(model),
        "executable": str(executable),
    }
    speakers = data.get("speaker_id_map")
    if isinstance(speakers, dict) and len(speakers) > 1 and all(
        isinstance(key, str) and isinstance(value, int) for key, value in speakers.items()
    ):
        return [
            {**base, "name": f"{base['name']} - {speaker.replace('_', ' ')}", "speaker": speaker_id}
            for speaker, speaker_id in sorted(speakers.items(), key=lambda item: item[1])
        ]
    return [base]


def discover_piper_voices(folders=None):
    """Return ``(voices, error)`` for every Piper installation found in ``folders``."""
    voices = []
    errors = []
    for folder in piper_search_folders() if folders is None else folders:
        if not folder.is_dir():
            continue
        executable = find_piper_executable(folder)
        models = sorted(path for path in folder.rglob("*.onnx") if path.is_file())
        if executable is None:
            if models:
                errors.append(f"{PIPER_EXECUTABLE} was not found in {folder}")
            continue
        if not models:
            errors.append(f"no .onnx voice models were found in {folder}")
            continue
        for model in models:
            try:
                voices.extend(read_voice_model(model, executable))
            except (OSError, ValueError) as exc:
                errors.append(str(exc))
    return voices, "; ".join(errors) or None


def _quote(value):
    return "'" + str(value).replace("'", "''") + "'"


def piper_speech_script(executable, model, text, speaker=None):
    """PowerShell that synthesises ``text`` with Piper to a temporary WAV and plays it."""
    arguments = f"--model {_quote(model)}"
    if speaker is not None:
        arguments += f" --speaker {int(speaker)}"
    return (
        "$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'; "
        "$OutputEncoding = New-Object System.Text.UTF8Encoding $false; "
        "$wav = Join-Path ([System.IO.Path]::GetTempPath()) "
        "('mea-tabula-piper-' + [guid]::NewGuid().ToString('N') + '.wav'); "
        "try { "
        # Piper logs to stderr; PowerShell 5.1 would turn that into a terminating error while stopping.
        "$ErrorActionPreference = 'Continue'; "
        f"{_quote(text)} | & {_quote(executable)} {arguments} --output_file $wav 2>$null; "
        "$code = $LASTEXITCODE; $ErrorActionPreference = 'Stop'; "
        "if ($code -ne 0) { throw ('Piper speech synthesis failed (error ' + $code + ').') }; "
        "if (-not (Test-Path -LiteralPath $wav)) { throw 'Piper did not produce any audio.' }; "
        "$player = New-Object System.Media.SoundPlayer($wav); "
        "try { $player.PlaySync() } finally { $player.Dispose() } "
        "} finally { Remove-Item -LiteralPath $wav -Force -ErrorAction SilentlyContinue }"
    )
