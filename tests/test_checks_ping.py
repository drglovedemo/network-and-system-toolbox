"""The ping rules (``core.checks.ping``, shared by the Latency monitor and the slow-internet wizard): numbers in words,
statistics over pings, the thresholds and the targets from Settings. No network."""
from __future__ import annotations

import pytest

from core.checks import format_mbps, format_ms, format_percent, ping
from core.platform import NO_GATEWAY, PING_TIMEOUT, PingResult, Unavailable
from core.platform.common import BasePlatform
from core.verdict import Status

OK = lambda ms: PingResult(True, ms)           # noqa: E731
LOST = PingResult(False, None, PING_TIMEOUT)


def pings(*items):
    """OK(ms) for numbers, LOST for None: oldest first."""
    return [LOST if item is None else OK(item) for item in items]


@pytest.mark.parametrize('value, text', [(0.4, '0.4'), (9.96, '10.0'), (10.4, '10'), (123.6, '124')])
def test_delay_in_words(value, text):
    assert format_ms(value) == text


@pytest.mark.parametrize('value, text', [(0, '0'), (1.7, '1.7'), (5.0, '5'), (12.4, '12'), (100, '100')])
def test_loss_in_words(value, text):
    assert format_percent(value) == text


def test_no_pings_no_stats():
    assert ping.stats_of([]) is None


def test_stats_count_loss_and_average():
    stats = ping.stats_of(pings(10, None, 20, None))
    assert (stats.sent, stats.lost, stats.loss, stats.average, stats.latest) == (4, 2, 50.0, 15.0, None)
    assert not stats.down


def test_down_needs_five_pings_in_a_row_without_an_answer():
    assert not ping.stats_of(pings(5, 5, None, None, None, None)).down      # only four in a row
    assert ping.stats_of(pings(5, None, None, None, None, None)).down
    assert not ping.stats_of(pings(None, None, None)).down                  # too few to say


@pytest.mark.parametrize('lost, status', [(0, Status.GOOD), (1, Status.GOOD), (2, Status.WARNING),
                                          (5, Status.WARNING), (6, Status.CRITICAL)])
def test_loss_rule_over_sixty_pings(lost, status):
    items = [None] * lost + [5] * (60 - lost)
    items = items[::2] + items[1::2]          # spread out, so it is never five lost pings in a row
    assert ping.status_for(ping.ROUTER, ping.stats_of(pings(*items))) == status


@pytest.mark.parametrize('key, ms, status', [
    (ping.ROUTER, 29.9, Status.GOOD), (ping.ROUTER, 30, Status.WARNING), (ping.ROUTER, 99, Status.WARNING),
    (ping.ROUTER, 100, Status.CRITICAL),
    (ping.PUBLIC, 99, Status.GOOD), (ping.PUBLIC, 100, Status.WARNING), (ping.PUBLIC, 249, Status.WARNING),
    (ping.PUBLIC, 250, Status.CRITICAL)])
def test_delay_rule_differs_for_the_router_and_the_internet(key, ms, status):
    assert ping.status_for(key, ping.stats_of(pings(*[ms] * 60))) == status


def test_speed_in_words():
    assert [format_mbps(v) for v in (0.62, 9.96, 681.25)] == ['0.6', '10.0', '681']


class Gateway(BasePlatform):
    def __init__(self, fake_ps, gateway):
        super().__init__(ps=fake_ps)
        self.gateway = gateway

    def default_gateway(self):
        return self.gateway


@pytest.mark.parametrize('typed, expected', [('', '192.168.1.1'), ('10.0.0.138', '10.0.0.138'),
                                             ('my router', '192.168.1.1'), (None, '192.168.1.1')])
def test_the_router_is_the_typed_one_or_the_computers_own(fake_ps, typed, expected):
    system = Gateway(fake_ps, '192.168.1.1')
    assert ping.router_address(system, {ping.ROUTER_KEY: typed}) == expected
    assert ping.typed_router(system, {ping.ROUTER_KEY: typed}) == ('' if expected == '192.168.1.1' else expected)


def test_no_router_known_is_said_with_the_reason(fake_ps):
    assert ping.router_address(Gateway(fake_ps, Unavailable(NO_GATEWAY)), None) == Unavailable(NO_GATEWAY)


@pytest.mark.parametrize('typed, expected', [(None, '1.1.1.1'), ('9.9.9.9', '9.9.9.9'), ('', '1.1.1.1'),
                                             ('example.com', '1.1.1.1')])
def test_the_public_server_falls_back_to_the_default(fake_ps, typed, expected):
    settings = {} if typed is None else {ping.PUBLIC_KEY: typed}
    assert ping.public_address(BasePlatform(ps=fake_ps), settings) == expected
