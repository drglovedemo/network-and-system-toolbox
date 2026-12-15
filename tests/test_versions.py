"""The version written in the docs is the version in the code (core/__init__.py is the single source)."""
from __future__ import annotations

import re
from pathlib import Path

import core

ROOT = Path(__file__).resolve().parent.parent


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding='utf-8')


def test_the_newest_changelog_entry_is_this_version():
    heading = re.search(r'^## (v\.\d+\.\d+\.\d+)\b', _read('CHANGELOG.md'), re.MULTILINE)
    assert heading, 'CHANGELOG.md has no "## v.X.Y.Z" heading'
    assert heading.group(1) == core.VERSION_TEXT


def test_the_readme_version_line_is_this_version():
    mentioned = re.findall(r'Version \*\*(v\.\d+\.\d+\.\d+)\*\*', _read('README.md'))
    assert mentioned, 'README.md has no "Version **v.X.Y.Z**" line'
    assert set(mentioned) == {core.VERSION_TEXT}


def test_the_architecture_status_line_is_this_version():
    status = re.search(r'^\*\*Status \([^)]*\) — (v\.\d+\.\d+\.\d+)\b', _read('ARCHITECTURE.md'), re.MULTILINE)
    assert status, 'ARCHITECTURE.md has no "**Status (date) — v.X.Y.Z" line'
    assert status.group(1) == core.VERSION_TEXT
