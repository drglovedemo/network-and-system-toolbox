"""Pinging without admin rights through an ICMP datagram socket (macOS and Linux allow this for normal users) and the
reading of the ``ping`` program's answer as a fallback. No Windows code here (that is the ICMP API in windows.py).

The reply is recognised by a random token in the payload and the sequence number, never by the id (the system may
change it), and never by any words: nothing here depends on the computer's language.
"""
from __future__ import annotations

import os
import re
import socket
import struct
import time

from . import (PING_TIMEOUT, PING_UNREACHABLE, PROBE_HOP, PROBE_REACHED, PROBE_TIMEOUT, PROBE_UNREACHABLE, HopProbe,
               PingResult)

ECHO_REQUEST, ECHO_REPLY, UNREACHABLE, TIME_EXCEEDED = 8, 0, 3, 11


class PingNotAllowed(OSError):
    """The system does not let this user open an ICMP socket."""


def checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b'\0'
    total = sum(struct.unpack(f'!{len(data) // 2}H', data))
    total = (total >> 16) + (total & 0xFFFF)
    total += total >> 16
    return ~total & 0xFFFF


def build_echo(token: bytes, sequence: int, ident: int = 0) -> bytes:
    header = struct.pack('!BBHHH', ECHO_REQUEST, 0, 0, ident, sequence)
    return struct.pack('!BBHHH', ECHO_REQUEST, 0, checksum(header + token), ident, sequence) + token


def read_packet(packet: bytes, token: bytes, sequence: int) -> str | None:
    """'reply' / 'unreachable' when this packet answers our ping, else None. macOS puts the IP header in front of
    the ICMP message, Linux doesn't: skip it when it is there."""
    if packet and packet[0] >> 4 == 4:
        packet = packet[(packet[0] & 0x0F) * 4:]
    if len(packet) < 8:
        return None
    kind = packet[0]
    if kind == ECHO_REPLY:
        got_sequence = struct.unpack('!H', packet[6:8])[0]
        return 'reply' if got_sequence == sequence and packet[8:8 + len(token)] == token else None
    if kind == UNREACHABLE and token in packet:
        return 'unreachable'
    return None


def socket_ping(host: str, timeout: float, *, sock_factory=socket.socket, clock=time.perf_counter,
                sequence: int = 1) -> PingResult:
    """One ping over an unprivileged ICMP socket. Raises PingNotAllowed when the system refuses the socket."""
    try:
        sock = sock_factory(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP)
    except OSError as error:
        raise PingNotAllowed(str(error)) from error
    token = os.urandom(8)
    try:
        started = clock()
        deadline = started + timeout
        try:
            sock.sendto(build_echo(token, sequence), (host, 0))
        except OSError:                         # no route, network is down…
            return PingResult(False, None, PING_UNREACHABLE)
        while True:
            left = deadline - clock()
            if left <= 0:
                return PingResult(False, None, PING_TIMEOUT)
            sock.settimeout(left)
            try:
                packet, _ = sock.recvfrom(2048)
            except (TimeoutError, socket.timeout):
                return PingResult(False, None, PING_TIMEOUT)
            except OSError:
                return PingResult(False, None, PING_UNREACHABLE)
            answer = read_packet(packet, token, sequence)
            if answer == 'reply':
                return PingResult(True, (clock() - started) * 1000.0)
            if answer == 'unreachable':
                return PingResult(False, None, PING_UNREACHABLE)
    finally:
        sock.close()


def read_probe_packet(packet: bytes, token: bytes, sequence: int, host: str) -> str | None:
    """'reply' / 'hop' / 'unreachable' when this packet answers our probe, else None. A router that drops a packet
    sends back only the packet's IP header and its first 8 bytes (our ICMP header, not the payload), so an error
    message is ours when it quotes an echo request with our sequence number sent to ``host``."""
    if packet and packet[0] >> 4 == 4:
        packet = packet[(packet[0] & 0x0F) * 4:]
    if len(packet) < 8:
        return None
    kind = packet[0]
    if kind == ECHO_REPLY:
        got_sequence = struct.unpack('!H', packet[6:8])[0]
        return 'reply' if got_sequence == sequence and packet[8:8 + len(token)] == token else None
    if kind not in (TIME_EXCEEDED, UNREACHABLE):
        return None
    quoted = packet[8:]
    if len(quoted) < 28 or quoted[0] >> 4 != 4:
        return None
    inner = quoted[(quoted[0] & 0x0F) * 4:]
    if len(inner) < 8 or inner[0] != ECHO_REQUEST or struct.unpack('!H', inner[6:8])[0] != sequence:
        return None
    if quoted[16:20] != socket.inet_aton(host):
        return None
    return 'hop' if kind == TIME_EXCEEDED else 'unreachable'


def socket_probe(host: str, ttl: int, timeout: float, *, sock_factory=socket.socket, clock=time.perf_counter,
                 sequence: int = 1) -> HopProbe:
    """One traceroute probe over an unprivileged ICMP socket: an echo request that is allowed ``ttl`` hops. The router
    where it runs out answers "time exceeded" (a hop); the destination answers with an echo reply (reached). Raises
    PingNotAllowed when the system refuses the socket or will not let the app set the hop limit."""
    try:
        sock = sock_factory(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP)
    except OSError as error:
        raise PingNotAllowed(str(error)) from error
    token = os.urandom(8)
    try:
        try:
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_TTL, ttl)
        except OSError as error:
            raise PingNotAllowed(str(error)) from error
        started = clock()
        deadline = started + timeout
        try:
            sock.sendto(build_echo(token, sequence), (host, 0))
        except OSError:                         # no route, network is down…
            return HopProbe(PROBE_UNREACHABLE)
        while True:
            left = deadline - clock()
            if left <= 0:
                return HopProbe(PROBE_TIMEOUT)
            sock.settimeout(left)
            try:
                packet, sender = sock.recvfrom(2048)
            except (TimeoutError, socket.timeout):
                return HopProbe(PROBE_TIMEOUT)
            except OSError:
                return HopProbe(PROBE_UNREACHABLE)
            answer = read_probe_packet(packet, token, sequence, host)
            if answer is None:
                continue
            ms = (clock() - started) * 1000.0
            if answer == 'reply':
                return HopProbe(PROBE_REACHED, ms, host)
            return HopProbe(PROBE_HOP if answer == 'hop' else PROBE_UNREACHABLE, ms, str(sender[0]))
    finally:
        sock.close()


_TIME = re.compile(r'time\s*[=<]\s*([0-9]+(?:[.,][0-9]+)?)')


def parse_ping_output(code: int, text: str) -> PingResult:
    """The result of ``ping -c 1`` on a Mac. The ``time=12.3 ms`` part is not translated; no time → no answer."""
    found = _TIME.search(text)
    if code == 0 and found:
        return PingResult(True, float(found.group(1).replace(',', '.')))
    return PingResult(False, None, PING_UNREACHABLE if re.search(r'unreachable|no route|down', text, re.I)
                      else PING_TIMEOUT)
