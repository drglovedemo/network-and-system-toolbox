"""Speed test: reading the program's saved output, the verdict rules, a whole test with a fake program and fake
clock (saved in the history), the page, the server picker in Settings. Nothing here connects to the network."""
from __future__ import annotations

import json

import pytest

from core import history as histories
from core import paths
from core.cancel import CancelToken
from core.errors import Cancelled, HealthError
from core.history import History, SpeedRow
from core.platform.windows import WindowsPlatform
from core.verdict import Status
from features.speedtest import logic

# ----- what librespeed-cli 1.0.15 printed (saved from a real run, shortened) -----
RESULT = {'timestamp': '2026-12-12T13:21:58.7929453-06:00',
          'server': {'name': 'Atlanta, United States (Clouvider)', 'url': 'https://atl.speedtest.clouvider.net/backend'},
          'client': {'ip': '203.0.113.7', 'hostname': '', 'city': '', 'region': '', 'country': '', 'loc': '',
                     'org': 'Example ISP', 'postal': '', 'timezone': ''},
          'bytes_sent': 698351616, 'bytes_received': 1328528702, 'ping': 34.92, 'jitter': 0.9, 'upload': 358.11,
          'download': 681.25, 'share': '', 'tls': {'version': 'TLS 1.3', 'cipher': 'TLS_AES_128_GCM_SHA256'}}
STREAM = [
    '{"event":"phase","phase":"ping"}',
    '{"event":"phase","phase":"download"}',
    '{"event":"progress","phase":"download","seconds":1,"mbps":623.12,"progress":6}',
    '{"event":"progress","phase":"download","seconds":15,"mbps":681.23,"progress":100}',
    '{"event":"phase","phase":"upload"}',
    '{"event":"progress","phase":"upload","seconds":1,"mbps":230.52,"progress":6}',
    '{"event":"progress","phase":"upload","seconds":15,"mbps":358.11,"progress":100}',
    json.dumps({'event': 'result', 'reports': [RESULT]}),
]
SERVER_LIST = '''librespeed-cli v1.0.15 (built on 2026-11-17T04:24:34Z)
https://github.com/librespeed/speedtest-cli
Retrieving server list from https://librespeed.org/backend-servers/servers.php
51: Amsterdam, Netherlands (Clouvider) (https://ams.speedtest.clouvider.net/backend)  [Sponsor: Clouvider @ https://www.clouvider.co.uk/]
74: Poznan, Poland (INEA) (https://speedtest.kamilszczepanski.com)  [Sponsor: Kamil Szczepa?ski @ https://x.pl]
'''


class FakeJob:
    """Stands in for core.jobs.Job: collects what the test reports."""

    def __init__(self):
        self.token = CancelToken()
        self.reports, self.logs = [], []

    def report(self, progress=None, message=None):
        self.reports.append((progress, message))

    def log(self, text):
        self.logs.append(text)


def make_row(**kwargs) -> SpeedRow:
    values = dict(time=1_800_000_000, connection='wifi', server='Atlanta', download=100.0, upload=40.0, ping=20.0,
                  jitter=2.0)
    values.update(kwargs)
    return SpeedRow(**values)


def fake_system(tmp_path, *, stdout=STREAM, stderr=(), code=0, installed=True, connection='wired', seen=None):
    """A Windows platform whose helper program 'prints' the given lines."""
    def streamer(args, *, on_stdout=None, on_stderr=None, cancel=None):
        if seen is not None:
            seen.append([str(a) for a in args])
        for line in stdout:
            on_stdout(line)
        for line in stderr:
            on_stderr(line)
        return code

    system = WindowsPlatform(ps=object(), env={}, which=lambda name: None, streamer=streamer)
    system.connection_type = lambda: connection
    if installed:
        paths.programs_dir().mkdir(parents=True, exist_ok=True)
        (paths.programs_dir() / 'librespeed-cli.exe').write_bytes(b'fake')
    return system


# ----- reading the program's output -----

def test_events_are_read_and_stray_lines_ignored():
    assert logic.read_event('{"event":"phase","phase":"ping"}') == {'event': 'phase', 'phase': 'ping'}
    assert logic.read_event('Retrieving server list…') is None
    assert logic.read_event('[1, 2]') is None
    assert logic.read_event('') is None


def test_the_server_list_is_read_without_the_banner():
    assert logic.read_servers(SERVER_LIST) == [('51', 'Amsterdam, Netherlands (Clouvider)'),
                                               ('74', 'Poznan, Poland (INEA)')]
    assert logic.read_servers('') == []


def test_the_report_becomes_a_history_row_without_the_clients_address():
    row = logic.row_from_report(RESULT, 'wifi', 1_800_000_000.7)
    assert row == SpeedRow(1_800_000_000, 'wifi', 'Atlanta, United States (Clouvider)', 681.25, 358.11, 34.92, 0.9)
    assert '203.0.113.7' not in repr(row) and 'Example ISP' not in repr(row)


@pytest.mark.parametrize('report', [{}, {**RESULT, 'download': 0, 'upload': 0}, {**RESULT, 'ping': 'fast'},
                                    {**RESULT, 'download': None}])
def test_a_report_without_numbers_is_a_plain_failure(report):
    with pytest.raises(HealthError, match='measured nothing'):
        logic.row_from_report(report, 'wifi', 1.0)


def test_a_missing_server_name_gets_a_plain_one():
    row = logic.row_from_report({**RESULT, 'server': {}}, 'wired', 1.0)
    assert row.server == 'unknown server'


# ----- the verdict -----

def test_a_fast_connection_is_fine_for_everything():
    result = logic.assess(make_row(download=300, upload=100, ping=15, jitter=2))
    assert result.verdict.status == Status.GOOD
    assert result.verdict.text == ('Your connection is fine for browsing and email, HD video, video calls, online '
                                   'games and 4K video.')
    assert result.details == ()


def test_not_enough_for_some_things_names_them_and_says_why():
    result = logic.assess(make_row(download=8, upload=1.2, ping=20, jitter=2))
    assert result.verdict.status == Status.WARNING             # video calls need 3 Mbps up
    assert result.verdict.text == ('Your connection is fine for browsing and email, HD video and online games, but '
                                   'not for video calls and 4K video.')
    assert any('video calls' in line and 'upload is 1.2 Mbps, it needs 3' in line for line in result.details)


def test_only_games_and_4k_missing_is_not_a_warning():
    result = logic.assess(make_row(download=20, upload=10, ping=90, jitter=5))
    assert result.verdict.status == Status.GOOD
    assert 'not for online games and 4K video' in result.verdict.text


def test_too_slow_for_anything_is_critical():
    result = logic.assess(make_row(download=0.6, upload=0.2, ping=40, jitter=2))
    assert result.verdict.status == Status.CRITICAL
    assert 'too slow' in result.verdict.text


@pytest.mark.parametrize('changes, status', [
    ({'download': logic.BROWSING_DOWN, 'upload': logic.BROWSING_UP}, Status.WARNING),      # browsing only
    ({'download': logic.BROWSING_DOWN - 0.01, 'upload': logic.BROWSING_UP}, Status.CRITICAL),
    ({'ping': logic.CALLS_PING}, Status.GOOD),                    # calls still fine; only online games fall short
    ({'ping': logic.CALLS_PING + 1}, Status.WARNING),             # video calls fall short
    ({'ping': logic.BROWSING_PING}, Status.WARNING),
    ({'ping': logic.BROWSING_PING + 1}, Status.CRITICAL),
    ({'jitter': logic.CALLS_JITTER + 1}, Status.WARNING)])
def test_the_limits_are_where_the_named_constants_say(changes, status):
    base = dict(download=50.0, upload=20.0, ping=20.0, jitter=2.0)
    base.update(changes)
    assert logic.assess(make_row(**base)).verdict.status == status


def test_verdict_words_in_spanish(in_language):
    text = logic.assess(make_row(download=8, upload=1.2)).verdict.text
    assert ('pero no para' in text) == (in_language == 'es-MX')


def test_the_fast_connection_note_applies_from_the_named_speed():
    assert not logic.under_reporting_note(make_row(download=logic.FAST_CONNECTION_MBPS - 1, upload=10))
    assert logic.under_reporting_note(make_row(download=10, upload=logic.FAST_CONNECTION_MBPS))


def test_numbers_in_words():
    assert [logic.format_mbps(v) for v in (0.62, 9.96, 681.25)] == ['0.6', '10.0', '681']
    assert logic.join_words(['a']) == 'a' and logic.join_words(['a', 'b']) == 'a and b'
    assert logic.join_words(['a', 'b', 'c']) == 'a, b and c'


def test_summary_uses_the_middle_value():
    rows = [make_row(time=i, download=d) for i, d in enumerate((10, 20, 1000))]
    assert logic.summarise(rows).download == 20 and logic.summarise(rows).count == 3
    assert logic.summarise([]) == logic.Summary(0, None, None, None)


def test_range_start():
    assert logic.since_for('all', 5000) == 0
    assert logic.since_for('30', 40 * histories.DAY) == 10 * histories.DAY


# ----- a whole test with a fake program -----

def test_a_test_runs_reports_progress_and_is_saved(tmp_path):
    seen, job = [], FakeJob()
    system = fake_system(tmp_path, seen=seen)
    history = History(tmp_path / 'h.db', clock=lambda: 1_800_000_100.0)
    outcome = logic.run_test(system, None, job, history, clock=lambda: 1_800_000_050.4)
    assert seen[0][1:] == ['--json-stream', '--concurrent', '6']      # automatic server: no --server
    assert outcome.row == SpeedRow(1_800_000_050, 'wired', 'Atlanta, United States (Clouvider)', 681.25, 358.11,
                                   34.92, 0.9)
    assert outcome.assessment.verdict.status == Status.GOOD and outcome.saved_problem == ''
    assert history.speedtests(0) == [outcome.row]
    progress = [p for p, _ in job.reports]
    assert progress[0] == 0.0 and progress == sorted(progress) and progress[-1] == 100.0
    assert any('Measuring download… 681 Mbps' in (m or '') for _, m in job.reports)


def test_a_server_picked_in_settings_is_passed_on(tmp_path, isolated_data):
    isolated_data.set('speedtest_server', '74')
    seen = []
    logic.run_test(fake_system(tmp_path, seen=seen), isolated_data, FakeJob(), None, clock=lambda: 1.0)
    assert seen[0][1:] == ['--json-stream', '--concurrent', '6', '--server', '74']


def test_a_bad_server_setting_means_automatic(isolated_data):
    isolated_data.set('speedtest_server', '--exclude')
    assert logic.chosen_server(isolated_data) == ''


def test_without_the_program_the_test_says_so(tmp_path):
    with pytest.raises(HealthError, match='not installed'):
        logic.run_test(fake_system(tmp_path, installed=False), None, FakeJob(), None)


def test_a_program_that_fails_gives_a_plain_message_with_its_last_words(tmp_path):
    system = fake_system(tmp_path, stdout=['{"event":"phase","phase":"ping"}'],
                         stderr=['Retrieving server list', 'Error: no route to host'], code=1)
    with pytest.raises(HealthError) as caught:
        logic.run_test(system, None, FakeJob(), None)
    assert 'could not finish' in str(caught.value) and 'no route to host' in str(caught.value)


def test_a_program_that_says_nothing_at_all_is_still_explained(tmp_path):
    with pytest.raises(HealthError, match='code 3'):
        logic.run_test(fake_system(tmp_path, stdout=[], code=3), None, FakeJob(), None)


def test_cancel_stops_the_test_and_saves_nothing(tmp_path):
    def streamer(args, *, on_stdout=None, on_stderr=None, cancel=None):
        on_stdout(STREAM[0])
        cancel.cancel()
        cancel.check()

    system = fake_system(tmp_path)
    system.streamer = streamer
    history = History(tmp_path / 'h.db')
    with pytest.raises(Cancelled):
        logic.run_test(system, None, FakeJob(), history)
    assert history.speedtests(0) == []


def test_a_history_that_cannot_be_written_is_reported_not_fatal(tmp_path):
    blocked = tmp_path / 'file'
    blocked.write_text('x')
    outcome = logic.run_test(fake_system(tmp_path), None, FakeJob(), History(blocked / 'h.db'))
    assert outcome.row.download == 681.25 and 'could not be used' in outcome.saved_problem


def test_running_a_test_prunes_old_history(tmp_path):
    history = History(tmp_path / 'h.db', clock=lambda: 1_800_000_000.0)
    history.add_speedtest(make_row(time=1_800_000_000 - 400 * histories.DAY))
    logic.run_test(fake_system(tmp_path), None, FakeJob(), history, clock=lambda: 1_800_000_000.0)
    assert [r.time for r in history.speedtests(0)] == [1_800_000_000]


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
