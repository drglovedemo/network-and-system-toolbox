# Health Multitool: the safe fixes (M11)

The only part of the app that changes the computer. Exactly three fixes (owner's decision): **clear the DNS cache**,
**switch the DNS server** (Cloudflare, Google Public DNS, Quad9 or another address) and **renew the IP address**. Nothing
else: no adapter reset, firewall, registry or hosts-file changes. The manual check lists: [FIXES-CHECKLIST.md](FIXES-CHECKLIST.md)
(Windows) and section K of [MAC-CHECKLIST.md](MAC-CHECKLIST.md).

## Where they appear

- **DNS page:** a "Fixes" section under the lookup: Clear DNS cache… / Switch DNS server… / Renew IP address…, then
  **Recent fixes** (newest 6) with **Undo** where undoing makes sense.
- **Slow internet (wizard):** after a verdict caused by DNS → "Switch DNS server…"; by the router or the internet →
  "Renew IP address…". Nothing else changes in the wizard.

## The one path every fix takes (`core/fixes/engine.py`)

1. **Look** (a background job, read only): the adapter the internet goes through and its current DNS setting. Refused
   up front when: not connected, a **VPN** carries the traffic (it manages DNS itself), the address is set by hand
   (renew), or the current setting can't be read **exactly** (then it could not be put back, so nothing changes).
2. **Preview** in `FixDialog`: what the fix does in plain words, *Network / Now / After*, whether it can be undone, and
   which admin prompt will appear. Undo also warns when the setting changed since that fix, or when the old setting holds
   an address that would not normally be a DNS server (the journal is a file another program could edit).
3. **Confirm**: **Cancel is the default button**; Enter, Esc, closing the window and Cancel never run anything; Enter in
   an address box does nothing. Only the Confirm button calls `engine.confirm(plan)`, which makes a single-use `Ticket`
   for that exact plan object; `engine.apply` refuses to run without it.
4. **Apply** (a background job; the dialog can't be closed meanwhile and says "Waiting for your permission…"): re-read the
   setting and stop if it is no longer what the preview showed → write the fix in the journal (`started`) → run the one
   command → **read the result back** (up to 6 s; renew: wait up to 30 s for the address and router) →
   - success → journal `done`;
   - the admin prompt was declined → the journal entry is removed (nothing ran);
   - the command failed and nothing changed → `failed`;
   - it failed half-way or reads back wrong → **automatic rollback** (one more admin prompt on Windows) and read back
     again → `rolled_back`, or `not_restored` (Undo stays offered);
   - the command did not finish in time → **no rollback** (it may still be running) → `interrupted`, Undo offered.
5. **Undo** goes through the same preview, confirmation and read-back; it puts back exactly the setting from before,
   including "automatic (from the router)" per address family.

One fix at a time (a lock). If the journal can't be written, nothing runs.

## The undo journal (`core/fixes/journal.py`)

`fixes.json` in the app's data folder (`core.paths.fixes_journal()`): Windows `%APPDATA%\Health Multitool\fixes.json`,
Mac `~/Library/Application Support/Health Multitool/fixes.json`. JSON `{"format": 1, "entries": [...]}`, newest first,
at most 50. Each entry: `id`, `kind` (`flush_dns` / `set_dns` / `renew_ip`), local `time`, `status` (`started`,
`done`, `undone`, `failed`, `rolled_back`, `not_restored`, `interrupted`, `no_address`), `target` (`device` = interface
number / name, `name`, `key` = Windows adapter GUID / Mac service name, `dhcp`, `ipv6`), `before` / `after`
(`{"ipv4": [...] | null, "ipv6": [...] | null}`, null = automatic), `choice`, `undo_of`. Written before the fix runs and
replaced atomically (temporary file + fsync + replace). Read back with every value checked again; bad entries are
dropped; an unreadable file is moved aside as `fixes.broken-<date>.json`; a file that exists but is locked makes the app
refuse to write (and so refuse to fix) rather than lose undo records. A `started` entry from an earlier run reads as
`interrupted`. Nothing personal beyond the adapter's name and the DNS addresses.

## The exact OS commands (`core/platform/netconfig_windows.py`, `netconfig_mac.py`)

The app itself never runs as admin. Each admin action is ONE command through the OS's own prompt. Commands are fixed
templates; the only variable parts are an interface number (ASCII digits from Windows' routing table), addresses in
their standard form (checked with `ipaddress` when typed AND again right before the command is built), and on a Mac the
network service name from `networksetup`'s own list, passed as an argument (never inside the script). Programs by full
system path only (never PATH). No shell with built strings.

### Windows

| Fix | Admin | Command |
|---|---|---|
| Read (all) | no | `GetBestRoute` (interface number), `ConvertInterfaceIndexToLuid` / `…LuidToGuid` / `…LuidToAlias`; registry `HKLM\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces\{GUID}` (`NameServer`, `DhcpNameServer`, `EnableDHCP`) and `…\Tcpip6\…\{GUID}` (`NameServer`) |
| Clear DNS cache | **no** | `%SystemRoot%\System32\ipconfig.exe /flushdns` (exit code only) |
| Switch DNS / Undo | UAC | `%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -Command "$ErrorActionPreference = 'Stop'; $env:PSModulePath = Join-Path $PSHOME 'Modules'; Get-DnsClientServerAddress -InterfaceIndex 12 -AddressFamily IPv4 \| Set-DnsClientServerAddress -ServerAddresses '1.1.1.1','1.0.0.1'; Get-DnsClientServerAddress -InterfaceIndex 12 -AddressFamily IPv6 \| Set-DnsClientServerAddress -ServerAddresses '2606:4700:4700::1111','2606:4700:4700::1001'"` (one statement per family that changes; back to automatic: `… \| Set-DnsClientServerAddress -ResetServerAddresses`) |
| Renew IP | UAC | same PowerShell start, script `$a = Get-CimInstance -ClassName Win32_NetworkAdapterConfiguration -Filter 'InterfaceIndex = 12'; if (-not $a) { exit 3 }; $r = Invoke-CimMethod -InputObject $a -MethodName RenewDHCPLease; if ($r.ReturnValue -le 1) { exit 0 } else { exit 4 }` (renews that adapter only, no release first) |

Elevation: `ShellExecuteExW` with verb `runas`, hidden window, waits up to 90 s, reads the exit code; error 1223 = the
owner said no. `$env:PSModulePath` is pinned to Windows' own module folder so a module planted in the person's
Documents folder can never load with admin rights. IPv6 DNS is set only when the adapter has IPv6 on; a family not
chosen keeps its setting.

### Mac

| Fix | Admin | Command |
|---|---|---|
| Read (all) | no | `route -n get default` (interface), `/usr/sbin/networksetup -listnetworkserviceorder` (interface → service), `-getdnsservers <service>`, `-getinfo <service>` (first line "DHCP Configuration") |
| Clear DNS cache | password | `/usr/bin/dscacheutil -flushcache; /usr/bin/killall -HUP mDNSResponder` |
| Switch DNS / Undo | password | `/usr/sbin/networksetup -setdnsservers <service> <addresses…>` (automatic: `Empty`) |
| Renew IP | password | `/usr/sbin/ipconfig set <interface> DHCP` |

All three run as `/usr/bin/osascript -e 'on run argv' … -e 'do shell script … with prompt (item 1 of argv) with
administrator privileges' -e 'end run' <prompt> <service> <values…>`: the AppleScript is fixed, the values arrive as
its arguments and are quoted for the inner shell by AppleScript's own `quoted form of`. A cancelled prompt ends with
error `(-128)`. On a Mac IPv4 and IPv6 DNS are one list.

## Unsure, and never run on a real system (as of M11)

- **No fix has ever run for real** on Windows or a Mac: only the read-only parts were run on the Windows development PC
  (reading the adapter and its DNS setting). Everything that changes something was tested with fakes.
- Windows: whether `-ResetServerAddresses` on the IPv4 instance (piped from `Get-DnsClientServerAddress -AddressFamily
  IPv4`) leaves IPv6 alone (if not, the read-back sees it and rolls back); whether the UAC prompt can appear behind other
  windows (no window handle is passed); renew on an adapter Windows reports "restart needed" for counts as done.
- Mac: the AppleScript `with prompt` + `with administrator privileges` wording, how long `ipconfig set <if> DHCP` lasts
  against macOS's own network setup, and the exact `networksetup -getinfo` first lines on current macOS.
- Two copies of the app open at once share the journal without a cross-process lock (one fix at a time is per copy).
