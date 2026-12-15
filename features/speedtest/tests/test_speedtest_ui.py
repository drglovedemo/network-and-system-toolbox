"""The Speed test page, its Install button and the server picker in Settings, with a fake program and a fake
download. Jobs really run on their own threads, so the tests wait for them like the window would."""
from __future__ import annotations

import hashlib
import io
import threading
import zipfile

import pytest

from core import install, language, paths, platform, programs
from core.context import Context
from core.history import History
from core.jobs import JobManager
from core.platform.windows import WindowsPlatform
from core.programs import Download
from features.speedtest import logic, texts
from features.speedtest.settings_ui import ServerSection
from features.speedtest.tests.test_speedtest import RESULT, SERVER_LIST, STREAM, make_row
from features.speedtest.ui import SpeedPage


MANAGERS: list = []


@pytest.fixture(autouse=True)
def let_jobs_end(qtbot):
    """A job still running when its test ends would touch deleted objects: wait for every job first."""
    MANAGERS.clear()
    yield
    qtbot.waitUntil(lambda: not any(m.active() for m in MANAGERS), timeout=5000)


def make_ctx(isolated_data, fake_ps, stream_lines=STREAM, installed=True, hold=None):
    """A context whose helper program 'prints' stream_lines (after ``hold`` is set, when given)."""
    def streamer(args, *, on_stdout=None, on_stderr=None, cancel=None):
        if '--list' in [str(a) for a in args]:
            for line in SERVER_LIST.splitlines():
                on_stdout(line)
            return 0
        if hold is not None:
            while not hold.wait(0.01):
                cancel.check()
        for line in stream_lines:
            on_stdout(line)
        return 0

    system = WindowsPlatform(ps=fake_ps, env={}, which=lambda name: None, streamer=streamer)
    system.connection_type = lambda: 'wired'
    platform.use(system)
    if installed:
        paths.programs_dir().mkdir(parents=True, exist_ok=True)
        (paths.programs_dir() / 'librespeed-cli.exe').write_bytes(b'fake')
    manager = JobManager()
    MANAGERS.append(manager)
    return Context(isolated_data, manager, system)


def idle(qtbot, page):
    qtbot.waitUntil(lambda: page.job is not None and not page.job.active and page.start.isEnabled(), timeout=5000)


def test_without_the_program_the_page_says_limited_and_offers_install(qtbot, isolated_data, fake_ps):
    page = SpeedPage(make_ctx(isolated_data, fake_ps, installed=False))
    qtbot.addWidget(page)
    page.show()
    assert not page.missing.isHidden() and not page.start.isEnabled()
    assert page.header.status.value == 'limited' and page.install_box is not None and page.start.isHidden()
    assert 'Install (4.1 MB)' in page.install_box.install.text()


def test_a_test_runs_shows_the_result_and_is_saved_and_charted(qtbot, isolated_data, fake_ps):
    page = SpeedPage(make_ctx(isolated_data, fake_ps))
    qtbot.addWidget(page)
    page.show()
    qtbot.waitUntil(lambda: page.start.isEnabled())
    assert page.missing.isHidden() and page.state.kind == 'empty' and 'No test yet' in page.state.sentence.text()
    assert page.header.isHidden()
    page.start.click()
    assert not page.start.isEnabled() and not page.cancel.isHidden() and page.state.kind == 'loading'
    idle(qtbot, page)
    assert page.header.sentence.text().startswith('Your connection is fine for')
    assert page.rows['download'].result.text() == '681 Mbps' and page.rows['ping'].result.text() == '35 ms'
    assert 'Atlanta, United States (Clouvider)' in page.header.meta.text() and 'cable' in page.header.meta.text()
    assert page.rows['download'].badge.status.value == 'good' and page.rows['download'].strip is not None
    assert not page.note.isHidden()                      # 681 Mbps is above the fast-connection limit
    saved = History().speedtests(0)
    assert len(saved) == 1 and saved[0].download == 681.25
    qtbot.waitUntil(lambda: page.chart.first.count() == 1)       # the chart reads the history back
    assert page.chart.second.count() == 1
    assert '1 test' in page.summary.text()


def test_a_second_test_adds_a_point_and_a_summary(qtbot, isolated_data, fake_ps):
    History().add_speedtest(make_row(time=int(__import__('time').time()) - 86400 * 3))
    page = SpeedPage(make_ctx(isolated_data, fake_ps))
    qtbot.addWidget(page)
    page.show()
    qtbot.waitUntil(lambda: page.chart.first.count() == 1)
    assert not page.header.isHidden()                    # the page opens with the last saved test
    assert page.rows['download'].result.text() == '100 Mbps'
    page.start.click()
    idle(qtbot, page)
    qtbot.waitUntil(lambda: page.chart.first.count() == 2)
    assert 'Typical: download' in page.summary.text()


def test_the_chart_switches_to_ping_and_jitter(qtbot, isolated_data, fake_ps):
    History().add_speedtest(make_row(time=int(__import__('time').time()) - 100, ping=30.0, jitter=3.0))
    page = SpeedPage(make_ctx(isolated_data, fake_ps))
    qtbot.addWidget(page)
    page.show()
    qtbot.waitUntil(lambda: page.chart.first.count() == 1)
    assert page.chart.first.at(0).y() == 100.0
    page.metric_choice.setCurrentIndex(page.metric_choice.findData('delay'))
    assert page.chart.first.at(0).y() == 30.0 and page.chart.second.at(0).y() == 3.0
    assert page.chart.y_axis.max() == 40


def test_cancel_stops_a_running_test_and_saves_nothing(qtbot, isolated_data, fake_ps):
    hold = threading.Event()                              # the fake program waits, like a real test would
    page = SpeedPage(make_ctx(isolated_data, fake_ps, hold=hold))
    qtbot.addWidget(page)
    page.show()
    page.start.click()
    qtbot.waitUntil(lambda: page.job.state == 'running')
    page.cancel.click()
    idle(qtbot, page)
    assert page.message.text() == texts.TEST_CANCELLED and page.cancel.isHidden() and page.state.kind == 'empty'
    assert History().speedtests(0) == []
    hold.set()


def test_a_failed_test_explains_itself_and_the_page_keeps_working(qtbot, isolated_data, fake_ps):
    page = SpeedPage(make_ctx(isolated_data, fake_ps, stream_lines=[]))
    qtbot.addWidget(page)
    page.show()
    page.start.click()
    idle(qtbot, page)
    assert page.state.kind == 'error' and 'could not finish' in page.state.sentence.text()
    assert page.start.isEnabled()


def test_the_page_in_spanish(qtbot, isolated_data, fake_ps):
    language.use(language.SPANISH)
    page = SpeedPage(make_ctx(isolated_data, fake_ps))
    qtbot.addWidget(page)
    page.show()
    page.start.click()
    idle(qtbot, page)
    assert page.header.sentence.text().startswith('Tu conexión está bien para')
    assert 'cable' in page.header.meta.text() and page.start.text().strip() == 'Iniciar prueba'


# ----- Install -----

def test_the_install_button_downloads_checks_and_enables_the_test(qtbot, isolated_data, fake_ps, monkeypatch):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as archive:
        archive.writestr('librespeed-cli.exe', b'FAKEPROGRAM')
    data = out.getvalue()
    spec = Download(programs.LIBRESPEED.downloads['windows'].url, hashlib.sha256(data).hexdigest(), len(data),
                    'librespeed-cli.exe')
    monkeypatch.setitem(programs.LIBRESPEED.downloads, 'windows', spec)
    asked = []

    def fake_download(url, target, progress=None, cancel=None):
        asked.append(url)
        target.write_bytes(data)
        progress(len(data), len(data))

    monkeypatch.setattr(install, 'download_file', fake_download)
    page = SpeedPage(make_ctx(isolated_data, fake_ps, installed=False))
    qtbot.addWidget(page)
    page.show()
    assert asked == []                                   # nothing is downloaded until the owner clicks
    page.install_box.install.click()
    qtbot.waitUntil(lambda: page.missing.isHidden(), timeout=5000)
    assert asked == [spec.url] and (paths.programs_dir() / 'librespeed-cli.exe').read_bytes() == b'FAKEPROGRAM'
    assert page.start.isEnabled()


def test_a_failed_install_says_why_and_can_be_tried_again(qtbot, isolated_data, fake_ps, monkeypatch):
    from core.errors import HealthError

    def broken(url, target, progress=None, cancel=None):
        raise HealthError('The download could not reach the internet (test).')

    monkeypatch.setattr(install, 'download_file', broken)
    page = SpeedPage(make_ctx(isolated_data, fake_ps, installed=False))
    qtbot.addWidget(page)
    page.show()
    box = page.install_box
    box.install.click()
    qtbot.waitUntil(lambda: box.install.isEnabled(), timeout=5000)
    assert 'Could not install librespeed-cli' in box.message.text() and 'reach the internet' in box.message.text()
    assert not page.missing.isHidden()


def test_the_setup_window_offers_install_for_the_missing_program(qtbot, isolated_data, fake_ps):
    from app.setup.window import SetupWindow
    from core.install_widget import InstallBox
    setup = SetupWindow(make_ctx(isolated_data, fake_ps, installed=False))
    qtbot.addWidget(setup)
    setup.choose_language()
    boxes = setup.programs_step.findChildren(InstallBox)
    assert len(boxes) == 1 and boxes[0].state.program.id == 'librespeed-cli'
    ready = SetupWindow(make_ctx(isolated_data, fake_ps, installed=True))
    qtbot.addWidget(ready)
    ready.choose_language()
    assert ready.programs_step.findChildren(InstallBox) == []


# ----- Settings: the server -----

def test_the_server_list_is_loaded_on_a_click_and_the_pick_is_saved(qtbot, isolated_data, fake_ps):
    section = ServerSection(make_ctx(isolated_data, fake_ps))
    qtbot.addWidget(section)
    assert section.server.count() == 1 and section.server.currentData() == ''      # nothing loaded before the click
    section.get_list.click()
    qtbot.waitUntil(lambda: section.server.count() == 3, timeout=5000)
    assert 'Poznan, Poland (INEA)' in [section.server.itemText(i) for i in range(3)]
    section.server.setCurrentIndex(section.server.findData('74'))
    assert isolated_data.get(logic.SERVER_KEY) == '74' and 'Poznan' in isolated_data.get(logic.SERVER_NAME_KEY)
    section.server.setCurrentIndex(0)
    assert isolated_data.get(logic.SERVER_KEY) == ''


def test_a_saved_server_shows_before_the_list_is_loaded(qtbot, isolated_data, fake_ps):
    isolated_data.set(logic.SERVER_KEY, '74')
    isolated_data.set(logic.SERVER_NAME_KEY, 'Poznan, Poland (INEA)')
    section = ServerSection(make_ctx(isolated_data, fake_ps))
    qtbot.addWidget(section)
    assert section.server.currentData() == '74' and 'saved' in section.server.currentText()


def test_a_server_list_that_fails_says_why(qtbot, isolated_data, fake_ps):
    ctx = make_ctx(isolated_data, fake_ps)
    ctx.platform.streamer = lambda args, *, on_stdout=None, on_stderr=None, cancel=None: (on_stderr('no route'), 1)[-1]
    section = ServerSection(ctx)
    qtbot.addWidget(section)
    section.get_list.click()
    qtbot.waitUntil(lambda: section.get_list.isEnabled(), timeout=5000)
    assert 'could not be loaded' in section.message.text() and section.server.count() == 1


def test_readings_are_judged_by_the_same_needs_as_the_verdict():
    from core.verdict import Status
    found = {r.key: r for r in logic.readings(make_row(download=4.0, upload=1.2, ping=35.0, jitter=50.0))}
    assert found['download'].status == Status.WARNING and 'HD video' in found['download'].reason
    assert found['ping'].status == Status.GOOD and found['ping'].reason == ''
    assert (found['jitter'].scale.band_high, found['jitter'].scale.high) == (logic.CALLS_JITTER, logic.BROWSING_JITTER)
    assert (found['download'].scale.band_low, found['download'].scale.high) == (logic.HD_VIDEO_DOWN,
                                                                               logic.UHD_VIDEO_DOWN)
    slow = {r.key: r for r in logic.readings(make_row(download=0.5))}
    assert slow['download'].status == Status.CRITICAL


def test_the_page_follows_a_mode_switch_like_a_fresh_build(qtbot, isolated_data, fake_ps):
    """The chart's baked colours are set again on theme_changed: switched to dark it looks like a fresh dark page."""
    from PySide6.QtWidgets import QApplication
    from core import appearance
    appearance.manager().start(QApplication.instance(), None)
    row = make_row(time=1_765_000_000)

    def build():
        page = SpeedPage(make_ctx(isolated_data, fake_ps))
        qtbot.addWidget(page)
        page.show_result(row)
        page._rows, page._now = [row], row.time + 3600
        page._redraw()
        page.resize(1000, 900)
        return page

    def grab(page):
        QApplication.processEvents()
        page.grab()
        QApplication.processEvents()
        return page.grab().toImage()
    try:
        appearance.manager().set_choice('light')
        first = build()
        light = grab(first)
        appearance.manager().set_choice('dark')
        assert grab(first) == grab(build()) and grab(first) != light
    finally:
        appearance.manager().set_choice('light')
