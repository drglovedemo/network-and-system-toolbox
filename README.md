# Health Multitool

A desktop toolbox for Windows and Mac that answers "Why is my internet slow?" and "Is my computer healthy?" in plain
language. Version **v.0.13.3** has seventeen tools (see [PROJECT-PLAN.md](PROJECT-PLAN.md) for what comes next):

- **Overview:** live processor, memory, graphics card, drives and network, with one plain verdict at the top.
- **Slow internet:** one button, "Why is my internet slow?". It checks, in order, the connection (and on Wi-Fi the
  signal), your router, the internet beyond it, DNS and the speed (compared with your own earlier tests), stops at the
  first clear problem and says in plain words what is wrong and what to do next. About a minute; it changes nothing.
  The speed test it runs is saved with the others.
- **Latency:** pings your router and one public server every second and draws a live timeline of delay and lost
  pings. The verdict says which side is the problem: your home network (Wi-Fi, cable, router) or beyond it (your
  internet provider). The targets can be changed in Settings. One summary per minute is saved to a history file while
  the page is open.
- **DNS:** look up a name (addresses and how long it took) and compare your computer's DNS with Cloudflare, Google and
  Quad9 (speed, and whether the answers match). Its **Fixes** section can clear the DNS cache, switch your DNS server
  and renew your IP address (see "Safe fixes" below); the Slow internet tool offers the same fixes after a verdict.
- **Speed test:** measures download, upload, ping and jitter (about 45 seconds) and says what your connection is good
  for, for example "fine for browsing and email, HD video and video calls, but not for 4K video". Every result is
  saved and drawn as a chart, so you can see whether it was always like this. The test server can be picked in
  Settings. It needs the small helper program librespeed-cli: the **Install** button (setup window, Settings or the
  Speed test page) downloads it, about 4 MB, from its publisher's GitHub page into the app's own folder. Nothing is
  installed on the system, no administrator rights are needed, and nothing is downloaded until you click.
- **Traceroute:** type a site and see the path to it, one line per router with its delay, and a plain verdict on where
  it slows down (your home network, or beyond your router). Silent routers are normal and are explained. Test packets
  are sent only when you click Trace.
- **Public IP and leak check:** shows the address the internet sees for you, whether a VPN looks on and whether your DNS
  questions leak around it. When you click Check it contacts one outside service (Cloudflare, `1.1.1.1`), which sees
  your public address, the time and the program name "Health-Multitool". Nothing is saved.
- **Connections:** which programs have network connections or open ports, and who can reach each port. Read-only; no
  administrator rights. A Mac shows only your own programs, so the page carries a grey "Limited" badge with the reason.
- **Wi-Fi:** your signal, channel, band and link speed, live while the page is open. **Scan** hears the networks nearby
  and says whether your channel is crowded and which quieter channel to pick on your router. Network names are never
  read. On a Mac the details need Location permission (the page says where to allow it).
- **Home devices:** **Scan** lists the devices on your home network right now (name, address, hardware address), with
  your router and this computer marked. It sends a tiny empty message to each address of your home network only when
  you click Scan, and saves nothing. On a Mac it needs Local Network permission.
- **Disk health:** asks each drive how healthy it is (the system's own health flag, temperature, wear, bad sectors) and
  says per drive whether it is fine or worth a worry. On Windows, NVMe drives give their full health numbers without
  administrator rights; SATA drives show only the system's flag and temperature ("Limited"). On a Mac, the optional
  smartmontools (`brew install smartmontools`) adds the numbers; the app never installs it. Each check is kept in the
  history, so a drive that gets worse is noticed.
- **Battery** (laptops): how much the battery still holds compared with new, charge cycles, the charge and the time
  left, with a plain verdict (worn below 80 %, replace soon below 60 %). The first reading of each day is kept in the
  history. A computer without a battery just says so.
- **Storage:** pick a drive or a folder and **Scan** to see what takes the space, biggest first; open a folder to go
  deeper, **Up** to go back, and **Show in File Explorer** (Finder on a Mac) to see the item in your file manager. It only
  reads sizes: it never deletes, moves or renames anything. A big drive takes a while; **Cancel** stops the scan.
- **Startup apps:** what starts with your computer (whether it is turned on or off; on Windows also its publisher) and which
  programs are running in the background right now, with their processor and memory use. It only reads: turn things
  off in Task Manager (Windows) or System Settings (Mac). A Mac lists the login items only to administrators, so the
  page says that part is "Limited". Apps from the Microsoft Store are not listed yet (Task Manager shows them).
- **Alerts and the tray icon:** an optional watch that keeps running in the Windows notification area (Mac: menu bar)
  after you close the window and tells you when your router or internet stops answering, the internet is slow, a drive
  is almost full or the battery is low or worn. It is **off by default** (Settings → Tray mode and alerts), explains
  itself before you turn it on, and while on pings your router and one public server every 30 seconds. See
  [docs/ALERTS.md](docs/ALERTS.md).
- **Benchmark:** a quick test (about 10 to 20 seconds) of how fast this computer's processor, memory and disk are, in
  plain speeds (no made-up score). Each run is kept, and the page says whether this run is slower than your usual
  (the last five runs). It writes one temporary file in the app's own folder and removes it afterwards, even if you
  cancel; your own files are never touched. Best with nothing else running.
- **Health report:** one button, **Export health report**, writes a single HTML file (also good for printing to PDF)
  that gathers what the other tools know: overview, network history, DNS servers, speed tests, disk health, battery,
  storage, startup apps and the last benchmark. Anything not measured says "Not measured". IP addresses and device
  names are hidden by default and your user name and folders are never written. It sends nothing anywhere and never
  overwrites an earlier report.

## Safe fixes

The tools only read. The one exception is the **Fixes** section on the DNS page (and the offers in Slow internet):
**Clear DNS cache**, **Switch DNS server** and **Renew IP address**. Each one shows exactly what it will do first and
waits for your **Confirm** (Cancel is the default); a fix that needs administrator rights uses Windows' own prompt (or
the Mac password prompt) for that one action, because the app itself never runs as administrator. **Undo** (in Recent
fixes) puts back exactly the earlier setting, including "automatic". Fixes are refused when they could not be put
back (no network, a VPN, a setting that can't be read exactly). Nothing else is ever changed.
These fixes have so far been tested only against a pretend system; try them with
[docs/FIXES-CHECKLIST.md](docs/FIXES-CHECKLIST.md) (Windows) and section K of [docs/MAC-CHECKLIST.md](docs/MAC-CHECKLIST.md) (Mac).
Things the app can't see without administrator rights show a grey "Limited" badge with the reason.

## Look: light or dark

Every page reads like a short lab report: the verdict at the top, then each reading next to its healthy range (a small
strip shows where it sits), and a plain "Limited:" line when something can't be seen. Settings → **Appearance** picks
**System** (follows Windows or macOS, the default), **Light** or **Dark**; the first start asks too. It switches at
once, no restart. Text is IBM Plex Sans (addresses in Plex Mono) and the icons are Lucide, both inside the app.

## Install the packaged app

Use the ZIP and checksum for your system from the newest version on
[GitHub Releases](https://github.com/drglovedemo/network-and-system-toolbox/releases).
The app includes Python. You can also [run from source](#run-from-source).

**Windows 10/11 x64** — Extract all of the Windows ZIP. Open the extracted **Health Multitool** folder and
double-click **Health Multitool.exe**. Complete setup, then choose **Settings → App updates → Install and open**.
The installed copy opens from `%LOCALAPPDATA%\Programs\Health Multitool\Health Multitool.exe`. Pin that copy to
Start or the taskbar. An existing installation stays in place. Open it to check for updates.

**Apple Silicon Mac** — Unzip the macOS download in Finder, drag **Health Multitool.app** to **Applications**
and double-click it there. If a copy already exists, open it and use Settings instead of replacing it.
This build has no Apple Developer ID or notarization. If macOS blocks it, check the source and checksum first, then on macOS 15 and later open **System Settings → Privacy &
Security**, scroll down and click **Open Anyway** (on older macOS: right-click the app → Open → Open).
Checked on a real Apple Silicon Mac (v.0.6.1): it opens and runs the network tools without asking for any permission.
From v.0.9.0 (the first download that has them) the Wi-Fi and Home devices tools may ask for Location and Local Network
permission (not checked yet).

**Download history** — Some versions have a tag on GitHub but no download. v.0.5.0 was published and then withdrawn
because it had no licence; v.0.6.0 was never published; **v.0.6.1 is the first download with a licence**. v.0.7.0 and
v.0.8.0 were never published as downloads: their changes (Wi-Fi, Home devices, Disk health, Battery) arrived in
**v.0.9.0**, the next download. v.0.10.0 is a download. v.0.11.0 (Benchmark, Health report), v.0.12.0 (Safe fixes)
and v.0.13.0 (Tray mode and alerts) were never published as downloads: they all arrived in **v.0.13.1**, the next download.

**Updates** — Choose **Settings → App updates → Check for updates**. Review the version and download size.
**Install and restart** closes the app after the download and checks finish. You can cancel during preparation.
Updating FROM v.0.13.2 or older with "Keep running in the tray" ticked still needs tray mode unticked once for that single update (the fix lives in the app that is running). From v.0.13.3 on, updating works with tray mode on.
Settings, history and helpers stay in the data folder. A previous copy stays in **Health Multitool recovery-…**
beside the app. See [verification and recovery](docs/RELEASE.md) if an update is interrupted.

## Run from source

You need Python 3.12 or newer ([python.org](https://www.python.org/downloads/)).

**Windows** (PowerShell, in this folder):

```powershell
py -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

```powershell
.venv\Scripts\python make_shortcut.py
```

The last command puts a **Health Multitool** shortcut on your desktop.

**Mac** (Terminal, in this folder):

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

If your Python came from python.org, run its certificate step once (change `3.14` to your version), or downloads
such as the speed-test helper fail with "certificate verify failed":

```bash
open "/Applications/Python 3.14/Install Certificates.command"
```

### Start from source

- **Windows:** double-click the **Health Multitool** desktop shortcut.
- **Mac:** double-click **Start Health Multitool** (the app icon) in this folder; no Terminal window opens. The first time, macOS may block it: on macOS 15 and later, open
  **System Settings → Privacy & Security**, scroll down and click **Open Anyway**; on older macOS, right-click it → Open → Open.
- From a terminal: `.venv\Scripts\python run.pyw` (Windows) or `.venv/bin/python run.pyw` (Mac).

The first start asks for your language (English or Español (México)) and shows which helper programs this computer
has, with an Install button for the ones the app can install (the speed test's librespeed-cli). You can change the
language later in Settings (the app restarts to show it).

## Check that it works

Settings → Advanced → **Run tests** checks the packaged tools, language files, chart support and an in-memory
database. It makes no network requests and leaves your history alone. In the source version the same button runs
the full test suite. You can also use `.venv\Scripts\python -m pytest -q` (Windows) or `.venv/bin/python -m pytest -q` (Mac).

### Testing on a Mac

The Mac-only parts have not been run on a real Mac yet: [docs/MAC-CHECKLIST.md](docs/MAC-CHECKLIST.md) lists what to try and what to send back.

## Graphics card

- **Windows, NVIDIA:** read with `nvidia-smi`, which comes with the NVIDIA driver. Nothing to install.
- **Windows, other graphics cards:** shown as "Limited" for now.
- **Mac:** the graphics use is read without administrator rights where macOS reports it; otherwise "not available on
  this Mac". Mac temperatures are not shown.

## Where things are stored

Settings, the history (`history.db`: latency summaries, speed tests, disk health checks, one battery reading a
day and benchmark runs), the list of fixes you made (`fixes.json`, for Undo), the last tray alerts (`alerts.json`), the health reports you export (`reports`), the helper programs (`programs`) and a few
small drawn files (`cache`) live in your user data folder, never in your own documents:
Windows `%APPDATA%\Health Multitool`, Mac `~/Library/Application Support/Health Multitool`. The exact folder is shown
in Settings.

## Licence

Health Multitool is free software under the **GNU General Public License, version 3 or later** (`LICENSE`).
Copyright (C) 2026 drglovedemo. You may use, copy, change and share it under those terms. The libraries it is built on
(PySide6, psutil, dnspython, PyInstaller), the optional speed test helper (librespeed-cli) and smartctl (never shipped
or installed by the app) keep their own licences, listed in `THIRD-PARTY-NOTICES.md`. Both files are also inside every packaged download.
