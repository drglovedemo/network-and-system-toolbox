"""The Alerts page and Settings → Tray mode and alerts, in both languages, plus the small platform and icon parts."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication, QMainWindow

from core.alerts import icons, messages, rules, texts as core_texts
from core.alerts.log import AlertLog
from core.alerts.monitor import Monitor
from core.alerts.tray import TrayController
from core.context import Context
from core.jobs import JobManager
from core.platform import BatteryInfo, DiskInfo, MemoryInfo
from core.platform.common import BasePlatform
from core.platform.mac import MacPlatform
from core.platform import tray_mac
from features.alerts import enable, logic, texts
from features.alerts.settings_ui import TraySection
from features.alerts.ui import AlertsPage
from tests.alerts_fakes import START, FakeSystem, FakeTray, IdleTicker, run


@pytest.fixture(autouse=True, scope='module')
def styled(qapp):
    """The app as main.py starts it (fonts, style sheet), so sizes are the real ones."""
    from core import appearance
    appearance.manager().start(qapp, None)
    yield


@pytest.fixture
def made(qtbot, isolated_data):
    system = FakeSystem()
    monitor = Monitor(system, isolated_data, AlertLog(), interval=30.0, ticker_class=IdleTicker)
    notes = []
    tray = TrayController(system, isolated_data, monitor, app=QApplication.instance(), tray_class=FakeTray,
                          available=lambda: True, notifier=lambda *n: notes.append(n), quit_app=lambda: None)
    window = QMainWindow()
    tray.attach(window)
    ctx = Context(settings=isolated_data, jobs=JobManager(), platform=system, tray=tray)
    yield ctx, system, tray, notes
    tray.shutdown()


# ---------- turning it on: the explanation comes first, once ----------

def test_the_first_time_the_explanation_must_be_accepted(made):
    ctx, system, tray, _ = made
    asked = []
    assert enable.turn_on(ctx, confirm=lambda: asked.append(1) or False) is False       # "Not now"
    assert not tray.active and ctx.settings.get(rules.EXPLAINED_KEY, False) is False
    assert enable.turn_on(ctx, confirm=lambda: asked.append(1) or True) is True
    assert tray.active and ctx.settings.get(rules.EXPLAINED_KEY) is True
    tray.set_enabled(False)
    assert enable.turn_on(ctx, confirm=lambda: pytest.fail('asked a second time')) is True


def test_the_explanation_says_what_will_happen_in_plain_words(made, in_language):
    ctx, system, *_ = made
    text = enable.explanation(ctx)
    assert '{' not in text and '1.1.1.1' in text and '30' in text
    if in_language == 'en':
        assert 'notification area' in text and 'does not start with your computer' in text
    else:
        assert 'área de notificaciones' in text and 'No se inicia con tu computadora' in text
    system.menu_bar_tray = True
    assert ('menu bar' in enable.explanation(ctx)) or ('barra de menús' in enable.explanation(ctx))


# ---------- Settings ----------

def test_the_settings_section_switches_tray_mode_and_keeps_the_choices(made, qtbot, in_language):
    ctx, system, tray, _ = made
    section = TraySection(ctx, confirm=lambda: True)
    qtbot.addWidget(section)
    assert not section.tray_check.isChecked() and not section.options.isEnabled()      # off by default, options grey
    section.tray_check.box.click()
    assert tray.active and section.options.isEnabled() and ctx.settings.get(rules.TRAY_KEY) is True
    section.checks[rules.DISK].box.click()                                             # switch the drive alert off
    assert ctx.settings.get('alert_disk') is False and not section.limits[rules.DISK].isEnabled()
    section.limits[rules.SLOW].setCurrentIndex(section.limits[rules.SLOW].findData(400))
    section.minutes.setCurrentIndex(section.minutes.findData(5))
    assert ctx.settings.get(rules.SLOW_KEY) == 400 and ctx.settings.get(rules.MINUTES_KEY) == 5
    assert rules.Config.read(ctx.settings).minutes == 5
    section.tray_check.box.click()
    assert not tray.active and ctx.settings.get(rules.TRAY_KEY) is False and not section.options.isEnabled()


def test_declining_the_explanation_leaves_the_switch_off(made, qtbot):
    ctx, *_ = made
    section = TraySection(ctx, confirm=lambda: False)
    qtbot.addWidget(section)
    section.tray_check.box.click()
    assert not section.tray_check.isChecked() and ctx.settings.get(rules.TRAY_KEY, False) is False


def test_no_tray_on_this_computer_says_so(made, qtbot):
    ctx, system, tray, _ = made
    tray._available = lambda: False
    section = TraySection(ctx, confirm=lambda: True)
    qtbot.addWidget(section)
    section.show()
    assert section.problem.isVisible()
    section.tray_check.box.click()
    assert not section.tray_check.isChecked() and not tray.active


def test_the_test_button_sends_a_test_notification(made, qtbot):
    ctx, system, tray, notes = made
    section = TraySection(ctx, confirm=lambda: True)
    qtbot.addWidget(section)
    assert not section.test_button.isEnabled()
    section.tray_check.box.click()
    section.test_button.click()
    assert notes and notes[-1][0] == 'Test notification' and section.test_message.text() == texts.TEST_SENT


def test_the_section_follows_a_switch_made_on_the_page(made, qtbot):
    ctx, *_ = made
    section = TraySection(ctx, confirm=lambda: True)
    qtbot.addWidget(section)
    enable.turn_on(ctx, confirm=lambda: True)
    assert section.tray_check.isChecked() and section.options.isEnabled()


def test_the_section_survives_a_context_without_a_tray(qtbot, isolated_data):
    section = TraySection(Context(settings=isolated_data, jobs=JobManager(), platform=FakeSystem()))
    qtbot.addWidget(section)
    section.tray_check.box.click()
    assert not section.tray_check.isChecked()


# ---------- the page ----------

def test_the_page_walks_through_the_states(made, qtbot, in_language):
    ctx, system, tray, _ = made
    page = AlertsPage(ctx, confirm=lambda: True)
    qtbot.addWidget(page)
    assert page.action == logic.TURN_ON and page.button.text() == texts.TURN_ON
    assert page.header.status.value == 'limited' and not page.table.isVisibleTo(page)
    page.button.click()                                                                # turn it on
    assert tray.active and page.action == logic.PAUSE
    run(tray.monitor, system, 0, 0.5)
    assert page.header.status.value == 'good' and page.header.sentence.text() == texts.ALL_GOOD
    page.button.click()                                                                # pause
    assert page.action == logic.RESUME and page.header.sentence.text() == texts.PAUSED
    page.button.click()                                                                # resume
    system.answers['1.1.1.1'] = None
    run(tray.monitor, system, 5, 9)
    assert page.header.status.value == 'critical'
    assert page.header.sentence.text() == messages.title(rules.Alert(START, 'internet', rules.ALERT))
    assert page.table.rowCount() == 1 and page.table.item(0, 2).text() == texts.EVENTS['alert']
    system.answers['1.1.1.1'] = 12.0
    run(tray.monitor, system, 9.5, 10)
    assert page.table.rowCount() == 2 and page.table.item(0, 2).text() == texts.EVENTS['recovered']
    page.clear.click()
    assert page.table.rowCount() == 0 and page.empty.isVisibleTo(page)


def test_two_problems_name_the_worst_first(made, qtbot):
    ctx, system, tray, _ = made
    tray.set_enabled(True)
    system.disk_list = [DiskInfo('C:', 'C:\\', 1000, 40, True)]
    system.answers['1.1.1.1'] = None
    run(tray.monitor, system, 0, 4)
    verdict = logic.verdict(True, True, tray.monitor.status())
    assert verdict.status.value == 'critical' and verdict.sentence == 'The internet is not answering'
    assert '1 more problem needs a look.' in verdict.summary


def test_the_page_without_a_tray_builds(qtbot, isolated_data):
    page = AlertsPage(Context(settings=isolated_data, jobs=JobManager(), platform=FakeSystem()))
    qtbot.addWidget(page)
    assert page.header.status.value == 'limited' and page.button.isHidden()


def test_page_and_settings_after_a_switch_look_exactly_like_a_fresh_build(made, qtbot, qapp):
    """DESIGN.md's hard rule: no colour is cached, so a live switch equals a fresh build (check box, tables, verdict)."""
    from PySide6.QtWidgets import QVBoxLayout, QWidget
    from core import appearance
    ctx, system, tray, _ = made
    appearance.manager().start(qapp, None)

    def build():
        holder = QWidget()
        column = QVBoxLayout(holder)
        page, section = AlertsPage(ctx, confirm=lambda: True), TraySection(ctx, confirm=lambda: True)
        column.addWidget(page)
        column.addWidget(section)
        holder.resize(760, 1100)
        qtbot.addWidget(holder)
        return holder

    def grab(widget):
        QApplication.processEvents()
        return widget.grab().toImage()

    try:
        enable.turn_on(ctx, confirm=lambda: True)
        system.answers['1.1.1.1'] = None
        run(tray.monitor, system, 0, 4)                     # a problem and a history row in the picture
        light = build()
        first = grab(light)
        appearance.manager().set_choice('dark')
        QApplication.processEvents()
        fresh_dark = build()
        assert grab(light) == grab(fresh_dark), 'a colour was cached: light kept something after the switch'
        assert grab(light) != first
        appearance.manager().set_choice('light')
        QApplication.processEvents()
        assert grab(light) == first
    finally:
        appearance.manager().set_choice('light')
        appearance.manager().settings = None


# ---------- words ----------

@pytest.mark.parametrize('kind', rules.KINDS)
def test_every_alert_has_a_complete_message_in_both_languages(kind, in_language):
    detail = {'name': 'C:', 'percent': 9, 'ms': 310, 'loss': 25, 'slow': True, 'lossy': True, 'router_ok': True}
    for event in (rules.ALERT, rules.RECOVERED):
        alert = rules.Alert(START, kind, event, detail)
        for text in (messages.title(alert), messages.body(alert), messages.short(kind, detail)):
            assert text and '{' not in text and '}' not in text
    assert messages.title(rules.Alert(START, 'test', rules.TEST)) == core_texts.TEST_TITLE


def test_the_slow_message_matches_what_was_found():
    delay = rules.Alert(START, 'slow', rules.ALERT, {'ms': 310, 'loss': 3, 'slow': True, 'lossy': False})
    loss = rules.Alert(START, 'slow', rules.ALERT, {'ms': 40, 'loss': 25, 'slow': False, 'lossy': True})
    both = rules.Alert(START, 'slow', rules.ALERT, {'ms': 310, 'loss': 25, 'slow': True, 'lossy': True})
    assert '310 ms' in messages.body(delay) and '%' not in messages.body(delay)
    assert '25%' in messages.body(loss) and 'ms' not in messages.body(loss)
    assert '310 ms' in messages.body(both) and '25%' in messages.body(both)


# ---------- the icon and the platform ----------

@pytest.mark.parametrize('state', [icons.OK, icons.PROBLEM, icons.PAUSED])
@pytest.mark.parametrize('template', [False, True])
def test_the_tray_icon_draws_in_every_state(state, template):
    icon = icons.tray_icon(state, template)
    assert not icon.isNull() and icon.isMask() is template
    assert icon.pixmap(32, 32).toImage().pixelColor(16, 16).alpha() >= 0


def test_the_icons_of_the_states_differ():
    images = {state: icons.tray_icon(state).pixmap(32, 32).toImage() for state in (icons.OK, icons.PROBLEM, icons.PAUSED)}
    assert images[icons.OK] != images[icons.PROBLEM] and images[icons.OK] != images[icons.PAUSED]


def test_only_a_mac_has_a_dock_and_a_menu_bar_icon():
    assert BasePlatform().dock_icon(False) is False and BasePlatform.menu_bar_tray is False
    assert MacPlatform.menu_bar_tray is True


def test_a_mac_that_cannot_change_its_dock_icon_just_says_no():
    mac = MacPlatform()
    mac.objc_runtime = object()                               # a runtime that is not one: nothing may raise
    assert mac.dock_icon(False) is False
    assert tray_mac.POLICY_REGULAR == 0 and tray_mac.POLICY_ACCESSORY == 1


@pytest.mark.parametrize('width', [428, 560, 708])
def test_the_settings_section_fits_the_narrowest_window(made, qtbot, in_language, width):
    """A 720 px window leaves about 428 px for a page: nothing may need more, in either language."""
    ctx, *_ = made
    enable.turn_on(ctx, confirm=lambda: True)
    section = TraySection(ctx)
    qtbot.addWidget(section)
    section.resize(width, 900)
    section.show()
    QApplication.processEvents()
    assert section.minimumSizeHint().width() <= width
    for combo in section.limits.values():
        assert combo.geometry().right() <= section.width()


def test_the_page_fits_the_narrowest_window(made, qtbot, in_language):
    from PySide6.QtWidgets import QScrollArea
    ctx, system, tray, _ = made
    enable.turn_on(ctx, confirm=lambda: True)
    system.answers['1.1.1.1'] = None
    run(tray.monitor, system, 0, 4)                         # a long verdict and some history rows
    page = AlertsPage(ctx)
    qtbot.addWidget(page)
    page.resize(492, 600)                                   # what a 720 px window leaves beside the sidebar
    page.show()
    QApplication.processEvents()
    assert page.findChild(QScrollArea).widget().minimumSizeHint().width() <= 492
