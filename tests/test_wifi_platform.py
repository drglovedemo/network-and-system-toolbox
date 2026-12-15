"""The Wi-Fi tool's platform questions (M7): the link's channel and band, and one scan of nearby radios. Fake WLAN
answers for Windows, saved-style ``system_profiler`` JSON for the Mac. Names and hardware addresses never appear."""
from __future__ import annotations

import ctypes
import json
import sys

import pytest

from core import platform
from core.platform import (BAND_2_4, BAND_5, BAND_6, NO_WIFI, NOT_SUPPORTED, WIFI_LOCATION, Unavailable, WifiDetails,
                           WifiLink, WifiNetwork, band_and_channel, band_guess)
from core.platform.common import BasePlatform
from core.platform.mac import parse_airport_details, parse_airport_scan, parse_channel
from core.platform.windows import (WindowsPlatform, WlanNetworks, WlanReading, _bss_structures, networks_from_answer,
                                   wifi_from_reading, wifi_scan_marked)
from tests.test_network_platform import AIRPORT, FakeIpHelper, make_mac


# ----- frequencies, channels and bands -----

@pytest.mark.parametrize('mhz, expected', [
    (2412, (BAND_2_4, 1)), (2437, (BAND_2_4, 6)), (2462, (BAND_2_4, 11)), (2484, (BAND_2_4, 14)),
    (5180, (BAND_5, 36)), (5745, (BAND_5, 149)), (5825, (BAND_5, 165)),
    (5955, (BAND_6, 1)), (5935, (BAND_6, 2)), (6115, (BAND_6, 33)), (7115, (BAND_6, 233)),
    (900, None), (3600, None), (60000, None)])
def test_band_and_channel_from_the_frequency(mhz, expected):
    assert band_and_channel(mhz) == expected


@pytest.mark.parametrize('channel, band', [(1, BAND_2_4), (14, BAND_2_4), (36, BAND_5), (165, BAND_5), (233, None),
                                           (None, None)])
def test_band_guessed_from_the_channel_number(channel, band):
    assert band_guess(channel) == band


# ----- Windows -----

class FakeWlan:
    """The WlanApi questions: ``read`` (the link), ``read_channel`` and ``networks`` (the last list or a scan)."""

    def __init__(self, reading=WlanReading(0, 70, -65, 866700), channel=36, cached=None, scanned=None, error=None):
        self.reading, self.channel, self.error = reading, channel, error
        self.cached = cached if cached is not None else WlanNetworks(0, ((5180000, -64),))
        self.scanned = scanned
        self.scans = 0

    def read(self):
        return self.reading

    def read_details(self):                 # the real one asks all three on one handle
        self.details_reads = getattr(self, 'details_reads', 0) + 1
        if self.error:
            raise self.error
        if self.reading is None:
            return None, None, None
        return self.reading, self.channel, self.cached if self.channel else None

    def read_channel(self):
        if self.error:
            raise self.error
        return self.channel

    def networks(self, scan=False):
        if self.error:
            raise self.error
        if scan:
            self.scans += 1
            return self.scanned
        return self.cached


def windows(fake_ps, wlan):
    return WindowsPlatform(ps=fake_ps, iphelper=FakeIpHelper(), wlan=wlan)


HEARD = WlanNetworks(0, ((5180000, -64), (5180000, -71), (5200000, -80), (2437000, -55), (2412000, -90),
                         (5955000, -75), (900000, -40)))


def test_windows_details_band_from_the_radio_heard_on_our_channel(fake_ps):
    found = windows(fake_ps, FakeWlan()).wifi_details()
    assert found == WifiDetails(WifiLink(70, -65, 866.7), 36, BAND_5)


def test_windows_details_pick_the_band_by_strength_when_a_channel_number_is_in_two_bands(fake_ps):
    cached = WlanNetworks(0, ((2412000, -40), (5955000, -66)))       # channel 1 on 2.4 GHz and on 6 GHz
    found = windows(fake_ps, FakeWlan(channel=1, cached=cached)).wifi_details()
    assert found.band == BAND_6


@pytest.mark.parametrize('cached', [WlanNetworks(5), WlanNetworks(0, ())])
def test_windows_details_guess_the_band_without_a_list(fake_ps, cached):
    assert windows(fake_ps, FakeWlan(channel=6, cached=cached)).wifi_details().band == BAND_2_4


def test_windows_details_keep_the_link_when_the_channel_cannot_be_read(fake_ps):
    assert windows(fake_ps, FakeWlan(channel=None)).wifi_details() == WifiDetails(WifiLink(70, -65, 866.7))
    broken = FakeWlan(error=OSError('no such function'))
    assert windows(fake_ps, broken).wifi_details() == WifiDetails(WifiLink(70, -65, 866.7))


@pytest.mark.parametrize('reading, reason', [(None, NO_WIFI), (WlanReading(5), WIFI_LOCATION),
                                             (WlanReading(87), NOT_SUPPORTED)])
def test_windows_details_unavailable_like_the_link(fake_ps, reading, reason):
    assert windows(fake_ps, FakeWlan(reading=reading)).wifi_details() == Unavailable(reason)


def test_windows_scan_lists_channels_and_marks_ours(fake_ps):
    wlan = FakeWlan(scanned=HEARD)
    found = windows(fake_ps, wlan).wifi_scan()
    assert wlan.scans == 1
    assert found == (WifiNetwork(36, BAND_5, -64, current=True), WifiNetwork(36, BAND_5, -71),
                     WifiNetwork(40, BAND_5, -80), WifiNetwork(6, BAND_2_4, -55), WifiNetwork(1, BAND_2_4, -90),
                     WifiNetwork(1, BAND_6, -75))                     # 900 MHz is not Wi-Fi: left out


@pytest.mark.parametrize('answer, reason', [(None, NO_WIFI), (WlanNetworks(5), WIFI_LOCATION),
                                            (WlanNetworks(1167), NOT_SUPPORTED)])
def test_windows_scan_refused_or_without_wifi(fake_ps, answer, reason):
    assert windows(fake_ps, FakeWlan(scanned=answer)).wifi_scan() == Unavailable(reason)


def test_windows_scan_without_the_library(fake_ps):
    assert windows(fake_ps, FakeWlan(error=FileNotFoundError('wlanapi'))).wifi_scan() == Unavailable(NO_WIFI)


def test_windows_scan_while_not_connected_marks_nothing(fake_ps):
    found = windows(fake_ps, FakeWlan(reading=None, scanned=HEARD)).wifi_scan()
    assert not any(n.current for n in found) and len(found) == 6


def test_marking_needs_a_known_channel():
    nets = (WifiNetwork(6, BAND_2_4, -50),)
    assert wifi_scan_marked(nets, WifiDetails(WifiLink(80, -50))) == nets
    assert wifi_scan_marked(nets, Unavailable(NO_WIFI)) == nets
    assert networks_from_answer(WlanNetworks(0, ())) == ()


def test_the_bss_entry_layout_matches_wlanapi_h():
    entry, listing = _bss_structures()
    assert ctypes.sizeof(entry) == 360
    assert listing.wlanBssEntries.offset == 8
    assert entry.ulChCenterFrequency.offset == 92 and entry.lRssi.offset == 56


@pytest.mark.skipif(sys.platform != 'win32', reason='the real Native Wi-Fi library exists only on Windows')
def test_the_real_windows_wifi_details_answer_without_admin():
    found = WindowsPlatform().wifi_details()                 # reads only; never scans
    assert isinstance(found, WifiDetails) or found.reason in (NO_WIFI, WIFI_LOCATION, NOT_SUPPORTED)


# ----- Mac -----

@pytest.mark.parametrize('text, expected', [
    ('149 (5GHz, 80MHz)', (149, BAND_5)), ('6 (2GHz, 20MHz)', (6, BAND_2_4)), ('37 (6GHz, 160MHz)', (37, BAND_6)),
    ('11', (11, BAND_2_4)), (44, (44, BAND_5)), ('', None), (None, None), ('auto', None)])
def test_mac_channel_text(text, expected):
    assert parse_channel(text) == expected


def scan_json(others=None, current=None):
    data = json.loads(json.dumps(AIRPORT))
    interface = data['SPAirPortDataType'][0]['spairport_airport_interfaces'][1]
    if current is not None:
        interface['spairport_current_network_information'] = current
    interface['spairport_airport_other_local_wireless_networks'] = others if others is not None else [
        {'_name': 'Neighbour One', 'spairport_network_channel': '149 (5GHz, 80MHz)',
         'spairport_signal_noise': '-70 dBm / -95 dBm'},
        {'_name': 'Neighbour Two', 'spairport_network_channel': '6 (2GHz, 20MHz)',
         'spairport_signal_noise': '-58 dBm / -92 dBm'},
        {'_name': '<redacted>', 'spairport_network_channel': '1 (2GHz, 20MHz)'},
        {'_name': 'Broken', 'spairport_network_channel': 'auto'}]
    return json.dumps(data)


def test_mac_details_with_channel_and_band_never_the_name():
    found = parse_airport_details(json.dumps(AIRPORT))
    assert found == WifiDetails(WifiLink(78, -61, 866.0), 149, BAND_5)
    assert 'Home Network' not in repr(found)


def test_mac_details_hidden_without_location():
    hidden = scan_json(current={'_name': '<redacted>'})
    assert parse_airport_details(hidden) == Unavailable(WIFI_LOCATION)


def test_mac_scan_counts_by_channel_without_names():
    found = parse_airport_scan(scan_json())
    assert found == (WifiNetwork(149, BAND_5, -61, current=True), WifiNetwork(149, BAND_5, -70),
                     WifiNetwork(6, BAND_2_4, -58), WifiNetwork(1, BAND_2_4, None))
    assert 'Neighbour' not in repr(found) and 'Home' not in repr(found)


def test_mac_scan_without_location_still_counts_the_others():
    found = parse_airport_scan(scan_json(current={'_name': '<redacted>'}))
    assert len(found) == 3 and not any(n.current for n in found)


def test_mac_scan_with_nothing_listed():
    assert parse_airport_scan(scan_json(others=[], current={'_name': '<redacted>'})) == Unavailable(WIFI_LOCATION)
    assert parse_airport_scan('not json') == Unavailable(NOT_SUPPORTED)
    assert parse_airport_scan('[]') == Unavailable(NO_WIFI)


def test_mac_platform_runs_system_profiler_once_per_question(fake_ps):
    system = make_mac(fake_ps, {'system_profiler': (0, scan_json())})
    assert system.wifi_details().channel == 149
    assert len(system.wifi_scan()) == 4
    assert [call[1:] for call in system.runner.calls] == [['-json', 'SPAirPortDataType']] * 2
    failing = make_mac(fake_ps, {})
    assert failing.wifi_details() == Unavailable(NOT_SUPPORTED)
    assert failing.wifi_scan() == Unavailable(NOT_SUPPORTED)


def test_every_wifi_platform_answers_the_new_questions(fake_ps):
    for name in ('win32', 'darwin'):
        system = platform.for_system(name)
        assert callable(system.wifi_details) and callable(system.wifi_scan)
    other = BasePlatform(ps=fake_ps)                                # other systems: the tool says "not supported"
    assert other.wifi_details() == other.wifi_scan() == Unavailable(NOT_SUPPORTED)


# ----- Wi-Fi switched off, and one handle per reading -----

@pytest.mark.parametrize('status', [0x80342002, 5023])
def test_windows_wifi_switched_off_reads_as_no_wifi_not_unsupported(fake_ps, status):
    # ERROR_NDIS_DOT11_POWER_STATE_INVALID / ERROR_INVALID_STATE: the radio is off
    assert networks_from_answer(WlanNetworks(status)) == Unavailable(NO_WIFI)
    assert wifi_from_reading(WlanReading(status)) == Unavailable(NO_WIFI)
    assert windows(fake_ps, FakeWlan(reading=None, scanned=WlanNetworks(status))).wifi_scan() == Unavailable(NO_WIFI)


def test_windows_reading_asks_the_wifi_library_once(fake_ps):
    wlan = FakeWlan()
    assert windows(fake_ps, wlan).wifi_details() == WifiDetails(WifiLink(70, -65, 866.7), 36, BAND_5)
    assert wlan.details_reads == 1


class _FakeWlanDll:
    """Just enough of wlanapi.dll for ``WlanApi.read_details``: counts the handles opened and closed."""

    def __init__(self):
        self.opened = self.closed = 0
        from core.platform.windows import _wlan_structures
        _, list_type, _ = _wlan_structures()
        self.listing = list_type()
        self.listing.dwNumberOfItems = 1
        self.listing.InterfaceInfo[0].isState = 1
        self.channel = ctypes.c_ulong(6)

    def WlanOpenHandle(self, version, reserved, negotiated, handle):
        self.opened += 1
        return 0

    def WlanCloseHandle(self, handle, reserved):
        self.closed += 1
        return 0

    def WlanEnumInterfaces(self, handle, reserved, found):
        found._obj.value = ctypes.addressof(self.listing)
        return 0

    def WlanQueryInterface(self, handle, guid, opcode, reserved, size, data, kind):
        if opcode == 8:
            data._obj.value = ctypes.addressof(self.channel)
            return 0
        return 87                           # the link itself: refused here (rssi too)

    def WlanGetNetworkBssList(self, *args):
        return 87

    def WlanFreeMemory(self, pointer):
        pass


def test_the_real_reading_code_opens_one_handle_per_reading():
    from core.platform.windows import WlanApi
    api = WlanApi()
    api._dll = _FakeWlanDll()
    api._scan_ready = True
    reading, channel, cached = api.read_details()
    assert channel == 6 and cached == WlanNetworks(87) and reading.status == 87
    assert (api._dll.opened, api._dll.closed) == (1, 1)
