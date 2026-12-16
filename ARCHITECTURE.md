This file is how the code is built today. For goals, scope and roadmap, see PROJECT-PLAN.md; if they disagree, this file wins.

# Health Multitool: Architecture

**Status (15 December 2026) — v.0.12.0 (Safe fixes).** Sixteen tools in the new look (light and dark, DESIGN.md);
M11 added three confirmed, undoable fixes (DNS page, Slow-internet wizard); M10 added Benchmark and Health report; M9 added Storage and Startup apps; M8 Disk health and Battery; M7 Wi-Fi and Home devices; M6 Traceroute, Public IP and
Connections. Packaged installation, offline diagnostics and optional GitHub updates. [Build and release checks](docs/RELEASE.md) include manual Mac
first-open checks; [docs/MAC-CHECKLIST.md](docs/MAC-CHECKLIST.md) lists what to try on a real Mac. M5 (v.0.5.0) was
published and then withdrawn for a missing licence; v.0.6.1 is the first download that includes the licence. v.0.7.0
and v.0.8.0 were tagged but never published: v.0.9.0 is the next published release.

## 1. What the app is

A desktop app (Python + PySide6) for Windows and macOS (Apple Silicon) that checks the network and the computer's health
and gives plain-language verdicts. One window, a sidebar of tools, slow work in background jobs. English and Spanish
(Mexico). Reference app: Audio Multitool (`github.com/drglovedemo/audio-multitool`), whose shell is copied, not shared.

## 2. Stack (each with the reason and what was rejected)

| Part | Choice | Why | Rejected |
|---|---|---|---|
| Language + UI | Python 3.12 or newer (CI tests 3.12 and 3.15; packages are built with 3.15), PySide6 6.12 | Same as Audio Multitool; its shell (jobs, setup, language, theme, Run tests) is proven | Electron/web UI: heavier, new stack |
| System numbers | psutil | CPU, RAM, disks, network, processes on both OSes from one library | Separate per-OS code for every number |
| DNS (M2) | dnspython | Lookups and resolver comparison without reading `nslookup` text, which changes with the Windows language; also reads the computer's own DNS servers | Parsing `nslookup` |
| Speed test (M3) | librespeed-cli 1.0.15 (installed by the setup window, Settings or the Speed test page), `--json-stream` output | Open, uses public LibreSpeed servers, small binary for both OSes; one JSON object per line, nothing parsed from text | Ookla (owner's rule); iperf3 parked (needs a second machine) |
| Disk health (M8) | Windows: storage queries through ctypes on a drive opened with no access rights (NVMe health log, temperature) + the Windows health flag (`MSFT_PhysicalDisk` via PowerShell `Get-CimInstance` JSON); Mac: `diskutil` + `system_profiler`; `smartctl` only when the owner installed it | Full NVMe numbers without admin (risk 5) | Installing smartmontools (admin-only installer, no SHA-256: risk 6) |
| Battery (M8) | psutil (charge); Windows: the battery driver through ctypes (SetupAPI + `IOCTL_BATTERY_*`); Mac: `ioreg` + `system_profiler SPPowerDataType` | No admin, nothing written, no translated text | WMI (no library, PowerShell slow), `powercfg /batteryreport` (writes a file) |
| GPU (Windows) | `nvidia-smi` | Ships with the NVIDIA driver; usage and temperature without admin | Vendor SDKs |
| GPU (Mac) | `ioreg -c IOAccelerator` ("Device Utilization %") | No admin needed; else "not available on this Mac" | `powermetrics` (needs admin) |
| Charts | Qt's built-in charts (`PySide6.QtCharts`), used by the Latency timeline. Risk 9 tested: a full hour of 1-second samples (3600 points ×2, worst case with many lost pings) redraws in about 60 ms per second, so no pyqtgraph | No new dependency | pyqtgraph (not needed) |
| Ping (M2) | Windows: `IcmpSendEcho` from `iphlpapi` through ctypes; Mac/Linux: an unprivileged ICMP socket, then the `ping` program as fallback | No admin and no translated text (risk 1): the OS answers with numbers | Parsing `ping` output on Windows (translated) |
| History (M2, M3) | SQLite (Python built-in), file `history.db`, `core/history.py` | Many small timed records, queries by date; latency summaries (M2) and speed tests (M3) | JSON files (slow to search as history grows) |
| Packaging (M5) | Native PyInstaller directory builds, Windows x64 and macOS arm64 | Fast launch, independent replacement helper | A self-extracting main app |

## 3. Files

```
run.pyw                         start without a console window (Windows); also works with python
make_shortcut.py                makes the Windows desktop shortcut (icon drawn by core/theme.py into assets/, git-ignored)
Start Health Multitool.app  Mac source launcher (double-click; no Terminal; runs .venv/bin/python run.pyw)
LICENSE                         GPL-3.0 text; the project is GPL-3.0-or-later
THIRD-PARTY-NOTICES.md          libraries and helper programs with their licences (both files are packaged: core.LICENSE_FILES)
requirements.txt                PySide6, psutil, dnspython, pytest, pytest-qt: exact pins, equal to requirements-build.txt
requirements-build.txt          pinned app and packaging dependencies, Mac HTTPS certificate bundle
build_app.py                    native build, icons, ZIP with Mac links, verification (fails without a licence file), SHA-256
packaging/Health.spec           PyInstaller tool markers, dynamic imports, translations, licence files (in _internal / Resources: the ZIP format allows nothing else at the top), Mac identity and purpose strings
packaging/updater.py            small independent helper that waits for confirmation and app exit
.github/workflows/              tests.yml (source, full history for the version-tag test), packages.yml (native builds)
conftest.py, pytest.ini         test setup: temporary data folder per test, hidden windows, a fake psutil
app/
  main.py                       start-up: Qt app, appearance (fonts, style, mode), language, crash handler, setup window on
                                first start, window
  window.py                     MainWindow (grouped sidebar with icons + pages, built on first open), AppMark, ErrorPage
  registry.py                   finds features/<name>/feature.py; a tool that fails to import is listed with its error;
                                sidebar group + icon per tool (feature GROUP / ICON, else the GROUPS / ICONS maps)
  settings_page.py              Settings: appearance (System / Light / Dark, live), language (+ Restart now), each tool's own section (feature.settings_section),
                                helper programs (+ Run setup again), Run tests
  selftest.py                   source pytest or packaged diagnostics as a job
  diagnostics.py                check tool inventory, translations, chart series and in-memory SQLite
  package_check.py              isolated frozen setup, both languages, all pages and Run tests button
  update_box.py                 Settings check, install, progress and cancel controls
  setup/window.py               setup window, 3 steps: language, appearance (cards with a drawn preview, applies live),
                                helper programs found / not found
  texts.py (+ _es_mx), setup/texts.py (+ _es_mx)    owner-facing texts
core/
  __init__.py                   APP_NAME, __version__, VERSION_TEXT (single version source)
  paths.py                      EVERY data path: data_dir, settings_file, history_db, programs_dir, cache_dir, temp_dir,
                                reports_dir, fixes_journal (+ code_dir, assets_dir, packaged)
  settings.py                   settings.json (damaged file kept aside as settings.broken-<date>.json, defaults used)
  history.py                    History: SQLite at paths.history_db(); tables latency (M2), speedtest (M3), disk_health and
                                battery (M8), benchmark (M10): add / read; prune() covers every table (TABLES); no Qt
  jobs.py                       Job + JobManager (one-off background work), Ticker (repeating live readings)
  cancel.py                     CancelToken (Cancel stops a running program at once)
  errors.py                     HealthError, Cancelled, ProgramProblem; explain(error) → plain sentence
  verdict.py                    Status scale good/warning/critical/limited, Verdict, overall(); no Qt
  checks/                       network rules shared by several tools (section 4, rule 4); no Qt, no feature imports
    __init__.py                 format_ms / format_percent / format_mbps (numbers in words)
    ping.py                     the targets from Settings (router_address, public_address), Stats, stats_of, status_for and
                                every ping threshold (loss %, delay ms) used by the Latency monitor and the wizard
    dns.py                      ask(), servers_for(), run_trials() (servers asked at the same time, Cancel) and find(): one
                                Finding (kind + status + numbers) per comparison; thresholds; the tools word it themselves
    speed.py                    run_test() (librespeed-cli `--json-stream`), assess() + ACTIVITIES (what a speed is good for)
    names.py                    clean_name(): what was typed or pasted → a host name (DNS and Traceroute)
    wifi.py                     SIGNAL_WEAK / SIGNAL_VERY_WEAK and signal_status() (the wizard and the Wi-Fi tool, M7)
    texts.py (+ _es_mx)         the speed test's progress, failure and verdict texts
  programs.py                   helper programs per OS, whether each is found, and for installable ones the pinned download
                                (address, SHA-256, size) per system: nvidia-smi and smartctl (Mac; detected only, never
                                installed), librespeed-cli (installable)
  install.py                    install(program, system, job): https download → checksum → unpack only the program into
                                paths.programs_dir(); Cancel; leaves nothing behind on failure; no Qt
  install_widget.py             InstallBox (Install button + progress + Cancel) and programs_grid(), used by the setup window,
                                Settings and the Speed test page
  theme.py                      THE tokens file: light + dark palettes (same keys), active COLOURS / STATUS (set_mode),
                                type, spacing, sizes, radius, contrast rules, fonts + icons (load_fonts, paint_icon), the
                                style sheet (build_qss; the drop-down chevron per colour in cache_dir), the drawn app icon
                                (.ico writer); old PALETTE / STATUS_COLOURS names
  appearance.py                 ThemeManager: System / Light / Dark (setting `appearance`), follows the OS, applies live
                                (theme_changed signal), AppStyle (Fusion + the focus ring outside buttons)
  assets/fonts/, assets/icons/  IBM Plex Sans/Mono TTFs + OFL.txt; Lucide SVGs + LICENSE (packaged)
  widgets.py                    label/button/rule helpers, Icon + themed_icon (tinted at paint time), StatusBadge (shape +
                                word), VerdictHeader, RangeStrip, ReportTable (columns by width, with hysteresis),
                                LimitedNote, PageState, split_verdict, Meter, FocusRing, the 100 ms hover fade,
                                scrolling_page(), tidy_table(), style_chart(), chart_font()
  fixes/                        M11 safe fixes (docs/FIXES.md): engine.py (look → plan → Ticket from the Confirm button only →
                                apply: re-check, journal, ONE command, read-back, automatic rollback), journal.py (undo journal),
                                words.py (preview / outcome in plain words), ui.py (FixDialog, FixesPanel, fix_button),
                                texts.py (+ _es_mx); used by the DNS page and the wizard, no Qt in engine / journal / words
  context.py                    Context(settings, jobs, platform, theme): what every tool page gets
  language.py                   English / Spanish (Mexico) switching (copied from Audio Multitool)
  texts.py (+ _es_mx)           status words, error texts, helper program descriptions
  updates/                      releases.py (GitHub), archive.py (safe ZIP), stage.py (prepare and confirm),
                                transaction.py (trial and rollback), texts.py + texts_es_mx.py (prompts)
  platform/                     the ONLY OS-specific code; every method and reason code: docs/PLATFORM.md
    __init__.py                 data types (readings, Unavailable + reason codes), current(), use() (tests)
    common.py                   BasePlatform: psutil numbers, programs, ICMP-socket ping, DNS servers, connections, Home
                                devices, battery charge, reveal() (M9), background_programs() (M9); else NOT_SUPPORTED
    icmp.py                     unprivileged ICMP socket ping and traceroute probe, ping-program reader (Mac)
    windows.py                  ctypes: IP Helper (ping, routes, probe, neighbour table), WLAN, app identity; Explorer
                                reveal, startup items (registry, Startup folders, schtasks, version.dll) (M9)
    mac.py                      route / networksetup / system_profiler / ioreg / arp readers; Finder reveal, Data-volume
                                firmlinks, launchd startup items (M9)
    disks_windows.py, disks_mac.py, battery_windows.py, battery_mac.py   M8 readers (storage queries, diskutil, ioreg)
    startup.py                  M9: pure parsers (command lines, .lnk targets, schtasks XML, launchd plists)
    bundle.py                   package layouts, installation paths, Mac HTTPS roots, launching children, helper errors
    netconfig.py                M11: NetworkTarget, DnsSetting, reason codes, strict address checks, NetworkFixes interface
    netconfig_windows.py, netconfig_mac.py   M11 backends: read the setting; run ONE command (Windows: PowerShell through UAC
                                `runas`; Mac: `osascript` with administrator privileges, values as arguments)
    uncached.py                 M10: disk read that skips the OS cache (Windows ctypes, Mac F_NOCACHE)
    process.py                  run()/stream(): no shell, no console window, whole tree stopped on timeout/cancel
features/<name>/                one folder per tool, always: feature.py (spec read by the registry: ID, ORDER, title(),
                                build(ctx), optional settings_section(ctx)), logic.py (no Qt), ui.py (the page),
                                texts.py + texts_es_mx.py, tests/ (the tool's own tests); extra files named below
features/overview, wizard,      one folder per tool, sidebar ORDER: overview 10, wizard (Slow internet) 15, latency 20,
  latency, dns, speedtest,      dns 30, speedtest 40, traceroute 50, public_ip 60, connections 70, wifi 75, lan_devices
  traceroute, public_ip, ...    (Home devices) 80, disk_health 100, battery 110, storage 120, startup_apps 130, benchmark
                                140, report 150 (M10; report/ has mask.py, sources.py, render.py). Extra files:
                                latency/timeline.py + speedtest/chart.py (QtCharts, restyled on a mode switch),
                                latency + speedtest settings_ui.py, disk_health/smartctl.py. What each logic.py holds:
                                docs/FEATURES.md (section "Short list")
tests/                          app, app_parts, language, versions, version_tag, requirements, package, releases, core,
                                jobs, history, install, verdict, theme (tokens, fonts, icons, live light / dark switch,
                                every page in both modes), widgets (verdict header, page states, verdict split);
                                platform tests: test_platform, _network_, _probes, _routes, _connections_, _wifi_, _lan_
                                (M7), _disk_, _battery_ (M8), _storage_, _startup_ (M9);
                                test_checks_ping / _dns / _speed / _wifi (core.checks; the tools' tests import their fakes)
DESIGN.md                       the design spec (redesign v.0.10.0): brief, tokens, components, Appearance setting
docs/design/                    the approved style tiles (PNG), made by tools/style_tile.py (offscreen, made-up data)
docs/FLOWS.md                   the longer tools step by step (speed test, installs, wizard, latency, DNS, traceroute,
                                public IP, connections, Wi-Fi, home devices, disk health, battery, storage, startup apps)
docs/PLATFORM.md, FEATURES.md   the platform layer file by file; every tool's files in detail
docs/TESTING.md                 what the tests fake, real calls, what they do not cover
docs/MAC-CHECKLIST.md           what to try on a real Mac and what to send back
docs/RELEASE.md                 build and release checks
docs/handoffs/                  one handoff per session ("M1 HANDOFF.md", ...); local only, git-ignored, not in the repo
```

## 4. Ground rules

1. **Read-only by default.** Anything that changes the system or network is a *fix*: from a fixed allowed list,
   explained, confirmed, undoable, using the OS's own admin prompt for one action at a time. M11 has exactly three:
   clear the DNS cache, switch the DNS server, renew the IP address (`core/fixes`, docs/FIXES.md). Only the Confirm
   button makes the single-use ticket the engine needs; tests use a fake system and never change the real one.
2. **Never runs as admin** (a fix asks the OS for one elevated command at a time). Each tool declares what it can't see without admin and shows a "Limited" badge with a
   plain reason (`Unavailable(reason)` from the platform layer → the tool's `REASONS` text).
3. **OS-specific code only in `core/platform/`.** Tools ask `ctx.platform`; they never run OS commands themselves.
   `app/selftest.py` starts pytest through `core.platform.process` too.
4. **Features never import each other** (nor `app`). A tool that fails to load or build shows an error page; the rest
   keeps working. Deleting a tool's folder breaks nothing else. One deliberate exception: `features/report/sources.py`
   reads other tools' `logic` through guarded imports ("Not measured" if one is missing or fails). Tools that combine
   others (the wizard) go through `core`:
   a rule or runner that a second tool needs moves into `core/checks/` with its tests (M4: the ping thresholds and
   targets, asking and judging DNS servers, running and judging a speed test; M7: the Wi-Fi signal limits), so each
   threshold exists once. `core.checks` returns statuses and numbers (DNS: a `Finding` kind); each tool keeps its own
   words. Only the speed test's texts moved too, because its progress and verdict sentences are the same in both tools.
5. **`logic.py` has no Qt.** Slow work (commands, network, scans) runs as a `Job` or `Ticker`; nothing slow before the
   window appears (the first Overview reading starts once the page is shown).
6. **Packaging-ready:** every data path comes from `core/paths.py` (user data folder), never from the code folder.
7. **Never touches the owner's files.** Storage (M9) only reads sizes (links and junctions never followed) and asks
   Explorer / Finder to show an item (`platform.reveal`); it has no delete, move or rename. Startup apps (M9) only
   reads: nothing is turned on or off, nothing is saved.
8. **Outbound connections only when the owner acts** (nothing at start, no telemetry):
   - Latency: pings to your router and one public server (1.1.1.1 by default), only while its page is open.
   - Wizard (its button): 60 pings each to the same two targets, `one.one.one.one` asked of your DNS and three public
     ones, one speed test.
   - DNS: the queries the owner triggers. Traceroute (Trace): three small pings per hop, up to 30 hops, to the site
     typed (its name looked up like the DNS tool does).
   - Speed test (Start): a LibreSpeed server; the server list from librespeed.org only on "Get the server list";
     librespeed-cli is never given `--share`, so nothing is uploaded.
   - Public IP (Check): one HTTPS request to `https://1.1.1.1/cdn-cgi/trace` (Cloudflare, chosen by the owner on 12
     December 2026); it sees the public address, the time and the program name "Health-Multitool"; nothing is saved.
   - Wi-Fi (Scan): the adapter listens for nearby radios; the link is read every 5 s while the page is open, nothing
     sent. Home devices (Scan): one empty UDP message to port 9 to each address of the home network (private ranges
     only, at most a /24, two rounds), then the computer's own neighbour table and reverse names from its own DNS
     server (which may be a public one).
   - Helper-program downloads from each publisher (pinned versions, checksums, only after Install); GitHub Releases
     only on a manual check or update.
   - Fixes (M11): a fix runs one local command; it makes no outbound connection of its own.
   - Disk health, Battery (M8), Storage and Startup apps (M9) send nothing: they only ask this computer (and a
     smartctl the owner installed). M9 added no outbound connection. Benchmark and Health report (M10) send nothing.
9. **Errors are plain-language messages**; "no internet" is a verdict, not a crash. An unexpected error shows a plain
   message box (`app/main.py` crash handler) and the app keeps running.

## 5. Main flows

Every tool after the Overview is told step by step, with every threshold, in [docs/FLOWS.md](docs/FLOWS.md).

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
- **Run tests** uses pytest in the source folder. A frozen copy runs four offline component checks, never pytest.
- **Installation and updates:** Settings → Check (GitHub's latest stable release) → Install: verified native ZIP, a
  staged copy tested, a separate helper switches folders with rollback. Step by step in docs/FLOWS.md.
- **Language change:** saved at once; widgets keep their texts, so Settings offers **Restart now** (starts a new copy,
  quits this one). Run setup again from Settings switches back after the dialog and says a restart is needed.
- **Latency:** `Ticker` 1 s while visible → router + public server pinged together (`core.checks.ping` limits) → the
  side with the problem named (home network or beyond the router); one summary per minute saved in `latency`.
- **DNS:** a job: `lookup` (A + AAAA) or `compare` (own servers + Cloudflare, Google, Quad9, 3 times each, at the same
  time, `core.checks.dns`). The page's **Fixes** section (M11): clear DNS cache, switch DNS server, renew IP address, and
  Recent fixes with Undo (also offered by the wizard after a DNS / router / internet verdict).
- **Speed test (M3):** Start → a job → `platform.stream_program(librespeed-cli --json-stream --concurrent 6)` → one
  JSON object per line (phase, progress, result) → a `SpeedRow` saved in `core.history` → verdict by what the speed is
  good for (`core.checks.speed.assess`). Missing program → Limited + Install.
- **Install a helper program:** Install → a job → pinned https download → SHA-256 check → only the program copied into
  `programs/`; Cancel or a failure leaves nothing behind.
- **Slow-internet wizard (M4):** one job, checks in order, stopping at the first clear cause: connection (+ the Wi-Fi
  signal, `core.checks.wifi`), router, internet (pings, `core.checks.ping`), DNS (`core.checks.dns`), speed (compared
  with your usual). The verdict is the cause + "What to do"; it changes nothing.
- **Traceroute (M6):** Trace → a job → three probes per hop at the same time (`platform.probe`, a hop limit; no program
  text read), up to 30 hops or 8 silent ones → verdict names where it slows down (home network or beyond the router).
- **Public IP and leak check (M6):** Check → a job → this computer's side first (`platform.route_to`: a VPN looks on?
  which DNS servers go where), then one HTTPS question to Cloudflare's trace page; a DNS server reached outside the VPN
  = **DNS leak** (warning). Never saved.
- **Connections (M6):** reads when first shown and on Refresh (a job → `platform.connections()`); a Mac hides other
  users' and system programs → Limited with the reason in a note (risk 4).
- **Wi-Fi (M7):** `Ticker` while visible (5 s; longer after a slow reading, at most 30 s) → `platform.wifi_details()`;
  Scan → a job → `platform.wifi_scan()` → signal (`core.checks.wifi`) and crowded-channel verdict with a quieter
  channel to pick (the own router's extra networks within 2 dB are not crowding; a scan is dropped when the link
  changes channel or band; Wi-Fi switched off on Windows reads as "Wi-Fi is off"). Names and hardware addresses never read;
  nothing saved.
- **Home devices (M7):** Scan → a job → the home network (private, at most a /24) → an empty UDP message to each
  address, twice → the computer's neighbour table (Windows re-reads it about 9 s later and keeps only confirmed
  entries; the Mac cannot tell, a note says so) → reverse names. Nothing saved; hardware addresses only on screen.
- **Disk health (M8):** first show and Check again → a job → `logic.read`: `platform.drive_health()` (Windows: storage
  queries + health flag; Mac: `diskutil`), then smartctl when found; joined by serial → `judge` per drive (OS failing,
  NVMe warning bits, spare, % used ≥ 90 / 100, bad sectors, errors grown since the last check, temperature) → one row per
  drive saved in `disk_health` (never the serial) → prune. Only the OS flag readable → Limited with the reason (SATA on
  Windows: admin; a Mac drive macOS says "Not Supported" for: `os_no_details`).
- **Battery (M8):** every show and Refresh → a job → `platform.battery()` → health % (≥ 80 good, 60-79 warning, < 60
  critical; the system's own "Service Recommended" never reads good) + cycles, charge, time left. The first reading of
  each day is saved (`battery`), never without a battery. No battery → Limited "This computer has no battery."
- **Storage (M9):** first show lists the drives (a job); Scan → one job → `logic.scan` walks the folder (Cancel,
  progress, short rests; links and junctions never followed; another drive inside not entered; Mac firmlinks counted
  once) → biggest first, drill down, Up; refused folders → Limited note. Verdict: a whole drive's fullness (≥ 90 %
  warning, ≥ 95 % critical), else the folder's size, + the biggest thing inside. "Show in File Explorer / Finder" →
  `platform.reveal`. Only `storage_folder` is saved.
- **Safe fix (M11):** a job reads the connection the internet uses and its DNS setting (refused with a plain reason: no
  network, VPN, address set by hand for Renew, setting unreadable) → preview (Network / Now / After, undoable?, which
  admin prompt) → Confirm (Cancel is the default; Enter, Esc, closing run nothing) → apply: re-read (stop if it
  changed), write the undo journal, run ONE command, read back; a failed or wrong read-back puts the old setting back
  (a timeout does not roll back; Undo stays offered). Undo = the same preview and confirmation, restores exactly the
  earlier setting, "automatic" included, also after a restart. Never run on a real system by tests (docs/FIXES.md).
- **Benchmark (M10):** Start → a job → CPU (one core, all cores), memory (copy, read), disk (128 MiB scratch file in
  `temp/`: sequential write, then an uncached read where the OS allows, else flagged "cached"); Cancel stops it; the
  file is always removed (old `benchmark-*.tmp` too, at the next start) → a row in `benchmark`; verdict against the
  median of the last 5 earlier runs (≥ 20 % slower = warning; floors disk 40 MB/s, memory 1000 MB/s). Cancel saves nothing.
- **Health report (M10):** Export → a job → `sources` reads each section from the saved history and the other tools'
  logic (a section that fails is "Not measured"; nothing starts network traffic) → `mask` hides IPs, hardware addresses
  and the computer name by default (user name and home paths always) → `render` writes
  `reports/health-report-YYYY-MM-DD-HHMMSS[-N].html` (inline CSS and icons, never overwrites). Details: docs/BENCHMARK-REPORT.md.
- **Startup apps (M9):** first show and Refresh → a job → `platform.startup_items()` (Windows: Run / RunOnce keys,
  StartupApproved, Startup folders, sign-in / start-up tasks, automatic services counted; Mac: launchd plists +
  `launchctl print-disabled`; login items only for administrators → a Limited note) and `background_programs()` (0.6 s
  of processor use, memory; top 25). The verdict only counts; what could not be read gets its own Limited note.
  Nothing saved, nothing turned on or off.

## 6. Data on disk

| What | Windows | Mac |
|---|---|---|
| Settings (JSON) | `%APPDATA%\Health Multitool\settings.json` | `~/Library/Application Support/Health Multitool/settings.json` |
| History (SQLite, from M2; speed tests from M3) | same folder, `history.db` | same folder, `history.db` |
| Helper programs (from M3) | same folder, `programs\` | same folder, `programs/` |
| Cache (v.0.10.0: drop-down arrow SVGs, remade when missing) | same folder, `cache\` | same folder, `cache/` |
| Undo journal of the fixes (M11) | same folder, `fixes.json` | same folder, `fixes.json` |
| Health reports (M10, never overwritten) / benchmark scratch file (removed after each run) | same folder, `reports\` / `temp\` | same folder, `reports/` / `temp/` |
| Packaged app (M5) | `%LOCALAPPDATA%\Programs\Health Multitool\` | `/Applications/Health Multitool.app` |

Settings keys: `language` (`en`, `es-MX`, null until chosen), `setup_done`, `history_days` (365; no screen yet),
`latency_router` (`''` = the computer's router) and `latency_public` (`1.1.1.1`), edited in Settings → Latency monitor
and also read by the wizard (`core.checks.ping`); `speedtest_server` (`''` = automatic, else LibreSpeed's number) and
`speedtest_server_name` (only to show it), edited in Settings → Speed test; `appearance` (`system` / `light` / `dark`, v.0.10.0); `storage_folder` (M9: the last folder chosen
in Storage, no default). `fixes.json` (M11) sits beside `settings.json`: the undo journal, newest first, at most 50
entries (id, kind, time, status, target, before / after, choice); written before each fix runs, replaced in one step; a
damaged file is kept aside as `fixes.broken-<date>.json`; a `started` entry from an earlier run reads as interrupted. History tables (`PRAGMA user_version` = 4; an older file gets new tables when opened; pruning
by `history_days` covers every table: `History.prune`, `TABLES`):
- `latency`: one row per minute per target (`time`, `target`, `address`, `connection`, `sent`, `lost`, `avg_ms`, `max_ms`).
- `speedtest`: one row per test (`time`, `connection` = wifi / wired / other / unknown, `server` name, `download` /
  `upload` Mbps, `ping` / `jitter` ms); never the Wi-Fi network's name or the computer's address (owner's decision, M3).
- `disk_health` (M8): one row per drive per check (`time`, `drive` = model + 8 hex of the serial's SHA-256, `kind`,
  `status`, `os_status`, `source`, temperature, power-on hours, % used, spare, media errors, reallocated, pending,
  uncorrectable). `battery` (M8): one row per local day (`day`, `time`, `health` %, `cycles`). `benchmark` (M10): one
  row per finished run (CPU single / all cores, memory copy / read, disk write / read speeds, whether the read was cached).
Storage and Startup apps (M9) save nothing else. `HEALTH_MULTITOOL_DATA` replaces the data folder (tests: a temp one).

## 7. Design

`DESIGN.md` is the spec (brief, references, tokens, components, the Appearance setting); `core/theme.py` holds every
value. Direction: a calm **lab report**: verdict at the top, every reading next to its healthy range (the range strip),
flags only where something is off. Light mode = warm report paper + deep petrol sidebar; dark = graphite + petrol
sidebar; one petrol accent. IBM Plex Sans (Plex Mono for addresses and paths), Lucide icons (one stroke weight),
sizes in px. Status = tinted badge + shape (circle, triangle, octagon, dashed circle) + word, never colour alone.

- **Appearance:** System (default) / Light / Dark in Settings and in setup step 2; `core.appearance.ThemeManager`
  switches live (no restart), follows the OS while on System, and asks Windows / macOS to draw the title bar in the
  same mode. Unknown OS scheme → light.
- **Hard rule: never cache a colour.** Widgets get colours from the style sheet through role properties (`role=`,
  `status=`, `nav=`, `choice=`); custom painting reads `theme.COLOURS` / `theme.STATUS` in `paintEvent`; button icons
  use `themed_icon()` (tinted while painting); anything Qt bakes (QtCharts pens) is rebuilt in a page `restyle()`
  connected to `ctx.theme.theme_changed`. `tests/test_theme.py` compares widgets after a switch with a fresh build.
- **Shell:** sidebar 228 px, Overview and Slow internet on top, groups Network and This computer, 28 px rows, Settings
  at the bottom; selected = accent tint + 3 px marker + white semibold text in both modes. Fits a 720 px window.
- **Buttons:** one primary per page; secondary steps fill AND edge on hover and press (100 ms fade in three steps via
  `hin` / `hout`); keyboard focus = a 2 px ring 2 px outside the button (`FocusRing`, drawn in the window, shown only
  after a key press: `InputTracker`); sidebar rows take focus by Tab only.
- No gradients, glow, glass, shadows, dials, emoji or glyph icons, made-up scores, cards around sections.
- **Pages (v.0.10.0):** every tool uses the shared parts: `VerdictHeader` (one primary action top right), `ReportTable`
  (Status | Check | Result | Healthy range | Where it sits; drops the range words under 860 px and the strips under
  640 px, columns come back 32 px above a limit so a scroll bar cannot flip them), `RangeStrip` where the logic has a
  scale, `LimitedNote` under the table, `PageState` for loading / empty / error. Real lists (Connections, Traceroute,
  Home devices, Startup apps) are `tidy_table()` tables. The app icon is a pulse line drawn in code.
- `tools/style_tile.py` renders the approved style tiles (`docs/design/`) offscreen.

## 8. Language

Every owner-facing text is a constant in a `texts.py` (English) with the same name and `{fields}` in `texts_es_mx.py`
(informal "tú"). Each `texts.py` ends with `language.register(__name__)`; `language.use(code)` copies the Spanish over
the English. Plurals: `Plural(one, other)`. `tests/test_language.py` lists every texts module and fails when a text,
a dict entry or a `{field}` is missing in Spanish, or a name is assigned twice. English is US English ("Canceled") and
writes `92%`; Spanish (Mexico) writes `92 %`. Development text (code, docs, commits, pytest's own summary line in
Run tests) stays English.

## 9. Running and testing

| Task | Command |
|---|---|
| Set up (Windows) | `py -m venv .venv` then `.venv\Scripts\python -m pip install -r requirements.txt` |
| Set up (Mac) | `python3 -m venv .venv` then `.venv/bin/python -m pip install -r requirements.txt` |
| Desktop shortcut (Windows) | `.venv\Scripts\python make_shortcut.py` |
| Start | Desktop shortcut (Windows) or `Start Health Multitool.app` (Mac); or `.venv` python `run.pyw` |
| Tests | `python -m pytest -q`, or Settings → Advanced → Run tests |
| Build | Project Python 3.15 with requirements-build.txt → `python build_app.py` |

Tests use fake OS answers (a fake psutil, saved program outputs, fake ctypes libraries, fake clocks, made-up devices
on documentation / private addresses, made-up program names); they never connect, never open a visible window and
never start Explorer / Finder. A few read-only tests call real Windows APIs (skipped elsewhere). `test_versions` keeps
the CHANGELOG / README / this file's version lines equal to `core.VERSION_TEXT`; `test_version_tag` fails when code was
committed after the last `v.X.Y.Z` tag under the same version (skipped without git, tags or full history; CI fetches
the whole history). Details and everything **not** covered (the look, real Mac behaviour, the real network, real
Wi-Fi, VPNs, Mac prompts, real laptop batteries, SATA / smartctl, real reveal and drive scans): docs/TESTING.md.

**Add a tool:** a new `features/<name>/` as in section 3 (add its texts module to `TEXT_MODULES` in
`tests/test_language.py`; a free ORDER). OS-specific needs go into `core/platform/` as a new method with an `Unavailable`
reason. A `settings_section(ctx)` (a widget with a `heading`) appears in Settings, which survives it failing.

## 10. Versions

Semantic Versioning, shown as `v.X.Y.Z` in the window title, CHANGELOG.md and commit messages. M1 = v.0.1.0, M2 = v.0.2.0, M3 = v.0.3.0; each
later milestone bumps MINOR. Every version is tagged `v.X.Y.Z` (annotated) on the commit `origin/main` points to right
after the release is pushed (the `v.X.Y.Z:` commit when main is fast-forwarded to it), and the tag is pushed and then
published as a GitHub release, which the update button reads. Pushed tags are never moved (v.0.7.0 sits on a merge
commit, older ones on the version commit). Updates accept only this exact format, including the dot after v.
