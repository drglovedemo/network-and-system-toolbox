"""The ONLY place with OS-specific code. Tools ask ``platform.current()`` for numbers and never run OS commands
themselves.

``current()`` gives a ``WindowsPlatform`` (windows.py), a ``MacPlatform`` (mac.py) or, elsewhere, the shared
``BasePlatform`` (common.py). All three answer the same questions with the plain data types below. Something the
computer won't tell (without admin rights, without a helper program…) comes back as ``Unavailable(reason)``; the tool
turns the reason code into a plain sentence and a "Limited" badge.

Tests swap in a platform built with fake OS answers: ``platform.use(WindowsPlatform(ps=fake, runner=fake_run))``.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass

# Reason codes of Unavailable (each tool has a plain sentence for each).
NEEDS_ADMIN = 'needs_admin'                 # only readable with administrator rights, which the app never asks for
NO_NVIDIA_SMI = 'no_nvidia_smi'             # Windows: nvidia-smi (comes with the NVIDIA driver) not found
GPU_NO_ANSWER = 'gpu_no_answer'             # the GPU reader ran but gave no usable answer
MAC_GPU = 'mac_gpu'                         # this Mac doesn't report its GPU use without admin
NOT_SUPPORTED = 'not_supported'             # this computer doesn't offer it at all
NO_GATEWAY = 'no_gateway'                   # no default route: the computer knows no router (not connected, or VPN)
NO_DNS = 'no_dns'                           # the computer has no DNS server set (not connected)
NO_PING = 'no_ping'                         # this computer won't let the app send a ping without admin rights
NO_WIFI = 'no_wifi'                         # no Wi-Fi adapter, or it is not connected to a Wi-Fi network
WIFI_LOCATION = 'wifi_location'             # the system hides Wi-Fi details from apps without Location permission

# Why a ping got no answer (a result, never an error), and the kinds of connection the computer is using.
PING_TIMEOUT = 'timeout'                    # nothing came back in time (the usual sign of packet loss)
PING_UNREACHABLE = 'unreachable'            # the network said there is no way to that address
CONNECTION_WIFI, CONNECTION_WIRED = 'wifi', 'wired'
CONNECTION_OTHER = 'other'                  # a VPN, a mobile modem, a virtual adapter…
CONNECTION_UNKNOWN = 'unknown'

# The state of a connection of a program (``Connection.state``).
CONN_LISTENING = 'listening'                # waiting for others to connect to this port
CONN_CONNECTED = 'connected'                # talking to the address and port at the other end
CONN_CONNECTING = 'connecting'              # asking for a connection that is not made yet
CONN_CLOSING = 'closing'                    # ending, or waiting a moment after ending
CONN_OPEN = 'open'                          # a UDP port in use (UDP has no connection)

# Where traffic to an address leaves this computer (``platform.route_to``).
ROUTE_VPN = 'vpn'                           # through a tunnel adapter: a VPN
ROUTE_NORMAL = 'normal'                     # through the Wi-Fi, the cable or another ordinary adapter
ROUTE_LOCAL = 'local'                       # never leaves this computer (a program on this computer answers)

# What one traceroute probe (a test packet that dies after a set number of hops) came back as.
PROBE_REACHED = 'reached'                   # the destination itself answered
PROBE_HOP = 'hop'                           # a router on the way answered "time ran out here": its address is known
PROBE_TIMEOUT = 'timeout'                   # nothing came back in time (normal: many routers never answer)
PROBE_UNREACHABLE = 'unreachable'           # a router (or this computer) says there is no way on to the destination


@dataclass(frozen=True)
class Unavailable:
    reason: str


@dataclass(frozen=True)
class MemoryInfo:
    total: int              # bytes
    available: int          # bytes that programs can still use


@dataclass(frozen=True)
class DiskInfo:
    name: str               # 'C:' on Windows, the volume name on a Mac
    mount: str
    total: int              # bytes
    free: int               # bytes
    system: bool = False    # the drive the operating system runs from


@dataclass(frozen=True)
class NetTotals:
    sent: int               # bytes since the computer started (all network adapters except loopback)
    received: int
    connected: bool         # at least one network adapter (not loopback) is up


@dataclass(frozen=True)
class GpuInfo:
    name: str
    usage: float | None = None          # percent
    temperature: float | None = None    # °C
    memory_used: int | None = None      # bytes
    memory_total: int | None = None     # bytes


@dataclass(frozen=True)
class PingResult:
    """One ping. ``ok`` with the delay in ``ms``, or not ok with ``reason`` (PING_TIMEOUT / PING_UNREACHABLE)."""
    ok: bool
    ms: float | None = None
    reason: str = ''


@dataclass(frozen=True)
class HopProbe:
    """One traceroute probe. ``kind`` is a PROBE_* value; ``address`` is who answered (IPv4 text, '' when nobody did or
    the answerer is unknown) and ``ms`` how long the answer took."""
    kind: str
    ms: float | None = None
    address: str = ''


@dataclass(frozen=True)
class Connection:
    """One network connection or open port of a program."""
    program: str                            # the program's name ('' when the system does not say)
    pid: int | None
    protocol: str                           # 'tcp' or 'udp'
    state: str                              # CONN_*
    local_address: str
    local_port: int
    remote_address: str = ''                # '' for a port that waits
    remote_port: int | None = None


@dataclass(frozen=True)
class ConnectionList:
    """What a normal user can see of the computer's connections. ``hidden`` is None when everything is shown, else an
    Unavailable (NEEDS_ADMIN) saying some programs' connections are not shown."""
    items: tuple[Connection, ...]
    hidden: Unavailable | None = None


@dataclass(frozen=True)
class WifiLink:
    """The Wi-Fi link the computer is using, without its network name (never read: the owner's decision)."""
    signal: int | None = None           # signal quality 0-100 %, as the system shows it (from dBm when only that is given)
    rssi: int | None = None             # signal strength in dBm (about -30 excellent … -90 unusable), when given
    rate: float | None = None           # Mbps the Wi-Fi link runs at (between the computer and the router), when given


def signal_from_rssi(rssi: int) -> int:
    """Signal quality from strength, the way Windows counts it: -100 dBm or weaker = 0 %, -50 dBm or stronger = 100 %."""
    return max(0, min(100, 2 * (rssi + 100)))


_current = None


def current():
    global _current
    if _current is None:
        _current = for_system(sys.platform)
    return _current


def for_system(name: str):
    """The platform class for a ``sys.platform`` value."""
    if name.startswith('win'):
        from .windows import WindowsPlatform
        return WindowsPlatform()
    if name == 'darwin':
        from .mac import MacPlatform
        return MacPlatform()
    from .common import BasePlatform
    return BasePlatform()


def use(platform):
    """Use this platform from now on (tests; None goes back to the real one)."""
    global _current
    _current = platform


# ----- M8 Battery -----

NO_BATTERY = 'no_battery'                   # this computer has no battery (a desktop): a plain fact, not a problem

# What the operating system itself says about the battery's condition (``BatteryInfo.condition``).
BATTERY_NORMAL = 'normal'                   # the system says nothing is wrong
BATTERY_WORN = 'worn'                       # the system says it holds noticeably less than new (Mac: "Fair")
BATTERY_SERVICE = 'service'                 # the system recommends service or replacement, or reports a failure
BATTERY_UNKNOWN = ''                        # the system does not say


@dataclass(frozen=True)
class BatteryInfo:
    """The computer's battery (several batteries are added together). The charge comes from psutil on every system;
    the capacities and cycles from the system's own battery driver. A part the system does not give is None, and
    ``details`` then says why (an Unavailable) when the capacities are missing."""
    percent: float | None = None            # how full it is now, 0-100
    plugged: bool | None = None             # the charger is connected
    charging: bool | None = None            # it is charging right now (a Mac may hold at 80 % while plugged in)
    seconds_left: int | None = None         # the system's estimate of time on battery; None when it has none
    design_capacity: int | None = None      # what it held when new (``unit``)
    full_capacity: int | None = None        # what it holds now when full (same unit)
    unit: str = ''                          # 'mWh' (Windows), 'mAh' (Mac), '' (only relative numbers given)
    cycles: int | None = None               # charge cycles (one cycle = 100 % used, in one go or in parts)
    condition: str = BATTERY_UNKNOWN        # BATTERY_* as the system itself words it
    os_health: float | None = None          # the system's own "maximum capacity" %, when it shows one (Mac)
    details: Unavailable | None = None      # why the capacities are missing (None when they are there)
