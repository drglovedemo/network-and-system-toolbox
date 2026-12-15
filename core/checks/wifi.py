"""Wi-Fi signal rules shared by the slow-internet wizard and the Wi-Fi tool. No Qt.

Below 40 % (about -80 dBm) the signal is weak (warning): a connection starts to slow down and drop. Below 20 % (about
-90 dBm) it is very weak (critical): barely usable. Both tools use these limits, so they never disagree. Each tool keeps
its own words.
"""
from __future__ import annotations

from core.verdict import Status

SIGNAL_WEAK = 40            # Wi-Fi signal below this % (about -80 dBm) → warning
SIGNAL_VERY_WEAK = 20       # below this % (about -90 dBm) → critical


def signal_status(signal: int | None) -> Status:
    """The status of a Wi-Fi signal % (None = not reported → Limited)."""
    if signal is None:
        return Status.LIMITED
    if signal < SIGNAL_VERY_WEAK:
        return Status.CRITICAL
    if signal < SIGNAL_WEAK:
        return Status.WARNING
    return Status.GOOD
