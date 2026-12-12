# Handoff - Health Multitool - 12 December 2026

## Feed this to
Model: GPT-6.1 Terra for Mac screen checks   Effort: high
Why: the remaining checks need the owner's Apple Silicon Mac and observation of native windows.
How: open a new session in the Mac clone, usually `~/Documents/Claude Code Projects/network-and-system-toolbox`.
The Windows clone is `%USERPROFILE%\Documents\Claude Code Projects\network-and-system-toolbox`.

## Prompt (copy everything in the box)

```text
Finish the MacBook checks for Health Multitool v.0.5.0, a Python/PySide6 desktop app. Read CLAUDE.md,
ARCHITECTURE.md, docs/handoffs/M5 HANDOFF 2.md and docs/RELEASE.md first. Check the current Git and CI state.
Use the verified arm64 ZIP from the v.0.5.0 Packages run. Review the destination before a fresh Finder install.
With the owner's permission for installation, check first open, both languages, Settings → Advanced → Run tests,
and which Local Network and Location prompts appear and persist on relaunch. Isolate data. Record omissions.
Never replace an existing installation or change security settings. Do not publish without explicit authorization.
Follow owner safety, design, version and Git rules. Stop on any failed check and report it. Summarize results.
```

## Status at a glance

- M5 code on `codex/m5-packaging`, based on `8697595`. Read current main and tag before continuing.
- Implementation `a123fba`, workflow correction `e3fb28f`, then Mac trust roots and test synchronization
  in the commit containing this handoff. Check the final tag's runs before selecting artifacts.
- Local `.venv\Scripts\python -m pytest -q` passed 551 tests on Windows Python 3.15.1. No separate type checker.
- At `e3fb28f`, [source CI](https://github.com/drglovedemo/network-and-system-toolbox/actions/runs/49034411351)
  passed on Python 3.12 (551 Windows, 548 Mac with 3 platform skips). Both
  [package jobs](https://github.com/drglovedemo/network-and-system-toolbox/actions/runs/49034411290) passed.
- No public GitHub Releases existed when checked. No publication authorized. M5 remains a release candidate.

## Done this session

- Native builds, icons, Mac bundle declarations, Windows installation from Settings, packaged Run tests,
  user-triggered GitHub releases, SHA-256 verification, safe extraction, backup and rollback. See ARCHITECTURE.md.
- A real Windows ZIP built with `.venv\Scripts\python build_app.py` passed frozen smoke checks. A disposable
  installation launched and closed. A simulated offline update to a throwaway v.0.5.1 package kept sample
  settings, a helper and the previous app. v.0.5.1 was never committed, tagged or published.
- Reviewed English and Spanish Settings previews with native Windows fonts. CI checks run offscreen.

## Left to do (in order)

1. Check the successful tag run, then follow the physical Mac checks in docs/RELEASE.md. A runner cannot test
   Finder quarantine, first open, permission persistence or replacement of the owner's app.
2. Review both downloads, checksums and release notes. Publish only with explicit approval and completed checks.
3. Test a live GitHub update when there is a later public release. Mark M5 shipped only when justified.

## Decisions (don't revisit unless the owner asks)

- Native PyInstaller directory builds plus an independent helper. Data stays separate. No telemetry, automatic
  downloads, admin, security overrides, changes to personal files, M6 tools or tray. Keep `v.X.Y.Z` tags immutable.

## Tried and didn't work

- Inline YAML misread a pip argument. Keep the multiline command. A CI warning showed an early test teardown,
  fixed by waiting for the final job signal. Qt's offscreen Windows preview drew boxes. Use native fonts for review.
- ZIP tests need raw backslash bytes since Windows rewrites the name when creating a ZIP.

## Not checked / risks

- Ad hoc signing gives no Apple-issued identity. First-open and permission decisions may differ across builds.
  The app does not force Location requests. No live published update, notarization or physical Mac test.

## Owner must do (if anything)

- Use a Mac session for the checks above. For isolated checks after a separate Finder first-open assessment,
  start the installed app from Terminal with a fresh temporary data directory for the session.

```bash
export HEALTH_MULTITOOL_DATA="$(mktemp -d)"
"/Applications/Health Multitool.app/Contents/MacOS/Health Multitool"
```

Repeat the second line in the same Terminal for a relaunch with the same temporary settings.
