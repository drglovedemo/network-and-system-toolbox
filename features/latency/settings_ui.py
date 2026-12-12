"""The latency targets inside Settings: the router address (empty = the one the computer uses) and the public server.
The shell shows this widget under its heading (``feature.settings_section``). A wrong address is explained and not
saved; a right one is saved at once and the monitor uses it from its next ping."""
from __future__ import annotations

import ipaddress

from PySide6.QtWidgets import QGridLayout, QLineEdit, QWidget

from core.widgets import button, label

from . import texts
from .logic import DEFAULT_PUBLIC

KEYS = {'latency_router': '', 'latency_public': DEFAULT_PUBLIC}


def is_ipv4(text: str) -> bool:
    try:
        return isinstance(ipaddress.ip_address(text), ipaddress.IPv4Address)
    except ValueError:
        return False


class TargetsSection(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.heading = texts.SETTINGS_TITLE
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(4)
        self.fields: dict[str, QLineEdit] = {}
        for row, (key, name, hint) in enumerate((('latency_router', texts.TARGET_ROUTER, texts.TARGET_ROUTER_HINT),
                                                 ('latency_public', texts.TARGET_PUBLIC, texts.TARGET_PUBLIC_HINT))):
            edit = QLineEdit(str(ctx.settings.get(key, KEYS[key]) or ''))
            edit.setAccessibleName(name)
            edit.setMaximumWidth(220)
            edit.editingFinished.connect(lambda key=key: self.save(key))
            self.fields[key] = edit
            grid.addWidget(label(name), 2 * row, 0)
            grid.addWidget(edit, 2 * row, 1)
            grid.addWidget(label(hint, 'dim', wrap=True), 2 * row + 1, 1, 1, 2)
        grid.setColumnStretch(2, 1)
        self.message = label(wrap=True)
        self.message.hide()
        grid.addWidget(self.message, 4, 0, 1, 3)
        grid.addWidget(button(texts.STANDARD_TARGETS, on_click=self.reset), 5, 0, 1, 2)

    def save(self, key: str):
        text = self.fields[key].text().strip()
        if text and not is_ipv4(text):
            self._say(texts.INVALID.format(text=text), error=True)
            return
        if key == 'latency_public' and not text:
            text = DEFAULT_PUBLIC
            self.fields[key].setText(text)
        if self.ctx.settings.get(key, KEYS[key]) != text:
            self.ctx.settings.set(key, text)
            self._say(texts.SAVED)
        else:
            self.message.hide()

    def reset(self):
        for key, standard in KEYS.items():
            self.fields[key].setText(standard)
            self.ctx.settings.set(key, standard)
        self._say(texts.SAVED)

    def _say(self, text: str, error: bool = False):
        self.message.setText(text)
        self.message.setProperty('role', 'error' if error else 'dim')
        self.message.style().unpolish(self.message)
        self.message.style().polish(self.message)
        self.message.show()
