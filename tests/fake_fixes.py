"""A fake fixes backend for the M11 tests: it simulates one network adapter's DNS setting and address, records every
call that would change the computer, and can be told to decline the admin prompt, fail, fail half-way or read back
something else. Nothing real is ever run."""
from __future__ import annotations

import threading

from core.platform import NO_GATEWAY, Unavailable
from core.platform.netconfig import (ADMIN_DECLINED, ADMIN_NONE, ADMIN_UAC, COMMAND_FAILED, DNS_UNREADABLE,
                                     TARGET_GONE, TIMED_OUT, DnsSetting, NetworkFixes, NetworkTarget)

ADAPTER = NetworkTarget('12', 'Ethernet', '{12345678-ABCD-4ABC-8ABC-123456789ABC}', dhcp=True, ipv6=True)
AUTOMATIC = DnsSetting(None, None, ('192.168.1.1',))
CLOUDFLARE = DnsSetting(('1.1.1.1', '1.0.0.1'), ('2606:4700:4700::1111', '2606:4700:4700::1001'))
GOOGLE = DnsSetting(('8.8.8.8', '8.8.4.4'), ('2001:4860:4860::8888', '2001:4860:4860::8844'))

OK, DECLINE, FAIL, HALF, STICK, SLOW = 'ok', 'decline', 'fail', 'half', 'stick', 'slow'


class FakeFixes(NetworkFixes):
    """``script``: what each changing call does, in order ('ok', 'decline', 'fail' = nothing changes and the command
    reports a failure, 'half' = only IPv4 changes then it fails, ('stick', setting) = reports success but the system
    ends up with ``setting``); after the script runs out, 'ok'."""
    system = 'windows'
    admin = {'flush_dns': ADMIN_NONE, 'set_dns': ADMIN_UAC, 'renew_ip': ADMIN_UAC}
    combined_families = False

    def __init__(self, setting: DnsSetting = AUTOMATIC, *, target=ADAPTER, script=(), readable=True,
                 reconnects=True, gate: threading.Event | None = None):
        self.state = setting
        self.net = target
        self.script = list(script)
        self.readable = readable
        self.reconnects = reconnects
        self.present = True
        self.gate = gate                        # set: changing calls wait for it (to test "working…")
        self.changes: list[tuple] = []          # every call that would change the computer
        self.reads = 0

    def _next(self):
        if self.gate is not None:
            self.gate.wait(5)
        return self.script.pop(0) if self.script else OK

    # ----- reading -----

    def target(self):
        return self.net

    def find(self, saved):
        if not self.present or isinstance(self.net, Unavailable) or saved.key != self.net.key:
            return Unavailable(TARGET_GONE)
        return self.net

    def read_dns(self, target):
        self.reads += 1
        return self.state if self.readable else Unavailable(DNS_UNREADABLE)

    def connected(self, target):
        return self.reconnects

    # ----- changing -----

    def _do(self, kind, *details):
        self.changes.append((kind, *details))
        step = self._next()
        if step == DECLINE:
            return Unavailable(ADMIN_DECLINED)
        if step == FAIL:
            return Unavailable(COMMAND_FAILED)
        if step == SLOW:
            return Unavailable(TIMED_OUT)
        return step

    def flush_dns(self):
        step = self._do('flush_dns')
        return step if isinstance(step, Unavailable) else None

    def renew(self, target):
        step = self._do('renew', target.device)
        return step if isinstance(step, Unavailable) else None

    def set_dns(self, target, setting):
        step = self._do('set_dns', target.device, setting)
        if isinstance(step, Unavailable):
            return step
        if step == HALF:
            self.state = DnsSetting(setting.ipv4, self.state.ipv6)
            return Unavailable(COMMAND_FAILED)
        if isinstance(step, tuple) and step[0] == STICK:
            self.state = step[1]
            return None
        self.state = DnsSetting(setting.ipv4, setting.ipv6)
        return None


class FakePlatform:
    """Just enough of a platform for the fixes: ``network_fixes()``."""

    def __init__(self, fixes):
        self.fixes = fixes

    def network_fixes(self):
        return self.fixes


NOT_CONNECTED = Unavailable(NO_GATEWAY)
