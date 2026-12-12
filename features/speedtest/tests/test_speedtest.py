"""Speed test, the parts only this tool has: the server list, the fast-connection note and the history summary.
Running a test and its verdict are tested in tests/test_checks_speed.py (core.checks.speed). No network."""
from __future__ import annotations

import pytest

from core import history as histories
from core.errors import HealthError
from features.speedtest import logic
from tests.test_checks_speed import RESULT, STREAM, FakeJob, fake_system, make_row  # noqa: F401 (the page tests use them)

# ----- what librespeed-cli 1.0.15 printed for --list (saved from a real run, shortened) -----
SERVER_LIST = '''librespeed-cli v1.0.15 (built on 2026-11-17T04:24:34Z)
https://github.com/librespeed/speedtest-cli
Retrieving server list from https://librespeed.org/backend-servers/servers.php
51: Amsterdam, Netherlands (Clouvider) (https://ams.speedtest.clouvider.net/backend)  [Sponsor: Clouvider @ https://www.clouvider.co.uk/]
74: Poznan, Poland (INEA) (https://speedtest.kamilszczepanski.com)  [Sponsor: Kamil Szczepa?ski @ https://x.pl]
'''


# ----- reading the program's output -----


def test_the_server_list_is_read_without_the_banner():
    assert logic.read_servers(SERVER_LIST) == [('51', 'Amsterdam, Netherlands (Clouvider)'),
                                               ('74', 'Poznan, Poland (INEA)')]
    assert logic.read_servers('') == []


# ----- the verdict -----


def test_the_fast_connection_note_applies_from_the_named_speed():
    assert not logic.under_reporting_note(make_row(download=logic.FAST_CONNECTION_MBPS - 1, upload=10))
    assert logic.under_reporting_note(make_row(download=10, upload=logic.FAST_CONNECTION_MBPS))


def test_summary_uses_the_middle_value():
    rows = [make_row(time=i, download=d) for i, d in enumerate((10, 20, 1000))]
    assert logic.summarise(rows).download == 20 and logic.summarise(rows).count == 3
    assert logic.summarise([]) == logic.Summary(0, None, None, None)


def test_range_start():
    assert logic.since_for('all', 5000) == 0
    assert logic.since_for('30', 40 * histories.DAY) == 10 * histories.DAY


# ----- a whole test with a fake program -----


def test_the_server_list_job(tmp_path):
    seen = []
    system = fake_system(tmp_path)
    system.streamer = lambda args, *, on_stdout=None, on_stderr=None, cancel=None: (
        seen.append([str(a) for a in args]), [on_stdout(l) for l in SERVER_LIST.splitlines()], 0)[-1]
    assert logic.list_servers(system) == [('51', 'Amsterdam, Netherlands (Clouvider)'), ('74', 'Poznan, Poland (INEA)')]
    assert seen[0][1:] == ['--list']
    system.streamer = lambda args, *, on_stdout=None, on_stderr=None, cancel=None: (on_stderr('timeout'), 1)[-1]
    with pytest.raises(HealthError, match='server list could not be loaded'):
        logic.list_servers(system)
