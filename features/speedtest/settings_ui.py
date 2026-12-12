"""The test server inside Settings: Automatic (the program picks the nearest one) or one of LibreSpeed's public
servers. The list is only loaded when the owner clicks the button (a network call, run as a background job). The pick
is saved at once (``speedtest_server`` = the server's number, ``''`` for automatic)."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QGridLayout, QWidget

from core.widgets import button, label, restyle

from . import logic, texts

TOOL = 'speedtest'


class ServerSection(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.heading = texts.SETTINGS_TITLE
        self.job = None
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(4)
        self.server = QComboBox()
        self.server.setAccessibleName(texts.SERVER_LABEL)
        self.server.setMinimumWidth(320)
        self._fill([])
        self.server.currentIndexChanged.connect(self.save)
        self.get_list = button(texts.GET_LIST, on_click=self.load_list)
        grid.addWidget(label(texts.SERVER_LABEL), 0, 0)
        grid.addWidget(self.server, 0, 1)
        grid.addWidget(self.get_list, 0, 2)
        grid.addWidget(label(texts.LIST_HINT, 'dim', wrap=True), 1, 1, 1, 2)
        self.message = label(wrap=True)
        self.message.hide()
        grid.addWidget(self.message, 2, 1, 1, 2)
        grid.setColumnStretch(3, 1)

    def _fill(self, servers):
        """Automatic, the saved server (if it is not in ``servers``), then the servers."""
        saved = logic.chosen_server(self.ctx.settings)
        self.server.blockSignals(True)
        self.server.clear()
        self.server.addItem(texts.SERVER_AUTO, '')
        known = {number for number, _ in servers}
        if saved and saved not in known:
            name = self.ctx.settings.get(logic.SERVER_NAME_KEY, '') or saved
            self.server.addItem(texts.SERVER_SAVED.format(name=name), saved)
        for number, name in servers:
            self.server.addItem(name, number)
        self.server.setCurrentIndex(max(0, self.server.findData(saved)))
        self.server.blockSignals(False)

    def load_list(self):
        if self.job is not None and self.job.active:
            return
        self.get_list.setEnabled(False)
        self._say(texts.LISTING, 'dim')
        system = self.ctx.platform
        job = self.ctx.jobs.submit(texts.LIST_JOB, TOOL, lambda job: logic.list_servers(system, job), start=False)
        job.finished.connect(self._listed)
        self.job = job
        job.start()

    def _listed(self, servers):
        self.get_list.setEnabled(True)
        if servers is None:
            self._say(self.job.error or texts.TEST_CANCELLED, 'error')
            return
        self._fill(servers)
        self._say(texts.LIST_DONE.format(count=len(servers)), 'dim')

    def save(self):
        number, name = self.server.currentData() or '', self.server.currentText()
        self.ctx.settings.set(logic.SERVER_KEY, number)
        self.ctx.settings.set(logic.SERVER_NAME_KEY, name if number else '')
        self._say(texts.SERVER_CHOSEN.format(name=name) if number else texts.SERVER_AUTOMATIC, 'dim')

    def _say(self, text: str, role: str):
        self.message.setText(text)
        restyle(self.message, 'role', role)
        self.message.show()
