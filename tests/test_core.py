"""Data paths, settings, plain error messages and the cancel switch."""
from __future__ import annotations

import errno
import json
from pathlib import Path

import pytest

from core import APP_NAME, VERSION_TEXT, __version__, errors, paths, settings
from core.cancel import CancelToken
from core.platform.mac import MacPlatform
from core.platform.windows import WindowsPlatform


def test_version_is_shown_with_a_dot_after_v():
    import re
    assert re.fullmatch(r'\d+\.\d+\.\d+', __version__)
    assert VERSION_TEXT == f'v.{__version__}'


def test_every_data_path_is_inside_the_data_folder(tmp_path):
    data = paths.data_dir()
    assert data == tmp_path / 'data'                        # the test override
    for path in (paths.settings_file(), paths.history_db(), paths.programs_dir()):
        assert path.parent == data
    assert paths.settings_file().name == 'settings.json'
    assert paths.history_db().name == 'history.db'


def test_data_folder_without_override_comes_from_the_platform(monkeypatch, tmp_path):
    from core import platform
    monkeypatch.delenv(paths.ENV_OVERRIDE)
    platform.use(WindowsPlatform(ps=object(), env={'APPDATA': str(tmp_path / 'Roaming')}))
    assert paths.data_dir() == tmp_path / 'Roaming' / APP_NAME
    platform.use(MacPlatform(ps=object(), env={}, home=tmp_path))
    assert paths.data_dir() == tmp_path / 'Library' / 'Application Support' / APP_NAME


def test_data_is_never_kept_in_the_code_folder():
    assert paths.code_dir() not in paths.data_dir().parents


def test_settings_are_saved_and_read_back():
    store = settings.current()
    store.set('setup_done', True)
    settings.reset()
    assert settings.current().get('setup_done') is True
    assert json.loads(paths.settings_file().read_text('utf-8'))['setup_done'] is True


def test_damaged_settings_are_kept_aside_and_defaults_used():
    paths.settings_file().write_text('{not json', 'utf-8')
    settings.reset()
    store = settings.current()
    assert store.get('setup_done') is False
    kind, kept, _detail = store.problem
    assert kind == 'damaged' and kept is not None and Path(kept).read_text('utf-8') == '{not json'


def test_plain_messages_for_errors():
    assert errors.explain(errors.HealthError('Plain words.')) == 'Plain words.'
    assert 'full' in errors.explain(OSError(errno.ENOSPC, 'No space'))
    unexpected = errors.explain(ValueError('boom'))
    assert 'keeps working' in unexpected and 'ValueError: boom' in unexpected


def test_cancel_switch_runs_attached_stops_and_raises():
    token = CancelToken()
    stopped = []
    token.attach(lambda: stopped.append(True))
    token.check()                                           # nothing yet
    token.cancel()
    assert stopped == [True] and token.cancelled
    with pytest.raises(errors.Cancelled):
        token.check()
