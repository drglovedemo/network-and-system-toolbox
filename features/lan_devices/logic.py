"""Home devices, the part without Qt: which devices are on the home network right now.

Only when the owner clicks Scan, and only on the network this computer is on (``platform.home_network``), and only when
that network uses home (private) addresses: 10.x, 172.16-31.x or 192.168.x. A network bigger than 254 addresses is
capped to the 254 addresses around this computer (its own /24), so a scan always stays small.

How: the platform says hello to every address (``platform.touch``: one empty UDP message, no admin rights), which makes
the computer ask the network "who has this address?". Every device that is there answers that question (even one whose
firewall ignores pings), so the computer's neighbour table (``platform.neighbours``) then lists it. Addresses not found
after the first round get a second hello. Names come from the network (``platform.host_name``), when it has one.

A device that left a few minutes ago can still have an entry in the table. Where the table says whether an entry was
confirmed (Windows: ``platform.confirms_neighbours``), the table is read once more CONFIRM_AFTER seconds after the first
hellos (the name lookups run meanwhile) and only devices that answered stay. By then the computer has re-checked every
old entry it sent a hello to (5 s wait + 3 one-second checks) and marked a device that is gone as unreachable. Where it
cannot say (a Mac's ``arp``, entries kept up to about 20 minutes), the result says so in a note.

Hardware (MAC) addresses are only shown on screen: nothing is saved, logged or sent anywhere.
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, wait as wait_for
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Network, ip_network

from core.platform import LOCAL_NETWORK, NOT_SUPPORTED, HomeNetwork, Unavailable
from core.verdict import Status, Verdict

from . import texts

PRIVATE = (ip_network('10.0.0.0/8'), ip_network('172.16.0.0/12'), ip_network('192.168.0.0/16'))
LARGEST = 24                    # the biggest network scanned whole: 254 addresses; a bigger one is capped to this
NOT_PRIVATE = 'not_private'     # a refusal reason of this tool (the platform's reasons are in core.platform)
BATCH = 32                      # hellos sent together, then a short pause (keeps the network and the CPU calm)
BATCH_PAUSE = 0.05              # seconds
FIRST_WAIT = 1.0                # seconds for the answers to the first round of hellos
LAST_WAIT = 1.5                 # seconds for the answers to the second round
NAME_WORKERS = 16
NAME_SECONDS = 5.0              # names that take longer are left out ("No name")
STEP = 0.1                      # how often a wait looks at Cancel
CONFIRM_AFTER = 9.0             # seconds after the first hellos: Windows has re-checked old entries (5 s + 3 × 1 s)
RETRY_WAIT = 2.0                # a Mac refusing the first send (its permission question just appeared): try once more

# Roles of a row.
THIS_COMPUTER, ROUTER, OTHER = 'this_computer', 'router', 'other'


@dataclass(frozen=True)
class Plan:
    network: IPv4Network        # the addresses that are scanned
    capped: bool                # True when the home network is bigger and only this part is scanned


@dataclass(frozen=True)
class Device:
    address: str
    hardware: str = ''          # 'aa:bb:…' or '' (shown only, never saved)
    name: str = ''
    role: str = OTHER

    @property
    def private_hardware(self) -> bool:
        """A made-up (private, "randomised") hardware address: phones, tablets and laptops use them for privacy."""
        return bool(self.hardware) and bool(int(self.hardware[:2], 16) & 2)


@dataclass(frozen=True)
class Row:
    name: str
    address: str
    hardware: str
    note: str
    sort: int                   # the address as a number, so 10.0.0.9 comes before 10.0.0.10


@dataclass(frozen=True)
class Result:
    verdict: Verdict
    note: str                   # what the list can't show, '' when there is nothing to say
    rows: tuple[Row, ...]


def plan_for(home: HomeNetwork) -> Plan | Unavailable:
    """What to scan: the home network when it is private and at most /24, its /24 around this computer when it is
    bigger; Unavailable(NOT_PRIVATE) for anything else."""
    network = IPv4Network(f'{home.address}/{home.prefix}', strict=False)
    if not any(network.subnet_of(private) for private in PRIVATE):
        return Unavailable(NOT_PRIVATE)
    if network.prefixlen < LARGEST:
        return Plan(IPv4Network(f'{home.address}/{LARGEST}', strict=False), True)
    return Plan(network, False)


def targets(plan: Plan, home: HomeNetwork) -> list[str]:
    """Every address to say hello to (not this computer, not the network's own first and last address)."""
    return [str(address) for address in plan.network.hosts() if str(address) != home.address]


def _waiter(check, sleep):
    def pause(seconds: float):
        left = seconds
        while left > 0:
            check()
            sleep(min(STEP, left))
            left -= STEP
        check()
    return pause


def say_hello(system, addresses, *, check, sleep, progress=None, start=0.0, end=0.0):
    """One hello to each address, BATCH at a time. Sends that fail are ignored (the neighbour table is the truth)."""
    for index, address in enumerate(addresses):
        if index % BATCH == 0:
            check()
            if index:
                sleep(BATCH_PAUSE)
            if progress:
                progress(start + (end - start) * index / max(1, len(addresses)), texts.STAGE_HELLO)
        system.touch(address)


def met(system, plan: Plan, keep=()) -> dict[str, str] | Unavailable:
    """address → hardware address of the neighbours on the scanned network (its first and last address left out), plus
    the addresses in ``keep`` wherever they are (the router of a network bigger than the scanned part)."""
    found = system.neighbours()
    if isinstance(found, Unavailable):
        return found
    edges = {plan.network.network_address, plan.network.broadcast_address} if plan.network.prefixlen < 31 else set()
    table = {}
    for neighbour in found:
        try:
            address = IPv4Address(neighbour.address)
        except ValueError:
            continue
        if (address in plan.network and address not in edges) or str(address) in keep:
            table[str(address)] = neighbour.hardware
    return table


def find_names(system, addresses, *, check, clock=time.monotonic, seconds=NAME_SECONDS) -> dict[str, str]:
    """The network's names for the addresses, asked at the same time; the ones that take too long stay ''."""
    names: dict[str, str] = {}
    if not addresses:
        return names
    pool = ThreadPoolExecutor(max_workers=min(NAME_WORKERS, len(addresses)), thread_name_prefix='lan-name')
    try:
        jobs = {pool.submit(system.host_name, address): address for address in addresses}
        deadline = clock() + seconds
        pending = set(jobs)
        while pending and clock() < deadline:
            check()
            done, pending = wait_for(pending, timeout=min(STEP * 2, max(0.0, deadline - clock())))
            for job in done:
                try:
                    names[jobs[job]] = job.result() or ''
                except Exception:               # one name that breaks is just "no name"
                    names[jobs[job]] = ''
    finally:
        pool.shutdown(wait=False, cancel_futures=True)      # a slow lookup finishes on its own; nobody waits for it
    return names


def _number(address: str) -> int:
    return int(IPv4Address(address))


def row_of(device: Device) -> Row:
    notes = []
    if device.role != OTHER:
        notes.append(texts.ROLES[device.role])
    if device.private_hardware:
        notes.append(texts.PRIVATE_HARDWARE)
    return Row(device.name or texts.NO_NAME, device.address, device.hardware or texts.NO_HARDWARE, ' · '.join(notes),
               _number(device.address))


def limited(reason: str) -> Result:
    return Result(Verdict(Status.LIMITED, texts.REASONS.get(reason, texts.REASONS[NOT_SUPPORTED])),
                  texts.HELP.get(reason, ''), ())


def judge(devices, plan: Plan, confirmed: bool = False) -> Result:
    """``confirmed``: devices that left were already taken out (see the module's notes); otherwise the note says they
    may still be listed."""
    rows = tuple(sorted((row_of(device) for device in devices), key=lambda row: row.sort))
    notes = [texts.NOTE_ASLEEP]
    if not confirmed:
        notes.append(texts.NOTE_RECENT)
    if plan.capped:
        notes.append(texts.NOTE_CAPPED.format(network=str(plan.network)))
    return Result(Verdict(Status.GOOD, texts.FOUND.format(count=len(rows))), ' '.join(notes), rows)


def run(system, *, check=None, progress=None, sleep=time.sleep, clock=time.monotonic) -> Result:
    """The whole scan. ``check`` raises Cancelled when the owner clicks Cancel; ``progress(percent, text)``."""
    check = check or (lambda: None)
    progress = progress or (lambda percent, text: None)
    pause = _waiter(check, sleep)

    progress(0, texts.STAGE_NETWORK)
    home = system.home_network()
    if isinstance(home, Unavailable):
        return limited(home.reason)
    plan = plan_for(home)
    if isinstance(plan, Unavailable):
        return limited(plan.reason)
    first = system.touch(home.gateway)                  # the router is surely there: a refusal here is the system's
    if isinstance(first, Unavailable) and first.reason == LOCAL_NETWORK:
        # macOS refuses the very first send while its Local Network question is still on screen: one more try
        pause(RETRY_WAIT)
        first = system.touch(home.gateway)
    if isinstance(first, Unavailable):
        return limited(first.reason)

    addresses = [a for a in targets(plan, home) if a != home.gateway]
    say_hello(system, addresses, check=check, sleep=sleep, progress=progress, start=2, end=30)
    greeted = clock()
    progress(30, texts.STAGE_LISTEN)
    pause(FIRST_WAIT)
    keep = (home.gateway,)
    table = met(system, plan, keep)
    if isinstance(table, Unavailable):
        return limited(table.reason)
    missing = [a for a in addresses if a not in table]
    say_hello(system, missing, check=check, sleep=sleep, progress=progress, start=40, end=55)
    progress(55, texts.STAGE_LISTEN)
    pause(LAST_WAIT)
    again = met(system, plan, keep)
    if not isinstance(again, Unavailable):
        table.update(again)

    progress(75, texts.STAGE_NAMES)
    table.pop(home.address, None)
    found = [home.address, *table]
    if home.gateway not in table:
        found.append(home.gateway)                      # the router is there even when the table forgot it
    names = find_names(system, found, check=check, clock=clock)
    check()
    confirmed = False
    if getattr(system, 'confirms_neighbours', False):
        progress(90, texts.STAGE_CONFIRM)
        pause(max(0.0, CONFIRM_AFTER - (clock() - greeted)))
        still = system.neighbours(answered=True)
        if not isinstance(still, Unavailable):
            confirmed = True
            answered = {neighbour.address for neighbour in still}
            found = [found[0], *(a for a in found[1:] if a in answered or a == home.gateway)]
    devices = [Device(home.address, home.hardware, names.get(home.address, ''), THIS_COMPUTER)]
    devices += [Device(address, table.get(address, ''), names.get(address, ''),
                       ROUTER if address == home.gateway else OTHER) for address in found[1:]]
    progress(100, texts.STAGE_NAMES)
    return judge(devices, plan, confirmed)
