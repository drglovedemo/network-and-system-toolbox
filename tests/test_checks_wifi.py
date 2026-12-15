"""core.checks.wifi: the Wi-Fi signal limits shared by the wizard and the Wi-Fi tool."""
from __future__ import annotations

import pytest

from core.checks import wifi
from core.verdict import Status


@pytest.mark.parametrize('signal, status', [(None, Status.LIMITED), (100, Status.GOOD), (40, Status.GOOD),
                                            (39, Status.WARNING), (20, Status.WARNING), (19, Status.CRITICAL),
                                            (0, Status.CRITICAL)])
def test_signal_status(signal, status):
    assert wifi.signal_status(signal) == status

