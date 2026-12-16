"""Every text the owner sees has a Spanish (Mexico) version with the same {fields}."""
from __future__ import annotations

import ast
import importlib
import string
from pathlib import Path

import pytest

from core import language

TEXT_MODULES = ['core.texts', 'app.texts', 'app.setup.texts', 'features.overview.texts', 'features.latency.texts',
                'features.dns.texts', 'features.speedtest.texts', 'core.checks.texts',
                'features.wizard.texts', 'core.updates.texts', 'features.traceroute.texts',
                'features.public_ip.texts', 'features.connections.texts',
                'features.lan_devices.texts', 'features.wifi.texts',
                'features.disk_health.texts', 'features.battery.texts', 'features.storage.texts',
                'features.startup_apps.texts', 'features.benchmark.texts', 'features.report.texts',
                'core.fixes.texts', 'core.alerts.texts', 'features.alerts.texts']


def _fields(text) -> set[str]:
    if isinstance(text, language.Plural):
        return set().union(*(_fields(form) for form in text.forms()))
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def _texts(value):
    if isinstance(value, dict):
        for key, entry in value.items():
            yield key, entry
    else:
        yield None, value


@pytest.mark.parametrize('name', TEXT_MODULES)
def test_every_text_has_a_spanish_version_with_the_same_fields(name):
    importlib.import_module(name)
    english = language.english(name)
    spanish = language.translation(name, language.SPANISH)
    assert spanish is not None, f'{name} has no Spanish module'
    for key, value in english.items():
        assert hasattr(spanish, key), f'{name}.{key} has no Spanish text'
        theirs = getattr(spanish, key)
        assert type(theirs) is type(value), f'{name}.{key}: Spanish is a {type(theirs).__name__}'
        if isinstance(value, dict):
            assert set(theirs) == set(value), f'{name}.{key}: different entries'
        for entry, text in _texts(value):
            other = theirs[entry] if entry is not None else theirs
            assert _fields(other) == _fields(text), f'{name}.{key} {entry or ""}: fields differ'


def test_every_texts_module_is_checked():
    for name in TEXT_MODULES:
        importlib.import_module(name)
    assert set(language.registered()) == set(TEXT_MODULES)


@pytest.mark.parametrize('name', TEXT_MODULES)
def test_no_text_is_assigned_twice_in_a_texts_file(name):
    """A second assignment of the same name silently replaces the first (a bad paste once hid a wizard verdict)."""
    root = Path(__file__).resolve().parent.parent
    base = root.joinpath(*name.split('.'))
    for path in (base.with_suffix('.py'), base.with_name(base.name + '_es_mx.py')):
        seen: dict[str, int] = {}
        for node in ast.parse(path.read_text(encoding='utf-8')).body:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
            for target in targets:
                if isinstance(target, ast.Name):
                    assert target.id not in seen, \
                        f'{path.name}: {target.id} is assigned on line {seen[target.id]} and again on line {node.lineno}'
                    seen[target.id] = node.lineno


def test_switching_language_changes_and_restores_texts():
    from features.overview import texts
    language.use(language.SPANISH)
    assert texts.TITLE == 'Resumen'
    language.use(language.ENGLISH)
    assert texts.TITLE == 'Overview'


def test_computer_language_choice():
    assert language.from_system(['es-MX', 'en-US']) == language.SPANISH
    assert language.from_system(['es_ES']) == language.SPANISH
    assert language.from_system(['de-DE', 'en-GB']) == language.ENGLISH
    assert language.from_system([]) == language.ENGLISH
