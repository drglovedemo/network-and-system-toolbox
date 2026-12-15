# Health Multitool: every tool's files in detail

ARCHITECTURE.md section 3 has one short entry per tool; this page keeps each tool's files with what they do. If the two
disagree, the code and ARCHITECTURE.md win. Every tool's tests live in its own `tests/` folder.

```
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
features/storage/               Storage (ORDER 120, M9)
  feature.py                    spec read by the registry
  logic.py                      no Qt: scan() (one iterative os.scandir walk on the job's thread: Cancel per folder,
                                progress at most every 0.25 s, 1 ms rest every 50 folders; links and junctions never
                                followed; another st_dev not entered; same_drive / skip from the platform), Node tree
                                (__slots__; the 100 biggest files per folder by name, the rest one "N smaller files"
                                row), rows_of(), path_of(), can_open(), disk_for(), is_drive_root(), verdict_for()
                                (drive 90 / 95 % full), details_for(), limited_note(), number formatting
  ui.py                         StoragePage: intro, picker (drives listed in a job on first show + the remembered
                                folder) + Choose a folder + Scan / Cancel + progress; verdict, numbers line, Limited badge
                                + note; Up / path / Open / Show in Explorer|Finder (the selected row, else the folder
                                shown); table Name | Type | Size | % of this folder (thin grey bar) | Items, biggest
                                first; Enter / double-click opens a folder
  texts.py (+ _es_mx), tests/ (test_storage, test_storage_ui)
features/startup_apps/          Startup apps (ORDER 130, M9)
  feature.py                    spec read by the registry
  logic.py                      no Qt: read() = Snapshot (verdict, limited, info, starts, running, running_text);
                                read_starts() (verdict leads with what was found, hidden reasons as a separate Limited
                                note, services and what is not listed as info), where_off(), read_running() (top 25 by
                                memory, grouped by name "(×N)"), filtered(), format_bytes()
  ui.py                         StartupAppsPage: Refresh + filter + verdict/badge + note; startup table (Name | Publisher
                                | Starts | State | Program dimmed); background table (Program | Processor | Memory)
  texts.py (+ _es_mx), tests/test_startup_apps.py
```
