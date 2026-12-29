# Piper text-to-speech

The Prompted BP Assistant reads its guidance with
[Piper](https://github.com/rhasspy/piper), an offline neural text-to-speech
engine, using the `en_GB-cori-high` voice. Piper and its voice model are
not distributed with this repository; everything in this folder except this
README is ignored by git.

## Bundling Piper with a build

1. Download the Windows release archive (`piper_windows_amd64.zip`) from the
   Piper releases page and extract it here so that `bp_app/piper/piper.exe` and
   `bp_app/piper/espeak-ng-data/` exist.
2. Download `en_GB-cori-high` from the Piper voices collection. Each voice is
   two files that must sit together, for example
   `en_GB-cori-high.onnx` and `en_GB-cori-high.onnx.json`. Place them in
   this folder (a `voices/` sub-folder is fine) and keep the voice's
   `MODEL_CARD` alongside them as a licence record.
3. Build as usual. `MeaTabularBP.spec` checks and copies the runtime and voice
   into the application and adds the Microsoft runtime DLLs supplied with
   PySide6 beside `piper.exe`. The installer includes them.

## Licences

Piper itself is MIT licensed. Its Windows release bundles eSpeak NG
(GPL-3.0, used for phonemisation via `piper_phonemize.dll` and
`espeak-ng-data`) and ONNX Runtime (MIT). The About tab, README and detailed
guide credit these components; keep those acknowledgements current if you
change what is bundled.

## Recommended voice

`en_GB-cori-high` (British English, female) is recommended for distribution:
its training recordings are public domain (LibriVox) and the model card carries
no usage restrictions. It adds about 115 MB to the build and takes one to two
seconds to begin speaking a prompt.

Check each model card before distributing other voices. At the time of writing
`en_GB-alan` is "all rights reserved, not for commercial use",
`en_GB-northern_english_male` and `en_GB-southern_english_female` are
CC BY-SA 4.0, and `en_GB-aru` (12 speakers) is CC BY 4.0, which requires
attribution.

## Adding Piper to an installed copy

Users can add Piper without rebuilding by creating a `piper` folder containing
the same files in either of these locations:

- `%LOCALAPPDATA%\MeaTabularBP\piper` (or `MeaTabularBP-Beta\piper` for the beta)
- the `piper` folder next to `MeaTabularBP.exe` in the installation folder

The assistant requires the `en_GB-cori-high` model and its matching JSON file.
Check the licence of each voice model before distributing it.
