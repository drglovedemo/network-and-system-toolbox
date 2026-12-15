"""A source install runs exactly what the packaged app ships: requirements.txt pins every package to one version, and
a package listed in both files has the same version in requirements-build.txt."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINE = re.compile(r'^([A-Za-z0-9_.-]+)\s*==\s*([^\s;#]+)')


def _requirements(name: str) -> dict[str, str]:
    found = {}
    for raw in (ROOT / name).read_text(encoding='utf-8').splitlines():
        line = raw.split('#', 1)[0].strip()
        if not line:
            continue
        match = LINE.match(line)
        assert match, f'{name}: "{line}" is not pinned with =='
        found[match.group(1).lower()] = match.group(2)
    return found


def test_every_source_requirement_is_pinned_like_the_build():
    source, build = _requirements('requirements.txt'), _requirements('requirements-build.txt')
    assert {'pyside6', 'psutil', 'dnspython', 'pytest', 'pytest-qt'} <= set(source)
    different = {name: (version, build[name]) for name, version in source.items()
                 if name in build and build[name] != version}
    assert not different, f'requirements.txt and requirements-build.txt disagree: {different}'
