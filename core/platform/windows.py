"""Windows: data folder in %APPDATA%, drive letters, and the NVIDIA GPU through nvidia-smi (comes with the NVIDIA
driver; usage and temperature need no admin rights)."""
from __future__ import annotations

from pathlib import Path

from . import GPU_NO_ANSWER, NO_NVIDIA_SMI, GpuInfo, Unavailable
from .common import BasePlatform
from ..errors import ProgramProblem

NVIDIA_QUERY = ['--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total',
                '--format=csv,noheader,nounits']
MIB = 1024 * 1024


def _number(text: str) -> float | None:
    """'45' → 45.0; '[N/A]', '[Not Supported]' or anything else → None."""
    try:
        return float(text.strip())
    except ValueError:
        return None


def parse_nvidia_smi(text: str) -> list[GpuInfo]:
    """One GpuInfo per line of ``nvidia-smi --query-gpu=name,utilization.gpu,temperature.gpu,memory.used,
    memory.total --format=csv,noheader,nounits`` (the same in every Windows language)."""
    gpus = []
    for line in text.splitlines():
        fields = [field.strip() for field in line.rsplit(',', 4)]     # a name could hold a comma: split from the right
        if len(fields) != 5 or not fields[0]:
            continue
        name, usage, temperature, used, total = fields
        used_mib, total_mib = _number(used), _number(total)
        gpus.append(GpuInfo(name=name, usage=_number(usage), temperature=_number(temperature),
                            memory_used=int(used_mib * MIB) if used_mib is not None else None,
                            memory_total=int(total_mib * MIB) if total_mib is not None else None))
    return gpus


class WindowsPlatform(BasePlatform):
    name = 'windows'

    def user_data_root(self) -> Path:
        base = self.env.get('APPDATA')
        return Path(base) if base else self.home / 'AppData' / 'Roaming'

    def keep_disk(self, part) -> bool:
        options = set(part.opts.split(','))
        return bool(part.fstype) and bool(options & {'fixed', 'removable'})

    def disk_name(self, part) -> str:
        return part.mountpoint.rstrip('\\/')          # 'C:\\' → 'C:'

    def is_system_disk(self, part) -> bool:
        system = (self.env.get('SystemDrive') or 'C:').rstrip('\\/').upper()
        return self.disk_name(part).upper() == system

    def exe_name(self, name: str) -> str:
        return name if name.lower().endswith('.exe') else name + '.exe'

    def known_places(self, name: str) -> list[Path]:
        if name != 'nvidia-smi':
            return []
        windows = Path(self.env.get('SystemRoot') or r'C:\Windows')
        programs = Path(self.env.get('ProgramFiles') or r'C:\Program Files')
        return [windows / 'System32' / 'nvidia-smi.exe', programs / 'NVIDIA Corporation' / 'NVSMI' / 'nvidia-smi.exe']

    def gpus(self):
        program = self.find_program('nvidia-smi')
        if program is None:
            return Unavailable(NO_NVIDIA_SMI)
        try:
            result = self.runner([program, *NVIDIA_QUERY], timeout=5)
        except ProgramProblem:
            return Unavailable(GPU_NO_ANSWER)
        found = parse_nvidia_smi(result.out) if result.code == 0 else []
        return found or Unavailable(GPU_NO_ANSWER)
