"""Plain words for the safe fixes: the preview (network, now, after), the notes (undo, admin prompt, warnings), the
outcome and the Recent fixes list. Reads ``texts`` at call time, so the language in use is always the one shown. No
Qt.
"""
from __future__ import annotations

from datetime import datetime

from ..platform import Unavailable
from ..platform.netconfig import usable_server
from ..verdict import Status
from . import engine, journal, texts


def _join(servers) -> str:
    return ', '.join(servers)


def resolver_name(setting) -> str:
    for resolver in engine.RESOLVERS.values():
        if setting.ipv4 == resolver.ipv4 and setting.ipv6 in (resolver.ipv6, (), None):
            return resolver.name
    return ''


def setting_text(setting) -> str:
    """'Automatic (from your router)', 'Cloudflare: 1.1.1.1, 1.0.0.1', or one line per family."""
    if setting is None:
        return '–'
    if setting.automatic:
        return texts.AUTOMATIC_FROM.format(servers=_join(setting.from_router)) if setting.from_router \
            else texts.AUTOMATIC
    name = resolver_name(setting)
    lines = []
    if setting.ipv4:
        lines.append(texts.NAMED_SERVERS.format(name=name, servers=_join(setting.ipv4)) if name else _join(setting.ipv4))
    elif setting.ipv4 is None:
        lines.append(texts.FAMILY_AUTOMATIC.format(family='IPv4'))
    if setting.ipv6 and not name:
        lines.append(texts.FAMILY_SERVERS.format(family='IPv6', servers=_join(setting.ipv6)))
    elif setting.ipv6 is None:
        lines.append(texts.FAMILY_AUTOMATIC.format(family='IPv6'))
    return '\n'.join(lines) or '–'


def short_setting(setting) -> str:
    """For the Recent fixes list: the service's name, else the first servers."""
    if setting is None:
        return '–'
    if setting.automatic:
        return texts.AUTOMATIC
    return resolver_name(setting) or _join(setting.servers()[:2])


def stamp(time_text: str) -> str:
    try:
        return f'{datetime.fromisoformat(time_text):%Y-%m-%d %H:%M}'
    except ValueError:
        return time_text


# ----- the dialog -----

def key_of(plan) -> str:
    """'undo' for an undo, else the fix's kind (keys of TITLE, WHAT, CONFIRM, UNDO_NOTE)."""
    return 'undo' if plan.undo_of else plan.kind


def what(plan) -> str:
    return texts.WHAT['undo'].format(when=stamp(plan.undo_time)) if plan.undo_of else texts.WHAT[plan.kind]


def preview(plan) -> list[tuple[str, str]]:
    """(label, value) rows: what exactly changes, the current value and the new one."""
    if plan.kind == engine.FLUSH_DNS:
        return [(texts.ROW_CHANGES, texts.FLUSH_CHANGES), (texts.ROW_SETTINGS, texts.NO_SETTING_CHANGES)]
    rows = [(texts.ROW_NETWORK, plan.target.name or plan.target.device)]
    if plan.kind == engine.RENEW_IP:
        return rows + [(texts.ROW_CHANGES, texts.RENEW_CHANGES), (texts.ROW_SETTINGS, texts.NO_SETTING_CHANGES)]
    return rows + [(texts.ROW_NOW, setting_text(plan.before)), (texts.ROW_AFTER, setting_text(plan.after))]


def notes(plan) -> list[tuple[str, str]]:
    """(kind, sentence): 'warning' (changed since the fix, or nothing would change), 'undo', 'admin'."""
    found = []
    if plan.changed_since:
        found.append(('warning', texts.CHANGED_SINCE.format(now=setting_text(plan.before).replace('\n', '; '))))
    if plan.undo_of and plan.after is not None:                 # the journal is a file: say what it would put back
        odd = [s for s in plan.after.servers() if not _usable(s)]
        if odd:
            found.append(('warning', texts.UNUSUAL.format(servers=_join(odd))))
    if plan.unchanged:
        found.append(('warning', texts.ALREADY))
    found.append(('undo', texts.UNDO_NOTE[key_of(plan)]))
    found.append(('admin', texts.ADMIN_NOTE.get(plan.admin, texts.ADMIN_NOTE['none'])))
    return found


def _usable(server: str) -> bool:
    try:
        usable_server(server)
        return True
    except ValueError:
        return False


def reason(code: str) -> str:
    return texts.REASONS.get(code, texts.REASONS['not_supported'])


def unavailable(problem: Unavailable) -> tuple[Status, str, str]:
    """A fix that can't even be prepared (no network, VPN, address set by hand…)."""
    status = Status.GOOD if problem.reason == engine.NOTHING_TO_UNDO else Status.LIMITED
    headline, detail = texts.RESULT_HEAD['unavailable'], texts.RESULT_DETAIL['unavailable']
    if problem.reason == engine.NOTHING_TO_UNDO:
        headline = texts.STATUS['undone'] + '.'
    return status, headline, detail.format(reason=reason(problem.reason))


_OUTCOME_STATUS = {engine.DONE: Status.GOOD, engine.NOTHING: Status.GOOD, engine.DECLINED: Status.LIMITED,
                   engine.STALE: Status.WARNING, engine.GONE: Status.WARNING, engine.FAILED: Status.CRITICAL,
                   engine.ROLLED_BACK: Status.WARNING, engine.NOT_RESTORED: Status.CRITICAL,
                   engine.NO_ADDRESS: Status.WARNING, engine.BUSY: Status.LIMITED,
                   engine.UNKNOWN: Status.WARNING}


def outcome(result: engine.Outcome) -> tuple[Status, str, str]:
    """(status, headline, detail) for what ``apply`` did."""
    key = result.kind if result.result == engine.DONE else result.result
    headline, detail = texts.RESULT_HEAD[key], texts.RESULT_DETAIL[key]
    now = setting_text(result.now).replace('\n', '; ')
    return _OUTCOME_STATUS[result.result], headline, detail.format(now=now, reason=reason(result.reason))


# ----- the Recent fixes list -----

_ENTRY_STATUS = {journal.DONE: Status.GOOD, journal.UNDONE: Status.LIMITED, journal.FAILED: Status.WARNING,
                 journal.ROLLED_BACK: Status.WARNING, journal.NOT_RESTORED: Status.CRITICAL,
                 journal.INTERRUPTED: Status.WARNING, journal.NO_ADDRESS: Status.WARNING,
                 journal.STARTED: Status.LIMITED}


def entry_line(entry) -> tuple[str, str, Status, str]:
    """(when, what was done, status, result words) for one journal entry."""
    if entry.undo_of:
        done = texts.ENTRY['undo'].format(servers=short_setting(entry.after))
    elif entry.kind == engine.SET_DNS:
        done = texts.ENTRY['set_dns'].format(servers=short_setting(entry.after))
    else:
        done = texts.ENTRY[entry.kind]
    return stamp(entry.time), done, _ENTRY_STATUS[entry.status], texts.STATUS[entry.status]
