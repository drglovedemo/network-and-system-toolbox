"""M9 Storage: asking the file manager to show an item (Explorer ``/select,``, Finder ``open -R``). The real file manager
is never started: the platform's ``detached`` starter is replaced by a fake that only records the command."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from core.platform import NOT_FOUND, NOT_SUPPORTED, Unavailable
from core.platform.common import BasePlatform
from core.platform.mac import MacPlatform
from core.platform.windows import WindowsPlatform


class Starter:
    def __init__(self, error=None):
        self.commands, self.error = [], error

    def __call__(self, command):
        if self.error:
            raise self.error
        self.commands.append(command)


def with_starter(platform, **kwargs):
    platform.detached = Starter(**kwargs)
    return platform


def windows(**kwargs):
    return WindowsPlatform(iphelper=object(), wlan=object(), env={'SystemRoot': 'X:\\none'}, which=lambda name: None,
                           ps=object(), **kwargs)


@pytest.fixture
def item(tmp_path):
    path = tmp_path / 'some folder' / 'file, with comma.txt'
    path.parent.mkdir()
    path.write_text('x')
    return str(path)


def test_windows_asks_explorer_to_select_the_item(item):
    pc = with_starter(windows())
    assert pc.reveal(item) is None
    program, select, target = pc.detached.commands[0]
    assert program == 'explorer' and select == '/select,' and target == str(Path(item))          # no explorer.exe in X:\none


def test_windows_uses_the_explorer_in_the_system_folder_when_there_is_one(item, tmp_path):
    (tmp_path / 'explorer.exe').write_text('')
    pc = with_starter(WindowsPlatform(iphelper=object(), wlan=object(), env={'SystemRoot': str(tmp_path)}, ps=object()))
    assert pc.reveal(item) is None
    assert pc.detached.commands[0][0] == str(tmp_path / 'explorer.exe')


def test_mac_asks_finder_to_reveal_the_item(item):
    pc = with_starter(MacPlatform(ps=object(), which=lambda name: None))
    assert pc.reveal(item) is None
    program, flag, target = pc.detached.commands[0]
    assert Path(program).name == 'open' and flag == '-R' and target == item


def test_a_missing_or_relative_path_is_refused_and_nothing_starts(item, tmp_path):
    pc = with_starter(windows())
    assert pc.reveal(str(tmp_path / 'gone.txt')) == Unavailable(NOT_FOUND)
    assert pc.reveal('relative\\path.txt') == Unavailable(NOT_FOUND)
    assert pc.reveal('') == Unavailable(NOT_FOUND)
    assert pc.detached.commands == []


def test_a_file_manager_that_will_not_start_is_a_plain_unavailable(item):
    pc = with_starter(windows(), error=OSError('no explorer'))
    assert pc.reveal(item) == Unavailable(NOT_SUPPORTED)


def test_a_computer_without_a_file_manager_command_says_so(item):
    pc = with_starter(BasePlatform(ps=object()))
    assert pc.reveal(item) == Unavailable(NOT_SUPPORTED) and pc.detached.commands == []


def test_the_real_starter_leaves_the_program_alone_without_a_shell_or_window(monkeypatch):
    """``start_detached`` itself, with Popen replaced: no shell, output thrown away, nobody waits."""
    from core.platform import common
    calls = []

    class Child:
        def wait(self):
            return 0

    def popen(args, **kwargs):
        calls.append((args, kwargs))
        return Child()
    monkeypatch.setattr(common.subprocess, 'Popen', popen)
    common.start_detached(['fm', Path('x')])
    args, kwargs = calls[0]
    assert args == ['fm', str(Path('x'))] and 'shell' not in kwargs
    assert kwargs['stdout'] is common.subprocess.DEVNULL and kwargs['stdin'] is common.subprocess.DEVNULL
    assert ('creationflags' in kwargs) == (os.name == 'nt')
