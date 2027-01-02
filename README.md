# MeaTabularBP

MeaTabularBP is a feature-complete beta personal blood pressure application. It
imports readings from compatible paired Omron monitors using
[Omblepy](https://github.com/felthamn136/omblepy) and stores them locally in
SQLite. Development and Bluetooth testing are on Windows. The application has
been tested with the Omron EVOLV (HEM-7600T-E) and RS7 Intelli IT
(HEM-6232T-E).

## Features

- Transfer monitor readings, import CSV files or enter measurements manually.
  Existing readings are never overwritten; conflicting timestamps are reported.
- Review measurement history, notes, charts and descriptive statistics, with
  optional chart accessibility settings.
- Assign readings to morning or evening sessions, optionally group new Bluetooth
  readings using wake-based tracking days, and review sessions or a home
  monitoring assessment.
- Save agreed blood-pressure reference values, patient and GP details, and a patient-reported
  medication register.
- Preview and save GP reports with the combined Dashboard chart and optional
  informational Statistics snapshot, and browse the user guide offline.

Device indicators and assessments are not diagnoses, and medication records
are patient-reported. Check readings and reports and consult a clinician when
needed. See the [detailed guide](<docs/BP Test Display.md>) for instructions,
limitations and interpretation.

## Approved design reference

The [dashboard design review](<Dashboard Design Review.cmd>) is the approved
visual style and layout reference for the application. It runs separately with
temporary sample data and does not synchronise with a monitor. The application
uses the logo's navy, blue and teal for buttons and icons, including its own
message dialogs. Windows-managed file and printer dialogs retain system styling.

## Start the app

### Installed beta

After running the Windows test installer, open **Mea Tabula Beta** from the
Start menu, or use the desktop shortcut if you chose to create one. If shortcuts
were not installed, run `MeaTabularBP.exe` from the installation folder.

### From source

Install Python with Tkinter. In PowerShell, open the repository folder and run
these commands once to initialize the Omblepy submodule and install dependencies:

```powershell
git submodule update --init --recursive
python -m pip install -r .\requirements.txt -r .\omblepy\requirements.txt
```

Then start the app from the repository folder:

```powershell
python .\bp_test_display.py
```

Alternatively, if you have already built the Windows application, run
`dist\MeaTabularBP\MeaTabularBP.exe`.

## Windows test installer

The unsigned per-user beta installer includes Python, SQLite, Omblepy, Qt and
the offline Piper runtime and Cori voice. No separate speech installation is
needed. Windows may show an unsigned-publisher warning. Installation on a
separate clean Windows machine still needs testing.

A first packaged beta starts with a bundled empty database template, separate
from earlier versions. Existing data is not deleted or imported.
Reinstallation or upgrade preserves beta readings. Close all copies of the app
before setup and do not reopen them until it finishes. If a beta database is found, setup
creates a checked `readings.pre-installer-*.sqlite3` backup alongside it;
setup stops if the backup fails. Setup does not create, migrate or delete the
readings database. Uninstall offers to remove the beta database, backups, settings
and transfer files; keeping them is the default. Silent uninstall always keeps
them. Exports and backups saved elsewhere and the Windows Bluetooth pairing are
not removed.

For build instructions, see
[Build the Windows test installer](<docs/BP Test Display.md#build-the-windows-test-installer>).

## Versioning

The project uses `MAJOR.MINOR.PATCH` versions: increase MAJOR for incompatible
changes, MINOR for backwards-compatible features, and PATCH for fixes. While
the application is still pre-1.0, a MINOR increase may also include
incompatible changes; describe those clearly in the release notes.

Pre-releases use a suffix such as `0.2.0-beta.1`; increment the final number
for subsequent betas of the same version. The existing `v0.1.0-beta` tag
predates this numbering convention. The current development target is
`0.2.0-beta.12`, a feature-complete beta build. It updates button and icon
colours to match the Mea Tabula logo, including a distinct Prompted BP Assistant
icon. Beta 11 made the assistant fit smaller screens, added metric icons and
bundled a verified empty database template for new installations. Beta 10
replaced the assistant with the verified sequence and bundled its offline speech
dependencies. Earlier betas improved startup performance and applied the approved light style
throughout the application, added alternating row colours to the history,
sessions and medication tables, and added optional offline
Piper voices to the Prompted BP Assistant, bundled the public-domain
`en_GB-cori-high` voice in the installer, credited third-party components,
corrected the name of the Prompted BP Assistant,
added daily and AM/PM average charts to the Home Monitoring Assessment report
and updated charts, report options, accessibility and the offline guide.
The minimum main-window client size is
1024 by 680 pixels. Existing beta data remains compatible and is preserved
during upgrades.

The application version is defined in
[bp_app/assets/app_version.txt](bp_app/assets/app_version.txt). The About tab
displays it, and the installer reads the version from the built application
payload for its metadata and filename. Each application build regenerates its
bundled offline guide with that version. Update the file before rebuilding for
a release, document
notable changes and compatibility considerations, and tag
the release commit with the same version prefixed by `v` (for example,
`v0.2.0-beta.1`). Development builds made from uncommitted changes or commits
after a release tag are not the tagged release, even if they share its version.
Database schema versions are separate from application versions.

## Device setup

In **Device Setup**, select the model and find or enter the monitor's address.
Confirm the device yourself: Bluetooth names do not prove its model. For a new
or reset monitor, select **Pair monitor**, follow the pairing-mode instructions
and approve any Windows pairing prompt. Pairing changes the monitor's pairing
configuration and can affect other connections. Then put it in transfer mode
and select **Connect and save device**. The app imports user 1. For subsequent
transfers, use **Synchronise** on the
Dashboard. **Forget saved device** removes the saved selection only; it does
not remove the Windows Bluetooth bond or change the monitor.

## Data, privacy and backups

- Packaged beta database: `%USERPROFILE%\MeaTabula-Beta\SQLite_UserDate\readings.sqlite3`.
  Running from source uses `%USERPROFILE%\SQLite_UserDate\readings.sqlite3`.
- Packaged beta transfer files: `%LOCALAPPDATA%\MeaTabularBP-Beta\readings\tests`
  on Windows. Source runs use `%LOCALAPPDATA%\MeaTabularBP\readings\tests`.
- The database, backups, transfer files and exported reports contain health
  data without application-level encryption. The app provides no database
  password. Protect your Windows account, use device encryption or BitLocker
  where available, and protect external backups separately. Disk encryption
  does not protect files from someone using your signed-in account.

Use **Settings > Back up database...** regularly and keep a protected copy on
separate storage. A backup contains only data saved when it was made. For safe
restoration, including preserving the existing database and its associated
files, follow [Backup and restore](<docs/BP Test Display.md#backup-and-restore>).
If a previously initialized database is missing, the app reports it rather
than silently replacing it; this protection cannot detect loss of both markers.

## Tests

```powershell
python -m unittest discover -s tests -v
```

Transfer tests use simulated readings and do not require a monitor.

## Project layout

- `bp_app/`: application, device and database modules.
- `tests/`: automated tests.
- `docs/`: detailed usage, database and build documentation.
- `omblepy/`: Omblepy Git submodule.
- `dist/`: generated builds, excluded from Git.

## Acknowledgements

Monitor transfer uses [Omblepy](https://github.com/userx14/omblepy) by
userx14 and contributors. The Prompted BP Assistant uses the
[Piper](https://github.com/rhasspy/piper) text-to-speech engine (MIT) by
Michael Hansen and the Rhasspy project, whose Windows release includes
eSpeak NG (GPL-3.0) and ONNX Runtime (MIT); the recommended `en_GB-cori-high`
voice was trained by Bryce Beattie on public-domain LibriVox recordings. The
pink noise recording is from [AudioCheck](https://www.audiocheck.net/) and is
for personal and educational use. Full details are in the
[Acknowledgements](<docs/BP Test Display.md#acknowledgements>) section of the
detailed guide.
