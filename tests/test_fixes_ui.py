"""M11 safe fixes on screen, with the fake backend: the confirmation dialog (Cancel is the default; Enter, Esc and
Cancel never run anything), confirm → outcome → Recent fixes → Undo, typed addresses, the wizard's offer. Offscreen."""
from __future__ import annotations

import threading

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from core import appearance
from core.context import Context
from core.fixes import engine, journal, texts
from core.fixes.ui import FixDialog, FixesPanel
from core.jobs import JobManager
from core.platform import Unavailable
from core.verdict import Status, Verdict
from tests.fake_fixes import AUTOMATIC, CLOUDFLARE, DECLINE, GOOGLE, FakeFixes, FakePlatform

MANAGERS: list[JobManager] = []


@pytest.fixture(autouse=True)
def let_jobs_end(qtbot):
    MANAGERS.clear()
    yield
    qtbot.waitUntil(lambda: not any(m.active() for m in MANAGERS), timeout=5000)


@pytest.fixture
def app(qapp):
    appearance.manager().start(qapp, None)
    yield qapp
    appearance.manager().settings = None


def context(isolated_data, fake):
    manager = JobManager()
    MANAGERS.append(manager)
    return Context(isolated_data, manager, FakePlatform(fake))


def dialog(qtbot, ctx, kind=engine.SET_DNS, entry=None) -> FixDialog:
    shown = FixDialog(ctx, kind, entry)
    qtbot.addWidget(shown)
    shown.open()
    qtbot.waitUntil(lambda: shown.plan is not None or shown.outcome_box.isVisibleTo(shown), timeout=3000)
    return shown


def finished(qtbot, shown):
    qtbot.waitUntil(lambda: shown.close_button.isVisibleTo(shown), timeout=5000)


@pytest.fixture
def no_waiting(monkeypatch):
    monkeypatch.setattr(engine, 'VERIFY_SECONDS', 0.0)
    monkeypatch.setattr(engine, 'ADDRESS_SECONDS', 0.0)


def test_the_preview_shows_now_and_after_and_cancel_is_the_default(qtbot, app, isolated_data):
    fake = FakeFixes()
    shown = dialog(qtbot, context(isolated_data, fake))
    assert shown.cancel_button.isDefault() and not shown.confirm_button.autoDefault()
    assert not shown.confirm_button.isDefault() and shown.confirm_button.isEnabled()
    assert shown.choices['cloudflare'].isChecked() and shown.plan.after == CLOUDFLARE
    texts_shown = [w.text() for w in shown.preview.findChildren(type(shown.heading))]
    assert texts.ROW_NOW in texts_shown and 'Cloudflare: 1.1.1.1, 1.0.0.1' in texts_shown
    assert fake.changes == []


@pytest.mark.parametrize('how', ['enter', 'escape', 'cancel', 'close'])
def test_every_way_out_but_confirm_runs_nothing(qtbot, app, isolated_data, monkeypatch, how):
    fake = FakeFixes()
    made = []
    monkeypatch.setattr(engine, 'confirm', lambda plan: made.append(plan))
    shown = dialog(qtbot, context(isolated_data, fake))
    if how == 'enter':
        QTest.keyClick(shown, Qt.Key.Key_Return)
    elif how == 'escape':
        QTest.keyClick(shown, Qt.Key.Key_Escape)
    elif how == 'cancel':
        shown.cancel_button.click()
    else:
        shown.close()
    assert not shown.isVisible() and shown.result() == 0
    assert made == [] and fake.changes == [] and journal.Journal().entries() == []


def test_enter_in_an_address_box_does_not_close_or_confirm(qtbot, app, isolated_data, monkeypatch):
    fake = FakeFixes()
    made = []
    monkeypatch.setattr(engine, 'confirm', lambda plan: made.append(plan))
    shown = dialog(qtbot, context(isolated_data, fake))
    shown.choices['custom'].click()
    QTest.keyClicks(shown.primary, '9.9.9.9')
    QTest.keyClick(shown.primary, Qt.Key.Key_Return)
    assert shown.isVisible() and made == [] and fake.changes == []


def test_confirm_switches_then_undo_puts_it_back(qtbot, app, isolated_data, no_waiting):
    fake = FakeFixes()
    ctx = context(isolated_data, fake)
    panel = FixesPanel(ctx)
    qtbot.addWidget(panel)
    shown = panel.open(engine.SET_DNS)
    qtbot.waitUntil(lambda: shown.plan is not None, timeout=3000)
    shown.confirm_button.click()
    finished(qtbot, shown)
    assert fake.state == CLOUDFLARE and shown.outcome.result == engine.DONE
    assert shown.result_head.text() == texts.RESULT_HEAD['set_dns']
    qtbot.waitUntil(lambda: len(panel.undo_buttons) == 1, timeout=3000)
    shown.close_button.click()
    [undo] = panel.undo_buttons.values()
    undo.click()
    undoing = panel.dialog
    qtbot.waitUntil(lambda: undoing.plan is not None, timeout=3000)
    assert undoing.plan.after == AUTOMATIC and undoing.chooser.isHidden()
    assert undoing.confirm_button.text() == texts.CONFIRM['undo']
    undoing.confirm_button.click()
    finished(qtbot, undoing)
    assert fake.state == AUTOMATIC and fake.state.ipv4 is None
    qtbot.waitUntil(lambda: not panel.undo_buttons, timeout=3000)
    assert [e.status for e in journal.Journal().entries()] == [journal.DONE, journal.UNDONE]


def test_undo_warns_when_the_setting_changed_since(qtbot, app, isolated_data, no_waiting):
    fake = FakeFixes()
    book = journal.Journal()
    entry = book.start(engine.SET_DNS, fake.net, AUTOMATIC, CLOUDFLARE, 'cloudflare')
    book.finish(entry.id, journal.DONE)
    fake.state = GOOGLE
    shown = dialog(qtbot, context(isolated_data, fake), entry=book.get(entry.id))
    assert shown.plan.changed_since
    sentences = [w.text() for w in shown.notes.findChildren(type(shown.heading))]
    assert any(s.startswith('Careful:') for s in sentences)
    assert fake.changes == []


def test_typed_addresses_are_checked_before_confirm_is_possible(qtbot, app, isolated_data):
    fake = FakeFixes()
    shown = dialog(qtbot, context(isolated_data, fake))
    shown.choices['custom'].click()
    assert not shown.custom.isHidden() and not shown.confirm_button.isEnabled() and shown.problem.isHidden()
    shown.primary.setText('1.1.1.1; calc')
    assert not shown.confirm_button.isEnabled() and not shown.problem.isHidden()
    assert '1.1.1.1; calc' in shown.problem.text()
    shown.primary.setText('9.9.9.9')
    shown.secondary.setText('9.9.9.9')
    assert not shown.confirm_button.isEnabled() and shown.problem.text() == texts.BAD_ADDRESS['same']
    shown.secondary.setText('')
    assert shown.confirm_button.isEnabled() and shown.plan.after.ipv4 == ('9.9.9.9',)
    assert fake.changes == []


def test_a_declined_prompt_says_nothing_changed(qtbot, app, isolated_data, no_waiting):
    fake = FakeFixes(script=[DECLINE])
    shown = dialog(qtbot, context(isolated_data, fake), engine.FLUSH_DNS)
    shown.confirm_button.click()
    finished(qtbot, shown)
    assert shown.result_head.text() == texts.RESULT_HEAD['declined'] and journal.Journal().entries() == []


def test_the_dialog_cannot_be_closed_while_a_fix_runs(qtbot, app, isolated_data, no_waiting):
    gate = threading.Event()
    fake = FakeFixes(gate=gate)
    shown = dialog(qtbot, context(isolated_data, fake), engine.RENEW_IP)
    shown.confirm_button.click()
    assert shown.working and not shown.cancel_button.isEnabled() and not shown.progress.isHidden()
    assert shown.step.text() == texts.STEP['admin_uac']
    shown.reject()
    shown.close()
    QTest.keyClick(shown, Qt.Key.Key_Escape)
    assert shown.isVisible()
    gate.set()
    finished(qtbot, shown)
    assert shown.outcome.result == engine.DONE


def test_no_fixes_on_this_computer(qtbot, app, isolated_data):
    ctx = context(isolated_data, Unavailable('not_supported'))
    shown = dialog(qtbot, ctx)
    assert shown.result_detail.text() == texts.REASONS['not_supported'] and not shown.confirm_button.isVisible()


def test_the_dialog_speaks_spanish(qtbot, app, isolated_data, in_language):
    shown = dialog(qtbot, context(isolated_data, FakeFixes()))
    assert shown.cancel_button.text() == texts.CANCEL and shown.heading.text() == texts.TITLE['set_dns']


def test_the_wizard_offers_the_matching_fix(qtbot, app, isolated_data):
    from features.wizard import logic
    from features.wizard.ui import WizardPage
    page = WizardPage(context(isolated_data, FakeFixes()))
    qtbot.addWidget(page)

    def result(key, status):
        checks = tuple(logic.Check(k, logic.DONE, Verdict(status if k == key else Status.GOOD, 'x'))
                       for k in ('link', 'router', 'internet', 'dns'))
        return logic.Result(Verdict(status, 'Something is off.'), 'Do this.', checks)
    page.show_result(result('dns', Status.WARNING))
    assert page.fix_buttons['dns'].isVisibleTo(page) and not page.fix_buttons['router'].isVisibleTo(page)
    page.show_result(result('internet', Status.CRITICAL))
    assert page.fix_buttons['router'].isVisibleTo(page) and not page.fix_buttons['dns'].isVisibleTo(page)
    page.show_result(result('dns', Status.GOOD))
    assert not any(b.isVisibleTo(page) for b in page.fix_buttons.values())
