"""Keeping private details out of the report, the part without Qt.

Two levels:

- **Always** (hide switch on or off): the Windows / Mac user name and the user's folder (``C:\\Users\\<name>``,
  ``/Users/<name>``), so the file can be sent to anyone without leaking who owns the computer.
- **With "Hide IP addresses and device names"**: every IPv4 and IPv6 address, every hardware (MAC) address, this
  computer's own name and any other name given (a Wi-Fi network, a device). The app never reads the Wi-Fi network's name
  or other devices' names for the report, so those only ever appear here if a caller passes them in ``names``.

Parts of the report that are private by nature (the router and DNS addresses, the computer's name) are not written at
all while hiding: the page shows "Hidden". This module is the safety net for everything else, run over every text
that goes into the file: a made-up sentence from another tool that happens to contain an address is masked too.
"""
from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field
from pathlib import Path

MIN_NAME = 3                    # shorter names are not searched for: "a" would damage every word

_MAC = re.compile(r'(?<![0-9A-Fa-f:-])(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f:-])')
_CANDIDATE = re.compile(r'(?<![\w.:])[0-9A-Fa-f:.]{2,}(?:%[\w.-]+)?(?![\w:])')        # could be an IPv4 / IPv6 address


@dataclass(frozen=True)
class Identity:
    """Who owns this computer: what the file never carries."""
    user: str = ''
    home: str = ''              # the user's folder, as the system writes it
    computer: str = ''          # this computer's own name


def own_identity(system=None) -> Identity:
    import getpass
    try:
        user = getpass.getuser()
    except Exception:
        user = ''
    try:
        home = str(Path.home())
    except Exception:
        home = ''
    computer = ''
    if system is not None:
        try:
            computer = system.computer_name() or ''
        except Exception:
            computer = ''
    return Identity(user, home, computer)


def _literal(name: str) -> re.Pattern | None:
    name = (name or '').strip()
    if len(name) < MIN_NAME:
        return None
    return re.compile(r'(?<![A-Za-z0-9])' + re.escape(name) + r'(?![A-Za-z0-9])', re.IGNORECASE)


def _paths(home: str) -> list[re.Pattern]:
    """The user's folder written either way round (back slashes, slashes), and with doubled back slashes."""
    if not home:
        return []
    forms = {home, home.replace('\\', '/'), home.replace('/', '\\'), home.replace('\\', '\\\\')}
    return [re.compile(re.escape(form), re.IGNORECASE) for form in sorted(forms, key=len, reverse=True)]


@dataclass
class Masker:
    hide: bool
    identity: Identity = field(default_factory=Identity)
    names: tuple = ()                   # further names to hide while hiding (a Wi-Fi network, a device)
    address_word: str = '[hidden address]'
    hardware_word: str = '[hidden hardware address]'
    name_word: str = '[hidden name]'
    user_word: str = '[user]'
    folder_word: str = '[user folder]'

    def __post_init__(self):
        self._paths = _paths(self.identity.home)
        self._user = _literal(self.identity.user)
        self._names = [p for p in (_literal(n) for n in (self.identity.computer, *self.names)) if p]

    def text(self, value) -> str:
        """``value`` with everything private replaced by a word. Always: the user's folder and name. While hiding: also
        addresses, hardware addresses and names."""
        out = str(value)
        for pattern in self._paths:
            out = pattern.sub(self.folder_word, out)
        if self._user:
            out = self._user.sub(self.user_word, out)
        if self.hide:
            for pattern in self._names:
                out = pattern.sub(self.name_word, out)
            out = _MAC.sub(self.hardware_word, out)
            out = _CANDIDATE.sub(self._address, out)
        return out

    def _address(self, found: re.Match) -> str:
        token = found.group(0).rstrip('.:')
        trailing = found.group(0)[len(token):]
        if ':' not in token and token.count('.') != 3:
            return found.group(0)
        try:
            ipaddress.ip_address(token.split('%')[0])
        except ValueError:
            return found.group(0)
        return self.address_word + trailing

    def private(self, value, hidden_word: str) -> str:
        """A value private by nature: the word while hiding, else the (still cleaned) value."""
        return hidden_word if self.hide else self.text(value)
