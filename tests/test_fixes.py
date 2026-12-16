"""M11 safe fixes: the engine (look → plan → confirm → apply with read-back and rollback), the undo journal and the
words, all against a fake backend (tests/fake_fixes.py). Nothing here touches the real computer."""
from __future__ import annotations

import json

import pytest

from core import paths
from core.fixes import engine, journal, texts, words
from core.platform import Unavailable
from core.platform.netconfig import (ADMIN_DECLINED, COMMAND_FAILED, DNS_UNREADABLE, NOT_DHCP, TARGET_GONE,
                                     DnsSetting, NetworkTarget)
from core.verdict import Status
from tests.fake_fixes import (ADAPTER, AUTOMATIC, CLOUDFLARE, DECLINE, FAIL, GOOGLE, HALF, SLOW, STICK, FakeFixes)


def no_wait(_seconds):
    pass


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def switch(fake, choice='cloudflare', **typed):
    seen = engine.look(fake, engine.SET_DNS)
    return engine.plan_dns(seen, choice, **typed)


def run(fake, plan, book=None):
    clock = Clock()
    return engine.apply(fake, plan, engine.confirm(plan), book or journal.Journal(), sleep=clock.sleep, clock=clock)


# ---------------------------------------------------------------- confirmation is required

def test_apply_without_confirmation_runs_nothing():
    fake = FakeFixes()
    plan = switch(fake)
    for ticket in (None, 'yes', engine.Ticket(plan.id), engine.confirm(switch(fake))):
        with pytest.raises(engine.NotConfirmed):
            engine.apply(fake, plan, ticket)
    assert fake.changes == [] and fake.state == AUTOMATIC and journal.Journal().entries() == []


def test_a_confirmation_is_for_that_exact_plan():
    import dataclasses
    fake = FakeFixes()
    plan = switch(fake)
    ticket = engine.confirm(plan)
    other = dataclasses.replace(plan, after=GOOGLE)               # same id, different change
    with pytest.raises(engine.NotConfirmed):
        engine.apply(fake, other, ticket)
    assert fake.changes == []


def test_a_command_that_does_not_finish_in_time_is_not_rolled_back_and_can_be_undone():
    fake = FakeFixes(script=[SLOW])
    outcome = run(fake, switch(fake))
    assert outcome.result == engine.UNKNOWN and len(fake.changes) == 1
    [entry] = journal.Journal().entries()
    assert entry.status == journal.INTERRUPTED and engine.can_undo(entry)


def test_no_fix_runs_when_the_journal_cannot_be_written():
    paths.fixes_journal().mkdir(parents=True)                    # a folder where the file should be: unreadable
    fake = FakeFixes()
    outcome = run(fake, switch(fake))
    assert outcome.result == engine.FAILED and outcome.reason == engine.JOURNAL_UNAVAILABLE
    assert fake.changes == [] and journal.Journal().entries() == []


def test_an_odd_address_to_put_back_is_pointed_out():
    fake = FakeFixes(CLOUDFLARE)
    book = journal.Journal()
    entry = book.start(engine.SET_DNS, ADAPTER, DnsSetting(('127.0.0.1',), None), CLOUDFLARE, 'cloudflare')
    book.finish(entry.id, journal.DONE)
    plan = engine.plan_undo(fake, book.get(entry.id))
    assert any(kind == 'warning' and '127.0.0.1' in text for kind, text in words.notes(plan))


def test_a_confirmation_is_good_for_one_run_only():
    fake = FakeFixes()
    plan = switch(fake)
    ticket = engine.confirm(plan)
    engine.apply(fake, plan, ticket, sleep=no_wait)
    with pytest.raises(engine.NotConfirmed):
        engine.apply(fake, plan, ticket, sleep=no_wait)
    assert len(fake.changes) == 1


# ---------------------------------------------------------------- switching DNS

def test_switching_dns_changes_verifies_and_writes_the_journal():
    fake = FakeFixes()
    plan = switch(fake)
    assert plan.before == AUTOMATIC and plan.after == CLOUDFLARE
    outcome = run(fake, plan)
    assert outcome.result == engine.DONE and outcome.now == CLOUDFLARE and fake.state == CLOUDFLARE
    assert fake.changes == [('set_dns', '12', CLOUDFLARE)]
    [entry] = journal.Journal().entries()
    assert entry.status == journal.DONE and entry.before == AUTOMATIC and entry.after == CLOUDFLARE
    assert entry.target == ADAPTER and engine.can_undo(entry)


def test_admin_prompt_declined_changes_nothing_and_leaves_no_entry():
    fake = FakeFixes(script=[DECLINE])
    outcome = run(fake, switch(fake))
    assert outcome.result == engine.DECLINED and outcome.reason == ADMIN_DECLINED
    assert fake.state == AUTOMATIC and journal.Journal().entries() == []


def test_a_command_that_fails_without_changing_anything_is_not_rolled_back():
    fake = FakeFixes(script=[FAIL])
    outcome = run(fake, switch(fake))
    assert outcome.result == engine.FAILED and outcome.reason == COMMAND_FAILED
    assert len(fake.changes) == 1 and fake.state == AUTOMATIC
    assert journal.Journal().entries()[0].status == journal.FAILED


def test_a_failure_half_way_is_rolled_back():
    fake = FakeFixes(script=[HALF])
    outcome = run(fake, switch(fake))
    assert outcome.result == engine.ROLLED_BACK and outcome.reason == COMMAND_FAILED
    assert [c[2] for c in fake.changes] == [CLOUDFLARE, AUTOMATIC]
    assert fake.state == AUTOMATIC and fake.state.ipv4 is None          # really automatic again, not an empty list
    [entry] = journal.Journal().entries()
    assert entry.status == journal.ROLLED_BACK and not engine.can_undo(entry)


def test_a_wrong_read_back_is_rolled_back():
    odd = DnsSetting(('1.1.1.1',), None)
    fake = FakeFixes(script=[(STICK, odd)])
    outcome = run(fake, switch(fake))
    assert outcome.result == engine.ROLLED_BACK and outcome.reason == 'not_verified'
    assert fake.state == AUTOMATIC


def test_when_putting_it_back_also_fails_undo_stays_offered():
    fake = FakeFixes(script=[HALF, FAIL])
    outcome = run(fake, switch(fake))
    assert outcome.result == engine.NOT_RESTORED
    [entry] = journal.Journal().entries()
    assert entry.status == journal.NOT_RESTORED and engine.can_undo(entry)
    plan = engine.plan_undo(fake, entry)
    assert plan.after == AUTOMATIC and plan.before == fake.state
    assert run(fake, plan).result == engine.DONE and fake.state == AUTOMATIC


def test_a_setting_changed_after_the_preview_is_never_overwritten():
    fake = FakeFixes()
    plan = switch(fake)
    fake.state = GOOGLE                                        # something else changed it meanwhile
    outcome = run(fake, plan)
    assert outcome.result == engine.STALE and outcome.now == GOOGLE
    assert fake.changes == [] and journal.Journal().entries() == []


def test_an_unreadable_setting_is_never_changed():
    fake = FakeFixes(readable=False)
    assert engine.look(fake, engine.SET_DNS) == Unavailable(DNS_UNREADABLE)


def test_choosing_what_is_already_set_changes_nothing():
    fake = FakeFixes(CLOUDFLARE)
    plan = switch(fake, 'cloudflare')
    assert plan.unchanged
    assert run(fake, plan).result == engine.NOTHING and fake.changes == []


def test_one_fix_at_a_time():
    fake = FakeFixes()
    plan = switch(fake)
    engine._lock.acquire()
    try:
        assert run(fake, plan).result == engine.BUSY
    finally:
        engine._lock.release()
    assert fake.changes == []


# ---------------------------------------------------------------- what exactly is set

def test_windows_sets_ipv6_dns_only_where_ipv6_is_on():
    fake = FakeFixes(target=NetworkTarget('12', 'Ethernet', ADAPTER.key, True, ipv6=False))
    plan = switch(fake, 'quad9')
    assert plan.after == DnsSetting(('9.9.9.9', '149.112.112.112'), None)


def test_a_custom_ipv4_server_keeps_the_ipv6_setting_on_windows():
    fake = FakeFixes(DnsSetting(None, ('2001:db8::53',)))
    plan = switch(fake, engine.CUSTOM, primary=' 192.0.2.53 ', secondary='')
    assert plan.after == DnsSetting(('192.0.2.53',), ('2001:db8::53',))


def test_a_mac_keeps_one_list_for_both_families():
    fake = FakeFixes()
    fake.combined_families = True
    assert switch(fake, 'google').after == GOOGLE
    assert switch(fake, engine.CUSTOM, primary='192.0.2.53').after == DnsSetting(('192.0.2.53',), ())


@pytest.mark.parametrize('text, reason', [
    ('', 'empty'), ('   ', 'empty'),
    ('1.1.1.1; rm -rf /', 'not_an_address'), ('1.1.1.1 & calc', 'not_an_address'), ('1.1.1.1 2.2.2.2', 'not_an_address'),
    ('1.1.1.1\n2.2.2.2', 'not_an_address'), ("1.1.1.1'", 'not_an_address'), ('"1.1.1.1"', 'not_an_address'),
    ('$(whoami)', 'not_an_address'), ('1.1.1.1`id`', 'not_an_address'), ('1.1.1.1|calc', 'not_an_address'),
    ('fe80::1%12', 'not_an_address'), ('[2606:4700:4700::1111]', 'not_an_address'), ('example.com', 'not_an_address'),
    ('010.1.1.1', 'not_an_address'), ('1.1.1', 'not_an_address'), ('1.1.1.256', 'not_an_address'),
    ('127.0.0.1', 'not_usable'), ('::1', 'not_usable'), ('0.0.0.0', 'not_usable'), ('224.0.0.1', 'not_usable'),
    ('255.255.255.255', 'not_usable'), ('fe80::1', 'not_usable'), ('::ffff:1.1.1.1', 'not_usable'),
    ('240.0.0.1', 'not_usable'),
])
def test_bad_typed_addresses_are_refused(text, reason):
    fake = FakeFixes()
    with pytest.raises(engine.BadAddress) as caught:
        switch(fake, engine.CUSTOM, primary=text)
    assert caught.value.reason == reason and caught.value.which == 'primary'
    if text.strip():                                            # an empty second box is fine: it is optional
        with pytest.raises(engine.BadAddress) as caught:
            switch(fake, engine.CUSTOM, primary='9.9.9.9', secondary=text)
        assert caught.value.which == 'secondary' and caught.value.reason == reason
    assert fake.changes == []


def test_the_same_address_twice_is_refused():
    with pytest.raises(engine.BadAddress) as caught:
        switch(FakeFixes(), engine.CUSTOM, primary='9.9.9.9', secondary=' 9.9.9.9')
    assert caught.value.reason == 'same'


def test_good_typed_addresses_are_written_in_standard_form():
    plan = switch(FakeFixes(), engine.CUSTOM, primary='2001:DB8:0:0::53', secondary='192.0.2.1')
    assert plan.after == DnsSetting(('192.0.2.1',), ('2001:db8::53',))


# ---------------------------------------------------------------- undo

def test_undo_after_a_restart_puts_back_automatic_exactly():
    fake = FakeFixes()
    run(fake, switch(fake))
    restarted = FakeFixes(CLOUDFLARE)                           # a new backend and a journal read from the file
    [entry] = journal.Journal().entries()
    plan = engine.plan_undo(restarted, entry)
    assert plan.before == CLOUDFLARE and plan.after == AUTOMATIC and not plan.changed_since
    outcome = run(restarted, plan)
    assert outcome.result == engine.DONE and outcome.kind == 'undo'
    assert restarted.state.ipv4 is None and restarted.state.ipv6 is None
    entries = journal.Journal().entries()
    assert [e.status for e in entries] == [journal.DONE, journal.UNDONE]
    assert entries[0].undo_of == entries[1].id and not any(engine.can_undo(e) for e in entries)


def test_undo_when_the_setting_changed_meanwhile_warns_and_needs_confirmation():
    fake = FakeFixes()
    run(fake, switch(fake))
    fake.state = GOOGLE
    [entry] = journal.Journal().entries()
    plan = engine.plan_undo(fake, entry)
    assert plan.changed_since and plan.before == GOOGLE and plan.after == AUTOMATIC
    assert any(kind == 'warning' for kind, _ in words.notes(plan))
    with pytest.raises(engine.NotConfirmed):
        engine.apply(fake, plan, None)
    assert fake.state == GOOGLE
    assert run(fake, plan).result == engine.DONE and fake.state == AUTOMATIC


def test_undo_when_already_back_changes_nothing_and_says_so():
    fake = FakeFixes()
    run(fake, switch(fake))
    fake.state = AUTOMATIC
    [entry] = journal.Journal().entries()
    assert engine.plan_undo(fake, entry) == Unavailable(engine.NOTHING_TO_UNDO)
    assert journal.Journal().entries()[0].status == journal.UNDONE and len(fake.changes) == 1


def test_undo_when_the_adapter_is_gone():
    fake = FakeFixes()
    run(fake, switch(fake))
    fake.present = False
    [entry] = journal.Journal().entries()
    assert engine.plan_undo(fake, entry) == Unavailable(TARGET_GONE)


def test_a_fix_cut_off_by_a_crash_reads_as_interrupted_and_can_be_undone():
    book = journal.Journal()
    entry = book.start(engine.SET_DNS, ADAPTER, AUTOMATIC, CLOUDFLARE, 'cloudflare')
    [read] = journal.Journal().entries()
    assert read.id == entry.id and read.status == journal.INTERRUPTED and engine.can_undo(read)
    fake = FakeFixes(CLOUDFLARE)
    plan = engine.plan_undo(fake, read)
    assert run(fake, plan).result == engine.DONE and fake.state == AUTOMATIC


# ---------------------------------------------------------------- flush and renew

def test_clearing_the_dns_cache_needs_no_undo():
    fake = FakeFixes()
    seen = engine.look(fake, engine.FLUSH_DNS)
    plan = engine.plan_of(seen)
    assert run(fake, plan).result == engine.DONE and fake.changes == [('flush_dns',)]
    [entry] = journal.Journal().entries()
    assert entry.status == journal.DONE and not engine.can_undo(entry)


@pytest.mark.parametrize('step, result', [(DECLINE, engine.DECLINED), (FAIL, engine.FAILED)])
def test_clearing_the_cache_can_be_declined_or_fail(step, result):
    fake = FakeFixes(script=[step])
    assert run(fake, engine.plan_of(engine.look(fake, engine.FLUSH_DNS))).result == result


def test_renewing_waits_for_the_address_to_come_back():
    fake = FakeFixes()
    plan = engine.plan_of(engine.look(fake, engine.RENEW_IP))
    assert run(fake, plan).result == engine.DONE and fake.changes == [('renew', '12')]
    fake = FakeFixes(reconnects=False)
    plan = engine.plan_of(engine.look(fake, engine.RENEW_IP))
    assert run(fake, plan).result == engine.NO_ADDRESS
    assert journal.Journal().entries()[0].status == journal.NO_ADDRESS


def test_renewing_an_address_set_by_hand_is_refused():
    fake = FakeFixes(target=NetworkTarget('12', 'Ethernet', ADAPTER.key, dhcp=False))
    assert engine.look(fake, engine.RENEW_IP) == Unavailable(NOT_DHCP)


def test_not_supported_platform():
    class Nothing:
        def network_fixes(self):
            return Unavailable('not_supported')
    backend = engine.backend_of(Nothing())
    assert engine.look(backend, engine.SET_DNS) == Unavailable('not_supported')


# ---------------------------------------------------------------- the journal file

def test_the_journal_survives_and_distrusts_its_file():
    fake = FakeFixes()
    run(fake, switch(fake))
    path = paths.fixes_journal()
    data = json.loads(path.read_text(encoding='utf-8'))
    good = data['entries'][0]
    bad = [dict(good, id='0' * 32, after={'ipv4': ['1.1.1.1; calc'], 'ipv6': None}),
           dict(good, id='1' * 32, target=dict(good['target'], device='12 & calc')),
           dict(good, id='2' * 32, target=dict(good['target'], key='-evil')),
           dict(good, id='3' * 32, kind='format_disk'),
           dict(good, id='4' * 32, before={'ipv4': ['2606:4700:4700::1111'], 'ipv6': None}),
           'nonsense']
    data['entries'] += bad
    path.write_text(json.dumps(data), encoding='utf-8')
    assert [e.id for e in journal.Journal().entries()] == [good['id']]


def test_a_damaged_journal_is_kept_aside():
    path = paths.fixes_journal()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{not json', encoding='utf-8')
    book = journal.Journal()
    assert book.entries() == [] and book.problem == 'damaged'
    assert list(path.parent.glob('fixes.broken-*.json'))


def test_the_journal_keeps_the_newest_entries():
    book = journal.Journal()
    for _ in range(journal.KEEP + 5):
        entry = book.start(engine.FLUSH_DNS)
        book.finish(entry.id, journal.DONE)
    assert len(book.entries()) == journal.KEEP


# ---------------------------------------------------------------- words, in both languages

OUTCOMES = [engine.Outcome(kind, result, COMMAND_FAILED, CLOUDFLARE)
            for kind in ('flush_dns', 'set_dns', 'undo', 'renew_ip')
            for result in (engine.DONE, engine.NOTHING, engine.DECLINED, engine.STALE, engine.GONE, engine.FAILED,
                           engine.ROLLED_BACK, engine.NOT_RESTORED, engine.NO_ADDRESS, engine.BUSY, engine.UNKNOWN)]


def test_every_outcome_and_preview_has_words(in_language):
    for outcome in OUTCOMES:
        status, headline, detail = words.outcome(outcome)
        assert isinstance(status, Status) and headline and '{' not in headline + detail
    fake = FakeFixes()
    plan = switch(fake)
    rows = dict(words.preview(plan))
    assert rows[texts.ROW_NOW] == texts.AUTOMATIC_FROM.format(servers='192.168.1.1')
    assert rows[texts.ROW_AFTER] == 'Cloudflare: 1.1.1.1, 1.0.0.1'
    assert [kind for kind, _ in words.notes(plan)] == ['undo', 'admin']
    for kind in (engine.FLUSH_DNS, engine.RENEW_IP):
        assert words.preview(engine.plan_of(engine.look(fake, kind)))
    for code in ('admin_declined', 'command_failed', 'target_gone', 'vpn_active', 'not_dhcp', 'dns_unreadable',
                 'no_gateway', 'not_supported', 'timed_out', engine.JOURNAL_UNAVAILABLE, engine.NOTHING_TO_UNDO):
        assert words.unavailable(Unavailable(code))[2]


def test_a_windows_setting_names_each_family():
    assert words.setting_text(DnsSetting(('192.0.2.1',), None)) == '192.0.2.1\nIPv6: automatic'
    assert words.setting_text(DnsSetting(None, ('2001:db8::1',))) == 'IPv4: automatic\nIPv6: 2001:db8::1'
    assert words.setting_text(DnsSetting(('9.9.9.9', '149.112.112.112'), None)) == \
        'Quad9: 9.9.9.9, 149.112.112.112\nIPv6: automatic'
