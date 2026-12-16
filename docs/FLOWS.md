# Health Multitool: tool flows in detail

Step by step, with every threshold, for every tool except the Overview (plus installation and updates). ARCHITECTURE.md section 5 has the one-line summaries and
the other flows; if the two disagree, the code and ARCHITECTURE.md win.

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
- **Disk health (M8):** `logic.read(platform, history, keep_days)`: `platform.drive_health()` → a list of `DriveHealth`.
  Windows (`disks_windows`): each `\\.\PhysicalDriveN` opened with access 0 (no admin) → `IOCTL_STORAGE_QUERY_PROPERTY`
  for the device (bus type, model, serial), temperature (with the drive's own warning / critical limits) and, for NVMe,
  log page 2 (the full health log); drive letters via `IOCTL_STORAGE_GET_DEVICE_NUMBER`; the health flag from
  `Get-CimInstance MSFT_PhysicalDisk` as JSON (PowerShell through `platform.process`, no window). SATA: flag +
  temperature only, `missing = NEEDS_ADMIN`. Mac (`disks_mac`): `diskutil info -plist` per disk (SMARTStatus Verified /
  Failing) + `system_profiler -json SPNVMeDataType SPSerialATADataType` for serials; `missing = NEEDS_SMARTCTL`. Then
  smartctl when found (PATH / Homebrew; never installed): `--scan --json`, each drive `-a -n standby --json` (a sleeping
  hard drive is not woken); its numbers replace the system's for the drive with the same serial (Windows' `_` and `.` in
  NVMe serials ignored). `judge` per drive → critical: OS failing, smartctl SMART failed, an attribute failing now, NVMe
  bits spare / reliability / read-only, spare below the drive's threshold, % used ≥ 100, bad sectors or media errors
  grown since that drive's last saved check; warning: OS warning, reallocated / pending / uncorrectable / media errors
  > 0, % used ≥ 90, NVMe "was too hot" or backup bit, temperature at the drive's own warning limit (else NVMe 70 / 80,
  SATA SSD 60 / 70, HDD 50 / 60 °C; limits outside 40-125 °C ignored); only the flag read → Limited with the reason.
  The page verdict is the worst drive's sentence. Each drive is saved as a `DiskHealthRow` keyed by model + 8 hex of
  the serial's SHA-256; then `History.prune(history_days)`. A broken history never hides the result (a note says it was
  not saved).
- **Battery (M8):** `logic.read(platform, history, keep_days)`: `platform.battery()` → `BatteryInfo` or
  `Unavailable(NO_BATTERY / NOT_SUPPORTED)`. psutil gives charge, plugged in and time left everywhere. Windows
  (`battery_windows`): SetupAPI lists battery interfaces → `IOCTL_BATTERY_QUERY_TAG` / `_INFORMATION` (designed and
  full-charge capacity, cycles, flags) / `_STATUS` (charging); UPS units skipped; cycle count 0 = not reported; access
  refused on every battery = NEEDS_ADMIN. Mac (`battery_mac`): `ioreg` (DesignCapacity, NominalChargeCapacity →
  AppleRawMaxCapacity → MaxCapacity, CycleCount, IsCharging, PermanentFailureStatus) and, when a battery exists,
  `system_profiler SPPowerDataType` (condition and "Maximum Capacity", preferred so the app matches System Settings).
  Health = the system's own % else full ÷ design, halves rounded up; ≥ 80 good, 60-79 warning, < 60 critical; a system
  condition of Worn / Fair / Service Recommended or a permanent failure → at least warning. Capacities missing →
  Limited with the reason, charge rows still shown. `save_day`: the first reading of each local day (time, health %,
  cycles) goes into `battery` (INSERT OR IGNORE on the day), then `History.prune`; nothing without a battery or numbers.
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
- **Wi-Fi (M7):** while the page is visible a `Ticker` (5 s) calls `logic.read` → `platform.wifi_details()` (signal,
  strength, link speed, channel, band; Windows takes the band from the adapter's last list of radios heard, else guesses
  it from the channel). Scan → one job → `platform.wifi_scan()` (Windows: `WlanScan`, 4 s wait, the BSS list; Mac: the
  nearby networks in `system_profiler`), ~4-5 s, no Cancel. `judge` → verdict: signal < 40 % warning, < 20 % critical
  (`core.checks.wifi`, same as the wizard); crowded = 3 or more other radios heard at -82 dBm or stronger on your
  channel (2.4 GHz: also within 4 channels) → warning, never critical; the worst leads, "What to do" gives every tip.
  Suggestions: 2.4 GHz → 5 GHz first, else the quietest of 1 / 6 / 11; 5 GHz → the quietest of 36-48 / 149-161 (no
  DFS); 6 GHz none; only when strictly quieter. Not on Wi-Fi, no adapter, or hidden without Location permission
  (Windows 11, Mac) = Limited with where to allow it. Network names and hardware addresses are never read; nearby
  networks are counted per channel. Nothing is saved. A slow reading spaces the next ones out (5 s, else 5 × the
  reading's time, at most 30 s), so a Mac's 1-3 s `system_profiler` is not running most of the time. Since v.0.9.0:
  the own router's extra networks (same channel, within 2 dB of the link) are not counted as crowding; Wi-Fi switched
  off on Windows reads as "Wi-Fi is off"; a failed scan says so on its own line; no "Click Scan" after a scan that
  could not judge the channel; a scan is dropped when the link moves to another channel or band; Windows reads the
  link, channel and radio list on one WLAN handle.
- **Home devices (M7):** Scan → a job → `logic.run`: `platform.home_network()` (the adapter that holds the router;
  none → Limited) → `plan_for` (only 10/8, 172.16/12, 192.168/16; a bigger network is cut to the computer's own /24,
  with a note) → `touch(router)` (refused on a Mac = Local Network permission → Limited) → an empty UDP message to
  every address in batches of 32 (0.05 s apart) → wait 1 s → `platform.neighbours()` (Windows: GetIpNetTable2; Mac:
  `arp -an`), only entries on the scanned network → a second round to the missing ones → wait 1.5 s → read again →
  reverse names (16 at a time, 5 s cap) → "N devices found on your home network." + a note (asleep devices are missed;
  the network was cut). Rows: name, address, hardware address, note (your router, this computer, a private
  (randomised) hardware address). Cancel stops between batches. Nothing on disk; hardware addresses only on screen.
  Since v.0.9.0: Windows reads the table once more about 9 s after the first hellos (`CONFIRM_AFTER`) and keeps only
  entries it just confirmed (`neighbours(answered=True)`), so devices that left drop out; a Mac cannot tell (`arp`
  keeps entries up to about 20 minutes), so a note says recent leavers may show. The router of a network bigger than
  the scanned /24 keeps its hardware address. A Mac that refuses the first hello (its Local Network question just
  appeared) tries once more after 2 s; the advice says to allow it and scan again.
- **Installation and updates (M5):** they use the existing single-column Settings design with one action, a progress bar and
  plain status text. Check asks GitHub for the latest stable release. Install downloads the exact native ZIP,
  verifies GitHub’s SHA-256 and size, validates paths and layout, then tests a staged copy with disposable data.
  The separate helper waits for confirmation and exit, renames the old folder into a unique sibling recovery
  directory, moves the new one into place, tests again and launches. A failed switch restores the previous copy.
  The first Windows install skips the download and refuses any existing destination. Mac install uses Finder.
- **Storage explorer (M9):** on first show a job lists the drives (`platform.disks()`); the picker also offers the last
  folder chosen with "Choose a folder…" (settings key `storage_folder`). Scan → one job → `logic.scan`: one iterative
  `os.scandir` walk, the Cancel token checked per folder, progress at most every 0.25 s (a real percentage only for a
  whole drive: its used bytes are the expectation; else a busy bar), a 1 ms rest every 50 folders so the computer stays
  responsive. Links and junctions are never followed; other Windows reparse points (cloud folders) are entered on
  purpose; another drive mounted inside (a different `st_dev`) is not entered. Mac: scanning `/` accepts the Data
  volume's device (`platform.same_drive_devices`) and skips `/System/Volumes/Data` (`platform.duplicate_paths`), so
  nothing is counted twice ("skipped" in the details). Sizes: the space a file really takes where the system says it
  (`st_blocks`, Mac), else its size (Windows; a cloud-only OneDrive file counts 0); the details line says which; hard links are not told apart. Memory: one
  `Node` per folder; only the 100 biggest files per folder are kept by name, the rest become one "N smaller files" row.
  Folders it may not read → `Scan.unreadable` → a grey "Limited" badge and a note, never an error. Verdict: a whole drive's
  root says how full it is (≥ 90 % warning, ≥ 95 % critical; its own constants, the same numbers as the Overview), a
  folder what it takes; then the biggest folder (else file) inside. The table (Name | Type | Size | % of this folder | Items) is always biggest first; double-click or Enter opens a
  folder, Up goes back. "Show in File Explorer / Finder" (`platform.reveal`: `explorer /select,<path>` / `open -R <path>`,
  started detached, nothing waits) acts on the selected row, else the folder shown; a path that is gone says so plainly.
  No delete, move or rename anywhere. The result lives in the page for the session only; nothing else is saved.
- **Startup apps (M9):** first show and Refresh → a job → `logic.read`: `platform.startup_items()` and
  `platform.background_programs()`. Windows: the Run and RunOnce keys (this person's; all users' in the 64- and 32-bit
  views), on or off as Task Manager records it (StartupApproved: an odd first byte = off), both Startup folders (a
  shortcut's target read from its bytes), the scheduled tasks that start at sign-in or with the computer (`schtasks
  /query /xml ONE`; Windows' own `\Microsoft\Windows\` tasks left out) and the services that start by themselves
  (counted only: a list would be a hundred of Windows' own). The publisher is the company in the program's version
  information (`version.dll`). Mac: the launchd property lists in `~/Library/LaunchAgents`, `/Library/LaunchAgents` and
  `/Library/LaunchDaemons` with `RunAtLoad` or `KeepAlive`; on or off from `launchctl print-disabled` (system and the
  person's own), else the list's own `Disabled`; a damaged list → hidden (`STARTUP_FILE_DAMAGED`). The login items
  added in System Settings are listed only to administrators (Windows: Microsoft Store apps' startup tasks are not
  read yet; the info line says so), so a Mac page always shows a "Limited" note
  (`STARTUP_LOGIN_ITEMS`; never read through System Events, which would ask for permission). Background programs:
  psutil, processor use measured over 0.6 s in the job, memory in use; a program that refuses is said in the text; the
  table shows the 25 using the most memory, grouped by name ("×N"). Verdict: Good, leading with what was found ("N
  programs start with your computer. M of them are turned off in Task Manager / Task Scheduler / System Settings."),
  no scores; Limited only when nothing could be read at all. What could not be read is a separate "Limited" badge and
  note; services counted and what is not listed are a plain info line. A filter box narrows the startup table.
  Nothing is saved, nothing is turned on or off.

## Newer tools: Benchmark, Health report, safe fixes (v.0.11.0, v.0.12.0)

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

- **Tray mode and alerts (M12):** the setting is off by default; the first time it is switched on, a box explains what will
  happen. While on and not paused, a `Ticker` thread reads every 30 s: 4 pings to the router and 4 to the public server
  (`core.checks.ping`); every 4th reading also the drives (`platform.disks`) and the battery. `core.alerts.rules.Engine`
  turns the readings into alerts: a problem is announced once when it starts (after "a network problem must last"
  minutes), not repeated, and one "recovered" message follows; a problem that clears and returns within 10 minutes of its
  last announcement stays quiet; a gap of over 3 readings (sleep) restarts the window. Closing the window hides it
  (`TrayController.intercept_close`); only the menu's Quit, ⌘Q, Restart now or the OS signing out really exit. Alerts are
  shown through Qt's tray notifications and kept in `alerts.json` (last 50). Full description and how to see an alert:
  docs/ALERTS.md.
