"""M9 Startup apps: the readers of startup files, without any system call (so tests give them saved-style text and files).

- ``command_program`` / ``expand``: the program out of a registry "Run" command line.
- ``disabled_by_approval``: a StartupApproved value (what Task Manager records as turned off).
- ``shortcut_target``: where a Windows ``.lnk`` file points, read from its bytes (no library).
- ``tasks_from_xml``: scheduled tasks with a sign-in or start-up trigger, from ``schtasks /query /xml`` (the XML does not
  change with the language Windows speaks).
- ``plist_item`` / ``disabled_labels``: a Mac launchd property list and ``launchctl print-disabled``.
No Qt. Nothing here changes anything.
"""
from __future__ import annotations

import os
import plistlib
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

from . import START_TASK_BOOT, START_TASK_SIGN_IN, StartupItem

_PROGRAM = re.compile(r'(.+?\.(?:exe|com|bat|cmd|lnk|msc|cpl|scr))(?=\s|$)', re.IGNORECASE)
_PERCENT = re.compile(r'%([^%]+)%')


def command_program(command: str) -> str:
    """The program of a command line: ``"C:\\Program Files\\Example\\updater.exe" --quiet`` → the path in quotes; an
    unquoted line → up to the first ``.exe`` (or similar); else its first word."""
    text = command.strip()
    if text.startswith('"'):
        end = text.find('"', 1)
        return text[1:end] if end > 0 else text[1:]
    found = _PROGRAM.match(text)
    if found:
        return found.group(1)
    return text.split(' ', 1)[0]


def expand(text: str, env) -> str:
    """``%ProgramFiles%\\Example`` with the environment's own values (an unknown name stays as written)."""
    lowered = {key.lower(): value for key, value in env.items()}
    return _PERCENT.sub(lambda m: lowered.get(m.group(1).lower(), m.group(0)), text)


def disabled_by_approval(data) -> bool:
    """A StartupApproved value is 12 bytes; the first says what Task Manager recorded: an even number (02, 06) =
    turned on, an odd one (03, 07) = turned off. Anything that is not bytes says nothing."""
    return isinstance(data, (bytes, bytearray)) and len(data) > 0 and bool(data[0] & 1)


# ----- Windows shortcuts -----

def shortcut_target(data: bytes) -> str:
    """The local path a ``.lnk`` file points to, or '' when it cannot be read. Only the header, the optional item list
    and the "local base path" of the link information are looked at."""
    try:
        if len(data) < 0x4C or struct.unpack_from('<I', data, 0)[0] != 0x4C:
            return ''
        flags = struct.unpack_from('<I', data, 0x14)[0]
        position = 0x4C
        if flags & 0x01:                                    # a list of items comes first
            position += 2 + struct.unpack_from('<H', data, position)[0]
        if not flags & 0x02:                                # no link information
            return ''
        size, header, info_flags = struct.unpack_from('<III', data, position)
        if not info_flags & 0x01 or size > len(data) - position:
            return ''
        base_at = struct.unpack_from('<I', data, position + 16)[0]
        suffix_at = struct.unpack_from('<I', data, position + 24)[0]
        unicode_form = header >= 0x24
        if unicode_form:
            base_at = struct.unpack_from('<I', data, position + 28)[0] or base_at
            suffix_at = struct.unpack_from('<I', data, position + 32)[0] or suffix_at

        def text(offset: int, wide: bool) -> str:
            start = position + offset
            if wide:
                end = start
                while data[end:end + 2] != b'\x00\x00' and end < len(data) - 1:
                    end += 2
                return data[start:end].decode('utf-16-le', 'replace')
            end = data.index(b'\x00', start)
            return data[start:end].decode('mbcs' if os.name == 'nt' else 'latin-1', 'replace')

        wide = unicode_form and struct.unpack_from('<I', data, position + 28)[0] != 0
        base = text(base_at, wide)
        suffix = text(suffix_at, wide) if suffix_at else ''
        return base + suffix
    except (struct.error, ValueError, IndexError):
        return ''


# ----- Windows scheduled tasks -----

def _name(tag: str) -> str:
    return tag.rsplit('}', 1)[-1]


def _child(parent, name: str):
    for child in parent:
        if _name(child.tag) == name:
            return child
    return None


def _text(parent, *path: str) -> str:
    node = parent
    for step in path:
        node = _child(node, step) if node is not None else None
    return (node.text or '').strip() if node is not None and node.text else ''


def tasks_from_xml(text: str, ignore_prefix: str = '\\Microsoft\\Windows\\') -> list[StartupItem]:
    """The scheduled tasks with a sign-in (or start-up) trigger, from ``schtasks /query /xml`` output (one XML document
    per task, or one with all tasks). Windows' own tasks (their name starts with ``ignore_prefix``) are left out.
    A task or a document that cannot be read is skipped."""
    items = []
    for chunk in re.split(r'(?=<\?xml)', text):
        chunk = chunk.strip()
        if not chunk:
            continue
        try:
            root = ET.fromstring(chunk)
        except ET.ParseError:
            continue
        tasks = [root] if _name(root.tag) == 'Task' else [node for node in root.iter() if _name(node.tag) == 'Task']
        for task in tasks:
            item = _task_item(task, ignore_prefix)
            if item:
                items.append(item)
    return items


def _task_item(task, ignore_prefix: str):
    triggers = _child(task, 'Triggers')
    if triggers is None:
        return None
    kinds, on = set(), False
    for trigger in triggers:
        kind = {'LogonTrigger': START_TASK_SIGN_IN, 'BootTrigger': START_TASK_BOOT}.get(_name(trigger.tag))
        if kind:
            kinds.add(kind)
            on = on or _text(trigger, 'Enabled').lower() != 'false'
    if not kinds:
        return None
    uri = _text(task, 'RegistrationInfo', 'URI')
    if ignore_prefix and uri.lower().startswith(ignore_prefix.lower()):
        return None
    enabled = on and _text(task, 'Settings', 'Enabled').lower() != 'false'
    command, arguments = '', ''
    actions = _child(task, 'Actions')
    if actions is not None:
        for action in actions:
            if _name(action.tag) == 'Exec':
                command, arguments = _text(action, 'Command'), _text(action, 'Arguments')
                break
    name = uri.rsplit('\\', 1)[-1] or Path(command).stem or '?'
    kind = START_TASK_SIGN_IN if START_TASK_SIGN_IN in kinds else START_TASK_BOOT
    program = command_program(command) if command else ''
    return StartupItem(name, program, kind, enabled, '', f'{command} {arguments}'.strip() if arguments else '')


# ----- Mac launchd -----

def plist_item(path: Path, kind: str, overrides=None):
    """A StartupItem from one launchd property list, None when the job does not start by itself (no ``RunAtLoad`` and no
    ``KeepAlive``). Raises ValueError for a file that cannot be understood. ``overrides`` maps a label to True when the
    system records it as turned off (``launchctl print-disabled``), False when turned on."""
    raw = Path(path).read_bytes()                           # OSError (a refused read) goes to the caller
    try:
        data = plistlib.loads(raw)
    except Exception as error:                              # plistlib raises several kinds for damaged files
        raise ValueError(str(error)) from error
    if not isinstance(data, dict):
        raise ValueError('not a property list of settings')
    if not data.get('RunAtLoad') and not data.get('KeepAlive'):
        return None
    label = str(data.get('Label') or Path(path).stem)
    arguments = data.get('ProgramArguments')
    command = str(data.get('Program') or (arguments[0] if isinstance(arguments, list) and arguments else ''))
    full = ' '.join(str(a) for a in arguments) if isinstance(arguments, list) else ''
    disabled = bool(data.get('Disabled'))
    if overrides and label in overrides:
        disabled = overrides[label]
    return StartupItem(label, command, kind, not disabled, '', full if full != command else '')


_PRINT_DISABLED = re.compile(r'"([^"]+)"\s*=>\s*(\w+)')


def disabled_labels(text: str) -> dict[str, bool]:
    """``launchctl print-disabled`` lines (``"com.example.updater" => disabled``; older systems say true / false) as
    label → turned off."""
    found = {}
    for label, value in _PRINT_DISABLED.findall(text):
        if value.lower() in ('disabled', 'true'):
            found[label] = True
        elif value.lower() in ('enabled', 'false'):
            found[label] = False
    return found
