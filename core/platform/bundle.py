"""Native application layouts and launching a separate frozen process. No Qt."""
from __future__ import annotations

import os
import platform
import struct
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from core import APP_NAME

IDENTITY = 'com.github.drglovedemo.health-multitool'


@dataclass(frozen=True)
class Layout:
    key: str
    folder: str
    executable: str
    resources: str
    helper: str

    def archive(self, tag):
        return f'Health-Multitool-{tag}-{self.key}.zip'

    def install_path(self):
        if self == MAC:
            return Path('/Applications') / self.folder
        return Path(os.environ['LOCALAPPDATA']) / 'Programs' / self.folder

    def running_folder(self):
        return Path(sys.executable).absolute().parents[len(Path(self.executable).parts) - 1]


WIN = Layout('windows-x64', APP_NAME, APP_NAME + '.exe', '_internal', 'Updater.exe')
MAC = Layout('macos-arm64', APP_NAME + '.app', 'Contents/MacOS/' + APP_NAME, 'Contents/Resources', 'Updater')


def native():
    machine = platform.machine().lower()
    if struct.calcsize('P') == 8:
        if sys.platform == 'win32' and machine in ('amd64', 'x86_64'):
            return WIN
        if sys.platform == 'darwin' and machine == 'arm64':
            return MAC
    return None


def launch(executable, *args, **env):
    # Never inherit a one-file updater's extraction directory or working directory.
    return subprocess.Popen([str(executable), *map(str, args)], cwd=executable.parent,
                            env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT='1', **env),
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def linked(path):
    return path.is_symlink() or path.is_junction()


def trust_roots():
    """A standalone Mac has no python.org certificate installation. Use the bundled CA file."""
    if sys.platform == 'darwin':
        import certifi
        os.environ.setdefault('SSL_CERT_FILE', certifi.where())


def alert(message):
    """The parent window has closed. The updater carries no second copy of Qt."""
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, APP_NAME, 0x10)
    else:
        subprocess.run(['/usr/bin/osascript', '-e', 'on run argv', '-e',
                        'display alert "Health Multitool" message (item 1 of argv) as critical',
                        '-e', 'end run', message], check=True)
