"""macOS: data folder in ~/Library/Application Support, volumes under /Volumes, and the GPU's use read from the
system registry with ``ioreg`` (no admin rights). Macs that don't report it there say "not available on this Mac".
"""
from __future__ import annotations

import re
from pathlib import Path

from . import MAC_GPU, GpuInfo, Unavailable
from .common import BasePlatform
from ..errors import ProgramProblem

IOREG = ['-r', '-d', '1', '-w', '0', '-c', 'IOAccelerator']
_MODEL = re.compile(r'"model"\s*=\s*(?:"([^"]+)"|<"?([^">]+)"?>)')
_USAGE = re.compile(r'"Device Utilization %"\s*=\s*(\d+)')


def parse_ioreg(text: str) -> list[GpuInfo]:
    """One GpuInfo per GPU entry of ``ioreg -r -d 1 -w 0 -c IOAccelerator`` that reports its use."""
    gpus = []
    for block in text.split('+-o ')[1:]:
        usage = _USAGE.search(block)
        if not usage:
            continue
        model = _MODEL.search(block)
        name = (model.group(1) or model.group(2)).strip() if model else 'GPU'
        gpus.append(GpuInfo(name=name, usage=float(usage.group(1))))
    return gpus


class MacPlatform(BasePlatform):
    name = 'mac'
    size_base = 1000          # Finder counts drive sizes in 1000s

    def user_data_root(self) -> Path:
        return self.home / 'Library' / 'Application Support'

    def keep_disk(self, part) -> bool:
        """The startup drive ('/') and drives under /Volumes. The system's own helper volumes under /System/Volumes
        share the startup drive's space, and read-only disk images (installers) are always "full": both left out."""
        if part.mountpoint == '/':
            return True
        return part.mountpoint.startswith('/Volumes/') and 'ro' not in part.opts.split(',')

    def disk_name(self, part) -> str:
        return 'Macintosh HD' if part.mountpoint == '/' else part.mountpoint.rsplit('/', 1)[-1]

    def known_places(self, name: str) -> list[Path]:
        return [Path('/usr/sbin') / name, Path('/opt/homebrew/bin') / name, Path('/usr/local/bin') / name]

    def gpus(self):
        program = self.find_program('ioreg')
        if program is None:
            return Unavailable(MAC_GPU)
        try:
            result = self.runner([program, *IOREG], timeout=5)
        except ProgramProblem:
            return Unavailable(MAC_GPU)
        found = parse_ioreg(result.out) if result.code == 0 else []
        return found or Unavailable(MAC_GPU)
