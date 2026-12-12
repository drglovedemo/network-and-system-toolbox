"""Network checks shared by several tools: the Latency monitor, the DNS tools, the Speed test and the slow-internet
wizard. No Qt.

Features never import each other (ARCHITECTURE.md section 4), so the rules that more than one tool needs live here,
once: the ping thresholds and numbers (``ping``), asking and comparing DNS servers (``dns``), running a speed test and
saying what it is good for (``speed``). Each tool keeps its own words around these rules; the thresholds exist only
here.
"""
from __future__ import annotations


def format_ms(value: float) -> str:
    """A delay in words: '4.2', '38'."""
    return f'{value:.1f}' if value < 10 else f'{value:.0f}'


def format_percent(value: float) -> str:
    """A percentage in words: '1.7', '2', '12'."""
    return f'{value:.1f}'.rstrip('0').rstrip('.') if value < 10 else f'{value:.0f}'


def format_mbps(value: float) -> str:
    """A speed in words: '4.5', '620'."""
    return f'{value:.1f}' if value < 10 else f'{value:.0f}'
