"""Settings → Tray mode and alerts: the one switch for tray mode, one switch per kind of alert with its limit, how long
a network problem must last, and a button that sends a test notification. Every change is saved at once; the watch
reads the settings again on its next round (at most 30 seconds later)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QWidget

from core import theme
from core.alerts import rules
from core.checks.battery import CRITICAL_BELOW
from core.widgets import button, label

from . import enable, texts
from .check import CheckRow


LIMIT_WIDTH = 210                 # px: every limit drop-down is as wide as the longest phrase
GAP = theme.SPACE[4]              # px between the words and their limit
WORDS_WIDTH = 330                 # px: at most this wide for the words of a row (less in a narrow window)


def _combo(name: str, choices, text, plural: bool = False) -> QComboBox:
    box = QComboBox()
    box.setAccessibleName(name)
    box.setMinimumWidth(LIMIT_WIDTH)
    for value in choices:
        box.addItem(texts.MINUTES_OPTION.format(value) if plural else text.format(value=value), value)
    return box


class TraySection(QWidget):
    def __init__(self, ctx, parent=None, confirm=None):
        super().__init__(parent)
        self.ctx = ctx
        self.confirm = confirm              # replaces the first-time message box (tests)
        self.heading = texts.SETTINGS_TITLE
        self.tray = getattr(ctx, 'tray', None)
        config = rules.Config.read(ctx.settings)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(theme.SPACE[5])
        grid.setVerticalSpacing(theme.SPACE[2])
        grid.setColumnStretch(0, 1)
        row = 0

        self.tray_check = CheckRow(texts.TRAY_CHECK, texts.TRAY_HINT.format(place=enable.place(ctx)))
        self.tray_check.setChecked(bool(self.tray and self.tray.active))
        self.tray_check.toggled.connect(self._tray_toggled)
        grid.addWidget(self.tray_check, row, 0, 1, 2)
        row += 1
        self.problem = label(texts.NO_TRAY_HERE, 'error', wrap=True)
        self.problem.setVisible(self.tray is not None and not self.tray.available())
        grid.addWidget(self.problem, row, 0, 1, 2)
        row += 1

        self.options = QWidget()
        options = QGridLayout(self.options)
        options.setContentsMargins(0, theme.SPACE[3], 0, 0)
        options.setHorizontalSpacing(GAP)
        options.setVerticalSpacing(theme.SPACE[3])
        self.options.setMaximumWidth(WORDS_WIDTH + LIMIT_WIDTH + GAP)     # never so wide that a limit drifts far from its words
        self.rows = options
        options.setColumnStretch(2, 1)
        options.addWidget(label(texts.WATCH_HEADING), 0, 0, 1, 2)
        options.addWidget(label(texts.NETWORK_HINT.format(seconds=round(rules.INTERVAL)), 'dim', wrap=True), 1, 0, 1, 2)
        self.checks: dict[str, CheckRow] = {}
        self.limits: dict[str, QComboBox] = {}
        rows = (
            (rules.ROUTER, texts.ROUTER_CHECK, '', None),
            (rules.INTERNET, texts.INTERNET_CHECK, '', None),
            (rules.SLOW, texts.SLOW_CHECK, '',
             (rules.SLOW_KEY, rules.SLOW_CHOICES, config.slow_ms, texts.SLOW_OPTION)),
            (rules.DISK, texts.DISK_CHECK, '',
             (rules.DISK_KEY, rules.DISK_CHOICES, config.disk_percent, texts.DISK_OPTION)),
            (rules.BATTERY_LOW, texts.BATTERY_LOW_CHECK, '',
             (rules.BATTERY_KEY, rules.BATTERY_CHOICES, config.battery_percent, texts.BATTERY_LOW_OPTION)),
            (rules.BATTERY_WORN, texts.BATTERY_WORN_CHECK, texts.BATTERY_WORN_HINT.format(limit=CRITICAL_BELOW), None),
        )
        for number, (kind, text, hint, limit) in enumerate(rows, start=2):
            check = CheckRow(text, hint)
            check.setChecked(config.wants(kind))
            check.toggled.connect(lambda on, kind=kind: self._kind_toggled(kind, on))
            self.checks[kind] = check
            options.addWidget(check, number, 0)
            if limit:
                key, choices, chosen, phrase = limit
                combo = _combo(text, choices, phrase)
                combo.setCurrentIndex(max(0, combo.findData(chosen)))
                combo.currentIndexChanged.connect(lambda _i, key=key, combo=combo: self._limit_changed(key, combo))
                self.limits[kind] = combo
                options.addWidget(combo, number, 1, Qt.AlignmentFlag.AlignTop)
        last = len(rows) + 2
        minutes_row = QHBoxLayout()
        minutes_row.setSpacing(theme.SPACE[3])
        minutes_row.addWidget(label(texts.MINUTES_LABEL))
        self.minutes = _combo(texts.MINUTES_LABEL, rules.MINUTES_CHOICES, '', plural=True)
        self.minutes.setCurrentIndex(max(0, self.minutes.findData(config.minutes)))
        self.minutes.currentIndexChanged.connect(lambda _i: self._limit_changed(rules.MINUTES_KEY, self.minutes))
        minutes_row.addWidget(self.minutes)
        minutes_row.addStretch(1)
        options.addLayout(minutes_row, last, 0, 1, 2)
        options.addWidget(label(texts.MINUTES_HINT, 'dim', wrap=True), last + 1, 0, 1, 2)
        test_row = QHBoxLayout()
        self.test_button = button(texts.TEST, on_click=self._test)
        test_row.addWidget(self.test_button)
        test_row.addStretch(1)
        options.addLayout(test_row, last + 2, 0, 1, 2)
        self.test_message = label('', 'dim', wrap=True)
        self.test_message.hide()
        options.addWidget(self.test_message, last + 3, 0, 1, 2)
        grid.addWidget(self.options, row, 0, 1, 2)

        self._enable_options()
        if self.tray is not None:
            self.tray.changed.connect(self._sync)

    # ----- tray mode -----

    def _tray_toggled(self, on: bool) -> None:
        if self.tray is None:
            self._set_tray_check(False)
            return
        if on:
            if not enable.turn_on(self.ctx, self.confirm, self):
                self._set_tray_check(False)
                self.problem.setVisible(not self.tray.available())
        else:
            self.tray.set_enabled(False)
        self._enable_options()

    def _set_tray_check(self, on: bool) -> None:
        self.tray_check.box.blockSignals(True)
        self.tray_check.setChecked(on)
        self.tray_check.box.blockSignals(False)

    def _sync(self) -> None:
        """Tray mode was switched somewhere else (the Alerts page)."""
        if self.tray is not None:
            self._set_tray_check(self.tray.active)
            self._enable_options()

    def _enable_options(self) -> None:
        on = bool(self.tray and self.tray.active)
        self.options.setEnabled(on)
        for kind, check in self.checks.items():
            check.setEnabled(on)
            if kind in self.limits:
                self.limits[kind].setEnabled(on and check.isChecked())
        self.minutes.setEnabled(on)
        self.test_button.setEnabled(on)

    # ----- the alerts -----

    def _kind_toggled(self, kind: str, on: bool) -> None:
        self.ctx.settings.set(f'alert_{kind}', bool(on))
        if kind in self.limits:
            self.limits[kind].setEnabled(on)

    def _limit_changed(self, key: str, combo: QComboBox) -> None:
        self.ctx.settings.set(key, combo.currentData())

    def _test(self) -> None:
        if self.tray is None or not self.tray.active:
            self.test_message.setText(texts.TEST_OFF)
        else:
            self.tray.monitor.test_alert()
            self.test_message.setText(texts.TEST_SENT)
        self.test_message.show()
