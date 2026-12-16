# Health Multitool: what the tests fake, and what they do not cover

ARCHITECTURE.md section 9 has the commands and a short summary. Tests never use the real network, never open a
visible window (`QT_QPA_PLATFORM=offscreen` in `conftest.py`) and never touch the owner's data (a temporary data
folder per test).

## Fake OS answers

- `conftest.FakePsutil`; saved `nvidia-smi` / `ioreg` / `route` / `networksetup` / `ping` outputs; a fake IP Helper and
  a fake ICMP socket (`tests/test_platform.py`, `tests/test_network_platform.py`); fake DNS servers and fake clocks in
  the tool tests.
- The wizard with a fake platform, fake DNS, a fake clock and a fake speed test.
- The speed test with the saved output of a real librespeed-cli 1.0.15 run (JSON lines and `--list`) and a fake program
  runner; installs with a fake download (`core.install.download_file` replaced).
- Traceroute with a scripted path (made-up routers on documentation addresses), ICMP packets built like the real "time
  exceeded" a Mac delivers (checked by hand on a real Mac: the first 8 bytes of our message are quoted, not the
  payload), and the Windows status codes with a fake IP Helper.
- Public IP with fake routes and a fake opener (tests never connect).
- Connections with a fake psutil (a refused whole list, programs that refuse, programs that vanish) and made-up
  connections on documentation addresses; the Mac's real answer was read by hand (not stored: it holds the owner's
  programs).
- Wi-Fi (M7) with fake platforms, a fake WLAN library and fixed-width BSS entries built like Windows'
  (`tests/test_wifi_platform.py`), saved-style Mac `system_profiler` JSON; the switched-off radio codes; the own
  router's extra networks within 2 dB.
- Home devices with a fake home network on documentation / private addresses, a fake neighbour table (with its states)
  and `arp -an` text, fake names and clocks.
- Disk health (M8) with a fake StorageApi (descriptor, temperature and NVMe log bytes built like Windows'), saved-style
  `diskutil` / `system_profiler` / smartctl JSON with made-up models and serials (also cut-off plists); Battery with a
  fake psutil, a fake BatteryApi and saved-style `ioreg` / `system_profiler`; their histories with fake clocks.
- Storage (M9) with folder trees made in the temporary folder (link and junction loops, refused folders and files,
  another drive mounted inside, the Mac Data volume through a fake `stat`), Cancel and progress timing, and a fake
  `detached` starter: the real Explorer / Finder is never
  started (`tests/test_storage_platform.py`).
- Startup apps (M9) with a fake registry, made-up Startup folder shortcuts (`.lnk` bytes built in the test), saved-style
  `schtasks` XML and launchd plists with made-up `Example` programs, fake `launchctl print-disabled` text and a fake
  psutil for the background programs (`tests/test_startup_platform.py`).
- Safe fixes (M11) with a fake backend that simulates one adapter's DNS setting and records every change
  (`tests/fake_fixes.py`): cancel / Enter / Esc run nothing, success, declined prompt, failure, half-way failure and
  wrong read-back with rollback, rollback failing, time-out, undo after a restart, undo after the setting changed,
  automatic restored exactly, typed-address and injection checks, a tampered journal; the exact Windows / Mac commands
  with fake runners (`tests/test_fixes_commands.py`); `tests/test_fixes_safety.py` reads the code to prove nothing
  changes the system without the Confirm button. The real elevated runners refuse to start under pytest.
- `tests/test_language.py`: every text in Spanish with the same `{fields}`, and no text assigned twice in a file.
  `tests/test_versions.py`: the CHANGELOG, README and ARCHITECTURE version lines match `core.VERSION_TEXT`.
  `tests/test_version_tag.py`: code committed after the last `v.X.Y.Z` tag needs a new version (skipped without git,
  tags or full history). `tests/test_requirements.py`: `requirements.txt` is pinned exactly like
  `requirements-build.txt`. `tests/test_app_parts.py`: the registry's discovery rules, the error page, closing the
  window, the theme's colours, style sheet and drawn `.ico`.

## Real calls (read only, skipped elsewhere)

One test reads the real Windows adapter and its DNS setting (never printed; any change attempt fails it). Two tests call the real Windows IP Helper and one the real WLAN library; one reads the real Windows neighbour table
(shape only); one traceroute test calls the real IP Helper.

## Not covered by automatic tests

- M11 safe fixes: no fix has ever run for real (no UAC or Mac password prompt, no real DNS change, flush or renew);
  only reading the real Windows adapter and its DNS setting is tested. Manual lists: [FIXES-CHECKLIST.md](FIXES-CHECKLIST.md)
  and MAC-CHECKLIST.md section J.

- The look (checked by eye on Windows; offscreen sizes only for a short window) and Run tests' button in the real
  window.
- Real Mac behaviour: only fake outputs (the ICMP socket, `route`, `networksetup`, `ping`, `ioreg`, `system_profiler`,
  `diskutil`, `launchctl`, plists). [MAC-CHECKLIST.md](MAC-CHECKLIST.md) lists what to try on a real Mac.
- Ping and DNS on a Spanish Windows (nothing parsed from text, so no difference expected, but not run there).
- The real network: tests never connect; a real speed test and a real install were run by hand on Windows. The Mac
  download (`darwin_arm64.tar.gz`) and running librespeed-cli on a Mac.
- A GPU other than NVIDIA on Windows.
- A real Wi-Fi signal reading or scan (the Windows test PC is wired: only "no Wi-Fi" was read for real; the Mac's
  `system_profiler` keys are from its documentation, not a real run).
- Home devices on a Mac (the Local Network prompt; the Windows scan was run by hand: 14 devices in about 9 s); the
  Location / Local Network prompts of the packaged Mac app.
- A real VPN on either OS: only "no VPN" was read for real (Mac).
- M8: Disk health and Battery on a Mac (only saved-style outputs), a SATA drive or a real smartctl on Windows, a real
  laptop battery (the Windows test PC has none: only "no battery" was read for real).
- M9: "Show in Explorer / Finder" for real (the tests replace the starter), a scan of a whole real drive (never run by
  the integrator: the owner's PC stays free), Storage and Startup apps on a real Mac (the Data-volume handling and
  launchd reading use fakes), the real registry / Startup folders / `schtasks` of a Windows PC with many programs.
