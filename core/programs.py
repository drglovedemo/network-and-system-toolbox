"""Helper programs the tools use, and whether this computer has them. No Qt; nothing slow (only looks for files).

Each ``Program`` says on which systems it is used and whether the setup window can install it into the app's own
programs folder (``core.paths.programs_dir``). nvidia-smi comes with the NVIDIA driver and is only detected;
librespeed-cli (M3) is installable. Later milestones add more (smartctl in M8). An installable program lists, per
system, exactly what to download: the address, its SHA-256 checksum and its size, all pinned to one version
(``core.install`` does the downloading).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import paths, platform, texts


@dataclass(frozen=True)
class Download:
    """One pinned file from the publisher: an archive that holds the program."""
    url: str                # https address on the publisher's GitHub release
    sha256: str             # checksum of the archive, from the publisher's own checksums.txt (checked after download)
    size: int               # bytes, to tell the owner how big it is
    member: str             # the program's file name inside the archive


@dataclass(frozen=True)
class Program:
    id: str                         # the program's file name without .exe
    systems: tuple[str, ...]        # platform names it is used on: 'windows', 'mac'
    installable: bool               # False: it comes with something else (a driver) and is only detected
    optional: bool = True           # True: the app works without it (one part shows "Limited")
    version: str = ''               # the pinned version of an installable program
    publisher: str = ''             # where it comes from, as text to show (github.com/owner/repo)
    downloads: dict = field(default_factory=dict, compare=False)     # platform name -> Download

    def download_for(self, system_name: str) -> Download | None:
        return self.downloads.get(system_name)


# librespeed-cli 1.0.15 (released 17 November 2026). The checksums are the ones in the release's own checksums.txt.
# The Mac file is for Apple Silicon; a Windows on ARM computer runs the normal 64-bit file.
_LIBRESPEED = 'https://github.com/librespeed/speedtest-cli/releases/download/v1.0.15/'
LIBRESPEED = Program(
    'librespeed-cli', ('windows', 'mac'), installable=True, version='1.0.15',
    publisher='github.com/librespeed/speedtest-cli',
    downloads={
        'windows': Download(_LIBRESPEED + 'librespeed-cli_1.0.15_windows_amd64.zip',
                            '198dfb0b5a01a2e7a0bf440de674889967434a72f61d79afb783b44da35cc157', 4112097,
                            'librespeed-cli.exe'),
        'mac': Download(_LIBRESPEED + 'librespeed-cli_1.0.15_darwin_arm64.tar.gz',
                        '485418766f0f6e3b617323c2025069cb34ed596eeca5ad8f57105880c6d031a1', 3755408,
                        'librespeed-cli'),
    })

# smartctl (smartmontools, Disk health M8) is only detected, never installed: smartmontools 7.5 ships no plain archive
# (Windows: an installer that needs admin rights; Mac: a .dmg with a system installer) and publishes no SHA-256. On a
# Mac, Homebrew's smartctl (``brew install smartmontools``) adds the health numbers macOS does not give. Not listed on
# Windows: there it needs admin rights for SATA drives, and NVMe drives' health log is read without it (core.platform).
SMARTCTL = Program('smartctl', ('mac',), installable=False)

PROGRAMS = [
    Program('nvidia-smi', ('windows',), installable=False),
    LIBRESPEED,
    SMARTCTL,
]


@dataclass(frozen=True)
class ProgramState:
    program: Program
    path: Path | None
    system_name: str = ''           # 'windows' / 'mac': which download applies

    @property
    def found(self) -> bool:
        return self.path is not None

    @property
    def purpose(self) -> str:
        return texts.PROGRAM_PURPOSE[self.program.id]

    @property
    def where_from(self) -> str:
        spec = self.program.download_for(self.system_name)
        return texts.PROGRAM_SOURCE[self.program.id].format(
            version=self.program.version, publisher=self.program.publisher,
            size=f'{spec.size / 1_000_000:.1f} MB' if spec else '')

    @property
    def download(self) -> Download | None:
        return self.program.download_for(self.system_name)

    @property
    def installable_here(self) -> bool:
        return not self.found and self.program.installable and self.download is not None


def for_this_computer(system=None) -> list[Program]:
    name = (system or platform.current()).name
    return [p for p in PROGRAMS if name in p.systems]


def check(system=None) -> list[ProgramState]:
    """Every program used on this computer, with where it was found (or None)."""
    system = system or platform.current()
    return [ProgramState(p, system.find_program(p.id, [paths.programs_dir()]), system.name)
            for p in for_this_computer(system)]


def to_install(system=None) -> list[ProgramState]:
    """Programs that are missing and that the setup window can install on this computer."""
    return [s for s in check(system) if s.installable_here]


def find(program_id: str, system=None) -> Path | None:
    """Where a helper program is on this computer (the app's own programs folder first), or None."""
    system = system or platform.current()
    return system.find_program(program_id, [paths.programs_dir()])
