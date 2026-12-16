"""What Windows and Mac share: numbers from psutil (CPU, memory, drives, network) and finding helper programs.

``BasePlatform`` takes its sources as arguments so tests can give fake OS answers:
``ps`` (the psutil module), ``runner`` (``process.run``), ``streamer`` (``process.stream``), ``which``
(``shutil.which``), ``env`` and ``home``.
"""
from __future__ import annotations

import ipaddress
import itertools
import os
import random
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

from .. import paths
from . import (CONN_CLOSING, CONN_CONNECTED, CONN_CONNECTING, CONN_LISTENING, CONN_OPEN, CONNECTION_UNKNOWN, NEEDS_ADMIN,
               NO_DNS, NO_PING, NOT_FOUND, NOT_SUPPORTED, PING_UNREACHABLE, Connection, ConnectionList, DiskInfo, MemoryInfo,
               NetTotals, PingResult, Unavailable, icmp, process)
from . import NO_HOME_NETWORK, HomeNetwork          # M7 Home devices
from . import BackgroundList, BackgroundProgram     # M9 Startup apps

_STATES = {'LISTEN': CONN_LISTENING, 'ESTABLISHED': CONN_CONNECTED, 'SYN_SENT': CONN_CONNECTING,
           'SYN_RECV': CONN_CONNECTING, 'NONE': CONN_OPEN}          # psutil's words; anything else is on its way out


class BasePlatform:
    name = 'other'
    size_base = 1024          # drive sizes as the file manager shows them (Explorer: 1024s)

    def __init__(self, *, ps=None, runner=None, streamer=None, which=None, env=None, home=None, sockets=None, clock=None,
                 dns_config=None):
        self.sockets = sockets or socket.socket         # opens the ICMP socket (tests give a fake one)
        self.clock = clock or time.perf_counter
        self.dns_config = dns_config                     # a Resolver-like factory (tests); None = dnspython's own
        self._sequence = itertools.count(random.randrange(1, 0xF000))      # numbers that tell our probes apart
        if ps is None:
            import psutil as ps
        self.ps = ps
        self.runner = runner or process.run
        self.streamer = streamer or process.stream
        self.which = which or shutil.which
        self.env = os.environ if env is None else env
        self.home = Path(home) if home else Path.home()

    # ----- where the app keeps its data (core.paths adds the app's own folder name) -----

    def user_data_root(self) -> Path:
        base = self.env.get('XDG_DATA_HOME')
        return Path(base) if base else self.home / '.local' / 'share'

    # ----- live numbers -----

    def cpu_percent(self) -> float:
        """Use of all processors together since the last call (the first call says 0)."""
        return float(self.ps.cpu_percent(interval=None))

    def cpu_count(self) -> int:
        return self.ps.cpu_count(logical=True) or 1

    def cpu_temperature(self):
        """Windows and macOS only give processor temperatures to programs running as administrator."""
        return Unavailable(NEEDS_ADMIN)

    def memory(self) -> MemoryInfo:
        info = self.ps.virtual_memory()
        return MemoryInfo(total=int(info.total), available=int(info.available))

    def disks(self) -> list[DiskInfo]:
        found, seen = [], set()
        for part in self.ps.disk_partitions(all=False):
            if not self.keep_disk(part):
                continue
            try:
                usage = self.ps.disk_usage(part.mountpoint)
            except OSError:             # an empty card reader, a drive that just went away…
                continue
            if usage.total <= 0 or part.mountpoint in seen:
                continue
            seen.add(part.mountpoint)
            found.append(DiskInfo(self.disk_name(part), part.mountpoint, int(usage.total), int(usage.free),
                                  self.is_system_disk(part)))
        return found

    def keep_disk(self, part) -> bool:
        options = set(part.opts.split(','))
        return bool(part.fstype) and ('ro' not in options or self.is_system_disk(part))

    def disk_name(self, part) -> str:
        return part.mountpoint

    def is_system_disk(self, part) -> bool:
        return part.mountpoint == '/'

    def net_totals(self) -> NetTotals:
        counters = self.ps.net_io_counters(pernic=True) or {}
        stats = self.ps.net_if_stats() or {}
        sent = received = 0
        for name, counter in counters.items():
            if not self.is_loopback(name):
                sent += counter.bytes_sent
                received += counter.bytes_recv
        connected = any(stat.isup for name, stat in stats.items() if not self.is_loopback(name))
        return NetTotals(sent, received, connected)

    @staticmethod
    def is_loopback(name: str) -> bool:
        lowered = name.lower()
        return lowered.startswith('lo') and (lowered == 'lo' or lowered[2:].isdigit()) or 'loopback' in lowered

    def gpus(self):
        """A list of GpuInfo, or Unavailable with the reason."""
        return Unavailable(NOT_SUPPORTED)

    # ----- the network path: router, kind of connection, ping -----

    def default_gateway(self):
        """The router's address (IPv4 text), or Unavailable with the reason (NO_GATEWAY when the computer knows no
        router, for example while it is not connected)."""
        return Unavailable(NOT_SUPPORTED)

    def connection_type(self) -> str:
        """How this computer reaches the network: CONNECTION_WIFI, _WIRED, _OTHER (VPN, mobile…) or _UNKNOWN."""
        return CONNECTION_UNKNOWN

    def connections(self):
        """Which programs have network connections (TCP) or open ports (TCP and UDP, IPv4 and IPv6), as a ConnectionList,
        or Unavailable (NOT_SUPPORTED) when the computer will not say at all. Never needs admin rights, and so shows
        only what the system gives a normal user: Windows lists every program's connections but not always the program's
        name; a Mac lists only the programs of the person who is using it. When some are missing, ``hidden`` says so."""
        ps = self.ps
        try:
            everything = ps.net_connections(kind='inet')                 # the whole computer at once
        except (ps.AccessDenied, PermissionError):
            everything = None                                            # macOS: only root may do this
        except (OSError, NotImplementedError):
            return Unavailable(NOT_SUPPORTED)
        if everything is not None:
            return self._named(everything)
        return self._per_program()

    def _named(self, everything) -> ConnectionList:
        """Connections that come with a process number: the program's name is looked up once per number."""
        ps, names, hidden, items = self.ps, {}, False, []
        for raw in everything:
            pid = raw.pid or None
            if pid is not None and pid not in names:
                try:
                    names[pid] = ps.Process(pid).name()
                except (ps.NoSuchProcess, ps.AccessDenied, ps.ZombieProcess):
                    names[pid] = ''
            name = names.get(pid, '')
            hidden = hidden or not name
            items.append(self._connection(name, pid, raw))
        return ConnectionList(tuple(items), Unavailable(NEEDS_ADMIN) if hidden else None)

    def _per_program(self) -> ConnectionList | Unavailable:
        """Ask each program for its own connections: allowed for the programs of the same person, not for the
        system's. The programs that refuse are counted, not listed."""
        ps, hidden, items = self.ps, False, []
        try:
            programs = list(ps.process_iter(['name']))
        except (OSError, NotImplementedError):
            return Unavailable(NOT_SUPPORTED)
        for program in programs:
            try:
                found = program.net_connections(kind='inet')
            except ps.AccessDenied:
                hidden = True
                continue
            except (ps.NoSuchProcess, ps.ZombieProcess):                 # it ended while we looked
                continue
            name = (program.info or {}).get('name') or ''
            items.extend(self._connection(name, program.pid, raw) for raw in found)
        return ConnectionList(tuple(items), Unavailable(NEEDS_ADMIN) if hidden else None)

    @staticmethod
    def _connection(name: str, pid: int | None, raw) -> Connection:
        udp = raw.type == socket.SOCK_DGRAM
        state = CONN_OPEN if udp else _STATES.get(raw.status, CONN_CLOSING)
        remote = raw.raddr if raw.raddr else None
        return Connection(name, pid, 'udp' if udp else 'tcp', state, raw.laddr.ip, raw.laddr.port,
                          remote.ip if remote else '', remote.port if remote else None)

    def route_to(self, address: str):
        """Where traffic to ``address`` (IPv4 or IPv6 text) leaves this computer: ROUTE_VPN (through a tunnel adapter),
        ROUTE_NORMAL (the Wi-Fi, the cable…) or ROUTE_LOCAL (a program on this computer), or Unavailable (NO_GATEWAY when
        the computer has no way there, NOT_SUPPORTED when it cannot tell). Reads the computer's routing table: nothing
        is sent."""
        return Unavailable(NOT_SUPPORTED)

    def wifi_link(self):
        """The Wi-Fi link in use (a WifiLink: signal, strength, link speed; never the network's name), or Unavailable:
        NO_WIFI (not on Wi-Fi), WIFI_LOCATION (hidden without Location permission) or NOT_SUPPORTED."""
        return Unavailable(NOT_SUPPORTED)

    # ----- M7 Wi-Fi: defaults for a system without these questions (Windows and Mac answer them) -----

    def wifi_details(self):
        """The Wi-Fi link with its channel and band (a WifiDetails), or Unavailable like ``wifi_link``."""
        return Unavailable(NOT_SUPPORTED)

    def wifi_scan(self):
        """One scan for nearby Wi-Fi radios (a tuple of WifiNetwork), or Unavailable."""
        return Unavailable(NOT_SUPPORTED)

    # ----- M8 Battery (the drivers' details: battery_windows.py, battery_mac.py) -----

    def battery(self):
        """The battery (a BatteryInfo): charge, charger and time left from psutil; capacities and cycles only where the
        system's own battery driver gives them (Windows, Mac). Unavailable: NO_BATTERY on a computer without one,
        NOT_SUPPORTED when the system cannot tell."""
        return self.battery_charge()

    def battery_charge(self):
        """psutil's battery reading as a BatteryInfo (charge, charger, time left; ``details`` = NOT_SUPPORTED), or
        Unavailable: NO_BATTERY when the computer has none, NOT_SUPPORTED when psutil cannot tell on this system."""
        from . import NO_BATTERY, BatteryInfo
        reader = getattr(self.ps, 'sensors_battery', None)
        if reader is None:
            return Unavailable(NOT_SUPPORTED)
        try:
            raw = reader()
        except (OSError, NotImplementedError, RuntimeError):
            return Unavailable(NOT_SUPPORTED)
        if raw is None:
            return Unavailable(NO_BATTERY)
        seconds = raw.secsleft
        # psutil gives POWER_TIME_UNLIMITED (-2) while plugged in and POWER_TIME_UNKNOWN (-1) while still estimating.
        seconds = int(seconds) if isinstance(seconds, (int, float)) and 0 < seconds < 7 * 24 * 3600 else None
        percent = float(raw.percent) if raw.percent is not None else None
        return BatteryInfo(percent=percent, plugged=raw.power_plugged, seconds_left=seconds,
                           details=Unavailable(NOT_SUPPORTED))

    @staticmethod
    def is_ipv4(host: str) -> bool:
        try:
            return isinstance(ipaddress.ip_address(host), ipaddress.IPv4Address)
        except ValueError:
            return False

    def ping(self, host: str, timeout: float = 1.0):
        """Ping an IPv4 address once, without admin rights and without reading any translated text. A PingResult:
        no answer is a result (``ok`` False with a reason), never an error. Unavailable(NO_PING) when the system
        won't let the app ping at all."""
        if not self.is_ipv4(host):
            return PingResult(False, None, PING_UNREACHABLE)
        try:
            return icmp.socket_ping(host, timeout, sock_factory=self.sockets, clock=self.clock)
        except icmp.PingNotAllowed:
            return Unavailable(NO_PING)

    def next_sequence(self) -> int:
        """A 16-bit number for one test packet (so an answer to another probe is never mistaken for ours)."""
        return next(self._sequence) % 0xFFFF + 1

    def probe(self, host: str, ttl: int, timeout: float = 1.0):
        """One traceroute probe: a test packet to the IPv4 address ``host`` that is allowed ``ttl`` hops. A HopProbe
        (who answered and how fast; no answer is a result, never an error), or Unavailable (NO_PING when the system
        won't let the app send one without admin rights, NOT_SUPPORTED on a computer that has no way to)."""
        return Unavailable(NOT_SUPPORTED)

    def dns_servers(self):
        """The DNS servers this computer is set to use (address text, first one first), read by dnspython from the
        system's own settings; or Unavailable(NO_DNS) when there are none (not connected)."""
        try:
            import dns.resolver
            found = (self.dns_config or dns.resolver.Resolver)().nameservers
        except Exception:                # an unreadable system setting is "no servers", not a crash
            return Unavailable(NO_DNS)
        servers = [str(address) for address in found if '%' not in str(address)]   # no scoped (link-local) addresses
        return servers or Unavailable(NO_DNS)

    def set_app_identity(self, app_id: str) -> None:
        """Tell the OS this program is its own app (Windows: so the taskbar shows the app's icon and not Python's)."""

    # ----- M12 Tray mode -----

    menu_bar_tray = False                   # the tray icon sits in a menu bar (Mac), not a notification area (Windows)

    def dock_icon(self, visible: bool) -> bool:
        """Show or hide the app's Dock icon while its window is hidden in the tray. Only a Mac has a Dock: False
        (nothing changed) everywhere else."""
        return False

    # ----- helper programs -----

    def exe_name(self, name: str) -> str:
        return name

    def known_places(self, name: str) -> list[Path]:
        """Where a helper program usually is when it is not on PATH."""
        return []

    def find_program(self, name: str, extra_dirs=()) -> Path | None:
        """The helper program's full path: the app's own programs folder first, then PATH, then its usual places."""
        for folder in extra_dirs:
            candidate = Path(folder) / self.exe_name(name)
            if candidate.is_file():
                return candidate
        found = self.which(name)
        if found:
            return Path(found)
        for candidate in self.known_places(name):
            if candidate.is_file():
                return candidate
        return None

    def program_path(self, name: str) -> Path | None:
        """A helper program the app can run: the one the setup window installed into the app's own programs folder
        (``core.paths.programs_dir``), else one on PATH or in its usual places; None when there is none."""
        return self.find_program(name, [paths.programs_dir()])

    def stream_program(self, args, *, on_stdout=None, on_stderr=None, cancel=None) -> int:
        """Run a helper program (never through a shell, no console window) and hand each output line to
        ``on_stdout`` while it runs. Cancel stops it and everything it started. Returns the exit code."""
        return self.streamer(args, on_stdout=on_stdout, on_stderr=on_stderr, cancel=cancel)

    # ----- disk health (M8) -----

    def drive_health(self):
        """Each physical drive's health (a list of ``DriveHealth``). Windows and Mac answer; elsewhere: not supported."""
        return Unavailable(NOT_SUPPORTED)

    # ----- M7 Home devices: the home network, saying hello to each address, the neighbour table, names -----

    reverse_lookup = staticmethod(socket.gethostbyaddr)     # tests put a fake on the instance

    def home_network(self):
        """The network that leads to the router (a HomeNetwork: this computer's address, the network's size, the
        router), or Unavailable: NO_GATEWAY (no router: not connected), NO_HOME_NETWORK (the router is not on a network
        this computer is directly part of, e.g. a VPN carries everything), NOT_SUPPORTED. Read from the computer's own
        settings (psutil): nothing is sent."""
        gateway = self.default_gateway()
        if isinstance(gateway, Unavailable):
            return gateway
        try:
            router = ipaddress.IPv4Address(gateway)
            addresses = self.ps.net_if_addrs() or {}
            stats = self.ps.net_if_stats() or {}
        except (OSError, AttributeError, ValueError):
            return Unavailable(NOT_SUPPORTED)
        link = getattr(self.ps, 'AF_LINK', None)
        for name, entries in addresses.items():
            if self.is_loopback(name) or (name in stats and not stats[name].isup):
                continue
            hardware = next((hardware_text(entry.address) for entry in entries if link is not None
                             and entry.family == link), '')
            for entry in entries:
                if entry.family != socket.AF_INET or not entry.netmask:
                    continue
                try:
                    network = ipaddress.IPv4Network(f'{entry.address}/{entry.netmask}', strict=False)
                except ValueError:
                    continue
                if router in network and str(router) != entry.address:
                    return HomeNetwork(entry.address, network.prefixlen, str(router), hardware)
        return Unavailable(NO_HOME_NETWORK)

    def touch(self, address: str):
        """Say hello to one IPv4 address on the home network: one empty UDP message to the discard port (9), which
        nothing answers but which makes the computer ask the network who has that address, so a device that is there
        lands in the neighbour table. No admin rights, nothing changed. True when sent, False when this one send was
        refused, Unavailable (LOCAL_NETWORK on a Mac that blocks the app; NOT_SUPPORTED) when no send is possible."""
        try:
            sock = self.sockets(socket.AF_INET, socket.SOCK_DGRAM)
        except OSError:
            return Unavailable(NOT_SUPPORTED)
        try:
            sock.sendto(b'', (address, DISCARD_PORT))
            return True
        except OSError as error:
            return self.touch_refused(error)
        finally:
            sock.close()

    def touch_refused(self, error: OSError):
        """What a refused hello means on this system (the Mac says LOCAL_NETWORK for some errors)."""
        return False

    confirms_neighbours = False             # True where neighbours(answered=True) can leave out devices that left

    def neighbours(self, answered: bool = False):
        """The devices this computer has recently met on its networks (its neighbour / ARP table), as a list of
        Neighbour with a real (unicast) hardware address; or Unavailable (NOT_SUPPORTED). Only read: nothing is sent.
        ``answered`` (only where ``confirms_neighbours``): only entries the computer has just confirmed."""
        return Unavailable(NOT_SUPPORTED)

    def host_name(self, address: str) -> str:
        """The name the network gives an address (reverse DNS, and on Windows also its local name services), or ''.
        Can take a few seconds when there is none: call it from a background thread."""
        try:
            name = self.reverse_lookup(address)[0]
        except (OSError, UnicodeError, ValueError, IndexError):
            return ''
        return '' if not name or name == address else name.rstrip('.')

    # ----- M9 Storage: show a file or folder in the computer's file manager -----

    def reveal(self, path):
        """Ask the file manager (Explorer, Finder) to show ``path`` selected in its folder. Returns None once it was
        asked, else Unavailable: NOT_FOUND (not a full path, or it is gone), NOT_SUPPORTED (this computer has no way to
        do it, or the file manager could not be started). The one thing the storage explorer ever does besides reading
        sizes: nothing is opened, changed or moved. Fire and forget: nothing waits for the file manager to close."""
        target = str(path)
        if not os.path.isabs(target) or not os.path.lexists(target):
            return Unavailable(NOT_FOUND)
        command = self.reveal_command(target)
        if command is None:
            return Unavailable(NOT_SUPPORTED)
        try:
            (getattr(self, 'detached', None) or start_detached)(command)
        except OSError:
            return Unavailable(NOT_SUPPORTED)
        return None

    def open_file(self, path):
        """M10: open a file the app made (the Health report) with the program the system uses for it, like a double
        click. Same answers as ``reveal``: None once asked, else Unavailable (NOT_FOUND, NOT_SUPPORTED)."""
        target = str(path)
        if not os.path.isabs(target) or not os.path.isfile(target):
            return Unavailable(NOT_FOUND)
        command = self.open_command(target)
        if command is None:
            return Unavailable(NOT_SUPPORTED)
        try:
            (getattr(self, 'detached', None) or start_detached)(command)
        except OSError:
            return Unavailable(NOT_SUPPORTED)
        return None

    def open_command(self, path: str):
        """The command line that opens ``path`` like a double click, or None. Windows and Mac override this."""
        return None

    def reveal_command(self, path: str):
        """The command line that makes the file manager show ``path`` (a full, existing path), or None when this
        computer has none. Windows and Mac override this."""
        return None

    def same_drive_devices(self, path: str) -> frozenset:
        """Device numbers (``st_dev``) that count as the same drive as ``path`` besides ``path``'s own, for a scan that
        stays on one drive. None by default; the Mac adds the Data volume when the startup volume is scanned."""
        return frozenset()

    def duplicate_paths(self, path: str) -> frozenset:
        """Full paths a scan of ``path`` must not enter because their content is already reached another way (so
        nothing is counted twice). None by default."""
        return frozenset()

    # ----- M10 Health report -----

    def computer_name(self) -> str:
        """This computer's own name on the network ('' when it cannot be read). The Health report hides it when the
        owner asks; nothing else reads it."""
        try:
            return socket.gethostname()
        except OSError:
            return ''

    # ----- M10 Benchmark -----

    def read_uncached(self, path, block: int = 4 * 2**20, on_block=None):
        """Read the whole file at ``path`` from the drive itself, not from the system's file cache. Returns the bytes
        read (calling ``on_block(bytes_so_far)`` after each block), or Unavailable (NOT_SUPPORTED) when this computer
        cannot (the Benchmark then reads normally and says the figure may be flattered by the cache)."""
        return Unavailable(NOT_SUPPORTED)

    def _uncached(self, reader, path, block, on_block):
        try:
            return reader(path, block, on_block)
        except OSError:
            return Unavailable(NOT_SUPPORTED)

    # ----- M11 safe fixes -----

    def network_fixes(self):
        """The backend that may change the network setup (core.platform.netconfig.NetworkFixes), used only by
        core.fixes after the owner confirmed; Unavailable(NOT_SUPPORTED) on a computer that has none."""
        return Unavailable(NOT_SUPPORTED)

    # ----- M9 Startup apps -----

    def startup_items(self):
        """What the computer starts by itself, as a StartupList (read only; never needs admin rights; what a normal user
        cannot read is named in ``hidden``), or Unavailable (NOT_SUPPORTED) on a computer that cannot say."""
        return Unavailable(NOT_SUPPORTED)

    def background_programs(self, wait: float = 0.6):
        """Every running program (process) with its processor use and memory, as a BackgroundList, or Unavailable
        (NOT_SUPPORTED). The processor use is measured over ``wait`` seconds: call it from a background thread. A program
        that refuses is counted in ``hidden``, one that ends meanwhile is left out."""
        ps = self.ps
        try:
            programs = list(ps.process_iter(['name']))
        except (OSError, NotImplementedError):
            return Unavailable(NOT_SUPPORTED)
        started = []
        for program in programs:
            try:
                program.cpu_percent(None)                              # the first call only sets the starting point
                started.append(program)
            except (ps.NoSuchProcess, ps.ZombieProcess):
                continue
            except ps.AccessDenied:
                started.append(program)
        if wait > 0:
            time.sleep(wait)
        cores, hidden, found = self.cpu_count(), False, []
        for program in started:
            try:
                memory = int(program.memory_info().rss)
            except (ps.NoSuchProcess, ps.ZombieProcess):
                continue
            except ps.AccessDenied:
                memory = None
            try:
                cpu = float(program.cpu_percent(None)) / cores
            except (ps.NoSuchProcess, ps.ZombieProcess):
                continue
            except ps.AccessDenied:
                cpu = None
            hidden = hidden or memory is None or cpu is None
            name = (program.info or {}).get('name') or ''
            found.append(BackgroundProgram(name, program.pid, cpu, memory))
        return BackgroundList(tuple(found), Unavailable(NEEDS_ADMIN) if hidden else None)


# ----- M7 Home devices: hardware addresses -----
DISCARD_PORT = 9                            # the "discard" service: nothing is expected to answer


def hardware_text(raw) -> str:
    """A hardware address as 'aa:bb:cc:dd:ee:ff' from bytes, 'AA-BB-…' (Windows) or '0:11:2:…' (macOS arp); '' when it
    is not one."""
    if isinstance(raw, (bytes, bytearray)):
        parts = [f'{byte:02x}' for byte in raw]
    else:
        parts = str(raw).strip().lower().replace('-', ':').split(':')
        if not all(1 <= len(part) <= 2 and all(c in '0123456789abcdef' for c in part) for part in parts):
            return ''
        parts = [part.zfill(2) for part in parts]
    return ':'.join(parts) if len(parts) == 6 else ''


def unicast_hardware(text: str) -> bool:
    """A real device's hardware address: six bytes, not all zero, not broadcast or multicast (first byte's lowest bit)."""
    if not text or text == '00:00:00:00:00:00':
        return False
    return not int(text[:2], 16) & 1


def start_detached(args) -> None:
    """Start a program and leave it: no shell, no console window, the output thrown away, nobody waits for it (only
    a small thread collects its exit so no zombie is left). Raises OSError when it can't start."""
    extra = ({'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {'start_new_session': True})
    child = subprocess.Popen([str(a) for a in args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, **extra)
    threading.Thread(target=child.wait, name='file manager', daemon=True).start()
