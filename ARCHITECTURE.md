This file is how the code is built today. For goals, scope and roadmap, see PROJECT-PLAN.md; if they disagree, this file wins.

# Health Multitool: Architecture

**Status (12 December 2026): no app code yet.** This repo holds the approved plan and this outline. M1 (app shell +
Overview) builds the first version, v.0.1.0. Everything marked *planned* below becomes real in M1; update this file in
the same commit as each change.

## 1. What the app is

A desktop app (Python + PySide6) for Windows and macOS (Apple Silicon) that checks the network and the computer's health
and gives plain-language verdicts. One window, a sidebar of tools, slow work in background jobs. English and Spanish
(Mexico). Reference app: Audio Multitool (`github.com/drglovedemo/audio-multitool`), whose shell is copied, not shared.

## 2. Stack (each with the reason and what was rejected)

| Part | Choice | Why | Rejected |
|---|---|---|---|
| Language + UI | Python 3.12+, PySide6 | Same as Audio Multitool; its shell (jobs, setup, language, theme, Run tests) is proven | Electron/web UI: heavier, new stack |
| System numbers | psutil | CPU, RAM, disks, network, processes on both OSes from one library | Separate per-OS code for every number |
| DNS | dnspython | Lookups and resolver comparison without reading `nslookup` text, which changes with the Windows language | Parsing `nslookup` |
| Speed test | librespeed-cli (installed by the setup window) | Open, uses public LibreSpeed servers, small binary for both OSes | Ookla (owner's rule); iperf3 parked (needs a second machine) |
| Disk health | smartmontools (`smartctl`), with the OS's own Healthy/Warning flag as the no-admin fallback | The standard SMART reader on both OSes | OS flag alone (too little detail) |
| GPU (Windows) | `nvidia-smi` | Ships with the NVIDIA driver; usage and temperature without admin | Vendor SDKs |
| Charts | Qt's built-in charts; pyqtgraph only if live timelines stutter (risk 9 in the plan) | No new dependency first | — |
| History | SQLite (Python built-in) | Many small timed records, queries by date | JSON files (slow to search as history grows) |
| Packaging (M5) | PyInstaller, same setup and self-update as Audio Multitool | Already proven for this owner | Other packagers |

## 3. Planned folder layout (M1)

```
run.pyw                    start without a console window (Windows); also works with python
app/                       main.py (QApplication, theme, window), window.py (sidebar + pages),
                           registry.py (finds tools), settings_page.py, selftest.py (Run tests), setup/ (setup window)
core/                      __init__.py (__version__), settings.py, paths.py (all data folders), theme.py (the ONE
                           palette), jobs.py (background work), widgets.py, errors.py, language.py + texts,
                           programs.py (helper programs), history.py, verdict.py (status scale + wording)
core/platform/             the ONLY place with OS-specific code: windows.py, mac.py, common interface in __init__.py
features/<name>/           one folder per tool: feature.py (spec), logic.py (no Qt), ui.py, tests/
tests/                     tests for app/ and core/ (fake OS answers, saved command outputs EN/ES/Mac)
docs/handoffs/             one prompt per session handoff ("M1 HANDOFF.md", ...); exists now
```

## 4. Ground rules

1. **Read-only by default.** Anything that changes the system or network is a *fix*: from a fixed allowed list,
   explained, confirmed, undoable, using the OS's own admin prompt for one action at a time (M11).
2. **Never runs as admin.** Each tool declares what it can't see without admin and shows a "Limited" badge with a
   plain reason.
3. **OS-specific code only in `core/platform/`.** Tools ask the platform layer; they never run OS commands themselves.
4. **Features never import each other.** A tool that fails to load shows an error page; the rest keeps working.
   Deleting a tool's folder breaks nothing else. Tools that combine others (the wizard) go through `core`.
5. **`logic.py` has no Qt.** Slow work (commands, network, scans) always runs as a background job; nothing slow
   before the window appears.
6. **Packaging-ready:** every data path comes from `core/paths.py` (user data folder), never from the code folder.
7. **Never touches the owner's files.** The storage explorer only reads sizes and opens Explorer/Finder.
8. **Outbound connections only:** speed test server, public IP / leak service, DNS queries the user triggers, setup
   downloads from each program's publisher (pinned versions, checksums). No telemetry.
9. **Errors are plain-language messages**; "no internet" is a verdict, not a crash.

## 5. Main flows (planned)

- **Start:** window first, then a check for helper programs; the setup window opens on first run (language step, then
  installs missing programs into the app's own programs folder after asking).
- **A tool's work:** the page asks → `jobs.submit(...)` runs `logic` in the background → `logic` calls
  `core/platform` → result → `core/verdict` turns it into status + plain sentence → page shows it.
- **Wizard:** runs the network checks in order and stops at the first clear cause.

## 6. Data on disk (planned)

| What | Windows | Mac |
|---|---|---|
| Settings (JSON) | `%APPDATA%\Health Multitool\settings.json` | `~/Library/Application Support/Health Multitool/settings.json` |
| History (SQLite) | same folder, `history.db` | same folder, `history.db` |
| Helper programs | same folder, `programs\` | same folder, `programs/` |
| Packaged app (M5) | `%LOCALAPPDATA%\Programs\Health Multitool\` | `/Applications/Health Multitool.app` |

Tests use a temporary folder (environment variable override, as in Audio Multitool).

## 7. Design

Research: `~/.claude/design-notes.md` ("Signs of AI-made design", "Dark desktop tools", "Status and health
dashboards"). Direction: **calm diagnostic instrument**, same family as Audio Multitool, dense and table-first.

| Role | Colour | Contrast on bg |
|---|---|---|
| Background | `#121417` cool graphite | — |
| Surface (panels, sidebar) | `#1b1e22` | — |
| Line (separators only) | `#2c3036` | decorative |
| Text | `#e6e8eb` off-white | 15.0:1 |
| Dim text, control outlines | `#9aa1aa` | 7.1:1 |
| Accent (main button, selection, sidebar marker) | `#6f9fd8` muted steel blue | 6.7:1 |
| Status good | `#5fb878` + ✓ + word | 7.6:1 |
| Status warning | `#e0a83a` + ! + word | 8.6:1 |
| Status critical | `#e5675a` + ✕ + word | 5.6:1 |
| Status limited / unknown | `#8a919a` + – + word | 5.8:1 |

One reason: graphite + one cool, muted accent reads calm and clinical; status colours are kept apart from the accent
so they always mean status. Rules: never colour alone; verdict large at top left; no gradients, glow, glass,
shadows, speedometer dials, emoji icons or made-up health scores; native fonts; Audio Multitool's button rule
(rounded, 100 ms hover fade, pressed/focus/disabled looks).

## 8. Running and testing (planned, M1)

| Task | Command |
|---|---|
| Set up (Windows) | `py -m venv .venv` then `.venv\Scripts\pip install -r requirements.txt` |
| Set up (Mac) | `python3 -m venv .venv` then `.venv/bin/pip install -r requirements.txt` |
| Start | Desktop shortcut (Windows, made by `make_shortcut.py`) or `Start Health Multitool.command` (Mac) |
| Tests | `python -m pytest -q`, or Settings → Advanced → Run tests |

## 9. Versions

Semantic Versioning, shown as `v.X.Y.Z` in the window title, CHANGELOG.md and commit messages. M1 = v.0.1.0.
Every version is tagged on main as `v.X.Y.Z` and the tag is pushed. Audio Multitool tags as `V8.4.2`, so its
self-update code must be adapted to this tag style when it is copied in M5.
