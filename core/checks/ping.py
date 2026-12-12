"""Ping rules shared by the Latency monitor and the slow-internet wizard. No Qt.

The targets (the router and one public server, both from Settings → Latency monitor), the plain thresholds and the
numbers over a list of pings. A router that does not answer pings while the internet works is not a problem: many
routers ignore pings. Every threshold is a named constant here, and only here.
"""
from __future__ import annotations

from dataclasses import dataclass

from core.verdict import Status

ROUTER, PUBLIC = 'router', 'public'
ROUTER_KEY = 'latency_router'   # setting: '' = the router the computer uses, else an IPv4 address typed in Settings
PUBLIC_KEY = 'latency_public'   # setting: the public server to ping
DEFAULT_PUBLIC = '1.1.1.1'      # Cloudflare's public DNS server: answers pings, near almost everyone

PING_TIMEOUT = 1.0              # seconds to wait for an answer before the ping counts as lost
MIN_SAMPLES = 5                 # pings needed before any verdict at all
DOWN_AFTER = 5                  # this many pings in a row without an answer → "does not answer"
LOSS_WARNING = 2.0              # % of pings lost → warning (two lost pings out of sixty)
LOSS_CRITICAL = 10.0            # % of pings lost → critical
ROUTER_DELAY_WARNING = 30       # ms average to the router → warning (a healthy home network is under 10 ms)
ROUTER_DELAY_CRITICAL = 100     # ms → critical
PUBLIC_DELAY_WARNING = 100      # ms average to the internet → warning
PUBLIC_DELAY_CRITICAL = 250     # ms → critical


@dataclass(frozen=True)
class Stats:
    sent: int
    lost: int
    loss: float                 # % lost
    average: float | None       # ms, of the pings that were answered
    latest: float | None        # ms of the newest ping; None when it got no answer
    down: bool                  # the last DOWN_AFTER pings got no answer


def stats_of(pings) -> Stats | None:
    """Numbers over a list of PingResult (oldest first); None for an empty list."""
    pings = list(pings)
    if not pings:
        return None
    answered = [p.ms for p in pings if p.ok]
    lost = len(pings) - len(answered)
    last = pings[-DOWN_AFTER:]
    return Stats(sent=len(pings), lost=lost, loss=100.0 * lost / len(pings),
                 average=sum(answered) / len(answered) if answered else None,
                 latest=pings[-1].ms if pings[-1].ok else None,
                 down=len(last) >= DOWN_AFTER and not any(p.ok for p in last))


def thresholds(key: str) -> tuple[float, float]:
    """(warning, critical) average delay in ms for the router or the public server."""
    return (ROUTER_DELAY_WARNING, ROUTER_DELAY_CRITICAL) if key == ROUTER else (PUBLIC_DELAY_WARNING,
                                                                                 PUBLIC_DELAY_CRITICAL)


def status_of(stats: Stats, delay_warning: float, delay_critical: float) -> Status:
    if stats.down or stats.loss >= LOSS_CRITICAL or (stats.average or 0) >= delay_critical:
        return Status.CRITICAL
    if stats.loss >= LOSS_WARNING or (stats.average or 0) >= delay_warning:
        return Status.WARNING
    return Status.GOOD


def status_for(key: str, stats: Stats) -> Status:
    """The status of the router's or the public server's pings."""
    return status_of(stats, *thresholds(key))


# ---------- the targets from Settings ----------

def _setting(settings, key: str, default: str) -> str:
    value = settings.get(key, default) if settings is not None else default
    return str(value or '').strip()


def typed_router(system, settings) -> str:
    """The router address typed in Settings, or '' for "the one the computer uses" (also for a typing mistake)."""
    typed = _setting(settings, ROUTER_KEY, '')
    return typed if typed and system.is_ipv4(typed) else ''


def router_address(system, settings):
    """The router to ping: the typed one, else the computer's own (an address, or ``Unavailable`` with the reason)."""
    return typed_router(system, settings) or system.default_gateway()


def public_address(system, settings) -> str:
    """The public server to ping: the typed one, else the default (also for a typing mistake)."""
    typed = _setting(settings, PUBLIC_KEY, DEFAULT_PUBLIC)
    return typed if system.is_ipv4(typed) else DEFAULT_PUBLIC
