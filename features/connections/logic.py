"""Connections, the part without Qt: which programs have network connections or open ports.

The platform layer (``platform.connections``) reads what the system gives a normal user: Windows lists every program's
connections (some without a program name); a Mac refuses the whole-computer list and answers only for the programs of
the person using it (checked on a real Mac, 12 December 2026: of 888 programs, 306 refused and the 582 that answered
had 47 connections between 8 of them). The app never asks for administrator rights, so the page says what is missing
instead (``ConnectionList.hidden``).

Each row says who can reach a port that waits ("only this computer", "anyone on your network") or where a connection
goes ("your network", "the internet"). Nothing is saved.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from ipaddress import IPv6Address, ip_address

from core.platform import (CONN_CLOSING, CONN_CONNECTED, CONN_CONNECTING, CONN_LISTENING, CONN_OPEN, NOT_SUPPORTED,
                           Connection, Unavailable)
from core.verdict import Status, Verdict

from . import texts

# Where an address is.
THIS_COMPUTER, NETWORK, INTERNET, ANYONE = 'this_computer', 'network', 'internet', 'anyone'
_ORDER = {CONN_CONNECTED: 0, CONN_CONNECTING: 1, CONN_LISTENING: 2, CONN_OPEN: 3, CONN_CLOSING: 4}


@dataclass(frozen=True)
class Row:
    program: str                # the program's name, or "Unknown program"
    protocol: str               # 'TCP' / 'UDP'
    port: int                   # the port on this computer
    state: str                  # a key of ``texts.STATES``
    details: str                # "203.0.113.5:443 · the internet" or "reachable by: only this computer"
    searchable: str             # lower-case text the filter looks at
    copies: int = 1             # how many identical rows this stands for (a browser's helper programs repeat each other)


@dataclass(frozen=True)
class Snapshot:
    verdict: Verdict            # the one-line summary (Limited when the system hides some programs)
    note: str                   # why the list is not complete, '' when it is
    rows: tuple[Row, ...]
    programs: int


def where(address: str) -> str:
    """THIS_COMPUTER / NETWORK (private, link-local) / INTERNET for an address at the other end of a connection."""
    try:
        ip = ip_address(address.split('%', 1)[0])
    except ValueError:
        return INTERNET
    if isinstance(ip, IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if ip.is_loopback:
        return THIS_COMPUTER
    return NETWORK if ip.is_private or ip.is_link_local else INTERNET


def reach(address: str) -> str:
    """Who can connect to a port that waits on ``address``: THIS_COMPUTER (loopback), ANYONE (every address of this
    computer: 0.0.0.0 or ::), else the kind of network the address is on."""
    try:
        ip = ip_address(address.split('%', 1)[0])
    except ValueError:
        return ANYONE
    if isinstance(ip, IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ANYONE if ip.is_unspecified else where(address)


def row_of(connection: Connection) -> Row:
    protocol = connection.protocol.upper()
    program = connection.program or texts.UNKNOWN_PROGRAM
    if connection.remote_address:
        remote = f'{connection.remote_address}:{connection.remote_port}'
        details = texts.GOES_TO.format(address=remote, where=texts.WHERE[where(connection.remote_address)])
    else:
        details = texts.REACHABLE_BY.format(who=texts.REACH[reach(connection.local_address)])
        remote = ''
    return Row(program, protocol, connection.local_port, connection.state, details,
               f'{program} {protocol} {connection.local_port} {remote} {connection.local_address}'.lower())


def sort_key(row: Row):
    return (row.program.lower(), _ORDER.get(row.state, 9), row.port)


def merged(rows) -> list[Row]:
    """Identical rows (same program, type, port, state and details) as one with a count: a browser runs many helper
    programs that all wait on the same port."""
    counts: dict[Row, int] = {}
    for row in rows:
        counts[row] = counts.get(row, 0) + 1
    return [replace(row, copies=count) for row, count in counts.items()]


def read(system) -> Snapshot:
    """What this computer lets the app see, as rows (by program) and one verdict."""
    found = system.connections()
    if isinstance(found, Unavailable):
        return Snapshot(Verdict(Status.LIMITED, texts.REASONS.get(found.reason, texts.REASONS[NOT_SUPPORTED])), '', (), 0)
    every = [row_of(c) for c in found.items]
    rows = tuple(sorted(merged(every), key=sort_key))
    programs = len({row.program for row in rows})
    counts = {state: sum(1 for row in every if row.state == state) for state in (CONN_CONNECTED, CONN_LISTENING,
                                                                                 CONN_OPEN)}
    if programs:
        text = texts.SUMMARY.format(count=programs, connected=counts[CONN_CONNECTED], listening=counts[CONN_LISTENING],
                                    open=counts[CONN_OPEN])
    else:
        text = texts.NOTHING
    if found.hidden is not None:
        return Snapshot(Verdict(Status.LIMITED, text), texts.REASONS.get(found.hidden.reason,
                                                                        texts.REASONS[NOT_SUPPORTED]), rows, programs)
    return Snapshot(Verdict(Status.GOOD, text), '', rows, programs)


def filtered(rows, text: str):
    """The rows whose program, protocol, port or address contains every word typed (case does not matter)."""
    words = text.lower().split()
    return [row for row in rows if all(word in row.searchable for word in words)]
