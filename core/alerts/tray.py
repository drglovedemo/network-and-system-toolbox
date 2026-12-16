"""The tray icon and what hangs on it: the menu (Open, status line, Pause / Resume, Quit), hiding the window to the tray
when it is closed (only while "Keep running in the tray" is on), real quitting, and the notifications.

Everything here is Qt's own cross-platform tray and notification support (``QSystemTrayIcon``); the few things Qt
cannot do (the Mac's Dock icon) go through ``core.platform``. The tray class, the availability test and the notifier
can be replaced, so the tests use a fake tray and never show anything on the screen.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import icons, messages, rules, texts
from .monitor import OFF, PAUSED, PROBLEM, Monitor

Reason = QSystemTrayIcon.ActivationReason
SHOW_MS = 10_000


class TrayController(QObject):
    changed = Signal()                  # tray mode switched on / off, or the status changed

    def __init__(self, system, settings, monitor: Monitor, *, app=None, tray_class=QSystemTrayIcon, available=None,
                 notifier=None, quit_app=None, parent=None):
        super().__init__(parent)
        self.system, self.settings, self.monitor = system, settings, monitor
        self.app = app or QApplication.instance()
        self.tray_class = tray_class
        self._available = available or tray_class.isSystemTrayAvailable
        self.notifier = notifier or self._tray_message
        self.quit_app = quit_app or (self.app.quit if self.app is not None else (lambda: None))
        self.window = None
        self.quitting = False           # Quit was chosen: closing the window really closes it
        self._quit_event = False        # the application itself was asked to quit (⌘Q, "Restart now", the OS)
        self.active = False             # tray mode is on and the icon is up
        self._tray = None
        self._menu = None
        self._icon_state = None
        self._told = False              # "still running" was said once this run
        monitor.alerted.connect(self.announce)
        monitor.changed.connect(self.refresh)
        if self.app is not None:
            self.app.aboutToQuit.connect(self.shutdown)
            self.app.installEventFilter(self)
            if system.menu_bar_tray:     # a click on the Dock icon (or the app) brings the hidden window back
                self.app.applicationStateChanged.connect(self._app_state)

    # ----- switching tray mode -----

    def available(self) -> bool:
        try:
            return bool(self._available())
        except Exception:
            return False

    def wanted(self) -> bool:
        """The saved choice (it may be on while this computer shows no tray)."""
        return self.settings.get(rules.TRAY_KEY, False) is True

    def attach(self, window) -> None:
        self.window = window

    def start(self) -> None:
        """At start-up: bring tray mode back when it was left on."""
        if self.wanted() and self.available():
            self._activate()

    def set_enabled(self, on: bool) -> bool:
        """Switch tray mode. Returns what is true now (False when asked to turn on but there is no tray)."""
        if on and not self.available():
            return False
        self.settings.set(rules.TRAY_KEY, bool(on))
        if on:
            self._activate()
        else:
            self._deactivate()
        self.changed.emit()
        return self.active

    def _activate(self) -> None:
        if self.active:
            return
        if self._tray is None:
            self._tray = self.tray_class(self)
            self._tray.activated.connect(self._clicked)
            self._menu = self._build_menu()
            self._tray.setContextMenu(self._menu)
        self.active = True
        self._icon_state = None
        self.refresh()
        self._tray.show()
        if self.app is not None:
            self.app.setQuitOnLastWindowClosed(False)    # hiding the window to the tray must not end the app
        self.monitor.start()

    def _deactivate(self) -> None:
        self.monitor.stop()
        self.active = False
        if self._tray is not None:
            self._tray.hide()
        if self.app is not None:
            self.app.setQuitOnLastWindowClosed(True)
        if self.window is not None and not self.window.isVisible():
            self.show_window()

    # ----- the menu and the icon -----

    def _build_menu(self) -> QMenu:
        menu = QMenu()
        self.open_action = QAction(texts.OPEN, menu)
        self.open_action.triggered.connect(self.show_window)
        self.status_action = QAction('', menu)
        self.status_action.setEnabled(False)
        self.pause_action = QAction(texts.PAUSE, menu)
        self.pause_action.triggered.connect(self.toggle_pause)
        self.quit_action = QAction(texts.QUIT, menu)
        self.quit_action.triggered.connect(self.quit)
        menu.addAction(self.open_action)
        menu.addSeparator()
        menu.addAction(self.status_action)
        menu.addAction(self.pause_action)
        menu.addSeparator()
        menu.addAction(self.quit_action)
        return menu

    def refresh(self) -> None:
        """Bring the menu, the tooltip and the icon up to date with the monitor."""
        if self._tray is None or not self.active:
            self.changed.emit()
            return
        status = self.monitor.status()
        self.status_action.setText(status.text)
        self.pause_action.setText(texts.RESUME if status.state == PAUSED else texts.PAUSE)
        self._tray.setToolTip(texts.TOOLTIP.format(status=status.text))
        state = icons.PAUSED if status.state == PAUSED else icons.PROBLEM if status.state == PROBLEM else icons.OK
        if state != self._icon_state:
            self._icon_state = state
            self._tray.setIcon(icons.tray_icon(state, template=self.system.menu_bar_tray))
        self.changed.emit()

    def toggle_pause(self) -> None:
        if self.monitor.paused:
            self.monitor.resume()
        else:
            self.monitor.pause()

    # ----- the window -----

    def eventFilter(self, obj, event):
        """A request to quit the whole application (⌘Q on a Mac, "Restart now" in Settings, the system signing out)
        closes the window for real; only the window's own close button hides it to the tray."""
        if obj is self.app and event.type() == QEvent.Type.Quit:
            self._quit_event = True
            QTimer.singleShot(0, self._quit_event_over)     # the window's close events are handled before this
        return False

    def _quit_event_over(self) -> None:
        self._quit_event = False

    def intercept_close(self, window) -> bool:
        """The window's close event asks: True = it was hidden to the tray instead of closing."""
        if self.quitting or self._quit_event or (self.app is not None and self.app.isSavingSession()):
            return False
        if not self.active:
            return False
        if not self._tray_visible():             # the icon is gone (the shell restarted?): never hide with no way back
            if self.app is not None:
                self.app.setQuitOnLastWindowClosed(True)    # so this close ends the app instead of leaving it unseen
            return False
        window.hide()
        self.system.dock_icon(False)
        if not self._told:
            self._told = True
            where = texts.WHERE_MENU_BAR if self.system.menu_bar_tray else texts.WHERE_TRAY
            self.notifier(texts.HIDDEN_TITLE, texts.HIDDEN_BODY.format(where=where), 'info')
        return True

    def _tray_visible(self) -> bool:
        return self._tray is not None and self._tray.isVisible()

    def show_window(self) -> None:
        if self.window is None:
            return
        self.system.dock_icon(True)
        self.window.showNormal()
        self.window.raise_()
        self.window.activateWindow()

    def _clicked(self, reason) -> None:
        if reason in (Reason.Trigger, Reason.DoubleClick):
            self.show_window()

    def _app_state(self, state) -> None:
        if (state == Qt.ApplicationState.ApplicationActive and self.active and not self.quitting
                and self.window is not None and self.window.isHidden()):
            self.show_window()

    # ----- quitting -----

    def quit(self) -> None:
        """Quit for real: stop the watch, take the icon away, close the window and end the app."""
        self.quitting = True
        self.shutdown()
        if self.window is not None:
            self.window.close()
        self.quit_app()

    def shutdown(self) -> None:
        """Stop everything this controller started (also on the app's own way out)."""
        self.monitor.stop()
        if self._tray is not None:
            self._tray.hide()

    # ----- notifications -----

    def announce(self, event) -> None:
        self.notifier(messages.title(event), messages.body(event), 'info' if event.event != rules.ALERT else 'warning')

    def _tray_message(self, title: str, body: str, level: str) -> None:
        if self._tray is None or not self._tray_visible():
            return
        icon = QSystemTrayIcon.MessageIcon.Warning if level == 'warning' else QSystemTrayIcon.MessageIcon.Information
        self._tray.showMessage(title, body, icon, SHOW_MS)
