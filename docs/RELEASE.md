# Build, verify and recover Health Multitool

## Build on the target computer

Run in the project folder with a native Python 3.15 virtual environment. These commands use the project's
existing .venv. For a fresh checkout create it with `py -3.15 -m venv .venv` on Windows or
`python3.15 -m venv .venv` on Apple Silicon. Keep the source dependencies if you also run pytest.

**Windows PowerShell**

```powershell
.venv\Scripts\python -m pip install --only-binary=:all: -r requirements-build.txt
.venv\Scripts\python build_app.py
```

**Mac Terminal**

```bash
.venv/bin/python -m pip install --only-binary=:all: -r requirements-build.txt
.venv/bin/python build_app.py
```

Each run creates fresh `build/<timestamp>` and `dist/<timestamp>` folders. Use only a ZIP with a matching
`.zip.sha256` from a successful run. The build starts the helper, checks the extracted app using temporary data,
opens setup, constructs all tools in both languages without starting live tests, shows Settings offscreen, runs
the packaged tests and checks for a clean exit. A Mac build also checks the ad hoc code signature. No Developer ID
or notarization is included. A checksum confirms file integrity relative to the publisher, not publisher identity.

## Verify a download

In the folder containing both files, compare the two SHA-256 values on Windows, or look for OK on Mac.
Stop if they differ. Substitute the release tag for future versions.

```powershell
(Get-FileHash -Algorithm SHA256 .\Health-Multitool-v.0.6.1-windows-x64.zip).Hash.ToLower()
Get-Content .\Health-Multitool-v.0.6.1-windows-x64.zip.sha256
```

```bash
shasum -a 256 -c Health-Multitool-v.0.6.1-macos-arm64.zip.sha256
```

## Recovery

Close all copies. If the original app still opens after an interruption, keep using it. If the installation is
missing, look beside the normal app folder for the latest **Health Multitool recovery-…** containing a complete
previous **Health Multitool** folder (Windows) or **Health Multitool.app** (Mac). Copy that item back to its
normal location only if the destination is empty. Never use the **new** or **failed-…** copy for recovery.
Keep any broken installation separate and get help before replacing it. Never move or change the user data folder.
Recovery folders can take several hundred MB per update. They stay until you review them.

## Release checklist

1. Run the full suite and both native builds on the same commit. GitHub Actions **Tests** covers Python 3.12.
   **Packages** builds on Python 3.15. Inspect both jobs and the tag match. Never move an existing tag.
2. On Windows, install in isolation, launch, run diagnostics, then check an update and cancellation. On a real
   MacBook, verify Finder extraction, first open, launch from Applications, both languages and packaged checks.
   Up to v.0.6.1 no permission prompts appear (no tool needs Location or Local Network yet). From the Wi-Fi and
   home-devices milestone (M7), check Local Network and Location, record which prompts actually appear and whether
   decisions persist after reopening and updating. No prompt is not evidence of permission. Avoid changing machine-wide security or privacy settings.
3. After the version is merged and tagged, download the two **Packages** artifacts for the tag. Extract the
   outer Actions wrappers only. Keep the inner ZIPs intact to preserve Mac links and executable permissions.
   Verify both checksums, confirm each ZIP holds `LICENSE` and `THIRD-PARTY-NOTICES.md` (`unzip -l`), and review the four
   files with the owner. This workflow never publishes.
4. Only with publication approval and completed checks, attach those two ZIPs and their two .sha256 files to the
   existing tag in GitHub Releases, using the exact filenames. Review release notes and mark the stable channel's
   latest release. Confirm GitHub's asset digest matches each local checksum. Before publication the update
   checker can show that no public release exists. A live upgrade needs a later public release.
