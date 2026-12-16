"""The alert rules, without Qt: which alerts exist, their settings and thresholds, and the ``Engine`` that decides
when an alert is announced, when it is NOT repeated (cooldown) and when it is "recovered".

The six kinds (one switch each in Settings): the router stops answering, the internet stops answering, the internet is
slow or loses data, a drive is almost full, the battery is almost empty, the battery is worn out.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# ----- the kinds of alert -----
ROUTER, INTERNET, SLOW, DISK, BATTERY_LOW, BATTERY_WORN = 'router', 'internet', 'slow', 'disk', 'battery_low', 'battery_worn'
KINDS = (ROUTER, INTERNET, SLOW, DISK, BATTERY_LOW, BATTERY_WORN)
NETWORK_KINDS = (ROUTER, INTERNET, SLOW)

# ----- settings (all in settings.json; every default is here, so core/settings.py stays untouched) -----
TRAY_KEY = 'tray_enabled'               # keep running in the tray when the window is closed (OFF by default)
EXPLAINED_KEY = 'tray_explained'        # the "what will happen" explanation was confirmed once
MINUTES_KEY = 'alert_minutes'           # a network problem must last this long before it is announced
SLOW_KEY = 'alert_slow_ms'              # the internet counts as slow above this average delay
DISK_KEY = 'alert_disk_percent'         # a drive counts as almost full below this % free
BATTERY_KEY = 'alert_battery_percent'   # the battery counts as almost empty at or below this %, off the charger
MINUTES_CHOICES = (1, 2, 3, 5, 10)
SLOW_CHOICES = (100, 150, 250, 400)     # ms (core.checks.ping: 100 = warning, 250 = critical for the internet)
DISK_CHOICES = (5, 10, 15, 20)          # % free (core.checks.disk: 10 = warning, 5 = critical)
BATTERY_CHOICES = (10, 15, 20, 30)      # %
DEFAULTS = {TRAY_KEY: False, EXPLAINED_KEY: False, MINUTES_KEY: 3, SLOW_KEY: 250, DISK_KEY: 10, BATTERY_KEY: 15,
            **{f'alert_{kind}': True for kind in KINDS}}

# ----- how often, and how loud -----
INTERVAL = 30.0             # seconds between network readings (a few small pings; about 4 per address)
LOCAL_EVERY = 4             # drives and battery are read on every 4th reading (every 2 minutes): they change slowly
PINGS = 4                   # pings to each address per reading
SLOW_LOSS = 20.0            # % of pings lost over the whole "must last" time → "loses data" (the Latency tool's own
                            # critical level is 10 % over 60 pings; with 12 pings in a minute one lost ping must not alert)
COOLDOWN = 600.0            # seconds: a problem that clears and comes back sooner than this is not announced again
HISTORY_LIMIT = 50          # alerts kept in the history list
HYSTERESIS = {DISK: 2.0, BATTERY_LOW: 5.0}   # points beyond the limit before a problem counts as gone (no flicker)


def kind_of(key: str) -> str:
    """'disk:C:' → 'disk'."""
    return key.split(':', 1)[0]


def _choice(value, choices: tuple, default):
    """The saved value when it is one of the offered choices, else the nearest offered one (a hand-edited file)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return min(choices, key=lambda choice: abs(choice - number))


@dataclass(frozen=True)
class Config:
    """The alert settings, read from ``settings.json`` (bad values fall back to the nearest choice)."""
    enabled: frozenset
    minutes: int = 3
    slow_ms: int = 250
    disk_percent: int = 10
    battery_percent: int = 15

    @classmethod
    def read(cls, settings) -> 'Config':
        def get(key):
            value = settings.get(key, DEFAULTS[key]) if settings is not None else DEFAULTS[key]
            return DEFAULTS[key] if value is None else value
        return cls(enabled=frozenset(kind for kind in KINDS if get(f'alert_{kind}') is not False),
                   minutes=_choice(get(MINUTES_KEY), MINUTES_CHOICES, DEFAULTS[MINUTES_KEY]),
                   slow_ms=_choice(get(SLOW_KEY), SLOW_CHOICES, DEFAULTS[SLOW_KEY]),
                   disk_percent=_choice(get(DISK_KEY), DISK_CHOICES, DEFAULTS[DISK_KEY]),
                   battery_percent=_choice(get(BATTERY_KEY), BATTERY_CHOICES, DEFAULTS[BATTERY_KEY]))

    def wants(self, kind: str) -> bool:
        return kind in self.enabled


# ----- conditions in, alerts out -----

ALERT, RECOVERED, TEST = 'alert', 'recovered', 'test'


@dataclass(frozen=True)
class Condition:
    """What one check says right now. ``bad``: True = the problem is there, False = fine, None = cannot tell (nothing
    changes). ``detail`` holds the numbers the message needs."""
    bad: bool | None
    detail: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Alert:
    """One line of the alert history: an alert, its recovery, or a test."""
    time: float
    key: str                    # 'internet', 'disk:C:' …
    event: str                  # ALERT / RECOVERED / TEST
    detail: dict = field(default_factory=dict)

    @property
    def kind(self) -> str:
        return kind_of(self.key)


@dataclass
class _State:
    active: bool = False
    announced: bool = False     # this episode was announced (so its end is announced too)
    last_alert: float | None = None
    detail: dict = field(default_factory=dict)


class Engine:
    """Turns conditions into events. A problem is announced once when it starts; it is not announced again while it
    lasts; one that clears and returns within ``cooldown`` seconds of the last announcement stays quiet (no flicker);
    when an announced problem clears, one "recovered" event follows. No Qt, no clock of its own (``now`` is passed in)."""

    def __init__(self, cooldown: float = COOLDOWN):
        self.cooldown = cooldown
        self.states: dict[str, _State] = {}

    def update(self, now: float, conditions: dict[str, Condition]) -> list[Alert]:
        events = []
        for key, condition in conditions.items():
            if condition.bad is None:
                continue
            state = self.states.setdefault(key, _State())
            if condition.bad:
                state.detail = condition.detail
                if not state.active:
                    state.active = True
                    state.announced = state.last_alert is None or now - state.last_alert >= self.cooldown
                    if state.announced:
                        state.last_alert = now
                        events.append(Alert(now, key, ALERT, condition.detail))
            elif state.active:
                state.active = False
                if state.announced:
                    state.announced = False
                    events.append(Alert(now, key, RECOVERED, condition.detail or state.detail))
        return events

    def active(self) -> list[str]:
        """The keys of the problems that are there now (announced or not)."""
        return [key for key, state in self.states.items() if state.active]

    def details(self) -> dict[str, dict]:
        return {key: state.detail for key, state in self.states.items() if state.active}

    def drop(self, keep) -> None:
        """Forget every key for which ``keep(key)`` is False, silently (a switch turned off, a drive removed). A
        forgotten key that comes back is a new problem."""
        for key in [key for key in self.states if not keep(key)]:
            del self.states[key]

    def clear(self) -> None:
        self.states.clear()
