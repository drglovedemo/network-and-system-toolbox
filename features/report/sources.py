"""Where the report's facts come from, the part without Qt.

The report shows what the other tools already know. Features never import each other (ARCHITECTURE.md rule 4), so this
file is the ONE deliberate exception, kept soft: each section asks for another tool's ``logic`` module by name, at the
moment it is needed. A tool whose folder is deleted (or that fails to load) gives a section that says "Not measured";
nothing else changes. Nothing here changes the computer, writes to the history or starts a network connection: the
network facts come from what the Latency monitor and the Speed test saved earlier, and "not measured" says so when they
saved nothing.

Every reader returns a ``Section``. A reader that fails for any reason becomes "Not measured" with the reason, so one
broken part never stops the export.
"""
from __future__ import annotations

import importlib
import time
from dataclasses import dataclass

from core.errors import explain
from core.verdict import Status, worst

from . import texts

LATENCY_HOURS = 24
SPEED_SAMPLE = 5                    # the speed tests behind "usual speed"
TOP_STARTUP = 8
TOP_BACKGROUND = 5
SETTLE = 0.3                        # seconds the overview waits so its processor reading has something to measure


@dataclass(frozen=True)
class Item:
    name: str
    value: str
    status: Status | None = None        # None: a plain fact that is not judged
    note: str = ''
    private: bool = False               # an address or a name: "Hidden" while the owner hides them
    healthy: str = ''                   # the healthy range in words, '' when there is none


@dataclass(frozen=True)
class Section:
    key: str
    title: str
    measured: bool = True               # False: "Not measured"
    status: Status | None = None        # the section's overall status; None: not judged
    headline: str = ''                  # one sentence
    items: tuple = ()
    when: str = ''                      # "Latest test: 2026-12-15 14:32"
    private_title: bool = False


def _logic(tool: str):
    """Another tool's logic module, or None when it is not there (deleted, or failed to load)."""
    try:
        return importlib.import_module(f'features.{tool}.logic')
    except Exception:
        return None


def not_measured(key: str, why: str = '') -> Section:
    return Section(key, texts.SECTIONS[key], measured=False, headline=why or texts.NOT_MEASURED_WHY[key])


def guarded(key: str, reader, *args) -> Section:
    """Run a reader; anything that goes wrong is "Not measured" with a plain reason, never a crash."""
    try:
        section = reader(*args)
    except Exception as error:
        return not_measured(key, texts.COULD_NOT_READ.format(detail=explain(error)))
    return section if section is not None else not_measured(key)


def _worst(items) -> Status | None:
    found = [i.status for i in items if i.status is not None]
    return worst(found) if found else None


def stamp(seconds) -> str:
    return time.strftime('%Y-%m-%d %H:%M', time.localtime(seconds))


# ======================================================================= the readers

def overview(system, history, settings, now, hide) -> Section:
    logic = _logic('overview')
    if logic is None:
        return None
    snapshot = logic.Sampler(system, settle=SETTLE).sample()
    items, number = [], 0
    for row in snapshot.rows:
        name = row.name
        if row.key.startswith('disk'):
            number += 1
            name = texts.DRIVE_N.format(n=number) if hide else name
        text = row.verdict.text if row.verdict.status != Status.GOOD else ''
        items.append(Item(name, row.value, row.verdict.status, text, healthy=row.healthy))
    return Section('overview', texts.SECTIONS['overview'], True, snapshot.verdict.status, snapshot.verdict.text,
                   tuple(items))


def network(system, history, settings, now, hide) -> Section:
    from core import platform as p
    from core.checks import ping
    items = []
    kind = system.connection_type()
    items.append(Item(texts.CONNECTION, texts.CONNECTION_KINDS.get(kind, texts.CONNECTION_KINDS['unknown'])))
    router = system.default_gateway()
    items.append(Item(texts.ROUTER_ADDRESS, router if isinstance(router, str) else texts.NOT_FOUND_NOW, None, '',
                      private=isinstance(router, str)))
    if kind == p.CONNECTION_WIFI:
        link = system.wifi_link()
        if getattr(link, 'signal', None) is not None:
            items.append(Item(texts.WIFI_SIGNAL, f'{link.signal}%' if _en() else f'{link.signal} %'))
    since = now - LATENCY_HOURS * 3600
    saved = history.latency(since, now)
    for target in (ping.ROUTER, ping.PUBLIC):
        rows = [r for r in saved if r.target == target]
        sent = sum(r.sent for r in rows)
        if not sent:
            items.append(Item(texts.LATENCY_NAMES[target], texts.NOT_MEASURED, None, texts.NO_LATENCY))
            continue
        lost = sum(r.lost for r in rows)
        answered = [r for r in rows if r.avg_ms is not None and r.sent > r.lost]
        weight = sum(r.sent - r.lost for r in answered)
        average = sum(r.avg_ms * (r.sent - r.lost) for r in answered) / weight if weight else None
        stats = ping.Stats(sent, lost, 100.0 * lost / sent, average, None, False)
        status = ping.status_for(target, stats)
        value = texts.LATENCY_VALUE.format(delay=_ms(average), loss=_pct(stats.loss))
        items.append(Item(texts.LATENCY_NAMES[target], value, status,
                          texts.LATENCY_NOTE.format(minutes=len(rows), hours=LATENCY_HOURS)))
    return Section('network', texts.SECTIONS['network'], True, _worst(items),
                   texts.NETWORK_HEADLINE_OK if _worst(items) in (None, Status.GOOD) else texts.NETWORK_HEADLINE_BAD,
                   tuple(items))


def dns(system, history, settings, now, hide) -> Section:
    from core import platform as p
    servers = system.dns_servers()
    if not isinstance(servers, list):
        return Section('dns', texts.SECTIONS['dns'], True, Status.WARNING, texts.NO_DNS_SERVERS, ())
    items = [Item(texts.DNS_SERVER_N.format(n=i), address, None, '', private=True)
             for i, address in enumerate(servers, 1)]
    items.append(Item(texts.DNS_COMPARISON, texts.NOT_MEASURED, None, texts.DNS_COMPARISON_WHY))
    return Section('dns', texts.SECTIONS['dns'], True, None, texts.DNS_COUNT.format(count=len(servers)), tuple(items))


def speed(system, history, settings, now, hide) -> Section:
    logic = _logic('speedtest')
    if logic is None:
        return None
    rows = history.speedtests(0, now)
    if not rows:
        return not_measured('speed', texts.NO_SPEED_YET)
    last = rows[-1]
    assessment = logic.assess(last)
    items = [Item(r.name, r.value, r.status, r.reason, healthy=r.healthy) for r in logic.readings(last)]
    items.append(Item(texts.SPEED_SAVED, texts.SPEED_SAVED_VALUE.format(count=len(rows))))
    return Section('speed', texts.SECTIONS['speed'], True, assessment.verdict.status, assessment.verdict.text,
                   tuple(items), texts.LATEST.format(when=stamp(last.time)))


def disk_health(system, history, settings, now, hide) -> Section:
    logic = _logic('disk_health')
    if logic is None:
        return None
    found = logic.read_drives(system)
    if not isinstance(found, list) or not found:
        from core.platform import Unavailable
        reason = found.reason if isinstance(found, Unavailable) else 'not_supported'
        return Section('disk_health', texts.SECTIONS['disk_health'], True, Status.LIMITED,
                       logic.texts.REASONS.get(reason, logic.texts.NO_DRIVES), ())
    previous = {}
    for row in history.disk_health(until=now):
        previous[row.drive] = row
    verdict, reports = logic.judge_all(found, previous, now)
    items = []
    for number, report in enumerate(reports, 1):
        name = texts.DRIVE_N.format(n=number) if hide else report.name
        note = report.verdict.text if report.verdict.status != Status.GOOD else ''
        items.append(Item(name, f'{report.description}. {report.numbers}'.strip('. '), report.verdict.status, note))
    return Section('disk_health', texts.SECTIONS['disk_health'], True, verdict.status, verdict.text, tuple(items))


def battery(system, history, settings, now, hide) -> Section:
    logic = _logic('battery')
    if logic is None:
        return None
    report = logic.judge(system.battery(), '')
    if report.no_battery:
        return Section('battery', texts.SECTIONS['battery'], True, None, report.verdict.text)
    items = [Item(row.name, row.value, row.status,
                  row.detail if row.status in (Status.WARNING, Status.CRITICAL, Status.LIMITED) else '',
                  healthy=row.healthy) for row in report.rows]
    if report.note:
        items.append(Item(texts.LIMITED_NOTE, report.note))
    return Section('battery', texts.SECTIONS['battery'], True, report.verdict.status, report.verdict.text, tuple(items))


def storage(system, history, settings, now, hide) -> Section:
    logic = _logic('overview')
    if logic is None:
        return None
    base = getattr(system, 'size_base', 1024)
    disks = [d for d in system.disks() if d.total > 0]
    if not disks:
        return None
    items, verdicts = [], []
    for number, disk in enumerate(disks, 1):
        free = 100.0 * disk.free / disk.total
        name = texts.DRIVE_N.format(n=number) if hide else disk.name
        verdict = logic.drive_verdict(name, free)
        verdicts.append(verdict)
        value = texts.DRIVE_VALUE.format(free=logic.format_bytes(disk.free, base), total=logic.format_bytes(disk.total, base),
                                         percent=int(free))
        items.append(Item(name, value, verdict.status, '' if verdict.status == Status.GOOD else verdict.text,
                          healthy=logic.texts.HEALTHY_DRIVE.format(limit=logic.DRIVE_LOW)))
    status = worst(v.status for v in verdicts)
    headline = texts.STORAGE_OK if status == Status.GOOD else next(v.text for v in verdicts if v.status == status)
    return Section('storage', texts.SECTIONS['storage'], True, status, headline, tuple(items))


def startup_apps(system, history, settings, now, hide) -> Section:
    logic = _logic('startup_apps')
    if logic is None:
        return None
    snapshot = logic.read(system)
    on = [r for r in snapshot.starts if r.state == 'on']
    items = [Item(texts.STARTUP_COUNT, texts.STARTUP_COUNT_VALUE.format(on=len(on), total=len(snapshot.starts)))]
    items += [Item(r.name, r.publisher or '', None) for r in on[:TOP_STARTUP]]
    if len(on) > TOP_STARTUP:
        items.append(Item('…', texts.AND_MORE.format(count=len(on) - TOP_STARTUP)))
    for row in snapshot.running[:TOP_BACKGROUND]:
        items.append(Item(texts.RUNNING_PREFIX.format(name=row.name), logic.format_bytes(row.memory) if row.memory else ''))
    if snapshot.limited:
        items.append(Item(texts.LIMITED_NOTE, snapshot.limited))
    return Section('startup_apps', texts.SECTIONS['startup_apps'], True, snapshot.verdict.status, snapshot.verdict.text,
                   tuple(items))


def benchmark(system, history, settings, now, hide) -> Section:
    logic = _logic('benchmark')
    if logic is None:
        return None
    runs = history.benchmarks(0, now)
    report = logic.last_report(runs)
    if report is None:
        return not_measured('benchmark', texts.NO_BENCHMARK_YET)
    items = [Item(r.name, r.value, r.status, ' '.join(p for p in (r.reason, r.detail) if p), healthy=r.healthy)
             for r in report.rows]
    return Section('benchmark', texts.SECTIONS['benchmark'], True, report.verdict.status, report.verdict.text,
                   tuple(items), texts.LATEST.format(when=stamp(runs[-1].time)))


READERS = (('overview', overview), ('network', network), ('dns', dns), ('speed', speed), ('disk_health', disk_health),
           ('battery', battery), ('storage', storage), ('startup_apps', startup_apps), ('benchmark', benchmark))


def _en() -> bool:
    from core import language
    return language.current() == language.ENGLISH


def _ms(value) -> str:
    if value is None:
        return '–'
    return f'{value:.1f} ms' if value < 10 else f'{value:.0f} ms'


def _pct(value: float) -> str:
    text = f'{value:.1f}'.rstrip('0').rstrip('.') if value < 10 else f'{value:.0f}'
    return f'{text}%' if _en() else f'{text} %'
