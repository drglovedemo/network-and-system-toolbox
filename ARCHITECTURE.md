This file is how the code is built today. For goals, scope and roadmap, see PROJECT-PLAN.md; if they disagree, this file wins.

# Health Multitool: Architecture

**Status (15 December 2026) — v.0.8.0 (M8).** Twelve tools (M8 added Disk health and Battery; M7 Wi-Fi and Home
devices; M6 Traceroute, Public IP and leak check and Connections) plus packaged installation, offline diagnostics and optional GitHub updates. [Build and release
checks](docs/RELEASE.md) include manual Mac first-open checks. M5 (v.0.5.0) was published and then withdrawn for a missing licence;
v.0.6.1 is the first download that includes the licence.

## 1. What the app is

A desktop app (Python + PySide6) for Windows and macOS (Apple Silicon) that checks the network and the computer's health
and gives plain-language verdicts. One window, a sidebar of tools, slow work in background jobs. English and Spanish
(Mexico). Reference app: Audio Multitool (`github.com/drglovedemo/audio-multitool`), whose shell is copied, not shared.

## 2. Stack (each with the reason and what was rejected)

| Part | Choice | Why | Rejected |
|---|---|---|---|
| Language + UI | Python 3.12+ (tested on 3.15), PySide6 6.12 | Same as Audio Multitool; its shell (jobs, setup, language, theme, Run tests) is proven | Electron/web UI: heavier, new stack |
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
requirements.txt                PySide6, psutil, dnspython, pytest, pytest-qt
requirements-build.txt          pinned app and packaging dependencies, Mac HTTPS certificate bundle
build_app.py                    native build, icons, ZIP with Mac links, verification (fails if a licence file is missing) and
                                SHA-256
packaging/Health.spec           PyInstaller tool markers, dynamic imports, translations, licence files (in _internal / Resources: the ZIP format allows nothing else at the top), Mac identity and purpose strings
packaging/updater.py            small independent helper that waits for confirmation and app exit
.github/workflows/              tests.yml (source), packages.yml (native builds and verified artifacts)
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
  paths.py                      EVERY data path: data_dir, settings_file, history_db, programs_dir (+ code_dir, assets_dir,
                                packaged)
  settings.py                   settings.json (damaged file kept aside as settings.broken-<date>.json, defaults used)
  history.py                    History: SQLite at paths.history_db(); tables latency (M2), speedtest (M3), disk_health and
                                battery (M8): add / read; prune() covers every table (TABLES); no Qt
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
                                style sheet (build_qss), the drawn app icon (.ico writer); old PALETTE / STATUS_COLOURS names
  appearance.py                 ThemeManager: System / Light / Dark (setting `appearance`), follows the OS, applies live
                                (theme_changed signal), AppStyle (Fusion + the focus ring outside buttons)
  assets/fonts/, assets/icons/  IBM Plex Sans/Mono TTFs + OFL.txt; Lucide SVGs + LICENSE (packaged)
  widgets.py                    label/button/rule helpers, Icon + themed_icon (tinted at paint time), StatusBadge (shape +
                                word), VerdictHeader, RangeStrip, LimitedNote, Meter, FocusRing, the 100 ms hover fade,
                                scrolling_page(), tidy_table(), style_chart()
  context.py                    Context(settings, jobs, platform, theme): what every tool page gets
  language.py                   English / Spanish (Mexico) switching (copied from Audio Multitool)
  texts.py (+ _es_mx)           status words, error texts, helper program descriptions
  updates/                      releases.py (GitHub), archive.py (safe ZIP), stage.py (prepare and confirm),
                                transaction.py (trial and rollback), texts.py + texts_es_mx.py (prompts)
  platform/                     the ONLY OS-specific code
    bundle.py                   package layouts, installation paths, Mac HTTPS roots, launching children, helper errors
    __init__.py                 data types (MemoryInfo, DiskInfo, NetTotals, GpuInfo, PingResult, WifiLink, Unavailable +
                                reason codes), signal_from_rssi(), current(), use() (tests); M7: WifiDetails (link +
                                channel + band), WifiNetwork (channel, band, strength; never a name), band_and_channel(),
                                band_guess(), HomeNetwork, Neighbour, NO_HOME_NETWORK / LOCAL_NETWORK reasons; M8:
                                DriveHealth + DRIVE_* / OS_* + DRIVE_NO_DETAILS / NEEDS_SMARTCTL; BatteryInfo +
                                BATTERY_* + NO_BATTERY
    common.py                   BasePlatform: psutil numbers, drive/loopback filtering, find_program / program_path (the app's
                                programs folder first), stream_program (runs a helper program through process.stream), ping through an
                                ICMP socket, dns_servers() (dnspython), default router / connection type / Wi-Fi link (none),
                                set_app_identity (no-op), connections(): psutil's whole-computer list, else (when the system
                                refuses it) each of the person's own programs one by one; what stays hidden is named in
                                ConnectionList.hidden; wifi_details / wifi_scan (NOT_SUPPORTED by default); M7 Home
                                devices: home_network() (the adapter that holds the router, psutil), touch() (an empty
                                UDP message to port 9), neighbours() (NOT_SUPPORTED by default), host_name() (reverse DNS);
                                M8: drive_health() (NOT_SUPPORTED by default), battery() / battery_charge() (psutil)
    icmp.py                     unprivileged ICMP socket ping and traceroute probe (a hop limit, answers read by their
                                number and destination), ping-program output reader (Mac); no Windows code
    windows.py                  APPDATA, drive letters, nvidia-smi; IpHelper = ping (IcmpSendEcho), router and kind of
                                connection (GetBestRoute, GetIfEntry) through ctypes, language-independent; WlanApi = Wi-Fi
                                signal %, dBm and link speed (wlanapi: WlanQueryInterface, never the network's name);
                                the traceroute probe is IcmpSendEcho with a TTL (reply status 11013 = a router's answer); route_to() =
                                GetBestRoute + the adapter's type and description (a PPP / tunnel type or a VPN
                                program's words such as "TAP-Windows", "WireGuard" = a VPN; "Hyper-V virtual" is not);
                                set_app_identity (own AppUserModelID: the taskbar shows the app's icon, not Python's);
                                M7: WlanApi channel (opcode 8) and scan (WlanScan + WlanGetNetworkBssList, only the
                                frequency and strength fields read) → wifi_details / wifi_scan; NeighbourTable =
                                GetIpNetTable2 (the neighbour table, numbers only) → neighbours(); M8: drive_health() and
                                battery() (fake slots `storage`, `battery_api`)
    mac.py                      ~/Library/Application Support, /Volumes, ioreg GPU use, sizes in 1000s like Finder;
                                router + interface (`route -n get default`), Wi-Fi or cable (`networksetup`), ping,
                                traceroute probe (ICMP socket with IP_TTL: routers' "time exceeded" answers arrive);
                                route_to() = `route -n get <address>` → its interface (utun / ipsec / ppp / tun / tap /
                                wg = a VPN, lo = this computer, else the normal connection); nothing is sent;
                                Wi-Fi signal + link speed (`system_profiler -json SPAirPortDataType`, never the name);
                                M7: channel, band and nearby radios from the same report (never `_name`); neighbours =
                                `arp -an`; a refused touch() (EHOSTUNREACH / EPERM) = LOCAL_NETWORK (permission);
                                M8: drive_health() (disks_mac) and battery() (battery_mac)
    disks_windows.py            M8: StorageApi (ctypes: device, temperature, NVMe health log, drive letters), the
                                PowerShell health-flag reader, parsers, drive_health()
    disks_mac.py                M8: `diskutil info -plist` (SMART status) + `system_profiler` (serials only to join)
    battery_windows.py          M8: BatteryApi (SetupAPI + IOCTL_BATTERY_QUERY_*), UPS skipped, combine(), battery()
    battery_mac.py              M8: `ioreg -r -n AppleSmartBattery -a` + `system_profiler -json SPPowerDataType`
    process.py                  run()/stream(): no shell, no console window, whole tree stopped on timeout/cancel
features/overview/              the Overview tool
  feature.py                    spec read by the registry: ID, ORDER, title(), build(ctx)
  logic.py                      Sampler (no Qt): readings → rows with verdicts; the thresholds; number formatting
  ui.py                         OverviewPage: verdict top left, one row per part; Ticker every 1 s while visible
  texts.py (+ _es_mx), tests/test_overview.py
features/wizard/                the slow-internet wizard (ORDER 15)
  feature.py                    spec read by the registry
  logic.py                      no Qt: run() = the checks in order, stopping at the first clear cause; each rule is a small
                                function (link_check, wifi_check, ping_series + ping_checks, dns_check, speed_check,
                                conclude); the wizard's own constants (60 pings 0.1 s apart, Wi-Fi signal and "below your
                                usual" limits) at the top; every other threshold comes from core.checks
  ui.py                         WizardPage: verdict + "What to do" at the top, the button with Cancel and progress, the
                                checklist (waiting → checking → badge, finding and numbers; "Not checked" after the cause)
  texts.py (+ _es_mx), tests/test_wizard.py, tests/test_wizard_ui.py
features/latency/               the Latency monitor (ORDER 20)
  feature.py                    spec + settings_section(ctx) (the targets, shown by Settings)
  logic.py                      Monitor (no Qt): pings router + public server together, rolling hour, verdict, minute
                                summaries into core.history; thresholds from core.checks.ping
  timeline.py                   Timeline: QtCharts delay lines + lost-ping marks below zero
  ui.py                         LatencyPage: verdict, two rows, range selector, timeline; Ticker 1 s while visible
  settings_ui.py                the router / public server fields inside Settings
  texts.py (+ _es_mx), tests/test_latency.py
features/dns/                   the DNS tools (ORDER 30)
  feature.py, logic.py          lookup() and compare() in the DNS tool's words (no Qt); asking and the rules in core.checks.dns
  ui.py                         DnsPage: name, server, Look up / Compare (background jobs, Cancel)
  texts.py (+ _es_mx), tests/test_dns.py
features/speedtest/             the Speed test (ORDER 40)
  feature.py                    spec + settings_section(ctx) (the test server, shown by Settings)
  logic.py                      no Qt: list_servers() reads `--list`; summarise(), chart periods, the fast-connection note;
                                run_test() and assess() are core.checks.speed's (re-exported for the page)
  chart.py                      HistoryChart: QtCharts date axis, download+upload or ping+jitter over time
  ui.py                         SpeedPage: verdict, Start/Cancel + progress, last result rows, history chart; Limited badge +
                                Install button while librespeed-cli is missing
  settings_ui.py                the test server picker inside Settings (the list loads only on a click)
  texts.py (+ _es_mx), tests/test_speedtest.py, tests/test_speedtest_ui.py
features/public_ip/             Public IP and leak check (ORDER 60)
  feature.py                    spec read by the registry
  logic.py                      no Qt: fetch() (the one outside question), parse_trace(), route_of() / dns_routes() from
                                the platform, judge() = verdict + three rows (IP, VPN, DNS questions); run()
  ui.py                         PublicIpPage: what it contacts (always shown), Check / Cancel, verdict, rows
  texts.py (+ _es_mx), tests/test_public_ip.py
features/connections/           Connections (ORDER 70)
  feature.py                    spec read by the registry
  logic.py                      no Qt: where() / reach() (this computer, your network, the internet), read() = Snapshot (one
                                summary verdict, a separate note saying what is hidden, rows with identical lines merged
                                as "×N"), filtered(), sort_key()
  ui.py                         ConnectionsPage: reads when first shown and on Refresh (a job), filter box, note, table
  texts.py (+ _es_mx), tests/test_connections.py (inside the feature folder)
features/wifi/                  Wi-Fi (ORDER 75, M7)
  feature.py                    spec read by the registry
  logic.py                      no Qt: read() / scan() from the platform, judge() = verdict + "What to do" + rows (signal,
                                channel, link speed, networks nearby) + channel rows; quietest(), the crowding constants
  ui.py                         WifiPage: Scan + busy bar, verdict, rows, "Channels nearby" table; Ticker while visible (5 s,
                                longer after a slow reading: logic.next_interval)
  texts.py (+ _es_mx), tests/test_wifi.py
features/lan_devices/           Home devices (ORDER 80, M7)
  feature.py                    spec read by the registry
  logic.py                      no Qt: plan_for() (private ranges only, at most a /24), targets(), say_hello(), met(),
                                find_names() (16 threads, 5 s cap), judge(), run()
  ui.py                         LanDevicesPage: Scan / Cancel + progress, verdict, note, table (Name | Address | Hardware
                                address | Note); addresses sort by number
  texts.py (+ _es_mx), tests/test_lan_devices.py
features/disk_health/           Disk health (ORDER 100, M8)
  feature.py                    spec read by the registry
  smartctl.py                   no Qt: smartctl `--scan` / `-a -n standby --json` through platform.stream_program, parsed
  logic.py                      no Qt: drive_key() (model + 8 hex of the serial's SHA-256), merge by serial, judge() with
                                the thresholds at the top, read() = check + compare with the previous check + save + prune
  ui.py                         DiskHealthPage: Check again + busy bar, verdict, one block per drive (badge, sentence, numbers)
  texts.py (+ _es_mx), tests/ (test_disk_health, test_disk_health_ui, disk_samples: made-up smartctl JSON)
features/battery/               Battery (ORDER 110, M8)
  feature.py                    spec read by the registry
  logic.py                      no Qt: health() (system's own % else full ÷ design), status_of(), judge() → Report, read()
                                = judge + save_day() (first reading of the day, then prune)
  ui.py                         BatteryPage: Refresh + progress, verdict, note, rows health / cycles / charge / time
  texts.py (+ _es_mx), tests/test_battery.py
features/traceroute/            Traceroute (ORDER 50)
  feature.py                    spec read by the registry
  logic.py                      no Qt: resolve() the name, trace() hop by hop (3 probes per hop at the same time, Cancel
                                within about a second), judge() = verdict + rows; find_jump(), router_hop(); the constants
                                (30 hops, 8 silent hops = "goes quiet", 30 ms = a notable step) at the top
  ui.py                         TraceroutePage: site, Trace / Cancel, verdict, table that fills in hop by hop
  texts.py (+ _es_mx), tests/test_traceroute.py
tests/                          test_package, test_releases, test_core, test_jobs, test_platform, test_network_platform, test_probes, test_routes, test_history, test_install,
                                test_connections_platform, test_wifi_platform, test_lan_platform (M7), test_disk_platform,
                                test_battery_platform (M8), test_verdict, test_theme (tokens, fonts, icons, live light /
                                dark switch, every page in both modes),
                                test_language, test_app, test_checks_ping / _dns / _speed / _wifi (core.checks;
                                the tools' tests import the fakes and samples from these)
DESIGN.md                       the design spec (redesign v.0.10.0): brief, tokens, components, Appearance setting
docs/design/                    the approved style tiles (PNG), made by tools/style_tile.py (offscreen, made-up data)
docs/FLOWS.md                   the longer tools step by step (speed test, installs, wizard, traceroute, public IP,
                                connections, disk health, battery)
docs/RELEASE.md                 build and release checks
docs/handoffs/                  one handoff per session ("M1 HANDOFF.md", ...); local only, git-ignored, not in the repo
```

## 4. Ground rules

1. **Read-only by default.** Anything that changes the system or network is a *fix*: from a fixed allowed list,
   explained, confirmed, undoable, using the OS's own admin prompt for one action at a time (M11).
2. **Never runs as admin.** Each tool declares what it can't see without admin and shows a "Limited" badge with a
   plain reason (`Unavailable(reason)` from the platform layer → the tool's `REASONS` text).
3. **OS-specific code only in `core/platform/`.** Tools ask `ctx.platform`; they never run OS commands themselves.
   `app/selftest.py` starts pytest through `core.platform.process` too.
4. **Features never import each other** (nor `app`). A tool that fails to load or build shows an error page; the rest
   keeps working. Deleting a tool's folder breaks nothing else. Tools that combine others (the wizard) go through `core`:
   a rule or runner that a second tool needs moves into `core/checks/` with its tests (decided in M4: the ping
   thresholds and targets, asking and judging DNS servers, running and judging a speed test; M7: the Wi-Fi signal
   limits), so each threshold exists
   once. `core.checks` returns statuses and numbers (DNS: a `Finding` kind); each tool keeps its own words. Only the
   speed test's texts moved too, because its progress and verdict sentences are the same in both tools.
5. **`logic.py` has no Qt.** Slow work (commands, network, scans) runs as a `Job` or `Ticker`; nothing slow before the
   window appears (the first Overview reading starts once the page is shown).
6. **Packaging-ready:** every data path comes from `core/paths.py` (user data folder), never from the code folder.
7. **Never touches the owner's files.** The storage explorer (M9) only reads sizes and opens Explorer/Finder.
8. **Outbound connections only:** Traceroute's test packets (only when Trace is clicked: three small pings per hop,
   up to 30 hops, to the site the owner typed; the name is looked up like the DNS tool does), the Latency monitor's pings (your router and one public server, 1.1.1.1 by default,
   only while its page is open), the wizard (only when its button is clicked: 60 pings each to the same two targets, the
   DNS name `one.one.one.one` asked of your DNS and three public ones, one speed test), the speed test (a LibreSpeed server, only when Start is clicked; the server list
   from librespeed.org only when "Get the server list" is clicked), the Public IP page (only when Check is clicked: one
   HTTPS request to `https://1.1.1.1/cdn-cgi/trace`, Cloudflare, chosen by the owner on 12 December 2026; it sees the
   public IP address, the time and the program name "Health-Multitool"; nothing is saved), DNS queries the user
   triggers, helper-program downloads from each program's publisher (pinned versions, checksums, only after the
   owner clicks Install), GitHub Releases only on a manual check or update, the Wi-Fi tool's scan (only when Scan is
   clicked: the adapter listens for nearby radios; the link itself is read every 5 s while the page is open, nothing
   sent), Home devices (only when Scan is clicked: one empty UDP message to port 9 to each address of the home network
   the computer is on, only private ranges, at most a /24, two rounds; then the computer's own neighbour table is read
   and names are asked of the computer's own DNS server, which may be a public one). Disk health and Battery (M8) send
   nothing: they only ask this computer (and a smartctl the owner installed). No telemetry: librespeed-cli is not given `--share`, so
   nothing is uploaded to librespeed.org.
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
- **Run tests** uses pytest in the source folder. A frozen copy runs four offline component checks, never pytest.
- **Installation and updates** use the existing single-column Settings design with one action, a progress bar and
  plain status text. Check asks GitHub for the latest stable release. Install downloads the exact native ZIP,
  verifies GitHub’s SHA-256 and size, validates paths and layout, then tests a staged copy with disposable data.
  The separate helper waits for confirmation and exit, renames the old folder into a unique sibling recovery
  directory, moves the new one into place, tests again and launches. A failed switch restores the previous copy.
  The first Windows install skips the download and refuses any existing destination. Mac install uses Finder.
- **Language change:** saved at once; widgets keep their texts, so Settings offers **Restart now** (starts a new copy,
  quits this one). Run setup again from Settings switches back after the dialog and says a restart is needed.
- **Latency:** `Ticker` 1 s while visible → router + public server pinged together (`core.checks.ping` limits) → the
  side with the problem named (home network or beyond the router); one summary per minute saved in `latency`.
  Details: [docs/FLOWS.md](docs/FLOWS.md).
- **DNS:** a job: `lookup` (A + AAAA) or `compare` (own servers + Cloudflare, Google, Quad9, 3 times each, at the same
  time, `core.checks.dns`). Flush DNS waits for M11. Details: [docs/FLOWS.md](docs/FLOWS.md).
- **Speed test (M3):** Start → a job → `platform.stream_program(librespeed-cli --json-stream --concurrent 6)` → one
  JSON object per line (phase, progress, result) → a `SpeedRow` saved in `core.history` → verdict by what the speed is
  good for (`core.checks.speed.assess`). Missing program → Limited + Install. Details: [docs/FLOWS.md](docs/FLOWS.md).
- **Install a helper program:** Install → a job → pinned https download → SHA-256 check → only the program copied into
  `programs/`; Cancel or a failure leaves nothing behind. Details: [docs/FLOWS.md](docs/FLOWS.md).
- **Slow-internet wizard (M4):** one job, checks in order, stopping at the first clear cause: connection (+ the Wi-Fi
  signal, `core.checks.wifi`), router, internet (pings, `core.checks.ping`), DNS (`core.checks.dns`), speed (compared
  with your usual). The verdict is the cause + "What to do"; it changes nothing. Details: [docs/FLOWS.md](docs/FLOWS.md).
- **Traceroute (M6):** Trace → a job → three probes per hop at the same time (`platform.probe`, a hop limit; no program
  text read), up to 30 hops or 8 silent ones → verdict names where it slows down (home network or beyond the router).
  Details: [docs/FLOWS.md](docs/FLOWS.md).
- **Public IP and leak check (M6):** Check → a job → this computer's side first (`platform.route_to`: a VPN looks on?
  which DNS servers go where), then one HTTPS question to Cloudflare's trace page; a DNS server reached outside the VPN
  = **DNS leak** (warning). Never saved. Details: [docs/FLOWS.md](docs/FLOWS.md).
- **Connections (M6):** reads when first shown and on Refresh (a job → `platform.connections()`); a Mac hides other
  users' and system programs → Limited with the reason in a note (risk 4). Details: [docs/FLOWS.md](docs/FLOWS.md).
- **Wi-Fi (M7):** `Ticker` while visible (5 s; longer after a slow reading, at most 30 s) → `platform.wifi_details()`;
  Scan → a job → `platform.wifi_scan()` → signal (`core.checks.wifi`) and crowded-channel verdict with a quieter
  channel to pick. Names and hardware addresses never read; nothing saved. Details: [docs/FLOWS.md](docs/FLOWS.md).
- **Home devices (M7):** Scan → a job → the home network (private, at most a /24) → an empty UDP message to each
  address, twice → the computer's neighbour table → reverse names. Nothing saved; hardware addresses only on screen.
  Details: [docs/FLOWS.md](docs/FLOWS.md).
- **Disk health (M8):** first show and Check again → a job → `logic.read`: `platform.drive_health()` (Windows: storage
  queries + health flag; Mac: `diskutil`), then smartctl when found; joined by serial → `judge` per drive (OS failing,
  NVMe warning bits, spare, % used ≥ 90 / 100, bad sectors, errors grown since the last check, temperature) → one row per
  drive saved in `disk_health` (never the serial) → prune. Only the OS flag readable → Limited with the reason (SATA on
  Windows: admin). Details and thresholds: [docs/FLOWS.md](docs/FLOWS.md).
- **Battery (M8):** every show and Refresh → a job → `platform.battery()` → health % (≥ 80 good, 60-79 warning, < 60
  critical; the system's own "Service Recommended" never reads good) + cycles, charge, time left. The first reading of
  each day is saved (`battery`), never without a battery. No battery → Limited "This computer has no battery."

## 6. Data on disk

| What | Windows | Mac |
|---|---|---|
| Settings (JSON) | `%APPDATA%\Health Multitool\settings.json` | `~/Library/Application Support/Health Multitool/settings.json` |
| History (SQLite, from M2; speed tests from M3) | same folder, `history.db` | same folder, `history.db` |
| Helper programs (from M3) | same folder, `programs\` | same folder, `programs/` |
| Packaged app (M5) | `%LOCALAPPDATA%\Programs\Health Multitool\` | `/Applications/Health Multitool.app` |

Settings keys: `language` (`en`, `es-MX`, or null until chosen), `setup_done`, `history_days` (365; no screen for it
yet), `latency_router` (`''` = the router the computer uses) and `latency_public` (`1.1.1.1`); the last two are edited
in Settings → Latency monitor and also used by the wizard (`core.checks.ping` reads them); the wizard has no settings
of its own; `speedtest_server` (`''` = automatic, else LibreSpeed's server number) and
`speedtest_server_name` (its name, only to show it), edited in Settings → Speed test. History table `latency`: one row
per minute per target (`time`, `target`, `address`, `connection`, `sent`, `lost`, `avg_ms`, `max_ms`). History table
`speedtest`: one row per test (`time`, `connection` = wifi / wired / other / unknown, `server` = its name, `download` and
`upload` in Mbps, `ping` and `jitter` in ms); never the Wi-Fi network's name or the computer's address (owner's decision,
M3). History table `disk_health` (M8): one row per drive per check (`time`, `drive` = model + 8 hex of the serial's
SHA-256, `kind`, `status`, `os_status`, `source`, temperature, power-on hours, % used, spare, media errors, reallocated,
pending, uncorrectable). History table `battery` (M8): one row per local day (`day`, `time`, `health` %, `cycles`).
`PRAGMA user_version` = 3; an older file gets the new tables when it is opened. `history_days` pruning covers every
table (`History.prune`, `TABLES`). The environment variable
`HEALTH_MULTITOOL_DATA` replaces the whole data folder (the tests use a temporary one).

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
  `hin` / `hout`); keyboard focus = a 2 px ring 2 px outside the button (`FocusRing` + `AppStyle`).
- No gradients, glow, glass, shadows, dials, emoji or glyph icons, made-up scores, cards around sections.
- The app icon is a pulse line drawn in code (light-mode colours for the desktop icon). The tool pages move to the new
  components page by page in v.0.10.0 (old pages still use the legacy names and look partly old until then).
- `tools/style_tile.py` renders the approved style tiles (`docs/design/`) offscreen.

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
| Start | Desktop shortcut (Windows) or `Start Health Multitool.app` (Mac); or `.venv` python `run.pyw` |
| Tests | `python -m pytest -q`, or Settings → Advanced → Run tests |
| Build | Project Python 3.15 with requirements-build.txt → `python build_app.py` |

Tests use fake OS answers: `conftest.FakePsutil`, saved `nvidia-smi` / `ioreg` / `route` / `networksetup` / `ping` outputs, a
fake IP Helper and a fake ICMP socket (`tests/test_platform.py`, `tests/test_network_platform.py`), fake DNS servers and
fake clocks in the tool tests; the wizard with a fake platform, fake DNS, a fake clock and a fake speed test; Wi-Fi
with a fake WLAN library and a saved-style `system_profiler` JSON; the speed test with the saved output of a real librespeed-cli 1.0.15 run (JSON lines and
`--list`) and a fake program runner, installs with a fake download (`core.install.download_file` replaced). Two tests call the real Windows IP Helper and one the real WLAN library (skipped elsewhere).
The traceroute with a scripted path (made-up routers on documentation addresses), ICMP packets built like the real
"time exceeded" a Mac delivers (checked by hand on a real Mac: the first 8 bytes of our message are quoted, not the
payload), and the Windows status codes with a fake IP Helper (one test calls the real IP Helper, skipped elsewhere).
The Public IP check with fake routes and a fake opener (tests never connect). Wi-Fi (M7) with fake platforms, a fake
WLAN library and fixed-width BSS entries built like Windows' (`tests/test_wifi_platform.py`), saved-style Mac
`system_profiler` JSON; Home devices with a fake home network on documentation / private addresses, a fake neighbour
table and `arp -an` text, fake names and clocks (one test reads the real Windows neighbour table: shape only). Disk
health (M8) with a fake StorageApi (descriptor, temperature and NVMe log bytes built like Windows'), saved-style
`diskutil` / `system_profiler` / smartctl JSON with made-up models and serials; Battery with a fake psutil, a fake
BatteryApi and saved-style `ioreg` / `system_profiler`; their histories with fake clocks. Not tried with a real VPN on either OS:
only "no VPN" was read for real (Mac). Connections with a fake psutil (`conftest.FakePsutil`: a refused whole list, programs
that refuse, programs that vanish) and made-up connections on documentation addresses; the Mac's real answer was read by
hand (not stored: it holds the owner's programs).
Not covered by automatic tests: the look (checked by eye on Windows), real Mac behaviour (only fake outputs: the ICMP
socket, `route`, `networksetup`, `ping`, `ioreg`), ping and DNS on a Spanish Windows (nothing parsed from text, so no
difference expected, but not run there), the real network (tests never connect; a real test and a real install were run
by hand on Windows), the Mac download (`darwin_arm64.tar.gz`) and running librespeed-cli on a Mac, a GPU other than NVIDIA
on Windows, Run tests' button in the real window, a real Wi-Fi signal reading or scan (the Windows test PC is wired: only "no
Wi-Fi" was read for real; the Mac's `system_profiler` keys, also for nearby networks, are from its documentation, not a
real run), Home devices on a Mac (the Local Network prompt; the Windows scan was run by hand: 14 devices in about 9 s),
and the Location / Local Network prompts of the packaged Mac app; M8: Disk health and Battery on a Mac (only
saved-style outputs), a SATA drive or a real smartctl on Windows, a real laptop battery (the Windows test PC has none:
only "no battery" was read for real), and the pages' look in a short window (offscreen sizes only).

**Add a tool:** make `features/<name>/` with `feature.py` (`ID`, `ORDER`, `title()`, `build(ctx)`), `logic.py` (no Qt),
`ui.py`, `texts.py` + `texts_es_mx.py` (add the module to `TEXT_MODULES` in `tests/test_language.py`) and `tests/`.
OS-specific needs go into `core/platform/` as a new method with an `Unavailable` reason. A tool with settings of its own
adds `settings_section(ctx)` to `feature.py` (a widget with a `heading`); Settings shows it and survives it failing.

## 10. Versions

Semantic Versioning, shown as `v.X.Y.Z` in the window title, CHANGELOG.md and commit messages. M1 = v.0.1.0, M2 = v.0.2.0, M3 = v.0.3.0; each
later milestone bumps MINOR. Every version is tagged on main as `v.X.Y.Z` and the tag is pushed. Updates accept
only this exact format, including the dot after v.
