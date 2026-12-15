"""Public IP and leak check: reading the outside service's answer, asking it (a fake opener: no connection is ever made),
judging VPN and DNS from this computer's routes, the plain verdicts, nothing saved, and the page. Addresses are the
documentation ranges (192.0.2.x, 198.51.100.x, 203.0.113.x)."""
from __future__ import annotations

import io
import socket
import ssl
import threading
import urllib.error

import pytest

from core import paths
from core.errors import Cancelled
from core.platform import (NO_DNS, NO_GATEWAY, NOT_SUPPORTED, ROUTE_LOCAL, ROUTE_NORMAL, ROUTE_VPN, Unavailable)
from core.platform.common import BasePlatform
from core.verdict import Status
from features.public_ip import logic, texts

IP = '203.0.113.7'
TRACE = f'fl=1f23\nh=1.1.1.1\nip={IP}\nts=1765500000.0\nvisit_scheme=https\nuag=Health-Multitool\ncolo=QRO\nsliver=none\nhttp=http/2\nloc=MX\ntls=TLSv1.3\nsni=off\nwarp=off\ngateway=off\nrbi=off\nkex=X25519\n'
HOME_DNS, VPN_DNS = '192.0.2.53', '10.64.0.1'


class Computer(BasePlatform):
    """A computer whose routes are a table: ``routes[address]`` = ROUTE_* or an Unavailable."""

    def __init__(self, routes, dns=(HOME_DNS,), **kwargs):
        super().__init__(**kwargs)
        self.routes, self.dns = routes, dns

    def route_to(self, address):
        return self.routes.get(address, Unavailable(NO_GATEWAY))

    def dns_servers(self):
        return list(self.dns) if self.dns else Unavailable(NO_DNS)


NO_VPN = lambda: Computer({logic.SERVICE_HOST: ROUTE_NORMAL, HOME_DNS: ROUTE_NORMAL})                    # noqa: E731
VPN_OK = lambda: Computer({logic.SERVICE_HOST: ROUTE_VPN, VPN_DNS: ROUTE_VPN}, dns=(VPN_DNS,))          # noqa: E731
VPN_LEAKING = lambda dns=(VPN_DNS, HOME_DNS): Computer({logic.SERVICE_HOST: ROUTE_VPN, VPN_DNS: ROUTE_VPN,   # noqa: E731
                                                       HOME_DNS: ROUTE_NORMAL}, dns=dns)


def says(text=TRACE):
    return lambda: text


def failing(code):
    def get():
        raise logic.ServiceProblem(code)
    return get


# ----- reading the service's answer -----

def test_the_answer_is_read_by_its_key_value_lines():
    assert logic.parse_trace(TRACE) == logic.Outside(IP, 'MX', 'off')


@pytest.mark.parametrize('text, expected', [
    (f'ip={IP}\nwarp=on\n', logic.Outside(IP, '', 'on')),
    (f'ip={IP}\nwarp=plus\nloc=us\n', logic.Outside(IP, 'us', 'plus')),
    ('ip=2001:db8::7\nloc=MX\n', logic.Outside('2001:db8::7', 'MX', '')),
    (f'ip={IP}\nloc=Mexico\nwarp=maybe\n', logic.Outside(IP, '', ''))])      # an odd country or warp value is left out
def test_odd_optional_values_are_left_out(text, expected):
    assert logic.parse_trace(text) == expected


@pytest.mark.parametrize('text', ['', 'hello', 'ip=\n', 'ip=not-an-address\n', 'loc=MX\nwarp=off\n', '<html>blocked</html>'])
def test_an_answer_without_a_real_ip_is_a_bad_answer(text):
    with pytest.raises(logic.ServiceProblem) as error:
        logic.parse_trace(text)
    assert error.value.code == 'bad_answer'


# ----- asking the service (a fake opener) -----

class Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def test_the_question_goes_to_cloudflare_with_the_program_name_and_nothing_else():
    seen = []

    def opener(request, timeout):
        seen.append((request.full_url, dict(request.header_items()), timeout, request.data))
        return Answer(TRACE.encode())
    assert logic.fetch(opener=opener) == TRACE
    url, headers, timeout, data = seen[0]
    assert url == 'https://1.1.1.1/cdn-cgi/trace' and headers == {'User-agent': 'Health-Multitool'}
    assert timeout == logic.TIMEOUT and data is None                         # a plain GET: nothing is sent in a body


@pytest.mark.parametrize('error, code', [
    (urllib.error.HTTPError('u', 403, 'Forbidden', {}, None), 'refused'),
    (urllib.error.URLError(TimeoutError('timed out')), 'timeout'),
    (TimeoutError('timed out'), 'timeout'),
    (socket.timeout('timed out'), 'timeout'),
    (urllib.error.URLError(ssl.SSLError('certificate verify failed')), 'secure'),
    (urllib.error.URLError(OSError('Network is unreachable')), 'offline'),
    (ConnectionResetError('reset'), 'offline')])
def test_every_failure_to_ask_becomes_a_plain_code(error, code):
    def opener(request, timeout):
        raise error
    with pytest.raises(logic.ServiceProblem) as problem:
        logic.fetch(opener=opener)
    assert problem.value.code == code and code in texts.FETCH_ERRORS


def test_only_a_small_answer_is_read():
    class Big(Answer):
        def read(self, size=-1):
            assert 0 < size <= 8192
            return super().read(size)
    logic.fetch(opener=lambda request, timeout: Big(b'x' * 100000))


# ----- the verdicts -----

def judged(system, get=None):
    return logic.run(system, get=get or says())


def rows(result):
    return {row.key: row for row in result.rows}


def test_without_a_vpn_it_says_so_and_shows_the_ip():
    result = judged(NO_VPN())
    assert result.verdict.status == Status.GOOD
    assert result.verdict.text == f'No VPN seems to be on. The internet sees you at {IP}.'
    by = rows(result)
    assert (by['ip'].value, by['ip'].detail) == (IP, 'Country: MX')
    assert by['vpn'].value == texts.VPN_OFF and by['vpn'].verdict.status == Status.GOOD
    assert by['dns'].value == texts.DNS_NO_VPN and HOME_DNS in by['dns'].detail
    assert 'only some of your traffic' in by['vpn'].detail                 # the limit of the check is said


def test_a_vpn_with_its_dns_inside_is_good():
    result = judged(VPN_OK())
    assert result.verdict.status == Status.GOOD and 'DNS questions go through it' in result.verdict.text
    by = rows(result)
    assert by['vpn'].value == texts.VPN_ON and by['dns'].value == texts.DNS_THROUGH_VPN
    assert by['dns'].detail == f'{VPN_DNS}: through the VPN'


def test_a_dns_server_reached_outside_the_vpn_is_a_leak():
    result = judged(VPN_LEAKING())
    assert result.verdict.status == Status.WARNING
    assert f'DNS server {HOME_DNS} through your normal connection' in result.verdict.text
    assert 'DNS leak' in result.verdict.text
    dns = rows(result)['dns']
    assert dns.value == texts.DNS_OUTSIDE and dns.verdict.status == Status.WARNING
    assert dns.detail.splitlines() == [f'{VPN_DNS}: through the VPN', f'{HOME_DNS}: through your normal connection']


def test_several_leaking_servers_are_all_named():
    system = Computer({logic.SERVICE_HOST: ROUTE_VPN, HOME_DNS: ROUTE_NORMAL, '192.0.2.54': ROUTE_NORMAL},
                      dns=(HOME_DNS, '192.0.2.54'))
    text = judged(system).verdict.text
    assert f'DNS servers {HOME_DNS}, 192.0.2.54 through' in text


def test_dns_handled_by_a_program_on_the_computer_cannot_be_judged():
    system = Computer({logic.SERVICE_HOST: ROUTE_VPN, '127.0.0.1': ROUTE_LOCAL}, dns=('127.0.0.1',))
    result = judged(system)
    assert result.verdict.status == Status.LIMITED and 'cannot tell where your DNS questions go out' in result.verdict.text
    assert rows(result)['dns'].verdict.status == Status.LIMITED
    assert rows(result)['dns'].detail == '127.0.0.1: handled by a program on this computer'


def test_a_server_the_computer_cannot_place_is_limited_unless_another_one_leaks():
    system = Computer({logic.SERVICE_HOST: ROUTE_VPN, VPN_DNS: ROUTE_VPN}, dns=(VPN_DNS, '2001:db8::53'))
    assert judged(system).verdict.status == Status.LIMITED
    leaking = Computer({logic.SERVICE_HOST: ROUTE_VPN, HOME_DNS: ROUTE_NORMAL}, dns=('2001:db8::53', HOME_DNS))
    assert judged(leaking).verdict.status == Status.WARNING


def test_a_computer_without_dns_servers_is_limited():
    result = judged(Computer({logic.SERVICE_HOST: ROUTE_VPN}, dns=()))
    assert result.verdict.status == Status.LIMITED and rows(result)['dns'].detail == texts.NO_DNS


def test_a_computer_that_cannot_tell_if_a_vpn_is_on_says_so():
    result = judged(Computer({}, dns=(HOME_DNS,)))
    assert result.verdict.status == Status.LIMITED and 'does not say whether a VPN is on' in result.verdict.text
    by = rows(result)
    assert by['vpn'].value == texts.VPN_UNKNOWN and by['dns'].verdict.status == Status.LIMITED
    assert by['ip'].value == IP                                           # the public IP is still shown


def test_cloudflare_warp_counts_as_a_vpn_but_its_dns_cannot_be_judged():
    result = judged(NO_VPN(), says(TRACE.replace('warp=off', 'warp=on')))
    by = rows(result)
    assert by['vpn'].value == texts.VPN_ON and by['vpn'].detail == texts.VPN_WARP_DETAIL
    assert 'Cloudflare WARP is on' in by['ip'].detail
    assert by['dns'].verdict.text == texts.DNS_WARP and result.verdict.status == Status.LIMITED


@pytest.mark.parametrize('code', sorted(texts.FETCH_ERRORS))
def test_when_the_service_cannot_be_asked_the_rest_is_still_shown(code):
    result = judged(NO_VPN(), failing(code))
    assert result.verdict.status == Status.WARNING and result.verdict.text == texts.FETCH_ERRORS[code]
    by = rows(result)
    assert by['ip'].value == texts.NOT_READ and by['ip'].verdict.status == Status.WARNING
    assert by['vpn'].value == texts.VPN_OFF and by['dns'].value == texts.DNS_NO_VPN


def test_a_leak_is_said_first_even_when_the_service_cannot_be_asked():
    result = judged(VPN_LEAKING(), failing('offline'))
    assert 'DNS leak' in result.verdict.text and rows(result)['ip'].verdict.status == Status.WARNING


# ----- the whole job -----

def test_the_check_asks_the_service_once_and_the_routing_of_the_path_it_takes():
    asked = []
    system = VPN_OK()
    original = system.route_to
    system.route_to = lambda address: (asked.append(address), original(address))[1]
    judged(system, lambda: asked.append('service') or TRACE)
    assert asked.count('service') == 1 and asked[0] == logic.SERVICE_HOST


def test_cancel_before_the_question_sends_nothing():
    sent = []

    def check():
        raise Cancelled()
    with pytest.raises(Cancelled):
        logic.run(NO_VPN(), check=check, get=lambda: sent.append(1) or TRACE)
    assert sent == []


def test_nothing_is_saved_anywhere():
    judged(VPN_LEAKING())
    assert not paths.history_db().exists()


def test_the_default_question_is_the_real_one_and_tests_replace_it(monkeypatch):
    monkeypatch.setattr(logic, 'fetch', lambda: TRACE)
    assert logic.run(NO_VPN()).rows[0].value == IP


def test_every_verdict_row_and_error_exists_in_spanish(in_language):
    cases = [judged(NO_VPN()), judged(VPN_OK()), judged(VPN_LEAKING()), judged(Computer({}, dns=(HOME_DNS,))),
             judged(Computer({logic.SERVICE_HOST: ROUTE_VPN, '127.0.0.1': ROUTE_LOCAL}, dns=('127.0.0.1',))),
             judged(NO_VPN(), says(TRACE.replace('warp=off', 'warp=on'))),
             judged(Computer({logic.SERVICE_HOST: ROUTE_VPN, HOME_DNS: ROUTE_NORMAL, '192.0.2.54': ROUTE_NORMAL},
                             dns=(HOME_DNS, '192.0.2.54')))]
    cases += [judged(NO_VPN(), failing(code)) for code in texts.FETCH_ERRORS]
    for result in cases:
        assert result.verdict.text and '{' not in result.verdict.text
        for row in result.rows:
            assert row.name and row.verdict.text and '{' not in row.detail + row.value


# ----- the page -----

@pytest.fixture
def make_page(qtbot, isolated_data):
    from core.context import Context
    from core.jobs import JobManager
    from features.public_ip import ui
    managers = []

    def make(system):
        manager = JobManager()
        managers.append(manager)
        widget = ui.PublicIpPage(Context(isolated_data, manager, system))
        qtbot.addWidget(widget)
        return widget
    yield make
    qtbot.waitUntil(lambda: not any(m.active() for m in managers), timeout=5000)


def finish(qtbot, page):
    qtbot.waitUntil(lambda: page.job is not None and not page.job.active and page.check_button.isEnabled(), timeout=5000)


def test_the_page_says_what_it_will_contact_before_anything_is_sent(qtbot, make_page, monkeypatch):
    monkeypatch.setattr(logic, 'fetch', lambda: pytest.fail('nothing may be asked before the button is clicked'))
    page = make_page(NO_VPN())
    assert 'Cloudflare (1.1.1.1)' in page.state.sentence.text() and 'Nothing is saved' in page.state.sentence.text()
    assert page.job is None and page.header.isHidden() and page.state.kind == 'empty' and page.report.isHidden()


def test_the_page_checks_when_the_button_is_clicked(qtbot, make_page, monkeypatch):
    monkeypatch.setattr(logic, 'fetch', lambda: TRACE)
    page = make_page(VPN_LEAKING())
    page.check_button.click()
    assert not page.check_button.isEnabled() and not page.cancel_button.isHidden()
    finish(qtbot, page)
    assert page.check_button.isEnabled() and page.cancel_button.isHidden() and page.state.kind != 'loading'
    assert 'DNS leak' in page.header.summary.text() and page.header.status == Status.WARNING
    assert not page.header.isHidden() and page.state.kind != 'empty' and not page.report.isHidden()
    shown = [w.text() for w in page.findChildren(type(page.verdict)) if w.text()]
    assert IP in shown and texts.VPN_ON in shown and texts.DNS_OUTSIDE in shown


def test_cancel_frees_the_page_and_shows_nothing(qtbot, make_page, monkeypatch):
    release = threading.Event()
    monkeypatch.setattr(logic, 'fetch', lambda: release.wait(5) and TRACE)
    page = make_page(NO_VPN())
    page.check_button.click()
    qtbot.waitUntil(lambda: page.job.state == 'running', timeout=2000)
    page.cancel_button.click()
    release.set()
    finish(qtbot, page)
    assert page.job.state == 'cancelled' and page.header.isHidden() and page.state.kind == 'empty'


def test_a_check_that_breaks_shows_a_plain_message(qtbot, make_page, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError('boom')
    monkeypatch.setattr(logic, 'run', broken)
    page = make_page(NO_VPN())
    page.check_button.click()
    finish(qtbot, page)
    assert page.state.kind == 'error' and page.header.isHidden() and page.check_button.isEnabled()
    assert texts.TRY_AGAIN in page.check_button.text() and page.report.isHidden()


def test_the_page_works_in_spanish(qtbot, make_page, monkeypatch, in_language):
    monkeypatch.setattr(logic, 'fetch', lambda: TRACE)
    page = make_page(NO_VPN())
    page.check_button.click()
    finish(qtbot, page)
    assert page.verdict.text() and '{' not in page.verdict.text()


# ----- light / dark: nothing keeps a colour from the mode it was built in (DESIGN.md hard rule) -----

def test_the_page_after_a_light_dark_switch_looks_like_a_fresh_dark_build(qtbot, make_page):
    from PySide6.QtWidgets import QApplication
    from core import appearance
    from core.verdict import Verdict  # noqa: F401 (some builds use it)
    manager = appearance.manager()
    manager.start(QApplication.instance(), None)

    def build():
        page = make_page(NO_VPN())
        page.show_result(logic.judge(logic.Outside('198.51.100.23', 'ZZ'), '', ROUTE_VPN,
                                     [('192.0.2.1', ROUTE_NORMAL)]))
        page.resize(900, 640)
        return page

    def grab(page):
        QApplication.processEvents()
        return page.grab().toImage()
    try:
        light = build()
        first = grab(light)
        manager.set_choice('dark')
        QApplication.processEvents()
        dark = build()
        assert grab(light) == grab(dark), 'a colour stayed from light mode'
        assert grab(light) != first
    finally:
        manager.set_choice('light')
        manager.settings = None
