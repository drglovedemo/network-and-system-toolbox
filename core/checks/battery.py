"""Battery rules shared by the Battery tool and the tray alerts (M12). No Qt.

Health = what the battery holds when full now ÷ what it held when new. The system's own "maximum capacity" % is used
when it gives one (a Mac shows it in System Settings), so the app never disagrees with the system.
"""
from __future__ import annotations

from core.platform import BatteryInfo

# Thresholds, % of the original capacity. Laptop makers count a battery as worn below 80 % (Apple rates its batteries
# to keep 80 % for their rated cycles and its "Service Recommended" usually appears there; Windows laptop makers'
# warranties use the same line). Below 60 % a day's use is gone by early afternoon: replace it.
GOOD_FROM = 80
CRITICAL_BELOW = 60


def health(info: BatteryInfo) -> float | None:
    """% of the original capacity: the system's own figure when it shows one, else full ÷ design; None when unknown."""
    if info.os_health is not None:
        return info.os_health
    if info.design_capacity and info.full_capacity:
        return 100.0 * info.full_capacity / info.design_capacity
    return None
