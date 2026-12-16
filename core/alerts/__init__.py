"""Tray mode and background alerts (M12): the app can live in the system tray, keep a light watch on the internet,
the router, free disk space and the battery while its window is closed, and show a notification when something is
wrong (and again when it clears).

- ``rules``: the settings, the six kinds of alert and the ``Engine`` (cooldown, "recovered"); no Qt.
- ``checks``: reads the numbers through ``core.platform`` and turns them into yes / no conditions; no Qt.
- ``log``: the short alert history kept in the data folder; no Qt.
- ``messages``: the words of one alert (``texts`` / ``texts_es_mx``); no Qt.
- ``monitor``: the repeating background reading (``core.jobs.Ticker``) that feeds the engine.
- ``tray``: the tray icon, its menu, hiding the window to the tray and quitting.
Tools reach all of it through ``ctx.tray`` (``tray.TrayController``).
"""
