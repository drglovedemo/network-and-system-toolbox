"""Make the "Health Multitool" desktop shortcut (Windows): the app's own icon, no console window.

    .venv\\Scripts\\python make_shortcut.py

It starts ``.venv\\Scripts\\pythonw.exe run.pyw`` in this folder. On a Mac, double-click
"Start Health Multitool.command" instead (this script only says so).
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ICON = ROOT / 'assets' / 'Health Multitool.ico'
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def pythonw() -> Path:
    """The project's own .venv pythonw.exe (no console window)."""
    own = ROOT / '.venv' / 'Scripts' / 'pythonw.exe'
    if own.is_file():
        return own
    candidate = Path(sys.executable).with_name('pythonw.exe')
    return candidate if candidate.is_file() else Path(sys.executable)


def desktop() -> Path:
    """The real Desktop folder (it can be renamed, e.g. 'Escritorio', or moved by OneDrive)."""
    result = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command',
                             "[Environment]::GetFolderPath('Desktop')"], capture_output=True, text=True,
                            creationflags=NO_WINDOW)
    path = Path(result.stdout.strip()) if result.returncode == 0 and result.stdout.strip() else None
    return path if path and path.is_dir() else Path.home() / 'Desktop'


def write_icon() -> Path:
    from PySide6.QtGui import QGuiApplication
    sys.path.insert(0, str(ROOT))
    from core.theme import save_ico
    _app = QGuiApplication.instance() or QGuiApplication(['shortcut'])   # drawing needs an app object
    ICON.parent.mkdir(parents=True, exist_ok=True)
    save_ico(ICON)
    return ICON


def create(folder: Path) -> Path:
    link = folder / 'Health Multitool.lnk'
    script = ('$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:HM_LINK); '
              '$s.TargetPath = $env:HM_TARGET; $s.Arguments = $env:HM_ARGS; $s.WorkingDirectory = $env:HM_DIR; '
              "$s.IconLocation = $env:HM_ICON; $s.Description = 'Network and computer health checks'; $s.Save()")
    env = dict(os.environ, HM_LINK=str(link), HM_TARGET=str(pythonw()), HM_ARGS=f'"{ROOT / "run.pyw"}"',
               HM_DIR=str(ROOT), HM_ICON=f'{write_icon()},0')
    subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', script], env=env, check=True,
                   capture_output=True, creationflags=NO_WINDOW)
    return link


def main() -> int:
    if os.name != 'nt':
        print('On a Mac, double-click "Start Health Multitool.command" in this folder to start the app.')
        return 0
    if not (ROOT / '.venv' / 'Scripts' / 'pythonw.exe').is_file():
        print('First create the .venv and install the requirements (see README.md), then run this again.')
        return 1
    print(f'Shortcut made: {create(desktop())}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
