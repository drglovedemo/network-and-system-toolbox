# Health Multitool

A desktop toolbox for Windows and Mac that answers "Why is my internet slow?" and "Is my computer healthy?" in plain
language. Version **v.0.4.0** has five tools (see [PROJECT-PLAN.md](PROJECT-PLAN.md) for what comes next):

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
  Quad9 (speed, and whether the answers match). Flushing the DNS cache is not here: it changes the system, so it comes
  with the safe fixes later.
- **Speed test:** measures download, upload, ping and jitter (about 45 seconds) and says what your connection is good
  for, for example "fine for browsing and email, HD video and video calls, but not for 4K video". Every result is
  saved and drawn as a chart, so you can see whether it was always like this. The test server can be picked in
  Settings. It needs the small helper program librespeed-cli: the **Install** button (setup window, Settings or the
  Speed test page) downloads it, about 4 MB, from its publisher's GitHub page into the app's own folder. Nothing is
  installed on the system, no administrator rights are needed, and nothing is downloaded until you click.

The app only reads; it never changes system or network settings and never runs as administrator. Things it can't
see without administrator rights show a grey "Limited" badge with the reason.

## Install (once)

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

## Start

- **Windows:** double-click the **Health Multitool** desktop shortcut.
- **Mac:** double-click **Start Health Multitool.command** in this folder. The first time, macOS may ask: right-click
  it → Open → Open.
- From a terminal: `.venv\Scripts\python run.pyw` (Windows) or `.venv/bin/python run.pyw` (Mac).

The first start asks for your language (English or Español (México)) and shows which helper programs this computer
has, with an Install button for the ones the app can install (the speed test's librespeed-cli). You can change the
language later in Settings (the app restarts to show it).

## Check that it works

Settings → Advanced → **Run tests** runs the app's own checks and says "✓ All tests passed" or which failed. From a
terminal: `.venv\Scripts\python -m pytest -q` (Windows) or `.venv/bin/python -m pytest -q` (Mac).

## Graphics card

- **Windows, NVIDIA:** read with `nvidia-smi`, which comes with the NVIDIA driver. Nothing to install.
- **Windows, other graphics cards:** shown as "Limited" for now.
- **Mac:** the graphics use is read without administrator rights where macOS reports it; otherwise "not available on
  this Mac". Mac temperatures are not shown.

## Where things are stored

Settings, the history (`history.db`: latency summaries and speed tests) and the helper programs (`programs`) live in your user data folder, never in your own documents:
Windows `%APPDATA%\Health Multitool`, Mac `~/Library/Application Support/Health Multitool`. The exact folder is shown
in Settings.
