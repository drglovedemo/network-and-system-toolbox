"""M9 Startup apps, the platform layer: the readers of startup files (``core.platform.startup``), the Windows registry /
Startup folder / scheduled task reading with a fake registry, fake folders and a fake ``schtasks``, the Mac launchd
reading with made-up property lists in a temporary folder (one damaged), and the psutil background list. Everything is
made up (Example Corp; documentation-style paths); nothing real is read."""
from __future__ import annotations

import os
import plistlib
import struct
import types

import pytest

from conftest import AccessDenied, NoSuchProcess
from core.errors import ProgramProblem
from core.platform import (NEEDS_ADMIN, NOT_SUPPORTED, START_ANY_SIGN_IN, START_BOOT, START_ONCE, START_SIGN_IN,
                           START_TASK_BOOT, START_TASK_SIGN_IN, STARTUP_FILE_DAMAGED, STARTUP_LOGIN_ITEMS, STARTUP_TASKS,
                           StartupItem, Unavailable, startup)
from core.platform.common import BasePlatform
from core.platform.mac import MacPlatform
from core.platform.process import Result
from core.platform.windows import (RUN_KEY, RUN_ONCE_KEY, STARTUP_APPROVED, STARTUP_FOLDER, WindowsPlatform)

OFF, ON = bytes([3]) + bytes(11), bytes([2]) + bytes(11)


# ----- the small readers -----

@pytest.mark.parametrize('command, program', [
    ('"C:\\Program Files\\Example\\updater.exe" --quiet', 'C:\\Program Files\\Example\\updater.exe'),
    ('C:\\Program Files\\Example\\updater.exe -minimized', 'C:\\Program Files\\Example\\updater.exe'),
    ('C:\\Example\\tool.exe', 'C:\\Example\\tool.exe'), ('"C:\\Example\\tool.exe', 'C:\\Example\\tool.exe'),
    ('rundll32 shell32.dll,Example', 'rundll32'), ('  ', '')])
def test_the_program_out_of_a_command_line(command, program):
    assert startup.command_program(command) == program


def test_environment_names_are_expanded_and_unknown_ones_stay():
    assert startup.expand('%ProgramFiles%\\Example\\a.exe', {'PROGRAMFILES': 'C:\\Program Files'}) == \
        'C:\\Program Files\\Example\\a.exe'
    assert startup.expand('%Nothing%\\a.exe', {}) == '%Nothing%\\a.exe'


@pytest.mark.parametrize('data, off', [(OFF, True), (ON, False), (bytes([6]) + bytes(11), False),
                                       (bytes([7]) + bytes(11), True), (b'', False), ('text', False), (None, False)])
def test_startup_approved_says_what_task_manager_recorded(data, off):
    assert startup.disabled_by_approval(data) is off


def lnk(target: str, wide: bool = False) -> bytes:
    """A minimal Windows shortcut file: header, link information with a local base path (ANSI, or Unicode too)."""
    path = target.encode('latin-1') + b'\x00'
    header = bytearray(0x4C)
    struct.pack_into('<I', header, 0, 0x4C)
    struct.pack_into('<I', header, 0x14, 0x02)                       # HasLinkInfo
    info_header = 0x24 if wide else 0x1C
    volume = struct.pack('<IIIII', 17, 3, 0, 0, 0) + b'\x00'          # a tiny volume record
    base_at = info_header + len(volume)
    wide_bytes = target.encode('utf-16-le') + b'\x00\x00'
    suffix_at = base_at + len(path)
    wide_base_at = suffix_at + 1
    body = volume + path + b'\x00' + (wide_bytes + b'\x00\x00' if wide else b'')
    size = info_header + len(body)
    info = struct.pack('<IIIIIII', size, info_header, 1, info_header, base_at, 0, suffix_at)
    if wide:
        info += struct.pack('<II', wide_base_at, wide_base_at + len(wide_bytes))
    return bytes(header) + info + body


@pytest.mark.parametrize('wide', [False, True])
def test_a_shortcut_target_is_read_from_its_bytes(wide):
    assert startup.shortcut_target(lnk('C:\\Program Files\\Example\\notes.exe', wide)) == \
        'C:\\Program Files\\Example\\notes.exe'


@pytest.mark.parametrize('data', [b'', b'garbage' * 20, bytes(0x4C), lnk('C:\\x.exe')[:60]])
def test_a_shortcut_that_cannot_be_read_gives_nothing(data):
    assert startup.shortcut_target(data) == ''


TASK = '''<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><URI>{uri}</URI></RegistrationInfo>
  <Triggers>{triggers}</Triggers>
  <Settings>{settings}</Settings>
  <Actions Context="Author">{actions}</Actions>
</Task>
'''
LOGON = '<LogonTrigger><Enabled>true</Enabled></LogonTrigger>'
EXEC = '<Exec><Command>"C:\\Program Files\\Example\\sync.exe"</Command><Arguments>--background</Arguments></Exec>'
SCHTASKS = (TASK.format(uri='\\Example\\Example Sync', triggers=LOGON, settings='', actions=EXEC)
            + TASK.format(uri='\\Microsoft\\Windows\\Example\\Own Task', triggers=LOGON, settings='', actions=EXEC)
            + TASK.format(uri='\\Example\\Nightly', triggers='<TimeTrigger><Enabled>true</Enabled></TimeTrigger>',
                          settings='', actions=EXEC)
            + TASK.format(uri='\\Example\\Example Boot Job', triggers='<BootTrigger/>',
                          settings='<Enabled>false</Enabled>', actions=EXEC)
            + '<?xml this is not a task')


def test_scheduled_tasks_with_a_sign_in_or_start_up_trigger():
    found = startup.tasks_from_xml(SCHTASKS)
    assert found == [
        StartupItem('Example Sync', 'C:\\Program Files\\Example\\sync.exe', START_TASK_SIGN_IN, True, '',
                    '"C:\\Program Files\\Example\\sync.exe" --background'),
        StartupItem('Example Boot Job', 'C:\\Program Files\\Example\\sync.exe', START_TASK_BOOT, False, '',
                    '"C:\\Program Files\\Example\\sync.exe" --background')]


def test_one_xml_document_with_all_the_tasks_is_read_too():
    one = '<Tasks>' + SCHTASKS.split('<?xml version="1.0" encoding="UTF-16"?>')[1].strip() + '</Tasks>'
    assert [t.name for t in startup.tasks_from_xml(one)] == ['Example Sync']


# ----- Windows -----

class FakeRegistry:
    """read(hive, path, view) from a dict; a value that is an exception is raised (a missing or refused key)."""

    def __init__(self, keys=None):
        self.keys = keys or {}
        self.asked = []

    def read(self, hive, path, view=0):
        self.asked.append((hive, path, view))
        found = self.keys.get((hive, path, view), FileNotFoundError())
        if isinstance(found, Exception):
            raise found
        return found


def approved(name):
    return STARTUP_APPROVED + name


def registry():
    return FakeRegistry({
        ('HKCU', RUN_KEY, 0): [('Example Updater', '"C:\\Program Files\\Example\\updater.exe" --quiet'),
                               ('Example Chat', '%ProgramFiles%\\Example\\chat.exe'), ('Binary', b'\x00'), ('Empty', ' ')],
        ('HKCU', RUN_ONCE_KEY, 0): [('Example Setup', 'C:\\Example\\setup.exe /finish')],
        ('HKLM', RUN_KEY, 64): [('Example Sync', 'C:\\Program Files\\Example\\sync.exe')],
        ('HKLM', RUN_KEY, 32): [('Example Legacy', 'C:\\Program Files (x86)\\Example\\legacy.exe /start')],
        ('HKCU', approved('Run'), 0): [('Example Chat', OFF), ('Example Updater', ON)],
        ('HKLM', approved('Run32'), 64): [('Example Legacy', OFF)],
        ('HKCU', approved('StartupFolder'), 0): [('Example Notes.lnk', OFF)]})


def windows(tmp_path, fake_ps, *, registry=None, schtasks=SCHTASKS, services=None, publishers=None):
    appdata, programdata = tmp_path / 'Roaming', tmp_path / 'ProgramData'
    for base, files in ((appdata, {'Example Notes.lnk': lnk('C:\\Program Files\\Example\\notes.exe'),
                                   'Example Plain.bat': b'', 'desktop.ini': b''}),
                        (programdata, {'Example Shared.lnk': b'not a shortcut'})):
        folder = base / STARTUP_FOLDER
        folder.mkdir(parents=True)
        for name, data in files.items():
            (folder / name).write_bytes(data)

    def runner(args, timeout=10):
        assert args[:2] == ['schtasks', '/query']
        if isinstance(schtasks, Exception):
            raise schtasks
        return Result(0, schtasks, '')

    fake_ps.win_service_iter = lambda: iter(services or [])
    system = WindowsPlatform(ps=fake_ps, runner=runner, which=lambda n: None,
                             env={'APPDATA': str(appdata), 'ProgramData': str(programdata),
                                  'ProgramFiles': 'C:\\Program Files'})
    system.registry = registry or globals()['registry']()
    system.publisher_reader = lambda path: (publishers or {}).get(path, '')
    return system


def service(kind):
    return types.SimpleNamespace(start_type=lambda: kind)


def by_name(found):
    return {item.name: item for item in found.items}


def test_windows_lists_registry_folders_and_tasks_with_their_state(tmp_path, fake_ps):
    found = windows(tmp_path, fake_ps, publishers={'C:\\Program Files\\Example\\updater.exe': 'Example Corp'}) \
        .startup_items()
    items = by_name(found)
    assert set(items) == {'Example Updater', 'Example Chat', 'Example Setup', 'Example Sync', 'Example Legacy',
                          'Example Notes', 'Example Plain', 'Example Shared', 'Example Boot Job'}
    updater = items['Example Updater']
    assert (updater.program, updater.kind, updater.enabled, updater.publisher) == \
        ('C:\\Program Files\\Example\\updater.exe', START_SIGN_IN, True, 'Example Corp')
    assert updater.command == '"C:\\Program Files\\Example\\updater.exe" --quiet'
    chat = items['Example Chat']
    assert chat.program == 'C:\\Program Files\\Example\\chat.exe' and chat.enabled is False      # %ProgramFiles% expanded
    assert items['Example Setup'].kind == START_ONCE and items['Example Setup'].enabled is True
    assert sorted(i.kind for i in found.items if i.name == 'Example Sync') == [START_ANY_SIGN_IN, START_TASK_SIGN_IN]
    assert items['Example Legacy'].enabled is False                                    # off in Run32 (the 32-bit view)
    assert items['Example Notes'].program == 'C:\\Program Files\\Example\\notes.exe' and items['Example Notes'].enabled is False
    assert items['Example Plain'].enabled is True
    assert items['Example Shared'].kind == START_ANY_SIGN_IN and items['Example Shared'].program.endswith('Example Shared.lnk')
    assert 'desktop' not in ' '.join(items)
    assert items['Example Boot Job'].kind == START_TASK_BOOT and items['Example Boot Job'].enabled is False
    assert found.hidden == () and found.services == 0


def test_both_registry_views_and_both_hives_are_read(tmp_path, fake_ps):
    system = windows(tmp_path, fake_ps)
    system.startup_items()
    asked = set(system.registry.asked)
    assert {('HKCU', RUN_KEY, 0), ('HKLM', RUN_KEY, 64), ('HKLM', RUN_KEY, 32), ('HKLM', RUN_ONCE_KEY, 64),
            ('HKLM', RUN_ONCE_KEY, 32), ('HKCU', RUN_ONCE_KEY, 0)} <= asked


def test_a_refused_key_is_limited_not_a_crash(tmp_path, fake_ps):
    keys = registry().keys
    keys[('HKLM', RUN_KEY, 64)] = PermissionError(5, 'denied')
    found = windows(tmp_path, fake_ps, registry=FakeRegistry(keys)).startup_items()
    assert Unavailable(NEEDS_ADMIN) in found.hidden and len(found.hidden) == 1
    assert 'Example Updater' in by_name(found) and 'Example Sync' in by_name(found)      # the task still lists it


def test_unreadable_scheduled_tasks_are_limited(tmp_path, fake_ps):
    for broken in (ProgramProblem('too slow'), ):
        found = windows(tmp_path, fake_ps, schtasks=broken).startup_items()
        assert found.hidden == (Unavailable(STARTUP_TASKS),)
        assert 'Example Updater' in by_name(found)


def test_automatic_services_are_counted(tmp_path, fake_ps):
    found = windows(tmp_path, fake_ps, services=[service('automatic'), service('manual'), service('automatic'),
                                                 service('disabled')]).startup_items()
    assert found.services == 2


def test_a_service_that_refuses_is_skipped_not_fatal(tmp_path, fake_ps):
    def refuses():
        raise AccessDenied()
    system = windows(tmp_path, fake_ps, services=[service('automatic'), types.SimpleNamespace(start_type=refuses)])
    assert system.startup_items().services == 1


def test_a_service_removed_while_it_is_read_is_skipped_not_fatal(tmp_path, fake_ps):
    def gone():
        raise NoSuchProcess()
    system = windows(tmp_path, fake_ps, services=[service('automatic'), types.SimpleNamespace(start_type=gone)])
    assert system.startup_items().services == 1


def test_services_that_cannot_be_listed_are_none(tmp_path, fake_ps):
    system = windows(tmp_path, fake_ps)
    system.ps.win_service_iter = lambda: (_ for _ in ()).throw(AccessDenied())
    assert system.startup_items().services is None


# ----- Mac -----

def plist(folder, name, data):
    (folder / f'{name}.plist').write_bytes(plistlib.dumps(data) if isinstance(data, dict) else data)


def mac(tmp_path, answers=None):
    agents, shared, daemons = tmp_path / 'UserAgents', tmp_path / 'Agents', tmp_path / 'Daemons'
    for folder in (agents, shared, daemons):
        folder.mkdir()
    plist(agents, 'a', {'Label': 'com.example.updater', 'ProgramArguments': ['/Applications/Example.app/updater', '-q'],
                        'RunAtLoad': True})
    plist(agents, 'b', {'Label': 'com.example.helper', 'Program': '/Applications/Example.app/helper', 'KeepAlive': True,
                        'Disabled': False})
    plist(agents, 'c', {'Label': 'com.example.ondemand', 'Program': '/x/y'})                    # not at load: not listed
    plist(agents, 'd', b'<<< not a property list')
    plist(shared, 'e', {'Label': 'com.example.chat', 'Program': '/Applications/Chat.app/chat', 'RunAtLoad': True,
                        'Disabled': True})
    plist(shared, 'f', {'Label': 'com.example.synced', 'Program': '/Applications/Sync.app/sync', 'RunAtLoad': True})
    plist(daemons, 'g', {'RunAtLoad': True, 'ProgramArguments': ['/usr/local/bin/example-daemon']})
    (daemons / 'readme.txt').write_text('ignored')

    def runner(args, timeout=10):
        domain = args[2]
        text = (answers or {}).get(domain)
        if isinstance(text, Exception):
            raise text
        return Result(0 if text is not None else 1, text or '', '')

    system = MacPlatform(ps=object(), runner=runner, which=lambda name: '/bin/' + name, home=tmp_path)
    system.launchd_folders = [(agents, START_SIGN_IN), (shared, START_ANY_SIGN_IN), (daemons, START_BOOT),
                              (tmp_path / 'Missing', START_BOOT)]
    return system


GUI = f'gui/{getattr(os, "getuid", lambda: 0)()}'      # the person's own launchd domain, as mac.py asks it
DISABLED = '\t"com.example.synced" => disabled\n\t"com.example.updater" => enabled\n\t"com.apple.other" => disabled\n'


def test_mac_reads_launchd_property_lists(tmp_path):
    found = mac(tmp_path).startup_items()
    items = by_name(found)
    assert set(items) == {'com.example.updater', 'com.example.helper', 'com.example.chat', 'com.example.synced', 'g'}
    updater = items['com.example.updater']
    assert (updater.program, updater.kind, updater.enabled) == ('/Applications/Example.app/updater', START_SIGN_IN, True)
    assert updater.command == '/Applications/Example.app/updater -q'
    assert items['com.example.helper'].program == '/Applications/Example.app/helper'          # KeepAlive counts
    assert (items['com.example.chat'].kind, items['com.example.chat'].enabled) == (START_ANY_SIGN_IN, False)   # Disabled
    assert items['g'].kind == START_BOOT and items['g'].program == '/usr/local/bin/example-daemon'


def test_mac_says_what_it_could_not_read_without_crashing(tmp_path):
    found = mac(tmp_path).startup_items()
    assert {h.reason for h in found.hidden} == {STARTUP_LOGIN_ITEMS, STARTUP_FILE_DAMAGED}


def test_mac_takes_what_the_system_recorded_over_the_plist(tmp_path):
    items = by_name(mac(tmp_path, {'system': DISABLED, GUI: '\t"com.example.chat" => enabled\n'}).startup_items())
    assert items['com.example.synced'].enabled is False                  # turned off in System Settings
    assert items['com.example.chat'].enabled is True                     # turned on again by the person
    assert items['com.example.updater'].enabled is True


def test_mac_without_launchctl_answers_still_lists_the_files(tmp_path):
    system = mac(tmp_path, {'system': ProgramProblem('no'), GUI: ProgramProblem('no')})
    assert len(system.startup_items().items) == 5


def test_a_refused_folder_is_limited(tmp_path, monkeypatch):
    system = mac(tmp_path)
    folder = tmp_path / 'Agents'
    original = type(folder).iterdir

    def iterdir(path):
        if path == folder:
            raise PermissionError(1, 'not allowed')
        return original(path)

    monkeypatch.setattr(type(folder), 'iterdir', iterdir)
    assert NEEDS_ADMIN in {h.reason for h in system.startup_items().hidden}


def test_launchctl_lines_in_both_formats():
    assert startup.disabled_labels('\t"a.b" => disabled\n\t"c.d" => enabled\n"e" => true\n"f" => false\nnoise') == \
        {'a.b': True, 'c.d': False, 'e': True, 'f': False}


def test_other_computers_do_not_say():
    assert BasePlatform(ps=object()).startup_items() == Unavailable(NOT_SUPPORTED)


# ----- the background programs -----

class Running:
    def __init__(self, pid, name, rss=100, cpu=0.0, memory=None, usage=None):
        self.pid, self.info = pid, {'name': name}
        self._rss, self._cpu, self._memory, self._usage = rss, cpu, memory, usage

    def cpu_percent(self, interval=None):
        if isinstance(self._usage, Exception):
            raise self._usage
        return self._cpu

    def memory_info(self):
        if isinstance(self._memory, Exception):
            raise self._memory
        return types.SimpleNamespace(rss=self._rss)


def test_background_programs_show_cpu_share_and_memory(fake_ps):
    fake_ps.logical = 4
    fake_ps.programs = [Running(1, 'a.exe', rss=2000, cpu=40.0), Running(2, 'b.exe', rss=500, cpu=0.0)]
    found = BasePlatform(ps=fake_ps).background_programs(wait=0)
    assert [(p.name, p.memory, p.cpu) for p in found.items] == [('a.exe', 2000, 10.0), ('b.exe', 500, 0.0)]
    assert found.hidden is None


def test_background_programs_that_refuse_or_end_are_counted_or_left_out(fake_ps):
    fake_ps.programs = [Running(1, 'a.exe'), Running(2, 'system', memory=AccessDenied()),
                        Running(3, 'gone.exe', memory=NoSuchProcess()), Running(4, 'locked', usage=AccessDenied())]
    found = BasePlatform(ps=fake_ps).background_programs(wait=0)
    assert [p.name for p in found.items] == ['a.exe', 'system', 'locked']
    assert (found.items[1].memory, found.items[2].cpu) == (None, None)
    assert found.hidden == Unavailable(NEEDS_ADMIN)


def test_a_computer_that_will_not_list_programs(fake_ps):
    fake_ps.process_iter = lambda attrs=None: (_ for _ in ()).throw(OSError('no'))
    assert BasePlatform(ps=fake_ps).background_programs(wait=0) == Unavailable(NOT_SUPPORTED)
