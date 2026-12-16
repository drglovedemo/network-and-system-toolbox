# Health Multitool: the platform layer in detail

`core/platform/` is the only OS-specific code (ARCHITECTURE.md section 4, rule 3). Tools ask `ctx.platform`; what a
normal user cannot read comes back as `Unavailable(reason)`, which each tool words itself. ARCHITECTURE.md section 3
has one line per file; this page has what each one does. If the two disagree, the code and ARCHITECTURE.md win.

- **`__init__.py`:** data types (MemoryInfo, DiskInfo, NetTotals, GpuInfo, PingResult, WifiLink, Unavailable + reason
  codes), signal_from_rssi(), current(), use() (tests). M7: WifiDetails (link + channel + band), WifiNetwork (channel,
  band, strength; never a name), band_and_channel(), band_guess(), HomeNetwork, Neighbour, NO_HOME_NETWORK /
  LOCAL_NETWORK reasons. M8: DriveHealth + DRIVE_* / OS_* + DRIVE_NO_DETAILS / OS_NO_DETAILS (macOS says "Not
  Supported") / NEEDS_SMARTCTL; BatteryInfo + BATTERY_* + NO_BATTERY. M9: NOT_FOUND (a path to show is gone);
  StartupItem, StartupList (items, hidden reasons, Windows services count), BackgroundProgram, BackgroundList, the
  START_* kinds and the STARTUP_TASKS / STARTUP_LOGIN_ITEMS / STARTUP_FILE_DAMAGED reasons.
- **`common.py` (BasePlatform):** psutil numbers, drive/loopback filtering, find_program / program_path (the app's
  programs folder first), stream_program (runs a helper program through process.stream), ping through an ICMP socket,
  dns_servers() (dnspython), default router / connection type / Wi-Fi link (none), set_app_identity (no-op),
  connections(): psutil's whole-computer list, else (when the system refuses it) each of the person's own programs one
  by one; what stays hidden is named in ConnectionList.hidden; wifi_details / wifi_scan (NOT_SUPPORTED by default).
  M7 Home devices: home_network() (the adapter that holds the router, psutil), touch() (an empty UDP message to port
  9), neighbours(answered=) (NOT_SUPPORTED by default; `confirms_neighbours` says whether the system can tell entries
  it just confirmed), host_name() (reverse DNS). M8: drive_health() (NOT_SUPPORTED by default), battery() /
  battery_charge() (psutil). M9: reveal(path) (checks a full, existing path, then starts `reveal_command` detached
  through `start_detached`: no shell, no window, nobody waits; tests replace `platform.detached`),
  same_drive_devices() / duplicate_paths() (empty by default), startup_items() (NOT_SUPPORTED by default),
  background_programs(wait=0.6) (psutil: processor use over `wait` seconds, memory; refusals counted as hidden).
- **`icmp.py`:** unprivileged ICMP socket ping and traceroute probe (a hop limit, answers read by their number and
  destination), ping-program output reader (Mac); no Windows code.
- **`windows.py`:** APPDATA, drive letters, nvidia-smi; IpHelper = ping (IcmpSendEcho), router and kind of connection
  (GetBestRoute, GetIfEntry) through ctypes, language-independent; WlanApi = Wi-Fi signal %, dBm and link speed
  (wlanapi: WlanQueryInterface, never the network's name); the traceroute probe is IcmpSendEcho with a TTL (reply
  status 11013 = a router's answer); route_to() = GetBestRoute + the adapter's type and description (a PPP / tunnel type
  or a VPN program's words such as "TAP-Windows", "WireGuard" = a VPN; "Hyper-V virtual" is not); set_app_identity (own
  AppUserModelID: the taskbar shows the app's icon, not Python's). M7: WlanApi channel (opcode 8) and scan (WlanScan +
  WlanGetNetworkBssList, only the frequency and strength fields read) → wifi_details / wifi_scan; one WLAN handle per
  reading (`read_details`); a switched-off radio (ERROR_RADIO_OFF) reads as "no Wi-Fi"; NeighbourTable =
  GetIpNetTable2 (the neighbour table, numbers only) → neighbours(); `answered=True` keeps only reachable / permanent
  entries. M8: drive_health() and battery() (fake slots `storage`, `battery_api`). M9: reveal_command =
  `explorer.exe /select,<path>`; startup_items(): Run + RunOnce (HKCU; HKLM 64- and 32-bit views), StartupApproved
  (odd first byte = off), both Startup folders (.lnk target read from its bytes), `schtasks /query /xml ONE`, automatic
  services counted only; publisher from version.dll's CompanyName (`company_of`); injectable `registry` and
  `publisher_reader`.
- **`mac.py`:** ~/Library/Application Support, /Volumes, ioreg GPU use, sizes in 1000s like Finder; router + interface
  (`route -n get default`), Wi-Fi or cable (`networksetup`), ping, traceroute probe (ICMP socket with IP_TTL: routers'
  "time exceeded" answers arrive); route_to() = `route -n get <address>` → its interface (utun / ipsec / ppp / tun /
  tap / wg = a VPN, lo = this computer, else the normal connection); nothing is sent; Wi-Fi signal + link speed
  (`system_profiler -json SPAirPortDataType`, never the name). M7: channel, band and nearby radios from the same report
  (never `_name`); neighbours = `arp -an` (cannot tell confirmed entries: they stay up to about 20 minutes); a refused
  touch() (EHOSTUNREACH / EPERM) = LOCAL_NETWORK (permission). M8: drive_health() (disks_mac) and battery()
  (battery_mac). M9: reveal_command = `open -R <path>`; a scan of `/` also accepts the Data volume's device and does not
  enter `/System/Volumes/Data` (firmlinks: counted once); startup_items(): launchd plists in ~/Library/LaunchAgents,
  /Library/LaunchAgents, /Library/LaunchDaemons with RunAtLoad or KeepAlive, on/off from `launchctl print-disabled`
  (system + the person's own), login items always hidden (STARTUP_LOGIN_ITEMS: only administrators may list them);
  injectable `launchd_folders`.
- **`disks_windows.py` (M8):** StorageApi (ctypes: device, temperature, NVMe health log, drive letters), the PowerShell
  health-flag reader, parsers, drive_health().
- **`disks_mac.py` (M8):** `diskutil info -plist` (SMART status) + `system_profiler` (serials only to join); a cut-off
  plist is caught, never a crash.
- **`battery_windows.py` (M8):** BatteryApi (SetupAPI + IOCTL_BATTERY_QUERY_*), UPS skipped, combine(), battery().
- **`battery_mac.py` (M8):** `ioreg -r -n AppleSmartBattery -a` + `system_profiler -json SPPowerDataType` (macOS's own
  "Maximum Capacity" when shown); a cut-off plist is caught.
- **`startup.py` (M9):** pure parsers, no system calls: command_program, expand, disabled_by_approval, shortcut_target
  (.lnk bytes → local path, no library), tasks_from_xml (Windows' own `\Microsoft\Windows\` tasks skipped), plist_item
  (launchd), disabled_labels (`launchctl print-disabled`).
- **`netconfig.py`, `netconfig_windows.py`, `netconfig_mac.py` (M11 safe fixes):** the only code that may change the
  computer: NetworkTarget / DnsSetting, the fixes' reason codes, strict address checks, and the `NetworkFixes` backend
  each platform returns from `network_fixes()` (Base: NOT_SUPPORTED). Windows reads the registry and runs one elevated
  PowerShell through UAC (`ShellExecuteExW` runas); a Mac runs one fixed AppleScript `with administrator privileges`.
  Only `core.fixes.engine.apply` calls the changing methods. Exact commands: [FIXES.md](FIXES.md).
- **`process.py`:** run() / stream(): no shell, no console window, the whole tree stopped on timeout or cancel.
- **`bundle.py`:** package layouts, installation paths, Mac HTTPS roots, launching children, helper errors.
