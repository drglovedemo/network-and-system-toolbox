# Health Multitool

A desktop toolbox for Windows and Mac that answers "Why is my internet slow?" and "Is my computer healthy?" in plain
language. Version **v.0.1.0** has the **Overview**: live processor, memory, graphics card, drives and network, with
one plain verdict at the top. Speed test, latency, DNS and the slow-internet wizard come in the next versions
(see [PROJECT-PLAN.md](PROJECT-PLAN.md)).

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
has. You can change the language later in Settings (the app restarts to show it).

## Check that it works

Settings → Advanced → **Run tests** runs the app's own checks and says "✓ All tests passed" or which failed. From a
terminal: `.venv\Scripts\python -m pytest -q` (Windows) or `.venv/bin/python -m pytest -q` (Mac).

## Graphics card

- **Windows, NVIDIA:** read with `nvidia-smi`, which comes with the NVIDIA driver. Nothing to install.
- **Windows, other graphics cards:** shown as "Limited" for now.
- **Mac:** the graphics use is read without administrator rights where macOS reports it; otherwise "not available on
  this Mac". Mac temperatures are not shown.

## Where things are stored

Settings (and later history and helper programs) live in your user data folder, never in your own documents:
Windows `%APPDATA%\Health Multitool`, Mac `~/Library/Application Support/Health Multitool`. The exact folder is shown
in Settings.
