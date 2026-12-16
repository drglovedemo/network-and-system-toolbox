"""Tray mode: the watch (Monitor), the tray controller with a fake tray and a fake notifier, shutting down, and the whole
chain with the internet simulated down. Nothing here shows a window or a real notification."""
from __future__ import annotations

import json

import pytest
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QSystemTrayIcon

from core.alerts import checks, messages, rules
from core.alerts.log import AlertLog
from core.alerts.monitor import OFF, OK, PAUSED, PROBLEM, STARTING, Monitor
from core.alerts.tray import TrayController
from core.platform import BatteryInfo, DiskInfo
from tests.alerts_fakes import START, FakeSystem, FakeTray, IdleTicker, reading, run


class Setup:
    def __init__(self, settings, available=True, menu_bar=False):
        self.system = FakeSystem()
        self.system.menu_bar_tray = menu_bar
        self.settings = settings
        self.monitor = Monitor(self.system, settings, AlertLog(), interval=30.0, ticker_class=IdleTicker)
        self.notes = []
        self.quits = 0
        self.available = available
        self.tray = TrayController(self.system, settings, self.monitor, app=QApplication.instance(),
                                   tray_class=FakeTray, available=lambda: self.available,
                                   notifier=lambda *note: self.notes.append(note), quit_app=self._quit)
        self.window = QMainWindow()
        self.tray.attach(self.window)

    def _quit(self):
        self.quits += 1

    def close(self):
        self.tray.shutdown()
        self.window.deleteLater()


@pytest.fixture
def world(qtbot, isolated_data):
    made = Setup(isolated_data)
    yield made
    made.close()


# ---------- the whole chain: the internet simulated down ----------

def test_internet_simulated_down_gives_an_alert_then_a_recovery(world):
    world.tray.set_enabled(True)
    world.system.answers['1.1.1.1'] = None                                # the internet stops answering
    events = run(world.monitor, world.system, 0, 2)
    assert events == [] and world.notes == []                              # 2 minutes: not long enough yet
    events = run(world.monitor, world.system, 2.5, 4)
    assert [(e.key, e.event) for e in events] == [('internet', rules.ALERT)]
    assert len(world.notes) == 1
    title, body, level = world.notes[0]
    assert title == 'The internet is not answering' and 'router' in body and level == 'warning'
    assert world.monitor.status().state == PROBLEM
    assert run(world.monitor, world.system, 4.5, 8) == []                  # still down: not repeated
    world.system.answers['1.1.1.1'] = 18.0                                 # it comes back
    events = run(world.monitor, world.system, 8.5, 9)
    assert [(e.key, e.event) for e in events] == [('internet', rules.RECOVERED)]
    assert world.notes[-1][0] == 'The internet is back' and world.notes[-1][2] == 'info'
    assert world.monitor.status().state == OK
    assert [e.event for e in world.monitor.log.entries] == [rules.RECOVERED, rules.ALERT]   # newest first


def test_the_same_chain_in_spanish(world):
    from core import language
    language.use('es-MX')
    world.tray.set_enabled(True)
    world.system.answers['1.1.1.1'] = None
    run(world.monitor, world.system, 0, 4)
    title, body, _ = world.notes[0]
    assert title == 'Internet no responde' and 'router' in body
    assert world.tray.status_action.text() == '1 problema ahora: internet no responde'


def test_drive_and_battery_alerts_name_the_problem(world):
    world.tray.set_enabled(True)
    world.system.disk_list = [DiskInfo('C:', 'C:\\', 1000, 40, True)]                      # 4 % free
    world.system.battery_info = BatteryInfo(percent=9, plugged=False)
    run(world.monitor, world.system, 0, 0.5)
    titles = sorted(note[0] for note in world.notes)
    assert titles == ['Drive C: is almost full', 'The battery is almost empty']
    assert 'Only 4% is free' in [n for n in world.notes if n[0].startswith('Drive')][0][1]


def test_a_failing_check_does_not_stop_the_watch(world, caplog):
    world.tray.set_enabled(True)
    world.system.blow_up = {'ping', 'disks', 'battery'}
    run(world.monitor, world.system, 0, 3)
    assert world.monitor.errors > 0 and world.monitor.status().state == OK       # alive, nothing announced
    world.system.blow_up = set()
    world.system.answers['1.1.1.1'] = None
    run(world.monitor, world.system, 3.5, 7)
    assert [n[0] for n in world.notes] == ['The internet is not answering']       # it still works afterwards


# ---------- tray mode on and off ----------

def test_tray_mode_is_off_until_switched_on(world):
    assert not world.tray.active and not world.monitor.running
    assert world.monitor.status().state == OFF
    assert world.tray.intercept_close(world.window) is False                       # closing quits as before


def test_switching_on_shows_the_icon_and_starts_the_watch(world):
    assert world.tray.set_enabled(True) is True
    assert world.tray._tray.visible and world.monitor.running
    assert world.settings.get(rules.TRAY_KEY) is True
    assert 'Health Multitool' in world.tray._tray.tooltip
    assert QApplication.instance().quitOnLastWindowClosed() is False
    world.tray.set_enabled(False)
    assert not world.tray._tray.visible and not world.monitor.running
    assert world.settings.get(rules.TRAY_KEY) is False
    assert QApplication.instance().quitOnLastWindowClosed() is True


def test_a_computer_without_a_tray_cannot_turn_it_on(isolated_data, qtbot):
    made = Setup(isolated_data, available=False)
    assert made.tray.set_enabled(True) is False
    assert not made.tray.active and made.settings.get(rules.TRAY_KEY, False) is False
    assert made.tray.intercept_close(made.window) is False
    made.close()


def test_a_saved_choice_comes_back_at_start(isolated_data, qtbot):
    isolated_data.set(rules.TRAY_KEY, True)
    made = Setup(isolated_data)
    made.tray.start()
    assert made.tray.active and made.monitor.running
    made.close()
    isolated_data.set(rules.TRAY_KEY, True)
    away = Setup(isolated_data, available=False)
    away.tray.start()
    assert not away.tray.active                                                    # no tray: nothing happens
    away.close()


# ---------- closing, hiding, quitting ----------

def test_closing_the_window_hides_it_when_tray_mode_is_on(world):
    world.tray.set_enabled(True)
    world.window.show()
    assert world.tray.intercept_close(world.window) is True
    assert world.window.isHidden()
    assert len(world.notes) == 1 and world.notes[0][0] == 'Health Multitool is still running'
    assert 'notification area' in world.notes[0][1] and 'Quit' in world.notes[0][1]
    world.window.show()
    world.tray.intercept_close(world.window)
    assert len(world.notes) == 1                                                   # told once per run, not every time


def test_a_real_close_event_is_ignored_in_tray_mode_and_accepted_otherwise(qtbot, isolated_data):
    from app import registry
    from app.window import MainWindow
    from core.context import Context
    from core.jobs import JobManager
    made = Setup(isolated_data)
    ctx = Context(settings=isolated_data, jobs=JobManager(), platform=made.system, tray=made.tray)
    class Plain:
        @staticmethod
        def build(ctx):
            return QLabel('page')
    window = MainWindow(ctx, [registry.Tool('plain', 'Plain', 1, Plain)])
    qtbot.addWidget(window)
    made.tray.attach(window)
    window.show()
    assert window.close() is True and not window.isVisible()                       # tray mode off: a normal close
    window.show()
    made.tray.set_enabled(True)
    window.close()
    assert window.isHidden() and made.monitor.running                              # tray mode on: hidden, alive
    made.tray.show_window()
    assert window.isVisible()
    made.close()


def test_open_in_the_menu_and_a_click_bring_the_window_back(world):
    world.tray.set_enabled(True)
    world.window.hide()
    world.tray.open_action.trigger()
    assert world.window.isVisible()
    world.window.hide()
    world.tray._tray.activated.emit(QSystemTrayIcon.ActivationReason.Trigger)
    assert world.window.isVisible()


def test_quit_stops_everything_and_really_exits(world):
    world.tray.set_enabled(True)
    world.window.show()
    world.tray.quit()
    assert world.quits == 1
    assert not world.monitor.running and not world.tray._tray.visible
    assert world.window.isHidden()                                                 # closed, not just hidden to the tray
    assert world.tray.intercept_close(world.window) is False


def test_shutdown_is_safe_to_call_twice_and_before_anything_started(world):
    world.tray.shutdown()
    world.tray.set_enabled(True)
    world.tray.shutdown()
    world.tray.shutdown()
    assert not world.monitor.running


# ---------- pause and resume ----------

def test_pause_and_resume_from_the_menu(world):
    world.tray.set_enabled(True)
    run(world.monitor, world.system, 0, 0)
    assert world.tray.pause_action.text() == 'Pause monitoring'
    world.tray.pause_action.trigger()
    assert world.monitor.paused and world.monitor.status().state == PAUSED
    assert world.tray.pause_action.text() == 'Resume monitoring'
    assert world.tray.status_action.text() == 'Monitoring is paused.'
    world.tray.pause_action.trigger()
    assert not world.monitor.paused and world.monitor.status().state in (STARTING, OK)
    assert world.tray.pause_action.text() == 'Pause monitoring'


def test_a_reading_that_arrives_while_paused_is_ignored(world):
    world.tray.set_enabled(True)
    generation = world.monitor._generation
    world.monitor.pause()
    world.system.answers['1.1.1.1'] = None
    world.monitor._arrived((generation, reading(world.system, world.settings, START)))
    assert world.monitor.checked is None
    world.monitor.resume()
    world.monitor._arrived((generation, reading(world.system, world.settings, START)))      # an old tick: ignored too
    assert world.monitor.checked is None


def test_resuming_starts_the_window_of_a_problem_afresh(world):
    world.tray.set_enabled(True)
    world.system.answers['1.1.1.1'] = None
    run(world.monitor, world.system, 0, 2)
    world.monitor.pause()
    world.monitor.resume()
    assert len(world.monitor.samples) == 0                                         # nothing carried over


def test_the_status_line_and_icon_follow_a_problem(world):
    world.tray.set_enabled(True)
    assert world.tray.status_action.text() == 'Starting the first check…'
    run(world.monitor, world.system, 0, 0.5)
    assert world.tray.status_action.text().startswith('All good. Last check')
    icons_before = world.tray._tray.icons
    world.system.answers['1.1.1.1'] = None
    run(world.monitor, world.system, 1, 4)
    assert world.tray.status_action.text() == '1 problem now: internet not answering'
    assert world.tray._tray.icons > icons_before                                   # the icon got its problem dot


# ---------- the test notification, the history ----------

def test_the_test_notification_goes_through_the_same_path(world):
    world.tray.set_enabled(True)
    world.monitor.test_alert()
    assert world.notes[0][0] == 'Test notification'
    assert world.monitor.log.entries[0].event == rules.TEST


def test_the_history_is_kept_between_runs_and_limited(tmp_path):
    path = tmp_path / 'alerts.json'
    log = AlertLog(path, limit=3)
    for number in range(5):
        log.add(rules.Alert(START + number, 'internet', rules.ALERT))
    assert [a.time for a in AlertLog(path, limit=3).entries] == [START + 4, START + 3, START + 2]
    path.write_text('this is not json', 'utf-8')
    assert AlertLog(path).entries == []                                           # a damaged list starts empty
    log.clear()
    assert json.loads(path.read_text('utf-8')) == []


# ---------- the real background thread ----------

def test_the_background_watch_ticks_off_the_window_thread_and_stops(qtbot, isolated_data):
    system = FakeSystem()
    monitor = Monitor(system, isolated_data, AlertLog(), interval=0.05)
    changed = []
    monitor.changed.connect(lambda: changed.append(1))
    monitor.start()
    qtbot.waitUntil(lambda: monitor.checked is not None, timeout=3000)
    assert monitor.status().state == OK
    monitor.stop()
    qtbot.wait(150)
    calls = system.ping_calls
    qtbot.wait(300)
    assert system.ping_calls == calls and monitor.status().state == OFF            # quiet after stop


def test_a_request_to_quit_the_application_closes_the_window_for_real(world, qtbot):
    """⌘Q on a Mac, "Restart now" in Settings and a system sign-out ask the APPLICATION to quit: the hidden-in-the-tray
    close must not block them (otherwise a language restart would leave the old copy running in the tray)."""
    from PySide6.QtCore import QEvent
    world.tray.set_enabled(True)
    app = QApplication.instance()
    assert world.tray.eventFilter(app, QEvent(QEvent.Type.Quit)) is False           # the filter only watches
    assert world.tray.intercept_close(world.window) is False                         # during the quit: a real close
    qtbot.waitUntil(lambda: not world.tray._quit_event, timeout=1000)
    world.window.show()
    assert world.tray.intercept_close(world.window) is True                          # afterwards: hides again
    assert world.tray.eventFilter(world.window, QEvent(QEvent.Type.Quit)) is False   # events of other objects: ignored


def test_a_close_with_the_tray_icon_gone_really_closes(world):
    """If the system took the icon away, hiding the window would strand the app with no way back."""
    world.tray.set_enabled(True)
    world.tray._tray.hide()                                    # the icon vanished behind our back
    assert world.tray.intercept_close(world.window) is False
    assert QApplication.instance().quitOnLastWindowClosed() is True        # so the close ends the app


def test_an_update_really_exits_even_with_tray_mode_on(world, qtbot, monkeypatch):
    """The update helper waits for this process to end. With tray mode on, a plain window close only hides to the
    tray, so Install update must go through the real quit; a normal close must still hide."""
    from types import SimpleNamespace

    from app.update_box import UpdateBox

    class Window(QMainWindow):
        def closeEvent(self, event):
            if world.tray.intercept_close(self):
                event.ignore()
            else:
                super().closeEvent(event)

    world.window = Window()
    world.tray.attach(world.window)
    world.tray.set_enabled(True)
    world.window.show()
    world.window.close()                                        # the normal close button
    assert world.window.isHidden() and world.quits == 0 and not world.tray.quitting
    world.window.show()
    box = UpdateBox(SimpleNamespace(tray=world.tray, jobs=None, settings=None))
    qtbot.addWidget(box)
    monkeypatch.setattr(QApplication, 'quit', staticmethod(lambda: None))     # never end the test run itself
    box._exit_for_update()
    assert world.tray.quitting and world.quits == 1             # the real quit was requested
    assert world.window.isHidden()                              # the window closed instead of hiding
    assert world.monitor.status().state == OFF                  # the watch is stopped
    assert not world.tray._tray.isVisible()                     # the icon is gone
