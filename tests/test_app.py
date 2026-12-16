"""The app shell: window, tool registry (a broken tool shows an error page), Settings, setup window, Run tests."""
from __future__ import annotations

import pytest

from app import registry, selftest
from app.setup.window import SetupWindow
from app.window import SETTINGS_ID, ErrorPage, MainWindow
from core import VERSION_TEXT, language, platform
from core.context import Context
from core.errors import HealthError
from core.jobs import JobManager
from core.platform.windows import WindowsPlatform


@pytest.fixture
def ctx(isolated_data, fake_ps):
    system = WindowsPlatform(ps=fake_ps, which=lambda name: None, env={'SystemRoot': 'X:\\none'})
    platform.use(system)
    return Context(settings=isolated_data, jobs=JobManager(), platform=system)


def broken_tools(tmp_path, monkeypatch):
    """A features folder with one tool that works and one that fails to import."""
    package = tmp_path / 'fakefeatures'
    for name, body in (('good', 'ID = "good"\nORDER = 1\ndef title(): return "Good tool"\n'
                                'def build(ctx):\n    from PySide6.QtWidgets import QLabel\n    return QLabel("ok")\n'),
                       ('broken', 'import no_such_module_anywhere\n')):
        (package / name).mkdir(parents=True)
        (package / name / '__init__.py').write_text('', 'utf-8')
        (package / name / 'feature.py').write_text(body, 'utf-8')
    (package / '__init__.py').write_text('', 'utf-8')
    monkeypatch.syspath_prepend(str(tmp_path))
    return registry.discover(package, 'fakefeatures')


def test_registry_finds_the_tools_in_sidebar_order():
    tools = registry.discover()
    assert [t.id for t in tools] == ['overview', 'wizard', 'alerts', 'latency', 'dns', 'speedtest', 'traceroute', 'public_ip', 'connections', 'wifi',
                                       'lan_devices', 'disk_health', 'battery', 'storage', 'startup_apps', 'benchmark', 'report']
    assert all(t.module is not None for t in tools)


def test_broken_tool_is_listed_with_its_error(tmp_path, monkeypatch):
    tools = broken_tools(tmp_path, monkeypatch)
    by_id = {t.id: t for t in tools}
    assert by_id['good'].module is not None
    assert by_id['broken'].module is None and 'no_such_module_anywhere' in by_id['broken'].error


def test_window_shows_an_error_page_for_a_broken_tool_and_keeps_working(qtbot, ctx, tmp_path, monkeypatch):
    window = MainWindow(ctx, broken_tools(tmp_path, monkeypatch))
    qtbot.addWidget(window)
    window.open('broken')
    assert isinstance(window.stack.currentWidget(), ErrorPage)
    window.open('good')
    assert window.stack.currentWidget().text() == 'ok'


def test_tool_that_fails_while_building_shows_an_error_page(qtbot, ctx):
    class Boom:
        @staticmethod
        def build(ctx):
            raise HealthError('Could not build.')
    window = MainWindow(ctx, [registry.Tool('boom', 'Boom', 1, Boom)])
    qtbot.addWidget(window)
    assert isinstance(window.stack.currentWidget(), ErrorPage)


def test_window_title_sidebar_and_settings(qtbot, ctx, in_language):
    window = MainWindow(ctx)
    qtbot.addWidget(window)
    assert VERSION_TEXT in window.windowTitle()
    assert set(window.nav) == {'overview', 'wizard', 'alerts', 'latency', 'dns', 'speedtest', 'traceroute', 'public_ip', 'connections', 'wifi',
                               'lan_devices', 'disk_health', 'battery', 'storage', 'startup_apps', 'benchmark', 'report', SETTINGS_ID}
    assert window.nav['overview'].isChecked()               # the Overview opens first
    window.open(SETTINGS_ID)
    assert window.stack.currentWidget() is window.pages[SETTINGS_ID]
    window.close()


def test_every_tool_page_builds_and_the_settings_show_the_latency_targets(qtbot, ctx, in_language):
    window = MainWindow(ctx)
    qtbot.addWidget(window)
    for key in ('overview', 'wizard', 'alerts', 'latency', 'wifi', 'dns', 'speedtest', 'traceroute', 'public_ip', 'lan_devices', 'battery',
                'storage', SETTINGS_ID):
        window.open(key)
        assert not isinstance(window.stack.currentWidget(), ErrorPage), key
    from features.latency.settings_ui import TargetsSection
    assert window.pages[SETTINGS_ID].findChildren(TargetsSection)
    from features.speedtest.settings_ui import ServerSection
    assert window.pages[SETTINGS_ID].findChildren(ServerSection)
    window.close()


def test_a_tool_whose_settings_section_breaks_does_not_break_settings(qtbot, ctx):
    from app.settings_page import SettingsPage

    class Boom:
        @staticmethod
        def settings_section(ctx):
            raise RuntimeError('boom')
    page = SettingsPage(ctx, [registry.Tool('boom', 'Boom', 1, Boom)])
    qtbot.addWidget(page)
    assert page.run_tests is not None


def test_damaged_settings_are_reported_in_the_window(qtbot, ctx):
    ctx.settings.problem = ('damaged', 'C:/kept/settings.broken.json', 'bad json')
    window = MainWindow(ctx, [])
    qtbot.addWidget(window)
    assert not window.banner.isHidden() and 'settings.broken' in window.banner.text()


def test_language_choice_in_settings_is_saved_and_asks_for_restart(qtbot, ctx):
    from app.settings_page import SettingsPage
    page = SettingsPage(ctx)
    qtbot.addWidget(page)
    page.language.setCurrentIndex(page.language.findData(language.SPANISH))
    assert ctx.settings.get(language.SETTING) == language.SPANISH
    assert not page.restart.isHidden()
    assert language.current() == language.ENGLISH          # widgets keep their language until a restart


def test_setup_window_language_then_appearance_then_programs(qtbot, ctx):
    ctx.settings.set(language.SETTING, None)
    setup = SetupWindow(ctx)
    qtbot.addWidget(setup)
    spanish = next(b for b in setup.choices.buttons() if b.property('code') == language.SPANISH)
    spanish.setChecked(True)
    setup.choose_language()
    assert ctx.settings.get(language.SETTING) == language.SPANISH
    assert language.current() == language.SPANISH
    assert setup.stack.currentWidget() is setup.appearance_step          # step 2 of 3, in the chosen language
    assert setup.chosen_appearance() == 'system'                         # the default
    setup.show_programs()
    assert setup.stack.currentWidget() is setup.programs_step            # step 3 of 3
    setup.finish()
    assert ctx.settings.get('setup_done') is True


def test_setup_appearance_cards_apply_live_and_back_keeps_the_choice(qtbot, ctx, in_language):
    from app.setup import texts as setup_texts
    from core import appearance, theme
    setup = SetupWindow(ctx)
    qtbot.addWidget(setup)
    setup.choose_language()
    cards = {card.key: card for card in setup.cards.buttons()}
    assert set(cards) == set(appearance.CHOICES) and cards['system'].isChecked()
    assert setup_texts.APPEARANCE_SYSTEM['unknown'] in cards['system'].accessibleName()    # offscreen: OS unknown
    cards['dark'].click()
    assert theme.MODE == 'dark' and ctx.settings.get(appearance.SETTING) == 'dark'
    assert cards['dark'].check.isVisibleTo(cards['dark']) and not cards['system'].check.isVisibleTo(cards['system'])
    setup.show_programs()
    setup.stack.setCurrentWidget(setup.appearance_step)                 # Back from step 3
    assert setup.chosen_appearance() == 'dark'
    cards['light'].click()
    assert theme.MODE == 'light'
    setup.stack.setCurrentWidget(setup.language_step)                   # Back to step 1, then on again
    old_programs = setup.programs_step
    setup.choose_language()
    assert setup.chosen_appearance() == 'light' and setup.programs_step is not old_programs     # rebuilt


def test_setup_system_card_names_the_os_and_follows_it(qtbot, ctx):
    from app.setup import texts as setup_texts
    ctx.theme.os_mode = 'dark'
    setup = SetupWindow(ctx)
    qtbot.addWidget(setup)
    assert setup._system_text() == setup_texts.APPEARANCE_SYSTEM['windows'].format(mode='Dark')
    setup.choose_language()
    ctx.theme.os_mode = 'light'                                  # Windows switched while setup is open
    ctx.theme.os_changed.emit()
    assert setup.system_card.words.text() == setup_texts.APPEARANCE_SYSTEM['windows'].format(mode='Light')
    ctx.theme.os_mode = None


def test_setup_steps_fit_or_scroll_at_the_smallest_size(qtbot, ctx, in_language):
    from PySide6.QtWidgets import QPushButton, QScrollArea
    setup = SetupWindow(ctx)
    qtbot.addWidget(setup)
    setup.resize(setup.minimumSize())
    setup.show()
    setup.choose_language()
    for step in (setup.language_step, setup.appearance_step, setup.programs_step):
        setup.stack.setCurrentWidget(step)
        qtbot.wait(10)
        scroll = step.findChild(QScrollArea)
        body = scroll.widget()
        assert body.minimumSizeHint().height() <= body.height() or scroll.verticalScrollBar().maximum() > 0
        for widget in step.findChildren(QPushButton):           # the footer buttons are always whole
            if widget.parent() is step:
                assert widget.rect().height() >= 28 and widget.isVisible()
    setup.close()


# ----- Run tests -----

def test_reads_pytest_lines():
    assert selftest.parse_line('tests/test_jobs.py::test_done PASSED   [ 42%]') == \
        ('tests/test_jobs.py::test_done', 'PASSED', 42)
    assert selftest.parse_line('collected 10 items') is None
    assert selftest.parse_summary('==== 1 failed, 60 passed in 9.12s ====') == '1 failed, 60 passed in 9.12s'


class FakeJob:
    def __init__(self):
        from core.cancel import CancelToken
        self.token = CancelToken()
        self.reports, self.lines = [], []

    def report(self, progress=None, message=None):
        self.reports.append((progress, message))

    def log(self, text):
        self.lines.append(text)


def fake_pytest(lines, code):
    def stream(args, on_stdout=None, on_stderr=None, cancel=None, cwd=None):
        assert args[1:3] == ['-m', 'pytest']
        for line in lines:
            on_stdout(line)
        return code
    return stream


def test_run_tests_all_passed():
    outcome = selftest.run(FakeJob(), fake_pytest(['collected 2 items', 'a.py::t1 PASSED [ 50%]',
                                                   'a.py::t2 PASSED [100%]', '==== 2 passed in 0.1s ===='], 0))
    assert outcome.passed and outcome.message == '✓ All tests passed (2 passed in 0.1s).'


def test_run_tests_names_failures():
    outcome = selftest.run(FakeJob(), fake_pytest(['a.py::t1 FAILED [100%]', '==== 1 failed in 0.1s ===='], 1))
    assert not outcome.passed and 'a.py::t1' in outcome.message


def test_run_tests_that_cannot_run_is_a_plain_error():
    with pytest.raises(HealthError, match='code 4'):
        selftest.run(FakeJob(), fake_pytest([], 4))


def test_packaged_app_runs_offline_checks(monkeypatch):
    monkeypatch.setattr('sys.frozen', True, raising=False)
    result = selftest.run(FakeJob(), lambda *a, **kw: pytest.fail('ran pytest in a frozen app'))
    assert not result.passed and 'Tools' in result.message  # the source tree lacks a package manifest


def test_update_ui_requires_separate_confirmation(ctx, tmp_path, qtbot, monkeypatch, in_language):
    from app.update_box import UpdateBox
    from core.platform import bundle
    from core.updates import releases, stage, texts
    from core import paths
    calls = []
    monkeypatch.setattr(bundle, 'native', lambda: bundle.WIN)
    monkeypatch.setattr(bundle.Layout, 'running_folder', lambda self: tmp_path)
    monkeypatch.setattr(paths, 'installation', lambda layout: tmp_path)

    def check(job, layout):
        calls.append('check')
        return releases.Release('v.0.6.0', 'offline', 5000000, '0' * 64)

    def install(job, layout, release):
        calls.append(release.tag)
        job.token.cancel()

    monkeypatch.setattr(releases, 'check', check)
    monkeypatch.setattr(stage, 'handoff', install)
    page = UpdateBox(ctx)
    qtbot.addWidget(page)
    page.show()
    assert not calls and page.action.text() == texts.CHECK
    page.action.click()
    qtbot.waitUntil(page.action.isEnabled)
    assert calls == ['check'] and 'v.0.6.0' in page.status.text()
    assert page.action.text() == texts.INSTALL
    page.action.click()
    qtbot.waitUntil(page.action.isEnabled)
    assert calls == ['check', 'v.0.6.0'] and page.status.text() == texts.CANCELLED
