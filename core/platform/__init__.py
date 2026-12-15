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

# ----- M9 Storage -----
NOT_FOUND = 'not_found'                     # the file or folder to show in the file manager is gone (or not a full path)
# ----- end M9 Storage -----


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


# Wi-Fi bands (``WifiDetails.band``, ``WifiNetwork.band``), in GHz.
BAND_2_4, BAND_5, BAND_6 = '2.4', '5', '6'


@dataclass(frozen=True)
class WifiDetails:
    """The Wi-Fi link in use and the channel it runs on (``platform.wifi_details``). Never the network's name."""
    link: WifiLink
    channel: int | None = None          # the channel number, when given
    band: str | None = None             # BAND_2_4 / BAND_5 / BAND_6, when known


@dataclass(frozen=True)
class WifiNetwork:
    """One Wi-Fi radio heard nearby (``platform.wifi_scan``): only its channel, band and strength. Never its name nor
    its hardware (MAC / BSSID) address."""
    channel: int
    band: str
    rssi: int | None = None             # dBm, when given
    current: bool = False               # the one this computer is connected to (as far as the system lets us tell)


def band_and_channel(megahertz: float) -> tuple[str, int] | None:
    """(band, channel) from a radio's centre frequency in MHz (2412 → ('2.4', 1), 5180 → ('5', 36), 5955 → ('6', 1));
    None for a frequency outside the Wi-Fi bands."""
    mhz = int(round(megahertz))
    if mhz == 2484:
        return BAND_2_4, 14
    if 2412 <= mhz <= 2472:
        return BAND_2_4, (mhz - 2407) // 5
    if 5160 <= mhz <= 5885:
        return BAND_5, (mhz - 5000) // 5
    if mhz == 5935:
        return BAND_6, 2
    if 5955 <= mhz <= 7115:
        return BAND_6, (mhz - 5950) // 5
    return None


def band_guess(channel: int | None) -> str | None:
    """The band a channel number most likely belongs to when the system does not say: 1-14 → 2.4 GHz, 32-177 → 5 GHz.
    (6 GHz reuses these numbers, so a 6 GHz link is only known when the system names the band or frequency.)"""
    if channel is None:
        return None
    if 1 <= channel <= 14:
        return BAND_2_4
    if 32 <= channel <= 177:
        return BAND_5
    return None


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


# ----- M7 Home devices: the home network and the devices the computer has met on it -----
NO_HOME_NETWORK = 'no_home_network'         # the router is not on a network this computer is directly part of (a VPN…)
LOCAL_NETWORK = 'local_network'             # macOS: the app may not talk to devices on the home network (Local Network
                                            # permission refused or not given yet)


@dataclass(frozen=True)
class HomeNetwork:
    """The network that leads to the router: this computer's own place on it."""
    address: str                # this computer's IPv4 address on it
    prefix: int                 # the network's size as a prefix length (24 = 256 addresses)
    gateway: str                # the router's IPv4 address
    hardware: str = ''          # this computer's hardware (MAC) address on it, 'aa:bb:cc:dd:ee:ff'; '' when unknown


@dataclass(frozen=True)
class Neighbour:
    """One device in the computer's neighbour (ARP) table. The hardware address is only ever shown on the owner's own
    screen: never saved, logged or put in tests."""
    address: str                # IPv4 text
    hardware: str               # 'aa:bb:cc:dd:ee:ff', lower case


# ===== Disk health (M8): what each physical drive says about its own health =====

# The kind of drive (``DriveHealth.kind``).
DRIVE_NVME = 'nvme'                         # an NVMe SSD (on the PCIe bus)
DRIVE_SSD = 'ssd'                           # a SATA (or USB) solid-state drive
DRIVE_HDD = 'hdd'                           # a spinning hard drive
DRIVE_OTHER = 'other'                       # the system does not say

# The operating system's own health flag (``DriveHealth.os_status``).
OS_HEALTHY = 'healthy'
OS_WARNING = 'warning'                      # Windows "Warning" (the drive predicts trouble)
OS_FAILING = 'failing'                      # Windows "Unhealthy", Mac "Failing"
OS_UNKNOWN = 'unknown'                      # no flag (USB cases often pass none on)

# Why a drive's health numbers are missing (only the OS flag was read).
DRIVE_NO_DETAILS = 'drive_no_details'       # the drive, or the USB case it is in, passes no health numbers on
OS_NO_DETAILS = 'os_no_details'             # macOS says "Not Supported" (or nothing): it gives no health details for it
NEEDS_SMARTCTL = 'needs_smartctl'           # the system gives only its flag; smartmontools (smartctl) would read more


@dataclass(frozen=True)
class DriveHealth:
    """One physical drive's health readings. Every number is None when the drive or the system does not give it.
    ``serial`` only tells drives apart (the tool keeps a short hash of it); it is never shown or saved."""
    id: str                                 # the system's name for it: 'PhysicalDrive0', 'disk0', '/dev/sda'
    model: str = ''
    serial: str = ''
    kind: str = DRIVE_OTHER
    external: bool = False                  # on USB / Thunderbolt
    volumes: tuple = ()                     # drive letters on it ('C:', 'D:'), when the system says
    os_status: str = OS_UNKNOWN
    source: str = 'os'                      # 'os' (the system itself) or 'smartctl'
    temperature: float | None = None        # °C now
    temperature_warning: float | None = None    # °C, the drive's own limits when it reports them
    temperature_critical: float | None = None
    power_on_hours: int | None = None
    percentage_used: int | None = None      # % of the rated write life used (NVMe; some SATA SSDs); can pass 100
    available_spare: int | None = None      # % of spare blocks left (NVMe)
    spare_threshold: int | None = None      # % below which the drive itself says spare is too low (NVMe)
    critical_warning: int | None = None     # NVMe "critical warning" bits (0 = none)
    media_errors: int | None = None         # NVMe media and data integrity errors
    unsafe_shutdowns: int | None = None     # NVMe: power lost without a clean stop
    reallocated: int | None = None          # SATA: sectors moved to spares (attribute 5)
    pending: int | None = None              # SATA: sectors waiting to be moved (attribute 197)
    uncorrectable: int | None = None        # SATA: sectors that could not be read (attribute 198)
    smart_passed: bool | None = None        # the drive's own overall SMART check (smartctl)
    failing_attributes: tuple = ()          # SATA attribute names the drive itself marks as failing now
    missing: Unavailable | None = None      # why the numbers are missing (None: read in full)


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


# ----- M9 Startup apps: what starts with the computer, and what runs in the background -----
STARTUP_TASKS = 'startup_tasks'             # the list of scheduled tasks could not be read (Windows)
STARTUP_LOGIN_ITEMS = 'startup_login_items'     # the Mac only lists the login items added in System Settings to administrators
STARTUP_FILE_DAMAGED = 'startup_file_damaged'   # a startup file (a Mac launchd plist) could not be understood

# Where a startup item starts from (``StartupItem.kind``).
START_SIGN_IN = 'sign_in'                   # when this person signs in
START_ANY_SIGN_IN = 'any_sign_in'           # when anyone signs in (all-users registry key, folder or launch agent)
START_ONCE = 'once'                         # Windows RunOnce: the next sign-in, then it is removed
START_BOOT = 'boot'                         # with the computer, before anyone signs in (Mac launch daemon)
START_TASK_SIGN_IN = 'task_sign_in'         # a scheduled task with a "sign in" trigger
START_TASK_BOOT = 'task_boot'               # a scheduled task with a "computer starts" trigger


@dataclass(frozen=True)
class StartupItem:
    """One program the computer starts by itself. ``enabled`` is what the system records (None = it does not say)."""
    name: str                   # as the system names it (a registry value name, a shortcut name, a launchd label)
    program: str                # the program's path as written (no arguments); '' when unknown
    kind: str                   # START_*
    enabled: bool | None = True
    publisher: str = ''         # the company in the program's version information, when cheaply known
    command: str = ''           # the whole command line, when it differs from ``program``


@dataclass(frozen=True)
class StartupList:
    """Everything the computer starts by itself that a normal user can read. ``hidden`` holds one Unavailable per
    reason that something is missing (NEEDS_ADMIN, STARTUP_TASKS, STARTUP_LOGIN_ITEMS, STARTUP_FILE_DAMAGED).
    ``services`` is how many Windows services start by themselves (None when not known or not a Windows computer)."""
    items: tuple[StartupItem, ...]
    hidden: tuple[Unavailable, ...] = ()
    services: int | None = None


@dataclass(frozen=True)
class BackgroundProgram:
    """One running program (one process). ``cpu`` is percent of the whole computer's processors since the app looked
    a moment before; None when the system refused."""
    name: str
    pid: int
    cpu: float | None
    memory: int | None          # bytes in use; None when the system refused


@dataclass(frozen=True)
class BackgroundList:
    items: tuple[BackgroundProgram, ...]
    hidden: Unavailable | None = None       # NEEDS_ADMIN when some programs would not say how much they use
