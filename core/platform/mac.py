"""macOS: data folder in ~/Library/Application Support, volumes under /Volumes, and the GPU's use read from the
system registry with ``ioreg`` (no admin rights). Macs that don't report it there say "not available on this Mac".
"""
from __future__ import annotations

import re
from pathlib import Path

from . import (CONNECTION_OTHER, CONNECTION_UNKNOWN, CONNECTION_WIFI, CONNECTION_WIRED, MAC_GPU, NO_GATEWAY, NO_PING,
               GpuInfo, Unavailable, icmp)
from .common import BasePlatform
from ..errors import ProgramProblem

IOREG = ['-r', '-d', '1', '-w', '0', '-c', 'IOAccelerator']
_MODEL = re.compile(r'"model"\s*=\s*(?:"([^"]+)"|<"?([^">]+)"?>)')
_USAGE = re.compile(r'"Device Utilization %"\s*=\s*(\d+)')


_GATEWAY = re.compile(r'^\s*gateway:\s*(\d+\.\d+\.\d+\.\d+)\s*$', re.M)
_INTERFACE = re.compile(r'^\s*interface:\s*(\S+)\s*$', re.M)
_PORT = re.compile(r'Hardware Port:\s*(.+?)\s*\n\s*Device:\s*(\S+)')


def parse_route_get(text: str) -> tuple[str | None, str | None]:
    """(router address, interface name) from ``route -n get default``; each None when the line is missing."""
    gateway, interface = _GATEWAY.search(text), _INTERFACE.search(text)
    return (gateway.group(1) if gateway else None, interface.group(1) if interface else None)


def parse_hardware_ports(text: str) -> dict[str, str]:
    """Interface name → port name from ``networksetup -listallhardwareports`` ('en0' → 'Wi-Fi')."""
    return {device: port for port, device in _PORT.findall(text)}


def connection_kind(port: str | None) -> str:
    if not port:
        return CONNECTION_UNKNOWN
    lowered = port.lower()
    if 'wi-fi' in lowered or 'airport' in lowered:
        return CONNECTION_WIFI
    if 'ethernet' in lowered or 'lan' in lowered:
        return CONNECTION_WIRED
    return CONNECTION_OTHER


def parse_ioreg(text: str) -> list[GpuInfo]:
    """One GpuInfo per GPU entry of ``ioreg -r -d 1 -w 0 -c IOAccelerator`` that reports its use."""
    gpus = []
    for block in text.split('+-o ')[1:]:
        usage = _USAGE.search(block)
        if not usage:
            continue
        model = _MODEL.search(block)
        name = (model.group(1) or model.group(2)).strip() if model else 'GPU'
        gpus.append(GpuInfo(name=name, usage=float(usage.group(1))))
    return gpus


class MacPlatform(BasePlatform):
    name = 'mac'
    size_base = 1000          # Finder counts drive sizes in 1000s

    def user_data_root(self) -> Path:
        return self.home / 'Library' / 'Application Support'

    def keep_disk(self, part) -> bool:
        """The startup drive ('/') and drives under /Volumes. The system's own helper volumes under /System/Volumes
        share the startup drive's space, and read-only disk images (installers) are always "full": both left out."""
        if part.mountpoint == '/':
            return True
        return part.mountpoint.startswith('/Volumes/') and 'ro' not in part.opts.split(',')

    def disk_name(self, part) -> str:
        return 'Macintosh HD' if part.mountpoint == '/' else part.mountpoint.rsplit('/', 1)[-1]

    def known_places(self, name: str) -> list[Path]:
        return [Path('/sbin') / name, Path('/usr/sbin') / name, Path('/opt/homebrew/bin') / name,
                Path('/usr/local/bin') / name]

    # ----- the network path -----

    def _default_route(self):
        program = self.find_program('route')
        if program is None:
            return None, None
        try:
            result = self.runner([program, '-n', 'get', 'default'], timeout=5)
        except ProgramProblem:
            return None, None
        return parse_route_get(result.out) if result.code == 0 else (None, None)

    def default_gateway(self):
        gateway, _ = self._default_route()
        return gateway or Unavailable(NO_GATEWAY)

    def connection_type(self) -> str:
        _, interface = self._default_route()
        program = self.find_program('networksetup')
        if interface is None or program is None:
            return CONNECTION_UNKNOWN
        try:
            result = self.runner([program, '-listallhardwareports'], timeout=5)
        except ProgramProblem:
            return CONNECTION_UNKNOWN
        return connection_kind(parse_hardware_ports(result.out).get(interface))

    def ping(self, host: str, timeout: float = 1.0):
        """An unprivileged ICMP socket; if the system refuses it, the ``ping`` program (its ``time=`` is not
        translated)."""
        if not self.is_ipv4(host):
            return super().ping(host, timeout)
        try:
            return icmp.socket_ping(host, timeout, sock_factory=self.sockets, clock=self.clock)
        except icmp.PingNotAllowed:
            pass
        program = self.find_program('ping')
        if program is None:
            return Unavailable(NO_PING)
        try:
            result = self.runner([program, '-n', '-c', '1', '-W', str(int(timeout * 1000)), host], timeout=timeout + 2)
        except ProgramProblem:
            return Unavailable(NO_PING)
        return icmp.parse_ping_output(result.code, result.out + result.err)

    def gpus(self):
        program = self.find_program('ioreg')
        if program is None:
            return Unavailable(MAC_GPU)
        try:
            result = self.runner([program, *IOREG], timeout=5)
        except ProgramProblem:
            return Unavailable(MAC_GPU)
        found = parse_ioreg(result.out) if result.code == 0 else []
        return found or Unavailable(MAC_GPU)
