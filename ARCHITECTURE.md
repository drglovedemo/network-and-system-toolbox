This file is how the code is built today. For goals, scope and roadmap, see PROJECT-PLAN.md; if they disagree, this file wins.

# Health Multitool: Architecture

**Status (12 December 2026): v.0.1.0 (milestone M1).** The app shell (sidebar, tool registry, background jobs,
settings, language, setup window, Run tests, launchers, platform layer) and the Overview tool. Next: M2 (latency
monitor + DNS tools), not started.

## 1. What the app is

A desktop app (Python + PySide6) for Windows and macOS (Apple Silicon) that checks the network and the computer's health
and gives plain-language verdicts. One window, a sidebar of tools, slow work in background jobs. English and Spanish
(Mexico). Reference app: Audio Multitool (`github.com/drglovedemo/audio-multitool`), whose shell is copied, not shared.

## 2. Stack (each with the reason and what was rejected)

| Part | Choice | Why | Rejected |
|---|---|---|---|
| Language + UI | Python 3.12+ (tested on 3.15), PySide6 6.12 | Same as Audio Multitool; its shell (jobs, setup, language, theme, Run tests) is proven | Electron/web UI: heavier, new stack |
| System numbers | psutil | CPU, RAM, disks, network, processes on both OSes from one library | Separate per-OS code for every number |
| DNS (M2) | dnspython | Lookups and resolver comparison without reading `nslookup` text, which changes with the Windows language | Parsing `nslookup` |
| Speed test (M3) | librespeed-cli (installed by the setup window) | Open, uses public LibreSpeed servers, small binary for both OSes | Ookla (owner's rule); iperf3 parked (needs a second machine) |
| Disk health (M8) | smartmontools (`smartctl`), with the OS's own Healthy/Warning flag as the no-admin fallback | The standard SMART reader on both OSes | OS flag alone (too little detail) |
| GPU (Windows) | `nvidia-smi` | Ships with the NVIDIA driver; usage and temperature without admin | Vendor SDKs |
| GPU (Mac) | `ioreg -c IOAccelerator` ("Device Utilization %") | No admin needed; else "not available on this Mac" | `powermetrics` (needs admin) |
| Charts | Qt's built-in charts when a tool needs a timeline (M2); pyqtgraph only if they stutter (risk 9). M1 has none | No new dependency first | — |
| History (M3) | SQLite (Python built-in), file `history.db` | Many small timed records, queries by date | JSON files (slow to search as history grows) |
| Packaging (M5) | PyInstaller, same setup and self-update as Audio Multitool | Already proven for this owner | Other packagers |

## 3. Files

```
run.pyw                         start without a console window (Windows); also works with python
make_shortcut.py                makes the Windows desktop shortcut (icon drawn by core/theme.py into assets/, git-ignored)
Start Health Multitool.command  Mac launcher (double-click; runs .venv/bin/python run.pyw; executable in git)
requirements.txt                PySide6, psutil, pytest, pytest-qt
conftest.py, pytest.ini         test setup: temporary data folder per test, hidden windows, a fake psutil
app/
  main.py                       start-up: Qt app, style, language, crash handler, setup window on first start, window
  window.py                     MainWindow (sidebar + pages, built on first open) and ErrorPage (a tool that broke)
  registry.py                   finds features/<name>/feature.py; a tool that fails to import is listed with its error
  settings_page.py              Settings: language (+ Restart now), helper programs (+ Run setup again), Run tests
  selftest.py                   Run tests: pytest in a separate python.exe as a job; plain-language result
  setup/window.py               setup window: language step, then helper programs found / not found
  texts.py (+ _es_mx), setup/texts.py (+ _es_mx)    owner-facing texts
core/
  __init__.py                   APP_NAME, __version__ = '0.1.0', VERSION_TEXT = 'v.0.1.0'
  paths.py                      EVERY data path: data_dir, settings_file, history_db, programs_dir (+ code_dir, packaged)
  settings.py                   settings.json (damaged file kept aside as settings.broken-<date>.json, defaults used)
  jobs.py                       Job + JobManager (one-off background work), Ticker (repeating live readings)
  cancel.py                     CancelToken (Cancel stops a running program at once)
  errors.py                     HealthError, Cancelled, ProgramProblem; explain(error) → plain sentence
  verdict.py                    Status scale good/warning/critical/limited, Verdict, overall(); no Qt
  programs.py                   helper programs per OS and whether each is found (nvidia-smi in M1)
  theme.py                      THE palette, the style sheet, the drawn app icon (.ico writer)
  widgets.py                    label/button/line helpers, StatusBadge, Meter, the 100 ms hover fade
  context.py                    Context(settings, jobs, platform): what every tool page gets
  language.py                   English / Spanish (Mexico) switching (copied from Audio Multitool)
  texts.py (+ _es_mx)           status words, error texts, helper program descriptions
  platform/                     the ONLY OS-specific code
    __init__.py                 data types (MemoryInfo, DiskInfo, NetTotals, GpuInfo, Unavailable + reason codes),
                                current(), use() (tests)
    common.py                   BasePlatform: psutil numbers, drive/loopback filtering, find_program
    windows.py                  APPDATA, drive letters, nvidia-smi (finds it on PATH, System32 or NVSMI)
    mac.py                      ~/Library/Application Support, /Volumes, ioreg GPU use, sizes in 1000s like Finder
    process.py                  run()/stream(): no shell, no console window, whole tree stopped on timeout/cancel
features/overview/              the Overview tool
  feature.py                    spec read by the registry: ID, ORDER, title(), build(ctx)
  logic.py                      Sampler (no Qt): readings → rows with verdicts; the thresholds; number formatting
  ui.py                         OverviewPage: verdict top left, one row per part; Ticker every 1 s while visible
  texts.py (+ _es_mx), tests/test_overview.py
tests/                          test_core, test_jobs, test_platform, test_verdict, test_language, test_app
docs/handoffs/                  one handoff per session ("M1 HANDOFF.md", ...)
```

## 4. Ground rules

1. **Read-only by default.** Anything that changes the system or network is a *fix*: from a fixed allowed list,
   explained, confirmed, undoable, using the OS's own admin prompt for one action at a time (M11).
2. **Never runs as admin.** Each tool declares what it can't see without admin and shows a "Limited" badge with a
   plain reason (`Unavailable(reason)` from the platform layer → the tool's `REASONS` text).
3. **OS-specific code only in `core/platform/`.** Tools ask `ctx.platform`; they never run OS commands themselves.
   `app/selftest.py` starts pytest through `core.platform.process` too.
4. **Features never import each other** (nor `app`). A tool that fails to load or build shows an error page; the rest
   keeps working. Deleting a tool's folder breaks nothing else. Tools that combine others (the wizard) go through `core`.
5. **`logic.py` has no Qt.** Slow work (commands, network, scans) runs as a `Job` or `Ticker`; nothing slow before the
   window appears (the first Overview reading starts once the page is shown).
6. **Packaging-ready:** every data path comes from `core/paths.py` (user data folder), never from the code folder.
7. **Never touches the owner's files.** The storage explorer (M9) only reads sizes and opens Explorer/Finder.
8. **Outbound connections only:** speed test server, public IP / leak service, DNS queries the user triggers, setup
   downloads from each program's publisher (pinned versions, checksums). No telemetry. M1 makes no connections.
9. **Errors are plain-language messages**; "no internet" is a verdict, not a crash. An unexpected error shows a plain
   message box (`app/main.py` crash handler) and the app keeps running.

## 5. Main flows

- **Start:** `run.pyw` → `app.main.main()`: Qt app, style sheet, language (saved, else the computer's own). First start
  (no language saved, or setup not finished): the **setup window opens before the main window**, so the window is built
  in the chosen language. Then `MainWindow` finds the tools (`registry.discover`) and opens the first one.
- **A tool's work:** the page asks → `ctx.jobs.submit(...)` or a `Ticker` runs `logic` in the background → `logic`
  calls `ctx.platform` → result → `core.verdict` turns it into status + plain sentence → page shows it. Signals from
  the worker thread reach the page on the window's thread.
- **Overview:** `Ticker` every 1 s while visible → `Sampler.sample()` (GPU every 2 s, drives every 10 s, network
  speed = difference of byte counters) → `Snapshot(verdict, rows)` → `OverviewPage.apply`. One part failing becomes a
  "Limited" row; the overall verdict is the worst problem's sentence (+ "N more things need a look"); "Limited" never
  makes it worse. Rules: CPU ≥ 90 % for 10 s → warning; memory ≥ 85 % warning, ≥ 95 % critical; drive < 10 % free
  warning, < 5 % critical; GPU ≥ 83 °C warning, ≥ 90 °C critical; no network adapter up → warning.
- **Run tests:** Settings → Advanced → `selftest.run` as a job: `python -m pytest tests features -v` in the code
  folder; progress from each result line; "✓ All tests passed (…)" or the failed tests and the log.
- **Language change:** saved at once; widgets keep their texts, so Settings offers **Restart now** (starts a new copy,
  quits this one). Run setup again from Settings switches back after the dialog and says a restart is needed.
- **Wizard (M4):** runs the network checks in order and stops at the first clear cause.

## 6. Data on disk

| What | Windows | Mac |
|---|---|---|
| Settings (JSON) | `%APPDATA%\Health Multitool\settings.json` | `~/Library/Application Support/Health Multitool/settings.json` |
| History (SQLite, from M3) | same folder, `history.db` | same folder, `history.db` |
| Helper programs (from M3) | same folder, `programs\` | same folder, `programs/` |
| Packaged app (M5) | `%LOCALAPPDATA%\Programs\Health Multitool\` | `/Applications/Health Multitool.app` |

Settings keys: `language` (`en`, `es-MX`, or null until chosen) and `setup_done`. The environment variable
`HEALTH_MULTITOOL_DATA` replaces the whole data folder (the tests use a temporary one).

## 7. Design

Research: `~/.claude/design-notes.md` ("Signs of AI-made design", "Dark desktop tools", "Status and health
dashboards"). Direction: **calm diagnostic instrument**, same family as Audio Multitool, dense and table-first.
All colours live in `core/theme.py` (`PALETTE`, `STATUS_COLOURS`).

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
so they always mean status. Rules: never colour alone (`StatusBadge` = colour + symbol + word); verdict large at top
left; no gradients, glow, glass, shadows, speedometer dials, emoji icons or made-up health scores; native fonts (Segoe
UI on Windows, the system font on a Mac, sizes × 4/3 there); usage bars are neutral grey (status is the badge's job);
Audio Multitool's button rule (rounded, 100 ms hover fade in three steps via `hin`/`hout`, pressed/focus/disabled
looks). The app icon is a pulse line drawn in code (no image files).

## 8. Language

Every owner-facing text is a constant in a `texts.py` (English) with the same name and `{fields}` in `texts_es_mx.py`
(informal "tú"). Each `texts.py` ends with `language.register(__name__)`; `language.use(code)` copies the Spanish over
the English. Plurals: `Plural(one, other)`. `tests/test_language.py` lists every texts module and fails when a text,
a dict entry or a `{field}` is missing in Spanish. Development text (code, docs, commits, pytest's own summary line in
Run tests) stays English.

## 9. Running and testing

| Task | Command |
|---|---|
| Set up (Windows) | `py -m venv .venv` then `.venv\Scripts\python -m pip install -r requirements.txt` |
| Set up (Mac) | `python3 -m venv .venv` then `.venv/bin/python -m pip install -r requirements.txt` |
| Desktop shortcut (Windows) | `.venv\Scripts\python make_shortcut.py` |
| Start | Desktop shortcut (Windows) or `Start Health Multitool.command` (Mac); or `.venv` python `run.pyw` |
| Tests | `python -m pytest -q` (about 3 s, 107 tests), or Settings → Advanced → Run tests |

Tests use fake OS answers: `conftest.FakePsutil` and saved `nvidia-smi` / `ioreg` outputs in `tests/test_platform.py`.
Not covered by automatic tests: the look (checked by eye on Windows), real Mac behaviour (only fake `ioreg` output),
a GPU other than NVIDIA on Windows, Run tests' button in the real window (checked by hand once).

**Add a tool:** make `features/<name>/` with `feature.py` (`ID`, `ORDER`, `title()`, `build(ctx)`), `logic.py` (no Qt),
`ui.py`, `texts.py` + `texts_es_mx.py` (add the module to `TEXT_MODULES` in `tests/test_language.py`) and `tests/`.
OS-specific needs go into `core/platform/` as a new method with an `Unavailable` reason.

## 10. Versions

Semantic Versioning, shown as `v.X.Y.Z` in the window title, CHANGELOG.md and commit messages. M1 = v.0.1.0; each
later milestone bumps MINOR. Every version is tagged on main as `v.X.Y.Z` and the tag is pushed. Audio Multitool tags
as `V8.4.2`, so its self-update code must be adapted to this tag style when it is copied in M5.
