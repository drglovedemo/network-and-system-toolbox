This file is how the code is built today. For goals, scope and roadmap, see PROJECT-PLAN.md; if they disagree, this file wins.

# Health Multitool: Architecture

**Status (13 December 2026) — v.0.6.1 (M6).** Eight tools (M6 added Traceroute, Public IP and leak check and
Connections) plus packaged installation, offline diagnostics and optional GitHub updates. [Build and release
checks](docs/RELEASE.md) include manual Mac permission and first-open checks. M5 (v.0.5.0) was published and then withdrawn for a missing licence;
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
| Disk health (M8) | smartmontools (`smartctl`), with the OS's own Healthy/Warning flag as the no-admin fallback | The standard SMART reader on both OSes | OS flag alone (too little detail) |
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
  main.py                       start-up: Qt app, style, language, crash handler, setup window on first start, window
  window.py                     MainWindow (sidebar + pages, built on first open) and ErrorPage (a tool that broke)
  registry.py                   finds features/<name>/feature.py; a tool that fails to import is listed with its error
  settings_page.py              Settings: language (+ Restart now), each tool's own section (feature.settings_section),
                                helper programs (+ Run setup again), Run tests
  selftest.py                   source pytest or packaged diagnostics as a job
  diagnostics.py                check tool inventory, translations, chart series and in-memory SQLite
  package_check.py              isolated frozen setup, both languages, all pages and Run tests button
  update_box.py                 Settings check, install, progress and cancel controls
  setup/window.py               setup window: language step, then helper programs found / not found
  texts.py (+ _es_mx), setup/texts.py (+ _es_mx)    owner-facing texts
core/
  __init__.py                   APP_NAME, __version__, VERSION_TEXT (single version source)
  paths.py                      EVERY data path: data_dir, settings_file, history_db, programs_dir (+ code_dir, packaged)
  settings.py                   settings.json (damaged file kept aside as settings.broken-<date>.json, defaults used)
  history.py                    History: SQLite at paths.history_db(); tables latency (M2) and speedtest (M3): add / read /
                                prune (both tables); no Qt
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
    texts.py (+ _es_mx)         the speed test's progress, failure and verdict texts
  programs.py                   helper programs per OS, whether each is found, and for installable ones the pinned download
                                (address, SHA-256, size) per system: nvidia-smi (detected only), librespeed-cli (installable)
  install.py                    install(program, system, job): https download → checksum → unpack only the program into
                                paths.programs_dir(); Cancel; leaves nothing behind on failure; no Qt
  install_widget.py             InstallBox (Install button + progress + Cancel) and programs_grid(), used by the setup window,
                                Settings and the Speed test page
  theme.py                      THE palette, the style sheet (tables included: QTableView / QHeaderView), the drawn app icon
                                (.ico writer)
  widgets.py                    label/button/line helpers, StatusBadge, Meter, the 100 ms hover fade
  context.py                    Context(settings, jobs, platform): what every tool page gets
  language.py                   English / Spanish (Mexico) switching (copied from Audio Multitool)
  texts.py (+ _es_mx)           status words, error texts, helper program descriptions
  updates/                      releases.py (GitHub), archive.py (safe ZIP), stage.py (prepare and confirm),
                                transaction.py (trial and rollback), texts.py + texts_es_mx.py (prompts)
  platform/                     the ONLY OS-specific code
    bundle.py                   package layouts, installation paths, Mac HTTPS roots, launching children, helper errors
    __init__.py                 data types (MemoryInfo, DiskInfo, NetTotals, GpuInfo, PingResult, WifiLink, Unavailable +
                                reason codes), signal_from_rssi(), current(), use() (tests)
    common.py                   BasePlatform: psutil numbers, drive/loopback filtering, find_program / program_path (the app's
                                programs folder first), stream_program (runs a helper program through process.stream), ping through an
                                ICMP socket, dns_servers() (dnspython), default router / connection type / Wi-Fi link (none),
                                set_app_identity (no-op), connections(): psutil's whole-computer list, else (when the system
                                refuses it) each of the person's own programs one by one; what stays hidden is named in
                                ConnectionList.hidden
    icmp.py                     unprivileged ICMP socket ping and traceroute probe (a hop limit, answers read by their
                                number and destination), ping-program output reader (Mac); no Windows code
    windows.py                  APPDATA, drive letters, nvidia-smi; IpHelper = ping (IcmpSendEcho), router and kind of
                                connection (GetBestRoute, GetIfEntry) through ctypes, language-independent; WlanApi = Wi-Fi
                                signal %, dBm and link speed (wlanapi: WlanQueryInterface, never the network's name);
                                the traceroute probe is IcmpSendEcho with a TTL (reply status 11013 = a router's answer); route_to() =
                                GetBestRoute + the adapter's type and description (a PPP / tunnel type or a VPN
                                program's words such as "TAP-Windows", "WireGuard" = a VPN; "Hyper-V virtual" is not);
                                set_app_identity (own AppUserModelID: the taskbar shows the app's icon, not Python's)
    mac.py                      ~/Library/Application Support, /Volumes, ioreg GPU use, sizes in 1000s like Finder;
                                router + interface (`route -n get default`), Wi-Fi or cable (`networksetup`), ping,
                                traceroute probe (ICMP socket with IP_TTL: routers' "time exceeded" answers arrive);
                                route_to() = `route -n get <address>` → its interface (utun / ipsec / ppp / tun / tap /
                                wg = a VPN, lo = this computer, else the normal connection); nothing is sent;
                                Wi-Fi signal + link speed (`system_profiler -json SPAirPortDataType`, never the name)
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
features/traceroute/            Traceroute (ORDER 50)
  feature.py                    spec read by the registry
  logic.py                      no Qt: resolve() the name, trace() hop by hop (3 probes per hop at the same time, Cancel
                                within about a second), judge() = verdict + rows; find_jump(), router_hop(); the constants
                                (30 hops, 8 silent hops = "goes quiet", 30 ms = a notable step) at the top
  ui.py                         TraceroutePage: site, Trace / Cancel, verdict, table that fills in hop by hop
  texts.py (+ _es_mx), tests/test_traceroute.py
tests/                          test_package, test_releases, test_core, test_jobs, test_platform, test_network_platform, test_probes, test_routes, test_history, test_install,
                                test_connections_platform, test_verdict, test_language, test_app, test_checks_ping / _dns / _speed (core.checks;
                                the tools' tests import the fakes and samples from these)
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
   thresholds and targets, asking and judging DNS servers, running and judging a speed test), so each threshold exists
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
   owner clicks Install), GitHub Releases only on a manual check or update. No telemetry: librespeed-cli is not given `--share`, so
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
- **Latency:** `Ticker` every 1 s while the page is visible → `Monitor.sample()` asks `platform.default_gateway()` (every
  10 s) and `connection_type()` (every 30 s), pings the router and the public server at the same time
  (`platform.ping`, 1 s limit; no answer = lost ping, never an error) → the last 60 pings of each give loss % and
  average delay → verdict: router down / lossy / slow → "your home network"; router fine but internet down / lossy /
  slow → "beyond your router: your internet provider"; a router that ignores pings while the internet works is
  Limited, not a problem. Rules: loss ≥ 2 % warning, ≥ 10 % critical; router delay ≥ 30 ms warning, ≥ 100 ms critical;
  internet delay ≥ 100 ms warning, ≥ 250 ms critical; 5 pings in a row unanswered = "does not answer". The timeline keeps
  the last hour (1 minute / 5 minutes / 1 hour views). Every finished minute is saved to `core.history` per target
  (sent, lost, average, highest, address, connection type); history older than `history_days` (365) is deleted once a
  day. The window closing saves the minute in progress. A failing history never stops the pings: the page shows why.
- **DNS:** a job (`ctx.jobs`): `lookup` asks one server for A and AAAA; `compare` asks every server 3 times at the same
  time (the computer's own servers from `platform.dns_servers()`, up to 3, then Cloudflare, Google, Quad9 unless they
  are already among them). Verdict: own DNS silent while public ones answer → "your DNS server is the problem"; own
  DNS ≥ 100 ms (≥ 300 critical) and a public one at least twice as fast → named; own answers share no address with all
  public ones → warning (shared address = match, because big sites rotate addresses); a name that exists nowhere is a
  spelling warning, not an outage. Flush DNS is a fix and waits for M11 (owner's decision, 12 December 2026).
- **Speed test:** Start → a job (`ctx.jobs`) → `logic.run_test`: `platform.program_path('librespeed-cli')` (None → the
  page shows "Limited" + Install) → `platform.stream_program([...,'--json-stream','--concurrent','6'(,'--server',id)])`.
  The program prints one JSON object per line: a `phase` line (ping / download / upload), a `progress` line every second
  (percent of the 15 s stage, Mbps so far) and a final `result` line; progress bar: ping 0-8 %, download 8-54 %, upload
  54-100 %. Anything else it prints (for people) goes to stderr and is only kept to explain a failure. The result becomes
  a `SpeedRow` (the report's client address and provider are dropped), is saved in `core.history` and old history is pruned
  (`history_days`), then the page shows it and reloads the chart (the history is read in a job). Cancel stops the program
  and its children at once; nothing is saved. A history that cannot be written does not hide the result: the page says so.
  Verdict (`logic.ACTIVITIES`, named constants): browsing and email ≥ 1 / 0.5 Mbps down/up, ping ≤ 300 ms, jitter ≤ 100;
  HD video ≥ 5 Mbps down; video calls ≥ 3 / 3 Mbps, ping ≤ 150, jitter ≤ 40; online games ≥ 5 / 1 Mbps, ping ≤ 60, jitter
  ≤ 30; 4K video ≥ 25 Mbps down. Fails browsing → critical; fails HD video or video calls → warning; only games / 4K
  missing → good (still named). From 400 Mbps the page adds a note that the program can read about 10 % below a browser
  test (PROJECT-PLAN risk 2: measured). The server list (`librespeed-cli --list`, lines `12: Name (url) [Sponsor…]`) is
  only loaded on a click in Settings; the pick is saved as `speedtest_server`.
- **Install a helper program:** Install button (setup window / Settings / Speed test page) → job `core.install.install`:
  download the pinned https file (`core.programs.Download`: address, SHA-256, size) to `programs/<name>.download` → check
  the SHA-256 (a mismatch is thrown away with a plain message) → copy only the program out of the archive (zip on Windows,
  tar.gz on Mac; never a path from inside the archive, never extractall) → `programs/<name>.exe.new` → replace. Cancel or a
  failure removes the partial files. librespeed-cli 1.0.15: Windows `windows_amd64.zip` (4.1 MB), Mac `darwin_arm64.tar.gz`
  (3.8 MB); the checksums are those of the release's own `checksums.txt` and of GitHub's asset digests (both checked).
- **Slow-internet wizard (M4):** the button → one job (`ctx.jobs`) → `wizard.logic.run`; each check is sent to the page
  as it starts and ends (a Qt signal relays it from the job's thread), `job.report` moves one progress bar (connection
  0-2 %, router 2-10, internet 10-18, DNS 18-24, speed 24-100). In order, stopping at the first clear cause:
  1. **Connection:** `platform.connection_type()` + `default_gateway()` (the computer's own router, even when another
     one is typed). No kind of connection and no route out (`NO_GATEWAY`) = "not connected", a critical verdict. On
     Wi-Fi also `platform.wifi_link()`: signal < 40 % (about -80 dBm) warning, < 20 % (about -90 dBm) critical; hidden
     details (Location permission) or no reading = Limited with the reason. A weak signal never stops the wizard: it is
     added to a later home-network or speed cause, or becomes the verdict if nothing else is found.
  2. **Router:** 60 pings 0.1 s apart (the Latency monitor's 60-ping window, faster), stopping after 5 unanswered from
     the start or once 6 are lost (already critical). Same thresholds (`core.checks.ping`). Answers but lossy / slow →
     "your home network" (internet not pinged). Never answers → decided with step 3.
  3. **Internet:** the same to the public server. Router silent + internet fine = the router ignores pings: Limited
     ("check the address you typed in Settings" when one is typed). Both silent → home network (critical). Router fine,
     internet silent / lossy / slow → "beyond your router: your internet provider". Router unknown (no address, VPN) →
     the internet alone, worded as unsure. No pings allowed at all → both Limited, the wizard goes on.
  4. **DNS:** `core.checks.dns` asks `one.one.one.one` (the same addresses everywhere) 3 times of your DNS (up to 3) and
     Cloudflare, Google, Quad9. Your DNS silent, much slower than a public one, giving other answers, or nobody
     answering → a cause with what to do. Slow everywhere → a hint only.
  5. **Speed:** `core.checks.speed.run_test` (saved in the history like any test; not installed → Limited, not a
     cause), then compared with earlier tests over the same kind of connection in the last 90 days (at least 3; usual =
     median): download or upload ≥ 30 % below usual → warning, "about 40 % below your usual" (rounded to 5); plus
     `assess()` (what the speed is good for). Warning / critical → the cause.
  The verdict: the cause (what is wrong, why) + "What to do" (the wizard only suggests; it changes nothing), the rows
  after it "Not checked". No cause: the worst hint, else "No problem found" (worded without the router when it could not
  be checked). Cancel stops the pings within about a second, DNS at once and the speed test's program at once (stopped
  on a thread of its own so the window never waits). The wizard's own result is not saved (only its speed test).

- **Traceroute (M6):** Trace → a job → `logic.run`: the typed text → `clean_name` → an IPv4 address (typed addresses are
  used as they are; a name is asked of the computer's own DNS, then Cloudflare, Google, Quad9 through `core.checks.dns`).
  `trace` asks `platform.probe(address, ttl, 1 s)` three times at the same time for hop 1, 2, 3 …: Mac = an unprivileged
  ICMP datagram socket with `IP_TTL` (the router where the hop limit runs out sends "time exceeded" quoting our packet;
  matched by its sequence number and destination); Windows = `IcmpSendEcho` with a TTL option (status 11013 + the
  router's address). A hop with no answer is normal. It ends when the site answers, a router says "destination
  unreachable", 8 hops in a row stay silent ("goes quiet") or 30 hops are reached. No text of any program is read, so
  Windows' language does not matter. Verdict, in order: nothing answered (not connected when the computer knows no route
  out, else Limited); a router says no way on (warning; "your own router" or "beyond your router"); your router ≥ 30 ms
  warning, ≥ 100 critical (`core.checks.ping` thresholds) = "your home network"; the end ≥ 100 ms warning, ≥ 250
  critical = slow, naming the hop where the delay jumps (the biggest rise ≥ 30 ms that the later hops never fall back
  below, so a router that is only slow to answer about itself is not blamed) and "beyond your router"; fast but never
  reached = Limited, "goes quiet" (many servers ignore these packets). Reverse names are not looked up. Nothing is saved.

- **Public IP and leak check (M6):** Check → a job → `logic.run`: this computer's side first (`platform.route_to` for
  1.1.1.1, the path the check itself takes: a tunnel adapter = "a VPN looks on"; and for each DNS server the computer uses,
  up to 8), then the one outside question (`fetch`: a plain GET, 6 s, answer read up to 8 KB; `parse_trace` takes `ip=`,
  `loc=` and `warp=` from its `key=value` lines). Verdict, in order: a DNS server reached through the normal connection
  while a VPN looks on = **DNS leak** (warning, the servers named); the service could not be reached = warning (the other
  two rows are still shown); a VPN that is only Cloudflare's WARP, a DNS handled by a program on this computer, no DNS
  server, or a computer that cannot say = Limited; otherwise good. A VPN that carries only some traffic is not seen (the
  VPN row says so). Never saved, never run before the button is clicked.

- **Connections (M6):** the page reads when it is first shown and on Refresh (a job → `logic.read` →
  `platform.connections()`); nothing is sent anywhere and nothing is saved. What the system gives a normal user was
  tested for real (PROJECT-PLAN risk 4, 12 December 2026, Mac): the whole-computer list is refused, but each of the
  person's own programs answers about itself (582 of 888 programs answered, 306 refused; 47 connections from 8
  programs). So the platform layer tries the whole list first and, when refused, asks the programs one by one; what is
  missing (other users' programs, system programs, a program that refused) is `ConnectionList.hidden` =
  `Unavailable(NEEDS_ADMIN)`. The verdict is one summary line: Good when everything is visible, **Limited** when
  something is hidden, with the reason in a separate note (never an admin prompt). Each row: program, TCP / UDP, port,
  state (waiting / connected / connecting / closing / open) and details ("reachable by: only this computer / anyone on
  your network", or "203.0.113.5:443 · the internet"); identical rows are merged ("name (×3)"). Windows is expected to
  list every program (some without a name, shown as "Unknown program") but was not tried.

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
M3). `PRAGMA user_version` = 2; an older file gets the new table when it is opened. `history_days` pruning covers both
tables. The environment variable
`HEALTH_MULTITOOL_DATA` replaces the whole data folder (the tests use a temporary one).

## 7. Design

Research: `~/.claude/design-notes.md` ("Signs of AI-made design", "Dark desktop tools", "Status and health
dashboards", "Step-by-step checks / troubleshooters"). Direction: **calm diagnostic instrument**, same family as Audio Multitool, dense and table-first.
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
looks). The app icon is a pulse line drawn in code (no image files). The wizard is a checklist in the same table
style: a badge (or a dim "Waiting" / "Checking…" / "Not checked") | the step | what was found, with its numbers dim
below; no spinners or step graphics, the one progress bar shows activity; steps after the cause are neutral, never red.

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
The Public IP check with fake routes and a fake opener (tests never connect). Not tried with a real VPN on either OS:
only "no VPN" was read for real (Mac). Connections with a fake psutil (`conftest.FakePsutil`: a refused whole list, programs
that refuse, programs that vanish) and made-up connections on documentation addresses; the Mac's real answer was read by
hand (not stored: it holds the owner's programs).
Not covered by automatic tests: the look (checked by eye on Windows), real Mac behaviour (only fake outputs: the ICMP
socket, `route`, `networksetup`, `ping`, `ioreg`), ping and DNS on a Spanish Windows (nothing parsed from text, so no
difference expected, but not run there), the real network (tests never connect; a real test and a real install were run
by hand on Windows), the Mac download (`darwin_arm64.tar.gz`) and running librespeed-cli on a Mac, a GPU other than NVIDIA
on Windows, Run tests' button in the real window, a real Wi-Fi signal reading (the Windows test PC is wired: only "no
Wi-Fi" was read for real; the Mac's `system_profiler` keys are from its documentation, not from a real run).

**Add a tool:** make `features/<name>/` with `feature.py` (`ID`, `ORDER`, `title()`, `build(ctx)`), `logic.py` (no Qt),
`ui.py`, `texts.py` + `texts_es_mx.py` (add the module to `TEXT_MODULES` in `tests/test_language.py`) and `tests/`.
OS-specific needs go into `core/platform/` as a new method with an `Unavailable` reason. A tool with settings of its own
adds `settings_section(ctx)` to `feature.py` (a widget with a `heading`); Settings shows it and survives it failing.

## 10. Versions

Semantic Versioning, shown as `v.X.Y.Z` in the window title, CHANGELOG.md and commit messages. M1 = v.0.1.0, M2 = v.0.2.0, M3 = v.0.3.0; each
later milestone bumps MINOR. Every version is tagged on main as `v.X.Y.Z` and the tag is pushed. Updates accept
only this exact format, including the dot after v.
