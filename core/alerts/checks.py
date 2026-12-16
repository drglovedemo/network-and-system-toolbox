"""What the background watch reads, and how it judges it. No Qt.

Everything reuses the app's own checks: the targets and ping limits of ``core.checks.ping`` (the router and the public
server from Settings → Latency monitor), the drive limits of ``core.checks.disk`` and the battery health limit of
``core.checks.battery``. Readings come from ``core.platform``; this file runs no OS command itself.

A network reading is a small burst of pings (``rules.PINGS`` per address). A problem counts only when it lasts the
whole "must last" time (``Config.minutes``), so one lost packet never alerts.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field

from core.checks import ping as pings
from core.checks.battery import CRITICAL_BELOW, health
from core.platform import BatteryInfo, DiskInfo, Unavailable

from . import rules
from .rules import Condition

log = logging.getLogger('health.alerts')


@dataclass(frozen=True)
class NetSample:
    """One network reading. ``router`` / ``public`` are the numbers of the pings to that address, or None when it was
    not pinged (no router known, or the system does not let the app ping)."""
    time: float
    router: pings.Stats | None
    public: pings.Stats | None


@dataclass(frozen=True)
class Reading:
    """Everything one background reading brought. A part that is None was not read (switched off, not due yet, or it
    failed and was skipped)."""
    time: float
    net: NetSample | None = None
    disks: tuple | None = None
    battery: object = None          # BatteryInfo, Unavailable, or None
    errors: tuple = field(default_factory=tuple)    # plain notes of the parts that failed (kept for the log)


# ---------------------------------------------------------------- reading

def _burst(system, host: str, count: int = rules.PINGS):
    results = []
    for _ in range(count):
        found = system.ping(host, pings.PING_TIMEOUT)
        if isinstance(found, Unavailable):
            return None             # this computer will not let the app ping: nothing can be said
        results.append(found)
    return pings.stats_of(results)


def sample_network(system, settings, now: float) -> NetSample:
    router = pings.router_address(system, settings)
    return NetSample(now,
                     _burst(system, router) if isinstance(router, str) else None,
                     _burst(system, pings.public_address(system, settings)))


def read(system, settings, config: rules.Config, now: float, cycle: int) -> Reading:
    """One background reading. Only what is switched on is read; a part that raises is logged and skipped, the rest
    still counts. Runs on a worker thread."""
    errors = []
    net = disks = battery = None

    def attempt(name, fn):
        try:
            return fn()
        except Exception as error:      # a bug or an odd system answer: skip this part, keep watching
            log.error('Alert check "%s" failed: %s', name, error, exc_info=True)
            errors.append(f'{name}: {error}')
            return None

    if any(config.wants(kind) for kind in rules.NETWORK_KINDS):
        net = attempt('network', lambda: sample_network(system, settings, now))
    if cycle % rules.LOCAL_EVERY == 0:
        if config.wants(rules.DISK):
            found = attempt('disks', system.disks)
            disks = tuple(found) if found is not None else None
        if config.wants(rules.BATTERY_LOW) or config.wants(rules.BATTERY_WORN):
            battery = attempt('battery', system.battery)
    return Reading(now, net, disks, battery, tuple(errors))


# ---------------------------------------------------------------- judging: the network

def _answered(stats) -> bool:
    return stats is not None and stats.lost < stats.sent


def _silent(stats) -> bool:
    """Every ping of this reading got no answer (False when there are no numbers at all)."""
    return stats is not None and stats.sent > 0 and stats.lost >= stats.sent


def network_conditions(samples, config: rules.Config, interval: float = rules.INTERVAL) -> dict[str, Condition]:
    """The router / internet / slow conditions from the recent readings (oldest first). Only a full window of readings
    can say "bad"; a problem is "gone" as soon as the newest reading is fine."""
    samples = list(samples)
    if not samples:
        return {}
    newest = samples[-1]
    window = config.minutes * 60.0
    covered = samples[0].time <= newest.time - window + interval / 2
    recent = [s for s in samples if s.time >= newest.time - window - interval / 2]
    out: dict[str, Condition] = {}

    public_down = covered and all(_silent(s.public) for s in recent)
    router_down = public_down and all(_silent(s.router) for s in recent)
    router_known = any(s.router is not None for s in recent)

    # The router: it is a problem only when the internet is also gone (many routers ignore pings: the Latency tool
    # treats a silent router with a working internet as fine, and so does this).
    if config.wants(rules.ROUTER) and router_known:
        if router_down:
            out[rules.ROUTER] = Condition(True)
        elif _answered(newest.router) or _answered(newest.public):
            out[rules.ROUTER] = Condition(False)

    # The internet: the public server never answers while the router is not the cause.
    if config.wants(rules.INTERNET):
        if public_down and not router_down:
            out[rules.INTERNET] = Condition(True, {'router_ok': _answered(newest.router) if router_known else None})
        elif _answered(newest.public):
            out[rules.INTERNET] = Condition(False)

    # Slow or losing data: judged over the whole window. A reading with no answer at all belongs to "the internet is
    # down", so it is left out here (an outage that just ended must not read as "slow").
    if config.wants(rules.SLOW):
        measured = [s.public for s in recent if _answered(s.public)]
        if measured and not public_down:
            sent = sum(s.sent for s in measured)
            loss = 100.0 * sum(s.lost for s in measured) / sent
            delays = [s.average for s in measured if s.average is not None]
            average = sum(delays) / len(delays) if delays else None
            slow = average is not None and average >= config.slow_ms
            lossy = loss >= rules.SLOW_LOSS
            if covered and (slow or lossy):
                out[rules.SLOW] = Condition(True, {'ms': round(average) if average is not None else None,
                                                   'loss': round(loss), 'slow': slow, 'lossy': lossy})
            elif _answered(newest.public) and _slow_now(newest.public, config) is False:
                out[rules.SLOW] = Condition(False)
    return out


def _slow_now(stats, config: rules.Config) -> bool | None:
    """Is the newest reading still slow or lossy? None when it has no numbers."""
    if stats is None or not stats.sent:
        return None
    if stats.average is not None and stats.average >= config.slow_ms:
        return True
    return 100.0 * stats.lost / stats.sent >= rules.SLOW_LOSS


# ---------------------------------------------------------------- judging: this computer

def disk_conditions(disks, config: rules.Config) -> dict[str, Condition]:
    """One condition per drive: below the chosen % free is a problem; it is gone 2 points above the limit."""
    out = {}
    for disk in disks or ():
        if not isinstance(disk, DiskInfo) or disk.total <= 0:
            continue
        free = 100.0 * disk.free / disk.total
        key = f'{rules.DISK}:{disk.mount}'
        detail = {'name': disk.name, 'percent': math.floor(free), 'free': disk.free}
        if free < config.disk_percent:
            out[key] = Condition(True, detail)
        elif free >= config.disk_percent + rules.HYSTERESIS[rules.DISK]:
            out[key] = Condition(False, detail)
    return out


def battery_conditions(info, config: rules.Config) -> dict[str, Condition]:
    """"Almost empty" (off the charger, at or below the chosen %) and "worn out" (health below the Battery tool's
    critical limit). A computer without a battery, or one the system will not read, gives nothing."""
    if not isinstance(info, BatteryInfo):
        return {}
    out = {}
    if config.wants(rules.BATTERY_LOW) and info.percent is not None and info.plugged is not None:
        detail = {'percent': round(info.percent)}
        if info.plugged or info.percent >= config.battery_percent + rules.HYSTERESIS[rules.BATTERY_LOW]:
            out[rules.BATTERY_LOW] = Condition(False, detail)
        elif info.percent <= config.battery_percent:
            out[rules.BATTERY_LOW] = Condition(True, detail)
    if config.wants(rules.BATTERY_WORN):
        found = health(info)
        if found is not None:
            shown = int(found + 0.5)
            detail = {'percent': shown}
            if shown < CRITICAL_BELOW:
                out[rules.BATTERY_WORN] = Condition(True, detail)
            elif shown >= CRITICAL_BELOW + 2:
                out[rules.BATTERY_WORN] = Condition(False, detail)
    return out
