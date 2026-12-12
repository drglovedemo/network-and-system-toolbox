"""Helper programs the tools use, and whether this computer has them. No Qt; nothing slow (only looks for files).

Each ``Program`` says on which systems it is used and whether the setup window can install it into the app's own
programs folder (``core.paths.programs_dir``). M1 has one, nvidia-smi, which comes with the NVIDIA driver and is only
detected. Later milestones add installable ones (librespeed-cli in M3, smartctl in M8).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import paths, platform, texts


@dataclass(frozen=True)
class Program:
    id: str                         # the program's file name without .exe
    systems: tuple[str, ...]        # platform names it is used on: 'windows', 'mac'
    installable: bool               # False: it comes with something else (a driver) and is only detected
    optional: bool = True           # True: the app works without it (one part shows "Limited")


PROGRAMS = [
    Program('nvidia-smi', ('windows',), installable=False),
]


@dataclass(frozen=True)
class ProgramState:
    program: Program
    path: Path | None

    @property
    def found(self) -> bool:
        return self.path is not None

    @property
    def purpose(self) -> str:
        return texts.PROGRAM_PURPOSE[self.program.id]

    @property
    def where_from(self) -> str:
        return texts.PROGRAM_SOURCE[self.program.id]


def for_this_computer(system=None) -> list[Program]:
    name = (system or platform.current()).name
    return [p for p in PROGRAMS if name in p.systems]


def check(system=None) -> list[ProgramState]:
    """Every program used on this computer, with where it was found (or None)."""
    system = system or platform.current()
    return [ProgramState(p, system.find_program(p.id, [paths.programs_dir()])) for p in for_this_computer(system)]


def to_install(system=None) -> list[ProgramState]:
    """Programs that are missing and that the setup window could install (none in M1)."""
    return [s for s in check(system) if not s.found and s.program.installable]
