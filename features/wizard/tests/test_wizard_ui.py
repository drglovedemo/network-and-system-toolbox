"""The wizard's page: the checklist fills in, the verdict and advice appear, Cancel stops a running check, a failure
is explained, Spanish works. Fake platform, fake DNS, fake speed test: no network."""
from __future__ import annotations

import functools
import threading
import time

import pytest

from core.context import Context
from core.errors import Cancelled
from core.jobs import JobManager
from core.platform import CONNECTION_WIFI, PingResult, WifiLink
from core.verdict import Status, label as status_label
from features.wizard import logic, texts
from features.wizard.tests.test_wizard import PUBLIC, ROUTER, SITE, FakeSystem, speed_test
from features.wizard.ui import WizardPage
from tests.test_checks_dns import fake as fake_dns

MANAGERS: list[JobManager] = []


@pytest.fixture(autouse=True)
def let_jobs_end(qtbot):
    """A job still running when its test ends would touch deleted objects: wait for every job first."""
    MANAGERS.clear()
    yield
    qtbot.waitUntil(lambda: not any(m.active() for m in MANAGERS), timeout=5000)


def make_page(qtbot, isolated_data, fake_ps, monkeypatch, *, test=None, **system):
    fake = FakeSystem(fake_ps, **system)
    server, dns_clock = fake_dns({ROUTER: (8.0, SITE), PUBLIC: (9.0, SITE), '8.8.8.8': (9.0, SITE),
                                  '9.9.9.9': (9.0, SITE)})
    monkeypatch.setattr(logic, 'run', functools.partial(logic.run, speed_test=test or speed_test(),
                                                        resolver=server.factory, sleep=lambda s: None,
                                                        dns_clock=dns_clock))
    manager = JobManager()
    MANAGERS.append(manager)
    page = WizardPage(Context(isolated_data, manager, fake))
    qtbot.addWidget(page)
    return page


def idle(qtbot, page):
    qtbot.waitUntil(lambda: page.job is not None and not page.job.active and page.start.isEnabled(), timeout=5000)


def test_before_a_check_the_page_explains_and_waits(qtbot, isolated_data, fake_ps, monkeypatch):
    page = make_page(qtbot, isolated_data, fake_ps, monkeypatch)
    assert page.start.text().strip() == texts.START and page.state.kind == 'empty' and page.header.isHidden()
    assert [row.state.text() for key, row in page.rows.items() if key != logic.WIFI] == [texts.WAITING] * 5
    assert page.rows[logic.WIFI].name.isHidden()


def test_a_check_fills_in_the_list_and_gives_a_verdict(qtbot, isolated_data, fake_ps, monkeypatch):
    page = make_page(qtbot, isolated_data, fake_ps, monkeypatch)
    page.start.click()
    idle(qtbot, page)
    assert page.header.status == Status.GOOD and page.header.sentence.text().startswith('No problem found')
    assert page.advice.text() == texts.ADVICE_ALL_GOOD and not page.advice_heading.isHidden()
    for key in ('link', 'router', 'internet', 'dns', 'speed'):
        row = page.rows[key]
        assert row.state.isHidden() and row.badge.status == Status.GOOD, key
    assert 'Download 600 Mbps' in page.rows['speed'].numbers.text()
    assert page.start.text().strip() == texts.AGAIN and page.state.isHidden() and page.cancel.isHidden()


def test_on_wifi_the_signal_row_appears(qtbot, isolated_data, fake_ps, monkeypatch):
    page = make_page(qtbot, isolated_data, fake_ps, monkeypatch, kind=CONNECTION_WIFI, wifi=WifiLink(30, -85, 72.0),
                     test=speed_test(connection='wifi'))
    page.start.click()
    idle(qtbot, page)
    row = page.rows[logic.WIFI]
    assert not row.name.isHidden() and row.badge.status == Status.WARNING
    assert 'Signal 30 % (-85 dBm)' in row.numbers.text()
    assert page.header.status == Status.WARNING


def test_rows_after_the_cause_say_not_checked(qtbot, isolated_data, fake_ps, monkeypatch):
    page = make_page(qtbot, isolated_data, fake_ps, monkeypatch, replies={ROUTER: [PingResult(True, 1.0)],
                                                                          PUBLIC: [PingResult(False)]})
    page.start.click()
    idle(qtbot, page)
    assert ' '.join(t for t in (page.header.sentence.text(), page.header.summary.text()) if t) == texts.INTERNET_DOWN
    assert page.rows['dns'].state.text() == texts.NOT_CHECKED and page.rows['dns'].finding.text() == texts.SKIPPED
    assert page.rows['internet'].badge.status == Status.CRITICAL


def test_cancel_stops_a_running_check(qtbot, isolated_data, fake_ps, monkeypatch):
    started = threading.Event()

    def slow_test(system, settings, job, history=None):
        started.set()
        while True:
            job.token.check()
            time.sleep(0.01)

    page = make_page(qtbot, isolated_data, fake_ps, monkeypatch, test=slow_test)
    page.start.click()
    qtbot.waitUntil(started.is_set, timeout=5000)
    qtbot.waitUntil(lambda: page.rows['speed'].state.text() == texts.CHECKING, timeout=5000)
    page.cancel.click()
    idle(qtbot, page)
    assert page.message.text() == texts.CANCELLED and page.header.isHidden()
    assert page.rows['speed'].state.text() == texts.NOT_CHECKED
    assert page.rows['dns'].badge.status == Status.GOOD               # what finished stays


def test_an_unexpected_failure_is_explained_and_the_page_keeps_working(qtbot, isolated_data, fake_ps, monkeypatch):
    def broken(system, settings, job, history=None):
        raise ValueError('a bug')

    page = make_page(qtbot, isolated_data, fake_ps, monkeypatch, test=broken)
    page.start.click()
    idle(qtbot, page)
    assert page.state.kind == 'error' and 'could not finish' in page.state.title.text()
    assert 'a bug' in page.state.sentence.text()
    assert page.start.isEnabled()


def test_closing_the_window_cancels_the_check(qtbot, isolated_data, fake_ps, monkeypatch):
    def slow_test(system, settings, job, history=None):
        while True:
            job.token.check()
            time.sleep(0.01)

    page = make_page(qtbot, isolated_data, fake_ps, monkeypatch, test=slow_test)
    page.start.click()
    qtbot.waitUntil(lambda: page.rows['speed'].state.text() == texts.CHECKING, timeout=5000)
    page.stop()
    idle(qtbot, page)
    assert page.job.state == 'cancelled'


def test_the_page_in_spanish(qtbot, isolated_data, fake_ps, monkeypatch):
    from core import language
    language.use(language.SPANISH)
    try:
        page = make_page(qtbot, isolated_data, fake_ps, monkeypatch, installed=False)
        assert page.start.text().strip() == '¿Por qué mi internet está lento?'
        page.start.click()
        idle(qtbot, page)
        assert page.header.sentence.text().startswith('No se encontró ningún problema')
        assert page.rows['speed'].finding.text().startswith('Sin medir')
    finally:
        language.use(language.ENGLISH)
