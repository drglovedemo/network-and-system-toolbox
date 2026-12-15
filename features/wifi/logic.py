"""The Wi-Fi tool's rules (no Qt): the current link's signal and the crowding of its channel → one verdict first, the
numbers underneath.

The page reads the link (``read``) every few seconds while it is visible and scans for nearby radios (``scan``) only
when Scan is clicked; ``judge`` turns the latest reading and the last scan into a ``Snapshot``. Wi-Fi network names and
hardware addresses are never read by the platform layer, so they cannot appear here: nearby networks are counted per
channel.

Thresholds (named constants below):
- Signal: below 40 % (about -80 dBm) is weak (warning), below 20 % (about -90 dBm) very weak (critical). The same limits
  as the slow-internet wizard (both from core.checks.wifi), so the two tools never disagree. Around -80 dBm a connection starts to slow down and drop;
  at -90 it is barely usable.
- Crowding: only radios heard at -82 dBm or stronger count. That is the level at which Wi-Fi devices must wait for
  each other before sending (the 802.11 rule for a 20 MHz channel); weaker ones barely slow you down. 3 or more such
  other radios sharing your channel (on 2.4 GHz also overlapping it: channels less than 5 apart overlap) = crowded
  (warning). Crowding slows Wi-Fi down but does not break it, so it is never critical.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from core import platform as platforms
from core.checks import format_mbps
from core.checks.wifi import SIGNAL_VERY_WEAK, SIGNAL_WEAK, signal_status  # noqa: F401 (shared with the wizard)
from core.platform import BAND_2_4, BAND_5, BAND_6, Unavailable, WifiDetails, WifiNetwork, signal_from_rssi
from core.verdict import Status, Verdict

from . import texts

COUNTS_FROM = -82           # dBm: radios at least this strong make Wi-Fi devices wait for each other
CROWDED = 3                 # other radios on (or, on 2.4 GHz, overlapping) your channel → crowded
OVERLAP_2_4 = 4             # 2.4 GHz channels this close or closer overlap (20 MHz wide, 5 MHz apart)
INTERVAL = 5.0              # seconds between link readings while the page is visible (at least)
SLOW_READ_FACTOR = 5        # a slow reading (a Mac's system_profiler: 1-3 s) waits this many times its own length
LONGEST_INTERVAL = 30.0     # but never longer than this between readings



def next_interval(seconds_taken: float) -> float:
    """Seconds until the next link reading: the usual 5 s, longer when a reading itself is slow (a Mac takes 1-3 s per
    reading, so the program is not kept running most of the time), at most 30 s."""
    return min(LONGEST_INTERVAL, max(INTERVAL, SLOW_READ_FACTOR * max(0.0, seconds_taken)))


# The channels worth suggesting: on 2.4 GHz the three that do not overlap; on 5 GHz the common ones every device
# supports without radar checks (DFS). 6 GHz: no suggestion (few neighbours use it yet).
CHOICES = {BAND_2_4: (1, 6, 11), BAND_5: (36, 40, 44, 48, 149, 153, 157, 161)}
BAND_ORDER = {BAND_2_4: 0, BAND_5: 1, BAND_6: 2}

SIGNAL, CHANNEL, RATE, NEARBY = 'signal', 'channel', 'rate', 'nearby'


@dataclass(frozen=True)
class Row:
    key: str
    value: str                      # the main number ('62 %', '36', '866 Mbps')
    detail: str = ''                # dim words under or beside it
    verdict: Verdict | None = None  # None = no badge (a plain number)


@dataclass(frozen=True)
class ChannelRow:
    band: str
    channel: int
    others: int                     # radios heard on this channel, not counting yours
    strongest: int | None           # dBm of the strongest of them
    yours: bool = False
    overlaps: bool = False          # 2.4 GHz: overlaps your channel


@dataclass(frozen=True)
class Snapshot:
    verdict: Verdict
    advice: str                     # what to do ('' when nothing)
    rows: tuple[Row, ...]
    channels: tuple[ChannelRow, ...]
    scanned: bool                   # a scan result (or its reason) is part of this snapshot


# ----- reading (on a worker thread) -----

def read(system):
    """The current link: WifiDetails or Unavailable (a system without the question answers NOT_SUPPORTED)."""
    return system.wifi_details()


def scan(system):
    """One scan: a tuple of WifiNetwork or Unavailable."""
    return system.wifi_scan()


# ----- the rules -----

def reason_text(reason: str, system_name: str = '') -> str:
    """The plain sentence for an Unavailable reason (Location: where to allow it on this system)."""
    if reason == platforms.WIFI_LOCATION:
        return texts.REASONS[reason].format(where=texts.LOCATION_WHERE.get(system_name, texts.LOCATION_WHERE['other']))
    return texts.REASONS.get(reason, texts.REASONS[platforms.NOT_SUPPORTED])


def counts(network: WifiNetwork) -> bool:
    """Loud enough to make your Wi-Fi wait (or of unknown strength: counted, to be safe)."""
    return network.rssi is None or network.rssi >= COUNTS_FROM


def overlap(band: str, channel: int, other_band: str, other: int) -> bool:
    """Shares or overlaps the channel: same channel, or on 2.4 GHz fewer than 5 channels apart."""
    if band != other_band:
        return False
    if band == BAND_2_4:
        return abs(channel - other) <= OVERLAP_2_4
    return channel == other


def others(networks, band: str | None, channel: int | None) -> list[WifiNetwork]:
    """The other radios loud enough to matter on (or overlapping) this channel. Yours is not counted."""
    if band is None or channel is None:
        return []
    return [n for n in networks if not n.current and counts(n) and overlap(band, channel, n.band, n.channel)]


def quietest(networks, band: str | None, channel: int | None) -> int | None:
    """The suggested channel in the band with the fewest others on or overlapping it (ties: the lowest number), or
    None when it is no quieter than the one in use or the band has no list."""
    choices = CHOICES.get(band)
    if not choices or channel is None:
        return None
    busy = {choice: len(others(networks, band, choice)) for choice in choices}
    best = min(choices, key=lambda choice: (busy[choice], choice))
    return best if best != channel and busy[best] < len(others(networks, band, channel)) else None


def channel_rows(networks, band: str | None, channel: int | None) -> tuple[ChannelRow, ...]:
    """One row per channel where radios were heard (yours included even if alone), sorted by band and channel."""
    heard = Counter((n.band, n.channel) for n in networks if not n.current)
    loudest: dict = {}
    for n in networks:
        if not n.current and n.rssi is not None:
            key = (n.band, n.channel)
            loudest[key] = max(loudest.get(key, n.rssi), n.rssi)
    keys = set(heard)
    if band is not None and channel is not None:
        keys.add((band, channel))
    rows = []
    for key in sorted(keys, key=lambda k: (BAND_ORDER.get(k[0], 9), k[1])):
        mine = (key == (band, channel))
        rows.append(ChannelRow(key[0], key[1], heard.get(key, 0), loudest.get(key), mine,
                               not mine and band is not None and channel is not None and band == BAND_2_4
                               and overlap(band, channel, *key)))
    return tuple(rows)


def _band_words(band: str | None) -> str:
    return texts.BAND.format(band=band) if band else texts.BAND_UNKNOWN


def judge(details, scanned=None, system_name: str = '') -> Snapshot:
    """The page's whole content from the latest link reading and the last scan (None = not scanned yet)."""
    rows: list[Row] = []
    problems: list[tuple[Verdict, str]] = []          # (verdict, what to do), in the order found
    linked = isinstance(details, WifiDetails)
    band = details.band if linked else None
    channel = details.channel if linked else None
    networks = scanned if isinstance(scanned, tuple) else ()

    # 1. The link itself
    if not linked:
        reason = details.reason if isinstance(details, Unavailable) else platforms.NOT_SUPPORTED
        head = Verdict(Status.LIMITED, texts.NOT_ON_WIFI if reason == platforms.NO_WIFI
                       else reason_text(reason, system_name))
        rows.append(Row(SIGNAL, texts.NOT_READ, '', Verdict(Status.LIMITED, texts.SEE_ABOVE)))
    else:
        link = details.link
        status = signal_status(link.signal)
        if link.signal is None:
            rows.append(Row(SIGNAL, texts.NOT_READ, '', Verdict(Status.LIMITED, texts.SIGNAL_NOT_REPORTED)))
        else:
            detail = texts.DBM.format(rssi=link.rssi) if link.rssi is not None else ''
            words = {Status.GOOD: texts.SIGNAL_GOOD, Status.WARNING: texts.SIGNAL_WEAK_SHORT,
                     Status.CRITICAL: texts.SIGNAL_VERY_WEAK_SHORT}[status]
            rows.append(Row(SIGNAL, texts.PERCENT.format(signal=link.signal),
                            ' · '.join(part for part in (detail, texts.SIGNAL_SCALE) if part), Verdict(status, words)))
        if status == Status.CRITICAL:
            problems.append((Verdict(status, texts.VERY_WEAK.format(signal=link.signal)), texts.ADVICE_SIGNAL))
        elif status == Status.WARNING:
            problems.append((Verdict(status, texts.WEAK.format(signal=link.signal)), texts.ADVICE_SIGNAL))
        head = None

    # 2. The channel and how crowded it is
    crowd = others(networks, band, channel)
    channel_verdict = None
    if scanned is None:
        channel_detail = texts.SCAN_TO_CHECK if linked or channel is not None else ''
    elif isinstance(scanned, Unavailable):
        channel_detail = ''
        channel_verdict = Verdict(Status.LIMITED, texts.SCAN_LIMITED.format(reason=reason_text(scanned.reason,
                                                                                              system_name)))
    elif channel is None or band is None:
        channel_detail = ''
    else:
        channel_detail = texts.SHARED.format(count=len(crowd)) if band != BAND_2_4 else \
            texts.SHARED_2_4.format(count=len(crowd))
        if len(crowd) >= CROWDED:
            channel_verdict = Verdict(Status.WARNING, texts.CROWDED_SHORT)
            better = quietest(networks, band, channel)
            if band == BAND_2_4:
                advice = texts.ADVICE_CROWDED_2_4.format(channel=better) if better else texts.ADVICE_CROWDED_2_4_ANY
            else:
                advice = texts.ADVICE_CROWDED.format(channel=better) if better else texts.ADVICE_CROWDED_ANY
            problems.append((Verdict(Status.WARNING, texts.CROWDED.format(count=len(crowd), channel=channel,
                                                                           band=_band_words(band))), advice))
        else:
            channel_verdict = Verdict(Status.GOOD, texts.QUIET_SHORT)
    if linked or isinstance(scanned, Unavailable):
        value = str(channel) if channel is not None else texts.NOT_READ
        detail = ' · '.join(part for part in ((_band_words(band) if channel is not None else ''), channel_detail)
                            if part)
        rows.append(Row(CHANNEL, value, detail, channel_verdict))

    # 3. Link speed and the scan's totals (plain numbers)
    if linked:
        rate = details.link.rate
        rows.append(Row(RATE, texts.MBPS.format(rate=format_mbps(rate)) if rate else texts.NOT_READ, texts.RATE_DETAIL))
    if isinstance(scanned, tuple):
        heard = [n for n in networks if not n.current]
        by_band = Counter(n.band for n in heard)
        detail = ', '.join(texts.BAND_COUNT.format(band=b, count=by_band[b])
                           for b in sorted(by_band, key=lambda b: BAND_ORDER.get(b, 9)))
        rows.append(Row(NEARBY, str(len(heard)), detail or texts.NONE_HEARD))

    # 4. The verdict: the worst problem first, then how many more
    advice = ''
    if head is not None:
        verdict = head
    elif problems:
        ordered = sorted(problems, key=lambda p: p[0].status != Status.CRITICAL)
        text = ordered[0][0].text
        if len(ordered) > 1:
            text += ' ' + texts.ALSO_CROWDED          # crowding is never critical, so it is always the second one
        verdict = Verdict(ordered[0][0].status, text)
        advice = ' '.join(dict.fromkeys(p[1] for p in ordered))
    elif details.link.signal is None:
        verdict = Verdict(Status.LIMITED, texts.SIGNAL_NOT_REPORTED)
    elif isinstance(scanned, tuple) and channel is not None and band is not None:
        verdict = Verdict(Status.GOOD, texts.ALL_GOOD.format(signal=details.link.signal))
    else:
        verdict = Verdict(Status.GOOD, texts.GOOD_SIGNAL.format(signal=details.link.signal))
    return Snapshot(verdict, advice, tuple(rows), channel_rows(networks, band, channel) if networks else (),
                    scanned is not None)


def strength_words(rssi: int | None) -> str:
    """'-67 dBm (66 %)' for the channel table, or the "not read" dash."""
    if rssi is None:
        return texts.NOT_READ
    return texts.STRENGTH.format(rssi=rssi, signal=signal_from_rssi(rssi))
