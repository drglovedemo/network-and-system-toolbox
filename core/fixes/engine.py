"""The ONE path every safe fix goes through (M11; docs/FIXES.md):

    look (read the current state) → plan (current and new value) → the owner confirms in the dialog (a Ticket) →
    apply: check nothing changed since the preview → write the fix in the journal → run the one command → read the
    result back → if it failed or reads back wrong: put the old setting back and read that back → finish the journal.

``apply`` refuses to run without a Ticket from ``confirm(plan)``, and only the confirmation dialog's Confirm button
calls ``confirm`` (tests check both, and that nothing else calls the backend's changing methods). One fix at a time.
No Qt: the dialog runs ``look`` and ``apply`` as background jobs.
"""
from __future__ import annotations

import ipaddress
import threading
import time
import uuid
from dataclasses import dataclass, field

from ..platform import Unavailable
from ..platform.netconfig import (ADMIN_DECLINED, ADMIN_NONE, DNS_UNREADABLE, NOT_DHCP, NOT_SUPPORTED, TIMED_OUT,
                                  DnsSetting, NetworkTarget, usable_server)
from . import journal as journals
from . import texts

FLUSH_DNS, SET_DNS, RENEW_IP = 'flush_dns', 'set_dns', 'renew_ip'
KINDS = (FLUSH_DNS, SET_DNS, RENEW_IP)
CUSTOM, RESTORE = 'custom', 'restore'
NOTHING_TO_UNDO = 'nothing_to_undo'
JOURNAL_UNAVAILABLE = 'journal_unavailable'     # the undo journal can't be written: nothing runs
VERIFY_SECONDS = 6.0            # a new DNS setting must read back within this
ADDRESS_SECONDS = 30.0          # after renewing: the address and router must be back within this
POLL = 0.5


@dataclass(frozen=True)
class Resolver:
    name: str
    ipv4: tuple[str, ...]
    ipv6: tuple[str, ...]


# The public DNS services the owner can pick (their published addresses).
RESOLVERS = {
    'cloudflare': Resolver('Cloudflare', ('1.1.1.1', '1.0.0.1'), ('2606:4700:4700::1111', '2606:4700:4700::1001')),
    'google': Resolver('Google Public DNS', ('8.8.8.8', '8.8.4.4'), ('2001:4860:4860::8888', '2001:4860:4860::8844')),
    'quad9': Resolver('Quad9', ('9.9.9.9', '149.112.112.112'), ('2620:fe::fe', '2620:fe::9')),
}
CHOICES = (*RESOLVERS, CUSTOM)

# Outcomes of apply (core.fixes.texts.RESULT_HEAD / RESULT_DETAIL word each).
DONE, NOTHING, DECLINED, STALE, GONE = 'done', 'nothing', 'declined', 'stale', 'gone'
FAILED, ROLLED_BACK, NOT_RESTORED, NO_ADDRESS, BUSY = 'failed', 'rolled_back', 'not_restored', 'no_address', 'busy'
UNKNOWN = 'unknown'             # the command did not finish in time: the journal offers Undo, nothing is rolled back


@dataclass(frozen=True)
class Look:
    """What the dialog shows before anything is chosen: the network and its current DNS setting."""
    kind: str
    target: NetworkTarget | None
    current: DnsSetting | None
    admin: str                  # core.platform.netconfig ADMIN_*
    combined: bool              # the OS keeps one DNS list for IPv4 and IPv6 (Mac)


@dataclass(frozen=True)
class Plan:
    """One fix exactly as the preview shows it. ``before`` is what was read; ``apply`` refuses when the setting is
    no longer that."""
    kind: str
    target: NetworkTarget | None = None
    before: DnsSetting | None = None
    after: DnsSetting | None = None
    choice: str = ''
    admin: str = ADMIN_NONE
    undo_of: str = ''           # the journal entry this plan undoes
    undo_time: str = ''         # when that fix was made (for the words)
    changed_since: bool = False  # undo: the setting is not what that fix left any more
    id: str = field(default_factory=lambda: uuid.uuid4().hex)

    @property
    def unchanged(self) -> bool:
        return self.kind == SET_DNS and self.before == self.after


@dataclass(frozen=True)
class Outcome:
    kind: str                   # the plan's kind ('undo' for an undo)
    result: str                 # DONE, NOTHING, DECLINED, …
    reason: str = ''            # a reason code (core.platform.netconfig) when something did not work
    now: DnsSetting | None = None
    entry: str = ''


class NotConfirmed(Exception):
    """apply was called without the owner's confirmation for this exact plan (a programming error, never shown)."""


class Ticket:
    """The owner's yes for one plan. Made only by ``confirm``; good for one ``apply``."""
    __slots__ = ('plan', 'used')

    def __init__(self, plan: Plan):
        self.plan, self.used = plan, False


_issued: dict[str, Ticket] = {}
_lock = threading.Lock()                # one fix at a time
_running = ''                           # the journal entry of the fix running now


def confirm(plan: Plan) -> Ticket:
    """The owner pressed Confirm in the dialog showing ``plan``. Called ONLY by core.fixes.ui (a test checks this)."""
    ticket = Ticket(plan)
    _issued[plan.id] = ticket
    return ticket


def _take(plan: Plan, ticket) -> None:
    if not isinstance(ticket, Ticket) or ticket.used or ticket.plan is not plan or _issued.get(plan.id) is not ticket:
        raise NotConfirmed('a fix needs the owner’s confirmation')
    ticket.used = True
    del _issued[plan.id]


def running_entry() -> str:
    return _running


def backend_of(platform):
    """The platform's fixes backend, or Unavailable(NOT_SUPPORTED). The Mac prompt speaks the app's language."""
    try:
        backend = platform.network_fixes()
    except Exception:
        return Unavailable(NOT_SUPPORTED)
    if not isinstance(backend, Unavailable):
        backend.prompt = texts.MAC_PROMPT
    return backend


# ---------------------------------------------------------------- look and plan (read only)

def look(backend, kind: str):
    """Read what the preview needs. Look, or Unavailable(reason)."""
    if isinstance(backend, Unavailable):
        return backend
    admin = backend.admin.get(kind, ADMIN_NONE)
    if kind == FLUSH_DNS:
        return Look(kind, None, None, admin, backend.combined_families)
    target = backend.target()
    if isinstance(target, Unavailable):
        return target
    if kind == RENEW_IP:
        if not target.dhcp:
            return Unavailable(NOT_DHCP)
        return Look(kind, target, None, admin, backend.combined_families)
    current = backend.read_dns(target)
    if isinstance(current, Unavailable):
        return current
    return Look(kind, target, current, admin, backend.combined_families)


def plan_of(seen: Look) -> Plan:
    """The plan of a fix with nothing to choose (clear the DNS cache, renew the address)."""
    return Plan(seen.kind, seen.target, admin=seen.admin)


class BadAddress(ValueError):
    def __init__(self, which: str, reason: str, text: str = ''):
        super().__init__(reason)
        self.which, self.reason, self.text = which, reason, text


def typed_servers(primary: str, secondary: str = '') -> tuple[str, ...]:
    """The custom servers the owner typed, checked; raises BadAddress('primary' / 'secondary', reason, text)."""
    found = []
    for which, text in (('primary', primary), ('secondary', secondary)):
        if which == 'secondary' and not (text or '').strip():
            continue
        try:
            found.append(usable_server(text))
        except ValueError as error:
            raise BadAddress(which, str(error), (text or '').strip()) from None
    if len(found) == 2 and found[0] == found[1]:
        raise BadAddress('secondary', 'same')
    return tuple(found)


def plan_dns(seen: Look, choice: str, primary: str = '', secondary: str = '') -> Plan:
    """The DNS switch for a choice (a RESOLVERS key or CUSTOM with typed addresses). Raises BadAddress / KeyError."""
    if choice == CUSTOM:
        servers = typed_servers(primary, secondary)
        ipv4 = tuple(s for s in servers if ipaddress.ip_address(s).version == 4)
        ipv6 = tuple(s for s in servers if ipaddress.ip_address(s).version == 6)
    else:
        resolver = RESOLVERS[choice]
        ipv4, ipv6 = resolver.ipv4, resolver.ipv6
        if not seen.combined and not seen.target.ipv6:
            ipv6 = ()                                   # Windows: IPv6 DNS only where IPv6 is on
    current = seen.current
    if seen.combined:                                    # one list on a Mac
        after = DnsSetting(ipv4, ipv6)
    else:                                                # a family not chosen keeps what it has
        after = DnsSetting(ipv4 or current.ipv4, ipv6 or current.ipv6)
    return Plan(SET_DNS, seen.target, current, after, choice, seen.admin)


def can_undo(entry) -> bool:
    if entry.kind != SET_DNS or entry.before is None or entry.target is None:
        return False
    if entry.status == journals.DONE:
        return not entry.undo_of
    return entry.status in (journals.NOT_RESTORED, journals.INTERRUPTED)


def plan_undo(backend, entry, book=None):
    """Plan putting back the setting from before ``entry``. Unavailable(TARGET_GONE / DNS_UNREADABLE /
    NOTHING_TO_UNDO). When the setting is already back, the journal says so (nothing runs)."""
    if isinstance(backend, Unavailable):
        return backend
    if not can_undo(entry):
        return Unavailable(NOTHING_TO_UNDO)
    target = backend.find(entry.target)
    if isinstance(target, Unavailable):
        return target
    current = backend.read_dns(target)
    if isinstance(current, Unavailable):
        return current
    if current == entry.before:
        (book or journals.Journal()).finish(entry.id, journals.UNDONE)
        return Unavailable(NOTHING_TO_UNDO)
    return Plan(SET_DNS, target, current, entry.before, RESTORE, backend.admin.get(SET_DNS, ADMIN_NONE),
                undo_of=entry.id, undo_time=entry.time, changed_since=current != entry.after)


# ---------------------------------------------------------------- apply (changes the system)

def apply(backend, plan: Plan, ticket, book=None, *, progress=None, sleep=time.sleep, clock=time.monotonic) -> Outcome:
    """Run a confirmed plan. Never raises for an ordinary failure: the Outcome says what happened."""
    _take(plan, ticket)
    global _running
    kind = 'undo' if plan.undo_of else plan.kind
    if not _lock.acquire(blocking=False):
        return Outcome(kind, BUSY)
    book = book or journals.Journal()
    say = progress or (lambda step: None)
    try:
        return _apply(backend, plan, book, say, kind, sleep, clock)
    except _NoJournal:                                  # nothing ran: without a record there would be no undo
        return Outcome(kind, FAILED, JOURNAL_UNAVAILABLE)
    finally:
        _running = ''
        _lock.release()


def _apply(backend, plan, book, say, kind, sleep, clock) -> Outcome:
    if plan.kind == FLUSH_DNS:
        return _simple(backend, plan, book, say, kind, lambda: backend.flush_dns())
    target = backend.find(plan.target)
    if isinstance(target, Unavailable):
        return Outcome(kind, GONE, target.reason)
    if plan.kind == RENEW_IP:
        return _renew(backend, plan, target, book, say, sleep, clock)
    return _switch(backend, plan, target, book, say, kind, sleep, clock)


class _NoJournal(Exception):
    pass


def _start(book, plan: Plan, target=None):
    """Write the fix down before it runs; marked as running first, so a reader never takes it for a cut-off fix."""
    global _running
    _running = uuid.uuid4().hex
    try:
        return book.start(plan.kind, target or plan.target, plan.before, plan.after, plan.choice, plan.undo_of,
                          entry_id=_running)
    except OSError as error:
        raise _NoJournal() from error


def _admin_step(plan: Plan) -> str:
    return 'working' if plan.admin == ADMIN_NONE else f'admin_{plan.admin}'


def _simple(backend, plan, book, say, kind, run) -> Outcome:
    entry = _start(book, plan)
    say(_admin_step(plan))
    said = run()
    if isinstance(said, Unavailable):
        if said.reason == ADMIN_DECLINED:
            book.forget(entry.id)
            return Outcome(kind, DECLINED, said.reason)
        book.finish(entry.id, journals.FAILED)
        return Outcome(kind, FAILED, said.reason, entry=entry.id)
    book.finish(entry.id, journals.DONE)
    return Outcome(kind, DONE, entry=entry.id)


def _renew(backend, plan, target, book, say, sleep, clock) -> Outcome:
    entry = _start(book, plan, target)
    say(_admin_step(plan))
    said = backend.renew(target)
    if isinstance(said, Unavailable):
        if said.reason == ADMIN_DECLINED:
            book.forget(entry.id)
            return Outcome(RENEW_IP, DECLINED, said.reason)
        book.finish(entry.id, journals.FAILED)
        return Outcome(RENEW_IP, FAILED, said.reason, entry=entry.id)
    say('checking')
    if _wait(lambda: backend.connected(target), lambda ok: ok, ADDRESS_SECONDS, sleep, clock):
        book.finish(entry.id, journals.DONE)
        return Outcome(RENEW_IP, DONE, entry=entry.id)
    book.finish(entry.id, journals.NO_ADDRESS)
    return Outcome(RENEW_IP, NO_ADDRESS, entry=entry.id)


def _wait(read, good, seconds, sleep, clock):
    """Read until ``good(answer)`` or the time is up; returns the last answer."""
    end = clock() + seconds
    while True:
        answer = read()
        if good(answer) or clock() >= end:
            return answer
        sleep(POLL)


def _switch(backend, plan, target, book, say, kind, sleep, clock) -> Outcome:
    now = backend.read_dns(target)
    if isinstance(now, Unavailable):
        return Outcome(kind, FAILED, DNS_UNREADABLE)
    if now != plan.before:                              # changed after the preview: never change it blindly
        return Outcome(kind, STALE, now=now)
    if now == plan.after:
        return Outcome(kind, NOTHING, now=now)
    entry = _start(book, plan, target)
    say(_admin_step(plan))
    said = backend.set_dns(target, plan.after)
    if isinstance(said, Unavailable) and said.reason == ADMIN_DECLINED:
        book.forget(entry.id)
        return Outcome(kind, DECLINED, said.reason)
    if isinstance(said, Unavailable) and said.reason == TIMED_OUT:
        # The command may still be running: a rollback now could cross it. The journal offers Undo instead.
        book.finish(entry.id, journals.INTERRUPTED)
        return Outcome(kind, UNKNOWN, said.reason, entry=entry.id)
    say('checking')
    got = _wait(lambda: backend.read_dns(target), lambda s: s == plan.after, VERIFY_SECONDS, sleep, clock)
    if said is None and got == plan.after:
        book.finish(entry.id, journals.DONE)
        if plan.undo_of:
            book.finish(plan.undo_of, journals.UNDONE)
        return Outcome(kind, DONE, now=got, entry=entry.id)
    reason = said.reason if isinstance(said, Unavailable) else 'not_verified'
    if got == plan.before:                              # nothing changed: nothing to put back
        book.finish(entry.id, journals.FAILED)
        return Outcome(kind, FAILED, reason, now=got, entry=entry.id)
    say('restoring')
    back = backend.set_dns(target, plan.before)
    got = _wait(lambda: backend.read_dns(target), lambda s: s == plan.before, VERIFY_SECONDS, sleep, clock)
    if back is None and got == plan.before:
        book.finish(entry.id, journals.ROLLED_BACK)
        return Outcome(kind, ROLLED_BACK, reason, now=got, entry=entry.id)
    book.finish(entry.id, journals.NOT_RESTORED)
    return Outcome(kind, NOT_RESTORED, reason, now=got if isinstance(got, DnsSetting) else None, entry=entry.id)
