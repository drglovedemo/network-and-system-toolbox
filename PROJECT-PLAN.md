This file is the intent and roadmap. For how the code is built today, see ARCHITECTURE.md; if they disagree, ARCHITECTURE.md wins.

# Health Multitool: project plan

Tags: **[you]** = the owner said it, **[me]** = Claude's suggestion. Approved 12 December 2026.

## 1. Pitch

A desktop toolbox for Windows and Mac that answers two plain questions: **"Why is my internet slow?"** and
**"Is my computer healthy?"** Built like Audio Multitool: one window, a sidebar of tools, background jobs so it
never freezes, plain verdicts first (what's wrong, why, what to do) with numbers underneath. [you]

**Core promise:** an answer without needing to know what a "hop" or "SMART" is.

Comparable tools each cover one corner and none gives a verdict: PingPlotter (latency), CrystalDiskInfo (disk health),
WizTree/DaisyDisk (space), Fing (home devices), GlassWire (connections). [me]

## 2. Users and use

The owner first, on the Windows desktop and the MacBook; later possibly family or friends who aren't technical. Opened
when something feels wrong, plus occasional checkups. Not always running (tray mode comes later). [you]

## 3. Scope

- **MVP (M1–M4):** overview, latency monitor, DNS tools, speed test with history, slow-internet wizard. [you]
- **Later (M5–M12):** packaged app, traceroute, public IP and leak check, connections, Wi-Fi, home devices, disk
  health, battery, storage, startup apps, benchmark, health report, safe fixes, tray mode. [you]
- **Not doing:** Ookla [you]; packet capture [you]; scanning anything outside private address ranges [you]; deleting
  or "cleaning" files from the storage explorer [me]; "PC optimizer" tricks such as registry cleaning [me]; running the
  whole app as admin [me].

## 4. Features

| Tool | What it does | Priority | Module |
|---|---|---|---|
| Overview | Live CPU, RAM, GPU (nvidia-smi on Windows, basic on Mac), disks, network; one-line verdict at top [you] | MVP | `overview` |
| Latency monitor | Pings your router and the internet; timeline of delay and packet loss; says which side is bad [you] | MVP | `latency` |
| DNS tools | Lookup, compare resolvers (speed + answers), flush [you] | MVP | `dns` |
| Speed test | LibreSpeed test, saved history, chart [you] | MVP | `speedtest` |
| Slow-internet wizard | Checks in order (link → router → ISP → DNS → speed vs your history) → plain verdict + next step [you] | MVP | `wizard` |
| Traceroute | Path to a site, plain "where it slows down" [you] | Later | `traceroute` |
| Public IP and leak check | Public IP, VPN on/off, DNS leak [you] | Later | `public_ip` |
| Connections | Which programs use which ports or connections [you] | Later | `connections` |
| Wi-Fi | Signal, channel, crowded channels nearby [you] | Later | `wifi` |
| Home devices | Devices on your home network, private ranges only [you] | Later | `lan_devices` |
| Disk health | SMART → "healthy" or "worry" with the reason [you] | Later | `disk_health` |
| Battery | Health and cycles; says "no battery" on the desktop [you] | Later | `battery` |
| Storage explorer | What takes up space; read-only, "show in Explorer/Finder" only [you]/[me] | Later | `storage` |
| Startup apps | What starts with the computer and what runs in the background [you] | Later | `startup_apps` |
| Benchmark | Quick CPU/disk/RAM test, saved results [you] | Later | `benchmark` |
| Health report | Export to HTML (prints to PDF), option to hide IPs and device names [you]/[me] | Later | `report` |
| Safe fixes | Short allowed list; each confirmed, explained, undoable [you] | Later | inside each tool, shared confirm/undo helper |
| Tray mode | Background monitoring and alerts [you] | Later | `tray` |

## 5. Platforms

Windows 10/11 and macOS on Apple Silicon, one repo. [you] One-OS limits and permissions:
- nvidia-smi exists only on the Windows PC; its GPU temperature needs no admin, so the overview gets it for free. [me]
- Mac: the old `airport` tool is gone; Wi-Fi network names are hidden without Location permission. Windows 11 likely
  also asks for location before Wi-Fi scans (to confirm). [me]
- Mac (macOS 15+): "Local Network" permission is needed to reach home devices. [me]
- Mac permissions attach properly only to a real `.app`, which is why the packaged app (M5) comes before Wi-Fi and
  home devices (M7). [me]
- Temperatures and fans need admin on both and are very limited on Apple Silicon: parked. [you]

## 6. Technical direction

Now lives in ARCHITECTURE.md.

## 7. Look and feel

- **Mood:** a calm diagnostic instrument, more like a doctor's report than a gaming dashboard.
- Same family as Audio Multitool (graphite base, dense table-first pages, same controls and button rule) with one
  muted steel-blue accent so the two apps don't look identical. Amber and green can't be the accent: they mean status
  here. [me]
- Status scale good / warning / critical / limited, always colour + symbol + word, never colour alone; status colours
  only mean status. The verdict sits large at the top left, details below. [me, from research]
- Avoid: speedometer dials, RGB "gamer" looks, invented "health score 87/100" numbers, filler intros. [me]
- Key screens: Overview, Wizard (a checklist that fills in, then verdict + what to do), Latency timeline,
  Speed test + history, Setup window, Settings → Advanced → Run tests.

## 8. App specifics

- **Data kept over time:** speed tests, latency summaries (per minute, not every ping), benchmark runs, disk health
  snapshots; each with time and connection type. Default history length: 1 year. [me]
- **Export:** health report as HTML. CSV export is parked.
- **Offline:** system tools work fully offline; network tools treat "no internet" as a verdict, not an error.
- **Settings:** language (EN / ES-MX), latency targets (default: your router + one public server), speed test server
  (auto/pick), history length, programs (Install / Run setup again), Advanced → Run tests.
- **Safety:** reads only by default and never touches your files. Fixes come from a fixed allowed list: each shows
  exactly what changes, asks first, saves an undo, and uses the OS's own admin prompt one action at a time.
  **Outbound connections:** speed test server, public IP / leak service, DNS queries you trigger, setup downloads from
  each program's publisher. Nothing else, no telemetry. [you]/[me]

## 9. Risks and unknowns (each with a small test)

1. Ping/traceroute output is translated on a Spanish Windows and must work without admin. Test: run both on Windows
   (EN + ES) and Mac as a normal user; if parsing is fragile, ask the OS directly. *Result (M2):* ping and the router
   address are asked from Windows directly (IP Helper), no text is parsed, no admin needed (checked as a normal user on
   Windows). Mac: ICMP socket, then `ping`'s untranslated `time=`; not run on a Mac yet. *Result (M6, traceroute, 12 December 2026,
   Mac):* an unprivileged ICMP socket with a hop limit receives each router's "time exceeded" answer with the router's
   address (no admin, no text parsed), so traceroute is built like ping. Windows uses `IcmpSendEcho` with a TTL option
   (status 11013 = a router's answer); written from its documentation, **not run on Windows yet**.
2. LibreSpeed public servers may under-report fast connections. Test: 3 runs of librespeed-cli vs a browser test.
   *Result (M3, 12 December 2026, Windows, wired, a connection of about 700 Mbps, librespeed-cli 1.0.15 vs the
   librespeed.org browser test, same server: Denver, Sharktech):* browser 699 / 627, 718 / 653, 672 / 615 Mbps
   (download / upload; average 696 / 632). librespeed-cli with its standard 3 connections: 660 / 433, 595 / 401,
   599 / 375 (average 618 / 403): download 11 % lower, **upload 36 % lower**. With `--concurrent 6`: 632 / 586,
   622 / 578, 602 / 564 (average 619 / 576): download 11 % lower, upload 9 % lower; 12 connections gave no better
   result. So the app runs the program with 6 connections, and the Speed test page adds a plain note for connections
   from 400 Mbps (the CLI can read about 10 % below a browser test). Slower connections were not tested. Ping was
   35-38 ms to both servers; the browser page shows no ping. Automatic server choice picked Atlanta (Clouvider).
3. Wi-Fi details hidden without Location permission (Mac certain, Windows 11 likely). Test: read signal and channel on
   both as a normal user. *Result (M7, 14 December 2026, Windows):* the Windows test PC is wired, so only "no Wi-Fi"
   was read for real (signal, channel and the scan of nearby networks are tested with a fake WLAN library). The app
   never reads network names or hardware addresses. **Mac not tried yet:** what `system_profiler` shows without
   Location permission (channel, nearby networks) is from its documentation, not a real run.
4. "Who's hogging my bandwidth" may be impossible without admin. Test: psutil per-process data on both; if missing,
   the wizard says "total use now", not a program name. *Result (M6, 12 December 2026, Mac):* psutil's whole-computer
   connection list is refused for a normal user, but each of the user's own programs answers about itself (582 of 888
   programs answered, 306 refused; 47 connections from 8 programs; about 30 ms). So the Connections page lists the
   user's own programs and shows a "Limited" badge saying the rest is hidden. Windows is expected to give the whole list
   without admin (some names missing); **not tried on Windows yet**. Bandwidth per program was not looked at.
5. SMART without admin. Test: what the NVMe drives and the Mac SSD show without admin vs the OS health flag.
   *Result (M8, 14 December 2026, Windows 11, normal user, one NVMe drive):* a drive opened with no access rights still
   answers the storage queries: model, bus type, temperature with the drive's own limits, and the **full NVMe health
   log** (warning bits, spare, % used, power-on hours, unsafe shutdowns, media errors). Windows' own health flag
   (`MSFT_PhysicalDisk.HealthStatus`) also works without admin; the reliability counters answer nothing. SATA drives'
   SMART attributes need a drive opened for reading, which needs admin: they show the flag and temperature only, with a
   "Limited" badge. **Mac not tried:** the code reads `diskutil` (SMART status) and `system_profiler`, written from
   their documentation.
6. smartmontools for Windows ships as an admin installer. Test: whether the setup window can unpack it into the app's
   own programs folder. *Result (M8, 14 December 2026):* smartmontools 7.5 has no plain zip or tarball with a program
   (Windows: an installer that requires admin even when silent; Mac: a .dmg with a system installer) and publishes no
   SHA-256 (only MD5 and a signature), so it cannot meet the app's pinned-checksum rule. Decision: **the app never
   installs smartctl**; it only detects it (PATH or Homebrew) and uses it when found. The setup window lists it on the
   Mac with the `brew install smartmontools` command; on Windows it is not listed, because without admin smartctl reads
   nothing more than the app already reads itself (NVMe yes, SATA refused).
7. Mac GPU use without admin. Test: read it from the system registry (ioreg); otherwise "not available on this Mac".
8. Flush DNS needs the admin password on Mac (Windows probably not). Test both.
9. Live charts stutter. Test: 1 hour of 1-second samples. *Result (M2, Windows, off-screen):* 3600 samples × 2 targets
   with many lost pings redraw in about 60 ms per second: no stutter, Qt's charts are enough.
10. Mac permission prompts in an unsigned `.app`. Test in M5: Location and Local Network prompts appear and remember
    the answer; the first-open warning (on macOS 15 and later: System Settings → Privacy & Security → Open Anyway; right-click → Open on older macOS) is the only hurdle. *Result (M5, Mac):* no permission
    prompts appeared; the packaged app opens and runs the network tools without asking for any permission. The
    Location and Local Network prompts are still untested because no tool needs them yet; check them in M7 (Wi-Fi
    and home devices). *M7 (v.0.7.0):* the Wi-Fi tool and Home devices now need them; the packaged app's purpose
    strings name both. **Still to be checked by the owner on the Mac:** that the Location and Local Network prompts
    appear in the packaged app, remember the answer, and that a "Don't allow" shows the Limited reason.

## 10. Milestones

M1 ships as v.0.1.0; each later milestone bumps MINOR (all are *New feature*).

| # | What | Change type | Model · effort | Shipped in |
|---|---|---|---|---|
| M1 | App shell (sidebar, jobs, setup window, EN/ES-MX, Run tests, launchers, platform layer) + Overview; built packaging-ready | New feature | Opus · high | v.0.1.0 |
| M2 | Latency monitor + DNS tools | New feature | Sonnet · high | v.0.2.0 |
| M3 | Speed test with history (setup installs librespeed-cli) | New feature | Sonnet · high | v.0.3.0 |
| M4 | Slow-internet wizard (uses M2–M3 + basic Wi-Fi link info) | New feature | Opus · high | v.0.4.0 |
| M5 | Packaged app: Windows .exe in AppData\Local, Mac .app in Applications, launcher, self-update from GitHub releases | New feature | Sonnet · high | v.0.5.0 (download withdrawn for a missing licence; first download with a licence is v.0.6.1) |
| M6 | Traceroute + public IP / leak check + connections | New feature | Sonnet · high | v.0.6.1 (tag v.0.6.0 was made first; the first download is v.0.6.1) |
| M7 | Wi-Fi tool + home devices (packaged-app test on the Mac still to do) | New feature | Opus · high | v.0.7.0 |
| M8 | Disk health + battery | New feature | Opus · high | v.0.8.0 |
| M9 | Storage explorer + startup apps | New feature | Sonnet · high | v.0.9.0 |
| UI redesign | Full UI redesign with the design skill (references, style tile, one tokens file, real fonts and icons, screenshot checks, critique, polish gate); added by the owner on 14 December 2026 as the final milestone of this run | New feature | Opus · high | v.0.10.0 |
| M10 | Benchmark + health report export | New feature | Sonnet · high | v.0.11.0 (first download: v.0.13.1) |
| M11 | Safe fixes (confirm + undo) | New feature | Opus · xhigh | v.0.12.0 (first download: v.0.13.1) |
| M12 | Tray mode with background monitoring and alerts | New feature | Sonnet · high | v.0.13.0 (first download: v.0.13.1) |

## 11. Testing plan

- **Automatic:** command-output readers with saved samples (Windows English and Spanish, Mac); wizard rules (given
  these measurements → this verdict); history saving; platform layer with fake OS answers; jobs never block the
  window; every text has a Spanish version; setup window with fake downloads; fix confirm/undo with a fake system.
  CI on Windows and Mac.
- **Run tests** button in Settings → Advanced with plain-language results.
- **By eye only:** real speed tests and Wi-Fi, permission prompts, admin-limited labels, the look, Mac behaviour on the
  MacBook.

## 12. Decisions, assumptions, parked ideas

- **Decisions (owner, 12 December 2026):** read-only plus safe fixes (fixes in M11); window-only until tray mode
  (M12); one app, network first; name **Health Multitool** (no clash found in a quick search); packaged app as M5,
  with M1 built packaging-ready; Flush DNS waits for the safe-fixes milestone M11 (asked in M2: it changes the system's
  DNS cache, and on a Mac needs the admin password), so M2's DNS tool is read-only.
- **Decision (owner, M3, 12 December 2026):** the speed test history saves only the connection type (wifi / wired /
  other), never the Wi-Fi network's name.
- **Decisions (Claude):** copy Audio Multitool's shell, don't share code with it; no made-up composite health score;
  the app never runs as admin as a whole.
- **Assumptions:** personal use, not an app-store release; Mac = Apple Silicon, macOS 14+; English by default, Spanish
  chosen in setup; speed tests use public LibreSpeed servers; folder and repo keep the name
  `network-and-system-toolbox`.
- **Parked:** CPU temperatures and fans; iperf3 LAN test; CSV export; scheduled speed tests (needs tray mode);
  packet capture.

## 13. Open questions

1. Which fixes make the M11 list? Proposal: flush DNS, switch DNS to a chosen public resolver (undo restores the old
   one), renew the IP address. Decide before M11.
2. ~~Should history save the Wi-Fi network's name?~~ **Decided in M3 (owner, 12 December 2026): no.** History keeps only
   the connection type (wifi / wired / other / unknown).
