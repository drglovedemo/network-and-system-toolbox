# Changelog

Versions follow Semantic Versioning (`MAJOR.MINOR.PATCH`), written `v.X.Y.Z`:
- **PATCH**: a fix or tweak, nothing new.
- **MINOR**: a new or noticeably changed feature that breaks nothing.
- **MAJOR**: a breaking change (old settings or history stop working, or a feature is removed).
- Below 1.0.0, breaking changes bump MINOR. 1.0.0 only when the owner says the app is stable.

Newest first, one entry per version.

## v.0.13.3 - 16 December 2026

Fixed: **Install and restart now works while "Keep running in the tray" is on.** Before, the app only hid in the tray
instead of closing, so the update never started and you had to switch tray mode off first. Now an update always
closes the app completely, installs, and the new version opens again (in the tray if tray mode was on). The tray
menu's Quit, signing out and Cmd+Q still quit as before. If the app ever cannot close, it now tells you what to do.

**One-time catch:** Updating FROM v.0.13.2 or older with "Keep running in the tray" ticked still needs tray mode unticked once for that single update (the fix lives in the app that is running). From v.0.13.3 on, updating works with tray mode on.

## v.0.13.2 - 16 December 2026

Nothing changes in the app you use. Fixed one automatic check that failed on GitHub's Windows test computer (not in
the app).

- The check "a benchmark run is saved and the next one is compared with it" timed a tiny 2 MB drive write on the
  test computer's real disk and expected a "first run" verdict. On a slow, shared test disk that write came out under the
  40 MB/s "slow for any drive" line, so the benchmark rightly warned about the drive and the check failed. The check
  now ignores the speed floors (it is about saving and comparing, not speed), and a new check proves that a slow drive
  gives a plain warning and still saves the run. The real benchmark writes 128 MB, so it was not affected.

## v.0.13.1 - 16 December 2026

Nothing changes in the app you use. This is the first download that includes Benchmark and Health report (v.0.11.0),
Safe fixes (v.0.12.0) and Tray mode and alerts (v.0.13.0); those three versions were never published as downloads.

- Fixed two automatic checks that failed on GitHub's Mac and Windows test computers (not in the app): the Windows
  fix commands now build their program paths the Windows way on any computer, and the report test no longer picks up
  another program named "open".

## v.0.13.0 - 15 December 2026

Tray mode and alerts: the app can keep watching quietly after you close the window.

- **Tray icon:** a small pulse icon in the Windows notification area (Windows 11 may keep it behind the **^** arrow) or
  the Mac menu bar. Its menu has **Open Health Multitool**, a status line, **Pause / Resume monitoring** and **Quit**.
  The icon fades when paused and gets a dot while a problem is active.
- **Off by default.** Settings → **Tray mode and alerts** → "Keep running in the tray when I close the window". The first
  time you switch it on, a box explains what will happen; "Not now" leaves it off. With it on, closing the window only
  hides it; only **Quit** (or ⌘Q) really exits. A computer with no tray can't turn it on and the setting says so.
- **Background watch** (only while tray mode is on and not paused): every 30 seconds it pings your router and the public
  server (the same two targets as the Latency monitor), and every 2 minutes it looks at your drives and battery. It uses
  almost no processor (measured about 0.01% of one core).
- **Six alerts, each with its own switch:** router not answering, internet not answering, internet slow or losing data,
  drive almost full, battery almost empty (off the charger), battery worn out. A network problem must last 1, 2, **3**, 5
  or 10 minutes first. You are told **once** when a problem starts, and once more when it is over; a problem that goes and
  comes back within 10 minutes stays quiet.
- **Alerts page** (top of the sidebar): whether the watch is off, starting, all good, paused or has a problem, one button
  (turn on, pause, resume), the last 50 alerts, and a **Send a test notification** button in Settings.
- **How to see an alert for yourself:** [docs/ALERTS.md](docs/ALERTS.md).
- **New:** one icon (a bell, Lucide, ISC licence). English and Spanish (Mexico), light and dark.

## v.0.12.0 - 15 December 2026

The first time the app can change something on your computer: three safe fixes, each asking first and each undoable.

- **DNS page → Fixes:** **Clear DNS cache**, **Switch DNS server** (Cloudflare, Google Public DNS, Quad9, or an address
  you type) and **Renew IP address**. A **Recent fixes** list shows the last six, with **Undo** where it makes sense.
- **Slow internet** now offers **Switch DNS server…** after a DNS verdict and **Renew IP address…** after a router or
  internet verdict.
- **Always asks first:** every fix shows what it will do (the network, the setting now and after, whether it can be
  undone, which administrator prompt will appear). **Cancel** is the default button; Enter, Esc or closing the window
  never run anything. Changes that need it use Windows' own administrator prompt (or the Mac password prompt) for that
  one action; the app itself still never runs as administrator.
- **Undo restores exactly the earlier setting**, including "automatic (from the router)", and still works after you
  restart the app. If the setting is changed meanwhile, the undo says so first. If a fix fails half-way or reads back
  wrong, the app puts the old setting back by itself.
- **Safe by refusing:** no fix runs with no network, over a VPN, or when the current setting can't be read exactly
  (so it could not be put back). Renew only works on an address that comes from the router.
- **Not tested for real:** these fixes were tested only against a pretend system, never against a real Windows or Mac
  computer's DNS or IP. Please try them with [docs/FIXES-CHECKLIST.md](docs/FIXES-CHECKLIST.md) (Windows) and section K
  of [docs/MAC-CHECKLIST.md](docs/MAC-CHECKLIST.md) (Mac).

## v.0.11.0 - 15 December 2026

Two new tools in the This computer group: Benchmark and Health report.

- **Benchmark:** a quick test (about 10 to 20 seconds) of your processor (one core and all cores), memory and disk, with
  progress and Cancel. It shows plain speeds, not a made-up score. Each run is saved, and the page tells you when this
  run is 20% or more slower than your usual (the middle of your last five runs). The first run is only the starting
  point. It writes one temporary file of about 128 MB in the app's own folder and always removes it, even on Cancel;
  your own files are never touched. Needs about 400 MB free. Best with nothing else busy.
- **Health report:** one button, **Export health report**, writes a single HTML file you can open in any browser or
  print to PDF. It gathers the overview, network history, DNS servers, speed tests, disk health, battery, storage,
  startup apps and the last benchmark; anything not measured says "Not measured". IP addresses, hardware addresses and
  the computer's name are hidden by default (a switch turns that off); your user name and folders are never written.
  It sends nothing anywhere, never overwrites an earlier report, and offers **Open the report** and **Show in folder**.
- Both tools are in English and Spanish (Mexico), light and dark. Reports go to a new `reports` folder inside the app's
  data folder.
- README: a short **Download history** note says which versions have no download (v.0.5.0 withdrawn, v.0.6.0 never
  published, v.0.7.0 and v.0.8.0 shipped inside v.0.9.0; v.0.6.1 is the first download with a licence).

## v.0.10.0 - 15 December 2026

The new look (UI redesign). Nothing about what the tools check has changed.

- **Every page** now reads like a short lab report: the verdict at the top with its one main button, then each reading
  next to its healthy range, with a small strip that shows where it sits, and a reason under anything that is off.
  When something can't be seen, a plain "Limited:" line under the table says why. Loading, empty and error states look
  the same on every page.
- **Light or dark:** Settings → Appearance (System, Light or Dark) switches at once; the first start asks too. On
  System the app follows Windows or macOS.
- **Sidebar:** Overview and Slow internet on top, then "Network" and "This computer" groups, each tool with an icon.
- **Text and icons:** IBM Plex Sans (addresses and paths in Plex Mono) and Lucide icons, both inside the app.
- **Charts** (Latency, Speed test) follow the mode; lost pings show as one marker per run with a count.
- **Small fixes:** a table no longer crashes the app when the window is resized to certain widths; drop-down lists
  have a clean arrow; section headings line up with the controls under them.

## v.0.9.0 - 15 December 2026

v.0.7.0 and v.0.8.0 were never published as downloads: if you update from v.0.6.1, their entries below are new to you
too (Wi-Fi, Home devices, Disk health, Battery).

Milestone M9: two new tools, plus fixes from the review of the earlier tools.

- **Storage:** pick a drive or a folder and scan it to see what takes the space, biggest first, with how much of the
  folder each part takes. Open a folder to go deeper, Up to go back, and "Show in File Explorer" (Finder on a Mac) to see the
  item in your file manager. It only reads sizes and never deletes, moves or renames anything. Folders it may not read
  are counted and named in a grey "Limited" note. Cancel stops a long scan. OneDrive files that are only in the cloud
  count as taking no space (they take none on this drive).
- **Startup apps:** what starts with your computer (whether each one is on or off; on Windows also its publisher) and
  which programs are running in the background right now, with their processor and memory use. It only reads; the
  page says where to turn things off (Task Manager, Task Scheduler or System Settings). A Mac lists login items only to
  administrators, so that part is marked "Limited". Apps from the Microsoft Store are not listed yet (Task Manager shows
  them); the page says so.
- **Slow internet:** when only the connection could be checked, the result no longer shows the advice where the verdict
  should be.
- **Wi-Fi:** your own router's extra networks no longer count as a crowded channel; Wi-Fi switched off on Windows now
  says "Wi-Fi is off"; a scan that failed says so; an old scan is dropped when your connection moves to another
  channel or band.
- **Home devices:** on Windows, devices that left a few minutes ago no longer show (the list is checked again about 9
  seconds after the scan starts); on a Mac a note says they may. The router of a bigger network keeps its hardware
  address. On a Mac, the scan tries once more while macOS is asking for Local Network permission, and the advice says
  to allow it and scan again.
- **Disk health and Battery on a Mac:** a cut-off answer from the system no longer stops the page, and an Apple Silicon
  drive that macOS gives no health details for now says so plainly, with a grey "Limited" badge.
- **Texts:** about 65 wording fixes in English and Spanish across the app. English now writes percentages as `92%`
  (Spanish keeps `92 %`) and "Canceled"; the Overview counts processor "threads"; the update message reads "A new
  version, v.X.Y.Z, is available"; Storage's button names "File Explorer".
- **For developers:** `requirements.txt` now pins the exact versions the downloads ship with; the automatic tests run on
  Python 3.12 and 3.15; a new test fails when code changes without a new version number.
- **README:** how to open the Mac download on macOS 15 and later (System Settings → Privacy & Security → Open Anyway),
  and a checklist of what to try on a real Mac (`docs/MAC-CHECKLIST.md`).

## v.0.8.0 - 15 December 2026

Milestone M8: two new tools, plus small fixes to the M7 tools.

- **Disk health:** asks each drive how healthy it is and says, per drive, whether it is fine or worth a worry: the
  system's own health flag, temperature, wear (how much of its rated life an SSD has used), spare blocks and bad
  sectors. On Windows, NVMe drives give all of this without administrator rights; SATA drives show only the system's
  flag and temperature, with a grey "Limited" badge saying why. Every check is kept in the history, so a drive whose bad
  sectors grow since the last check is flagged. Serial numbers are never shown or saved. On a Mac, the optional
  smartmontools (`brew install smartmontools`) adds more detail; the app never installs it.
- **Battery** (laptops): how much the battery still holds compared with when it was new, charge cycles, the charge
  and the time left, with a plain verdict (worn below 80 %, replace soon below 60 %; the Mac's own "Service
  Recommended" always counts). The first reading of each day is kept in the history. A computer without a battery just
  says so.
- **Sidebar order:** the network tools stay together (Wi-Fi now sits just before Home devices), then Disk health and
  Battery.
- **History:** one setting (how many days to keep, 365) now trims every kind of history in one place.
- **Wi-Fi, Home devices and Connections:** in a short window the whole page now scrolls, so a long verdict is never
  cut off.
- **Wi-Fi on a Mac:** when reading the Wi-Fi details is slow (a Mac takes 1-3 seconds), the page waits longer between
  readings (up to 30 seconds), so it no longer keeps the Mac busy.

## v.0.7.0 - 14 December 2026

Milestone M7: two new tools.

- **Wi-Fi:** shows how strong your Wi-Fi signal is, which channel and band (2.4, 5 or 6 GHz) you are on and your link
  speed, updated every few seconds while the page is open. Click **Scan** to hear the Wi-Fi networks nearby: the page
  says whether your channel is crowded and, when a quieter one exists, which channel to pick on your router. Nearby
  networks are only counted per channel: their names are never read or shown. On a Mac (and possibly on newer Windows 11) the
  details need Location permission; without it the page says where to allow it.
- **Home devices:** click **Scan** to list the devices on your home network right now (name when it has one, address,
  hardware address), with your router and this computer marked. Phones that use a private (randomised) hardware address
  are marked too. It only looks at the home network this computer is on and stops when you click **Cancel**. Devices
  that are asleep may be missed. On a Mac it needs Local Network permission; without it the page says so.
- The slow-internet wizard and the Wi-Fi tool now share the same "weak signal" limits, so they never disagree.
- The Mac app's permission messages now mention the Wi-Fi details and the home devices list.

## v.0.6.1 - 13 December 2026

- **Licence:** the project is now free software under the GNU GPL, version 3 or later (`LICENSE`), with a list of the
  libraries it uses and their licences (`THIRD-PARTY-NOTICES.md`). Both files are now inside every download (Windows:
  in the `_internal` folder; Mac: inside the app's Resources), so the licence travels with the app when it
  is copied or passed on.
- The app's tools are the same as in v.0.6.0 (which was tagged but never published as a download; v.0.6.1 is the first
  download that includes Traceroute, Public IP and leak check and Connections).

## v.0.6.0 - 12 December 2026 (tag only, not published as a download)

Milestone M6: three new tools.

- **Traceroute:** type a site and see the path your data takes to it, one line per router, with the delay at each
  step. The verdict says where it slows down: your own home network, or beyond your router (and at which step the
  delay jumps). Some routers never answer these test packets; that is normal and the page says so instead of calling
  it a problem. Cancel works at any time. The test packets are only sent when you click Trace.
- **Public IP and leak check:** one button. It shows the address the internet sees for you, whether a VPN looks on, and
  whether your DNS questions go through the VPN or leak out through your normal connection. It contacts one outside
  service, Cloudflare (`1.1.1.1`), only when you click, and that service sees your public address, the time and the
  program name "Health-Multitool". Nothing is saved.
- **Connections:** which programs on this computer have network connections or open ports, who can reach each open
  port ("only this computer", "anyone on your network") and where each connection goes. It only reads and never asks
  for administrator rights. On a Mac the system shows only your own programs, so the page shows a grey "Limited"
  badge with the reason; Windows is expected to show more. Identical lines are merged ("×3").
- All new texts are in English and Mexican Spanish.
- Not tried on a real Windows computer yet, and not tried with a real VPN on either system.

## v.0.5.0 - 12 December 2026 (download withdrawn)

- Run a packaged copy on Windows x64 or Apple Silicon Mac without setting up Python.
- Check for GitHub updates in Settings. You choose when to download and restart. The app keeps the previous copy
  for recovery and leaves settings, history and helper programs in place.
- Run four offline checks from Settings → Advanced in packaged copies, in English or Mexican Spanish.
- Milestone M5. This version was published as a download, then withdrawn (the release was deleted) because it
  shipped without a licence. The tag stays. The first download with a licence is v.0.6.1, which includes everything
  from this version.

## v.0.4.0 - 12 December 2026

Milestone M4: the slow-internet wizard.

- **Slow internet:** a new tool with one button, "Why is my internet slow?". It checks, in order: whether you are
  connected and how (cable, Wi-Fi or other; on Wi-Fi also the signal strength and link speed, never the network's
  name), your router, the internet beyond it, your DNS against public ones, and a speed test compared with your own
  earlier tests ("Download is about 40 % below your usual"). It stops at the first clear problem and shows one plain
  verdict with what to do next, and every check's numbers underneath. "Not connected" is an answer, not an error.
  It takes about a minute, Cancel works at any step, and it changes nothing on your computer.
- The wizard uses the same rules as the Latency monitor, the DNS tools and the Speed test (the shared rules now live in
  one place, so a threshold can never differ between tools). Its speed test is saved in the history like any other.
- A router address typed in Settings that does not answer is shown as "check the address you typed", not as a fault.
- **Cancel** in the Speed test and the wizard no longer makes the window pause for a moment while the helper program
  is stopped.

## v.0.3.0 - 12 December 2026

Milestone M3: Speed test with history.

- **Speed test:** a new tool that measures download, upload, ping and jitter against a public LibreSpeed server (about
  45 seconds), shows which server it used and says in plain words what your connection is good for ("fine for
  browsing and email, HD video and video calls, but not for 4K video", and why). Cancel stops it at once; the window
  never freezes.
- **History:** every finished test is saved (time, Wi-Fi or cable, server, download, upload, ping, jitter) and drawn as
  a chart (download and upload, or ping and jitter; last 30 / 90 days, a year or everything), with the typical values
  of the period. The network's name is not saved, only whether it was Wi-Fi or cable. Old history is deleted after a
  year for both the latency and the speed tests. The slow-internet wizard will compare new tests with it.
- **Helper program:** the speed test uses librespeed-cli. The setup window, Settings and the Speed test page have an
  **Install** button that says what it downloads (version 1.0.15, about 4 MB, from the publisher's GitHub page), checks
  the download against the publisher's checksum and keeps it only in the app's own folder: nothing is installed on the
  system and no administrator rights are needed. Nothing is downloaded until you click. Without it the page shows
  "Limited" and the button.
- **Settings → Speed test:** pick the test server (Automatic, or one from LibreSpeed's list, loaded only when you click).
- Compared with a browser test on a connection of about 700 Mbps, the program read about 10 % lower; the page says so
  for fast connections. The program is run with 6 connections, which fixed an upload reading that was 36 % too low.
- Not tried on a Mac yet.

## v.0.2.1 - 12 December 2026

- The taskbar now shows the app's own pulse-line icon instead of the Python icon (Windows).

## v.0.2.0 - 12 December 2026

Milestone M2: Latency monitor and DNS tools.

- **Latency:** pings your router and one public server (1.1.1.1 by default) every second, without administrator rights
  and the same on a Spanish Windows. A live timeline of delay and lost pings (last minute, 5 minutes or hour). The
  verdict says which side is bad: "the problem is in your home network" or "beyond your router: your internet
  provider". A router that simply ignores pings is not called a problem. The window stays smooth even with an hour of
  pings on screen.
- **Settings → Latency monitor:** change the router address (empty = the one this computer uses) and the public server.
- **History:** one summary per minute (pings sent and lost, average and highest delay, Wi-Fi or cable) is saved to
  `history.db` while the Latency page is open, and kept for a year. The slow-internet wizard will use it.
- **DNS:** look up a name (IPv4 and IPv6 addresses and the time it took) and compare your computer's DNS servers with
  Cloudflare, Google and Quad9: speed and whether the answers match, with a plain verdict ("your DNS server is the
  problem", "your DNS is slow, Cloudflare answers in 15 ms").
- Flush DNS is not in this version: it changes the system, so it waits for the safe fixes (M11).
- New in the installation: dnspython (`python -m pip install -r requirements.txt` again).
- Not tried on a Mac yet.

## v.0.1.0 - 12 December 2026

First version (milestone M1).

- **Overview:** live processor use, memory, graphics card (NVIDIA on Windows: use, temperature, video memory; Mac: use
  where macOS reports it), free space on each drive, and current download/upload speed, updated every second.
- One plain verdict at the top ("Everything looks normal.", or the worst problem first), and a status badge on every
  line: ✓ Good, ! Warning, ✕ Critical, – Limited. "Limited" says why the app can't see something (for example, the
  processor temperature needs administrator rights, which the app never uses).
- English and Spanish (Mexico): chosen on first start, changeable in Settings (Restart now).
- Setup window on first start: language, then which helper programs this computer has.
- Settings → Advanced → Run tests, with a plain result.
- Desktop shortcut for Windows (`make_shortcut.py`) and `Start Health Multitool.command` for the Mac.
- The window never freezes: readings and tests run in the background.
