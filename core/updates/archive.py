"""Read our one-directory ZIP format without delegating path handling to extractall."""
from __future__ import annotations

import json
import os
import re
import stat
import zipfile
import zlib
from pathlib import PurePosixPath

from core.errors import HealthError
from core.platform.bundle import MAC, WIN
from . import texts

MANIFEST = 'health-package.json'
MAX_FILES = 16000
MAX_UNPACKED = 2 * 1024**3
_RESERVED = re.compile(r'(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(?:\..*)?', re.I)


def _require(ok):
    if not ok:
        raise HealthError(texts.BAD_PACKAGE)


def _parts(name):
    parts = name.split('/')
    for component in parts:
        _require(component and component[-1] not in ' .'
                 and not re.search(r'[\\:\x00-\x1f<>"|?*]', component)
                 and not _RESERVED.fullmatch(component))
    return parts


def _link_target(name, link, layout):
    # PyInstaller's .app contains relative framework/resource links. Allow leading
    # back-steps only, bounded by the bundle root. Write links last, never through a link.
    _require(layout == MAC and len(link) <= 1024)
    depth = len(PurePosixPath(name).parts) - 2
    remaining = link
    while remaining.startswith('../'):
        remaining = remaining[3:]
        depth -= 1
    _require(depth >= 0)
    _parts(remaining)


def validate(root, layout, tag):
    executable = root / layout.executable
    resources = root / layout.resources
    manifest = resources / MANIFEST
    _require(executable.is_file() and not executable.is_symlink() and executable.stat().st_size > 0)
    _require(manifest.is_file() and manifest.stat().st_size < 65536 and (resources / 'updater.bin').is_file())
    info = json.loads(manifest.read_text(encoding='utf-8'))
    _require(isinstance(info, dict) and info.get('version') == tag and info.get('platform') == layout.key
             and info.get('format') == 1)
    if layout == MAC:
        _require((root / 'Contents/Info.plist').is_file() and os.access(executable, os.X_OK))
    return info


def unpack(archive, folder, layout, tag, token):
    """folder is private and empty. Fail closed on links, collisions, bombs and wrong packages."""
    root = folder / layout.folder
    _require(not os.path.lexists(root))
    links = []
    try:
        with zipfile.ZipFile(archive) as package:
            entries = package.infolist()
            _require(0 < len(entries) <= MAX_FILES and sum(e.file_size for e in entries) <= MAX_UNPACKED)
            seen = set()
            for entry in entries:
                token.check()
                _require(entry.orig_filename == entry.filename and not entry.flag_bits & 1)
                name = entry.filename.removesuffix('/') if entry.is_dir() else entry.filename
                parts = _parts(name)
                _require(parts[0] == layout.folder and name.casefold() not in seen)
                seen.add(name.casefold())
                if layout == WIN:
                    _require(len(parts) > 1 and (parts[1] == layout.resources or parts[1:] == [layout.executable]))
                else:
                    _require(len(parts) > 1 and parts[1] == 'Contents')
                dest = folder.joinpath(*parts)
                mode = entry.external_attr >> 16
                if stat.S_ISLNK(mode):
                    _require(entry.file_size <= 1024)
                    link = package.read(entry).decode('utf-8')
                    _link_target(name, link, layout)
                    links.append((dest, link))
                elif entry.is_dir():
                    _require(stat.S_IFMT(mode) in (0, stat.S_IFDIR))
                    dest.mkdir(parents=True, exist_ok=True)
                else:
                    _require(stat.S_IFMT(mode) in (0, stat.S_IFREG))
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with package.open(entry) as src, dest.open('xb') as out:
                        while block := src.read(256 * 1024):
                            token.check()
                            out.write(block)
                    if mode & 0o111:
                        dest.chmod(0o755)
        for dest, _ in links:
            dest.parent.mkdir(parents=True, exist_ok=True)
        for dest, link in links:
            token.check()
            dest.symlink_to(link)
        base = root.resolve()
        for dest, _ in links:
            _require(dest.resolve(strict=True).is_relative_to(base))
        validate(root, layout, tag)
        return root
    except (zipfile.BadZipFile, FileExistsError, NotADirectoryError, FileNotFoundError, IsADirectoryError,
            ValueError, RuntimeError, NotImplementedError, zlib.error) as exc:
        raise HealthError(texts.BAD_PACKAGE) from exc
