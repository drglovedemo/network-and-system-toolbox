# Health Multitool: Mac test checklist

For the owner, on the MacBook, with the **packaged app** (not the source launcher). Everything Mac-specific in the app was
written from Apple's documentation on a Windows PC and has **never run on a real Mac** except where PROJECT-PLAN.md says
"checked". This list is what to try, what you should see, and what to send back.

**Which version?** Items are marked **[0.7]** (Wi-Fi, Home devices, the two permission prompts), **[0.8]** (Disk health,
Battery) or **[0.9]** (Storage, Startup apps). A tool only exists from its version on; test what your build has. **[any]** =
works in every version.

**Privacy first.** Never paste Wi-Fi names, MAC (hardware) addresses, IP addresses, serial numbers or your Mac user name
(it is in paths like `/Users/yourname/...`) into GitHub or any public place. Blank them (`xx:xx:xx`, `192.168.x.x`,
`<name>`) or describe instead ("12 devices"). Photos of the app window are fine if those parts are covered. All Terminal
commands below only **read**; none uses `sudo`.

**Order matters.** Do part A and B on a fresh first start of the new version, **before** clicking around: the permission
prompts only appear once. Write down which page you were on when each prompt appeared.

## A. Install and first open

- **A1 [any] First open of the unsigned app.** Unzip in Finder, drag **Health Multitool.app** to Applications, double-click.
  *Works:* it opens (maybe after a macOS warning). On recent macOS the warning has no "Open" button: go to **System
  Settings → Privacy & Security**, scroll down, click **Open Anyway**. *Bad:* "is damaged", or no way to open it. *Send:* what
  the warning said, your macOS version (Apple menu → About This Mac), and which way you got it open.
- **A2 [any] Version.** Window title shows the version you expect. *Send:* the version if it is wrong.

## B. The two permission prompts [0.7]

- **B1 Local Network prompt appears.** *Works:* a macOS box "Health Multitool would like to find and connect to devices on
  your local network" with the line "Check whether your router responds, measure local network delay and list the devices
  on your home network." *Bad:* no box at all, or the box appears but the wording is wrong or cut off. *Send:* which page you
  were on (Home devices, Latency, the slow-internet wizard…) and the exact wording.
- **B2 Deny it** (**Don't Allow**), then open **Home devices → Scan**. *Works:* a grey **Limited** note: "your Mac isn't
  letting the app talk to devices on your network… Allow it in System Settings → Privacy & Security → Local Network, then
  click Scan again." *Bad:* an error text, an empty list shown as "0 devices found" with no note, or the app freezes. Also
  open **Latency** and **Slow internet** and say whether they still show the router's delay.
- **B3 Allow it** (System Settings → Privacy & Security → Local Network → switch **Health Multitool** on), go back, click
  **Scan** again. *Works:* the list fills in (see D). *Bad:* still Limited after allowing, or the app is not in that list at all.
- **B4 Remembered.** Quit the app (⌘Q), open it again, Scan. *Works:* no second prompt, scan still works. *Bad:* asked again.
- **B5 Location prompt appears** when you first open **Wi-Fi**. *Works:* a box saying "Health Multitool would like to use your
  current location" with "Read the Wi-Fi signal, channel and nearby networks to diagnose a slow connection." *Bad (possible!):*
  no box at all; then look in **System Settings → Privacy & Security → Location Services** and say **whether Health Multitool
  is in the list**. The page's Limited note tells you to turn it on there; if the app is not in the list, that is a bug to report.
- **B6 Deny / allow Location.** With it denied, the Wi-Fi page should show a **Limited** note naming the right place; with it
  allowed, signal, channel and speed should appear (C1). *Send:* what you saw in each state, and whether the answer is still
  there after quitting and reopening.
- **B7 After an app update** (only once you install a later version through Settings → App updates): are the permissions
  still on, or asked again? The app is not Apple-signed, so asking again is possible. Just report.
- *Note:* the prompt texts follow **macOS's** language, not the app's. Spanish prompt text only shows if macOS itself is set
  to Spanish; skip unless it is easy to try.

## C. Wi-Fi tool [0.7] (be on Wi-Fi, Location allowed)

- **C1 Readings.** *Works:* verdict, then Signal (percent and strength in dBm), Channel + band (2.4 / 5 / 6 GHz) and Link
  speed, refreshed every ~5 s. Compare with Terminal **T1** (channel, rate, signal): the same numbers within a few units.
  *Bad:* "Limited" although Location is on, a missing channel, or numbers far from Terminal's.
- **C2 Scan.** Click **Scan** (takes ~5 s). *Works:* a table "Channels nearby" (band, channel, how many networks, strongest)
  and a line saying whether your channel is crowded. Compare with **T1b**. *Bad:* empty table in a city flat (you should hear
  other networks), or old/stale numbers. The page must never show network names.
- **C3 CPU while open.** Open Activity Monitor (Spotlight → "Activity Monitor") → **CPU** tab → search "Health" and then
  "system_profiler". Leave the Wi-Fi page open for 2 minutes. *Works:* Health Multitool stays under ~10 % and
  `system_profiler` flashes briefly. *Bad:* `system_profiler` constantly busy or the app steadily above ~20 %. *Send:* the two
  numbers; also whether the fans or battery drain noticeably. Switch to another page: it should go quiet.
- **C4 Not on Wi-Fi.** Turn Wi-Fi off in the menu bar. *Works:* the page says you are not using Wi-Fi (not an error).
  Turn it back on and see it recover.
- **C5 Slow-internet wizard** (any version with Wi-Fi): run it; the first step should show Wi-Fi with a signal reading, not
  "details hidden".

## D. Home devices [0.7]

- **D1 Scan count.** Click **Scan** (~10 s). *Works:* "N devices found on your home network", with your router and this Mac
  marked, phones with the "private hardware address" note. Count your real devices (router app, or Terminal **T2** count):
  N should be close (asleep devices are missed, so a few fewer is normal). *Bad:* 0 or 1 devices, much more than expected,
  or the window freezing. *Send:* N, your count, how long it took (no addresses).
- **D2 Cancel.** Start a Scan and click **Cancel**. *Works:* stops within a second or two.
- **D3 Names.** Some rows have names (e.g. a printer, a Mac), some blank. Fine; just say if every row is blank.

## E. Disk health [0.8]

- **E1 The page.** *Works:* one entry for the Mac's internal SSD with a plain verdict ("looks healthy", or "no details" with
  a reason). *Bad (important):* a verdict saying **failing / worry** on a Mac you know is fine, or no drive listed.
  Compare with **T3** (`SMART Status`: Verified / Not Supported). On Apple Silicon "Not Supported" is common; then the page
  should say it has no details, not "healthy" and not "failing".
- **E2 External drive** (optional, if you have one): plug it in, **Check again**; it should appear marked "external".
- **E3 Optional smartctl.** Only if you want more detail: `brew install smartmontools` (installs a program on the Mac). Then
  **Check again**. smartctl often cannot read Apple's own SSD without admin rights; the page should then say so and keep
  the system's answer. *Bad:* an error text or a crash. Skip if you don't use Homebrew.

## F. Battery [0.8]

- **F1 Health and cycles.** *Works:* "Battery is healthy: NN % of its original capacity", charge cycles, charge now, time
  left. Compare with **System Settings → Battery → Battery Health (ⓘ)**: Maximum Capacity and Cycle Count (also **T4**).
  *Works:* cycles equal; percent equal or within 1–2 points. *Bad:* cycles missing, percent off by more than ~3 points, or the
  page's wording ("worn") contradicts macOS's "Normal".
- **F2 Plugged vs on battery.** Unplug the charger, **Refresh**: charge now and time left change, "charging" disappears.
  *Send:* what changed.

## G. Storage explorer [0.9]

- **G1 A folder.** **Choose a folder…** → Downloads (or any folder), **Scan**. *Works:* biggest folders/files first, total
  close to Finder's Get Info size (⌘I; Finder counts in 1000s like the app; allow a few % difference). *Bad:* 0 bytes, a
  crash, or the total off by much.
- **G2 Folder permission boxes.** Scanning Desktop, Documents, Downloads, iCloud Drive or Photos may make macOS ask "…would
  like to access files in your Documents folder". *Works:* the box appears, **Allow**/**Don't Allow** both end in a finished
  scan (denied folders counted as "could not be read"). *Bad:* the scan hangs on the box. *Send:* which folders asked.
- **G3 Whole drive.** Pick **Macintosh HD**, **Scan** (a few minutes; Cancel works). *Works:* the total is roughly what the
  drive says is used, and **Users**, **Applications**, **Library** appear. *Bad (suspected!):* a tiny total or no Users /
  Applications folder with a note "shortcuts or other drives were not entered". *Send:* total scanned vs "used" shown.
- **G4 Show in Finder.** Select a row → **Show in Finder**. *Works:* Finder opens with that item highlighted. *Bad:* nothing
  happens or the wrong folder.

## H. Startup apps [0.9]

- **H1 The list.** Compare with **System Settings → General → Login Items & Extensions** (both "Open at Login" and "Allow in
  the Background") and **T5**. *Works:* items that start by themselves (launch agents/daemons from apps like updaters,
  helpers) appear with on/off matching the Settings toggle. *Expected gap:* the **Open at Login** apps you added yourself
  may not be listed; the page says login items are hidden. *Bad:* the page claims "nothing starts with your Mac" while
  Settings shows many background items, or on/off is the opposite of Settings.
- **H2 Read-only.** Nothing on the page may switch anything. Confirm Settings is unchanged afterwards.

## I. Older Mac items still "not checked" [any]

- **I1 Run tests.** **Settings → Advanced → Run tests**. *Works:* four checks, plain results, all passing, no crash.
  *Send:* any failed line (text as shown).
- **I2 Language switch.** Settings → language → Español (México): a **Restart now** button; restart; every page in Spanish,
  no English leftovers or cut-off words in the new pages (Wi-Fi, Home devices, plus 0.8/0.9 pages). Switch back.
- **I3 Latency (ICMP socket).** **Latency** page: router and internet lines fill in with sensible delays and 0 % loss; compare
  with `ping -c 5 1.1.1.1` (**T6**). *Bad:* "doesn't answer" for both while Terminal pings fine (the socket route failed).
- **I4 Traceroute.** Trace a site (e.g. `example.com`): hop lines, first hop = your router, a verdict. Compare with **T6**
  `traceroute -n -m 8 1.1.1.1`. Some silent hops are normal.
- **I5 Overview GPU.** Overview's graphics row shows a percentage, or "not available on this Mac" (both acceptable). *Bad:*
  an error or a frozen page. Also check CPU, memory and the drive list (should show Macintosh HD, not system helper volumes).
- **I6 DNS.** DNS → Compare: your own DNS servers are listed (compare with **T7**), and speeds/answers appear.
- **I7 Speed test.** First click **Install** for the speed-test helper (a Mac download that was never run), then Start.
  *Works:* ping, download, upload in ~45 s and a verdict. *Bad:* install fails with a message, or the macOS blocks the helper
  ("cannot be opened because the developer cannot be verified"). *Send:* the message.
- **I8 Public IP / Connections** (quick): both open and answer; Connections shows the grey "Limited" badge (Mac shows only
  your own programs). Only worth detail if you use a VPN: does "VPN looks on" match reality?

## J. Benchmark and Health report [M10]

- **J1 Benchmark runs.** Open **Benchmark**, click **Run benchmark**. *Works:* a progress bar and the part running now
  ("Processor, one core…" … "Drive, reading…"), about 10 to 20 seconds, then a verdict and six rows with speeds. The window
  stays usable and **Cancel** stops it within about a second. *Send:* how long it took and the six speeds (they are only
  numbers). On an Apple Silicon Mac the drive should read several GB/s.
- **J2 Drive test skips the file cache.** After a run, the **Drive read** row should NOT say "This computer would not skip
  its file cache…". *Bad:* that sentence appears (the Mac refused `F_NOCACHE`: the read speed is then flattered by memory).
- **J3 Scratch file is gone.** After a run, and after a **Cancel**, the folder `~/Library/Application Support/Health
  Multitool/temp/` holds no `benchmark-*.tmp` file. *Send:* what is in it, if anything (file names only).
- **J4 Second run compares.** Run it a second time. *Works:* "Your computer ran as fast as usual." (or names what is slower),
  strips under "Where it sits", and two rows under **Earlier runs**.
- **J5 Export health report.** Open **Health report**, leave **Hide IP addresses and device names** ticked, click **Export
  health report**. *Works:* a file `health-report-<date>-<time>.html` appears in `~/Library/Application Support/Health
  Multitool/reports/` and **Open the report** opens it in your browser; **Show in folder** shows it in Finder.
- **J6 Nothing private in the file.** Open the file in a text editor and search for your Mac user name, your Mac's name,
  `192.168.`, `10.` and `:`-separated hardware addresses. *Works:* none is found. Then untick the box, export again:
  *Works:* the router and DNS addresses and the Mac's name now appear, but your user name and `/Users/` never do.
  *Send:* "found / not found" for each search (never the values).
- **J7 Print to PDF.** In the browser choose Print → Save as PDF. *Works:* clean pages, no cut-off table, no page that is
  mostly empty. *Send:* a screenshot if a table is cut.
- **J8 Sections on a Mac.** In the report, **Disk health**, **Startup apps** and **Battery** (a laptop) show real values or
  an honest "Limited"/"No battery"; **Internet speed** and **Benchmark** say "Not measured" until you have run them.

## K. Safe fixes [Fixes] (the version that adds "Fixes" to the DNS page)

The first part of the app that **changes** something. Each fix explains itself, asks first (Cancel is the default) and,
where it needs it, shows macOS's **own** administrator password prompt for that one command. Details: [FIXES.md](FIXES.md).
None of this has ever run on a real Mac.

**Before you start:** System Settings → Network → your connection (Wi-Fi: Details…) → **DNS**: write down or photograph
the list (empty / greyed addresses = automatic, from the router). This is your way back. Read-only check:
`networksetup -getdnsservers Wi-Fi` (use your service name; "There aren't any DNS Servers set" = automatic).

- **K1 Clear DNS cache:** DNS page → Fixes → Clear DNS cache… → press **Enter** first: the window must close with nothing
  done. Open again → **Clear the cache** → expect the macOS prompt "**osascript** wants to make changes" (or the app's
  name) with the line "Health Multitool needs your permission for this one change." and your password field. Click
  **Cancel** first: expect "Nothing was changed." Then again with your password: expect "DNS cache cleared."
- **K2 Switch DNS:** Fixes → Switch DNS server… → check *Network* (your service, e.g. "Wi-Fi") and *Now* match your note
  → choose Cloudflare → **Switch DNS** → password → expect "DNS switched. Now: Cloudflare: 1.1.1.1, 1.0.0.1".
  System Settings → DNS now lists 1.1.1.1, 1.0.0.1 and two Cloudflare IPv6 addresses. Websites still open.
- **K3 Undo after a restart:** quit the app (⌘Q), open it, DNS page → Recent fixes → **Undo** → *After* must equal your
  note → **Put it back** → password → System Settings → DNS is exactly as before (empty if it was automatic).
- **K4 Renew IP address:** Fixes → Renew IP address… → (if it says the address is set by hand, that is the answer: note
  it) → **Renew address** → password → Wi-Fi may drop for a few seconds → expect "IP address renewed." within 30 s.
  Afterwards System Settings → Network → your connection → Details → TCP/IP must still say **Using DHCP**.
- **K5 Wrong password / cancel:** in any prompt, Cancel → "Nothing was changed"; a wrong password three times → macOS
  gives up → the app should say the fix did not work and nothing changed.

**If something goes wrong:** use Undo; if that fails, System Settings → Network → your connection → DNS → remove the
added addresses with **–** (or type back your noted ones) → OK. Send back: which step, the window's words, what the
password prompt said (screenshot, addresses covered), your macOS version.

## L. Tray mode and alerts [M12]

None of this has run on a Mac. Use the packaged app. Settings → **Tray mode and alerts**. Tray mode is OFF until you switch
it on; the alerts are described in docs/ALERTS.md.

- **L1 Switch it on.** Tick **Keep running in the tray when I close the window**. *Works:* a box "Keep running in the tray?"
  whose first bullet says the app keeps running in the **menu bar at the top of the screen**; press **Turn on**. A small icon
  appears at the right of the menu bar: a **pulse line**, black on a light menu bar and white on a dark one (macOS tints it
  itself). *Bad:* no icon; a coloured square instead of a line; an icon you cannot see on a dark menu bar. *Send:* a photo of
  the menu bar (cover other icons) and whether the menu bar is crowded (Macs with a notch hide extra icons).
- **L2 Close the window** (red button or ⌘W). *Works:* the window disappears, the **Dock icon disappears too**, the menu bar
  icon stays, and a notification "Health Multitool is still running" appears (see J5 if it does not). *Bad:* the app quits;
  the Dock icon stays (harmless, report it); the window disappears but cannot be brought back.
- **L3 The menu.** Click the menu bar icon. *Works:* **Open Health Multitool**, a status line ("All good. Last check 14:32."),
  **Pause monitoring**, **Quit**. **Open** brings the window back in front and the **Dock icon returns**. *Bad:* the window
  appears behind other windows or without the Dock icon, or opening it twice makes two windows.
- **L4 Reopen from outside.** Close the window again, then double-click **Health Multitool** in Applications (or Spotlight).
  *Works:* the same window comes back (no second copy, no second menu bar icon).
- **L5 Notification permission.** Press **Send a test notification** (Settings, same section). *Works:* the first time macOS
  asks "Health Multitool would like to send you notifications": press **Allow**; a banner "Test notification" appears. If
  nothing appears, open **System Settings → Notifications**: *Send:* whether **Health Multitool** is in that list, which
  alert style it has (None / Banners / Alerts), and whether a Focus (Do Not Disturb) was on. The app is not Apple-signed, so
  a missing entry is possible and important to report.
- **L6 A real alert.** Set "A network problem must last" to **1 minute**, close the window, turn **Wi-Fi off** in the menu
  bar for 2 minutes. *Works:* a notification "Your router is not answering" (the router and the internet are both gone) after
  1-2 minutes, and nothing more while it stays off; turn Wi-Fi on: "Your router answers again" within 30 seconds. Open the
  window: the **Alerts** page lists both. *Bad:* nothing appears; it repeats every minute; no "answers again" message.
- **L7 Pause.** In the icon's menu choose **Pause monitoring**. *Works:* the icon fades, the status line says "Monitoring is
  paused.", the menu item now says **Resume monitoring**. Turn Wi-Fi off for 2 minutes while paused: no alert. Resume: the
  icon is normal again.
- **L8 Quit.** Menu → **Quit**. *Works:* the icon disappears at once and **Health Multitool is gone from Activity Monitor**.
  Also test **⌘Q** with the window open and tray mode on: *Works:* the app really quits (it must not hide). *Bad:* ⌘Q only
  hides the window; a process is left in Activity Monitor.
- **L9 Language restart.** Switch the language in Settings and press **Restart now** with tray mode on. *Works:* one new copy
  opens and the old one is gone. *Bad:* two copies, or two menu bar icons.
- **L10 CPU.** With the window closed and tray mode on, Activity Monitor → CPU → search "Health": *Works:* mostly 0.0 % with
  a tiny blip every 30 seconds. *Bad:* a steady 1 % or more.
- **L11 Not started by itself.** Restart the Mac: the app does **not** open on its own and no icon appears.
- **L12 Update with tray mode on (v.0.13.3).** With tray mode on and an older installed copy, Settings → check for updates → **Install and restart**. *Works:* the app closes completely (the icon disappears and it is gone from Activity Monitor), the update installs, and the new version opens again with the icon back. *Problem:* it stays running, or a message says the app could not close. This can only be fully tried with the update AFTER v.0.13.3 (from v.0.13.3 to the next release); updating from v.0.13.2 or older still needs tray mode off once.

## Terminal commands (copy one block at a time into Terminal; all read-only)

**T1 Wi-Fi** (filtered so your network name is not shown):

```bash
system_profiler SPAirPortDataType -json | grep -E "channel|signal_noise|network_rate|status_information|phymode"
```

**T1b** (how many neighbours the Mac itself lists; count only):

```bash
system_profiler SPAirPortDataType -json | grep -c "spairport_network_channel"
```

**T2 Home network** (only the number; do not paste the list: it holds addresses):

```bash
arp -an | grep -v incomplete | wc -l
```

**T3 Disk**:

```bash
diskutil list physical
diskutil info disk0 | grep -E "Solid State|Protocol|SMART|Device Location|Media Name"
```

**T4 Battery** (no serial number in this filter):

```bash
ioreg -rn AppleSmartBattery | grep -E "CycleCount|DesignCapacity|NominalChargeCapacity|AppleRawMaxCapacity|\"MaxCapacity\"|IsCharging|ExternalConnected|PermanentFailureStatus"
system_profiler SPPowerDataType | grep -E "Cycle Count|Condition|Maximum Capacity"
```

**T5 Startup items** (file names only):

```bash
ls ~/Library/LaunchAgents /Library/LaunchAgents /Library/LaunchDaemons
```

**T6 Network path** (use your own router address or `1.1.1.1`):

```bash
ping -c 5 1.1.1.1
traceroute -n -m 8 1.1.1.1
```

**T7 DNS servers**:

```bash
scutil --dns | grep nameserver | sort -u
```

## What to send back

For each check: its number, **OK / odd / broken**, and one line of what you saw. For anything odd: a screenshot of the app
page (cover names and addresses), the matching Terminal output **with the blanked parts**, your macOS version and that the
app is the packaged one. Section B (the prompts) matters most: say for each prompt "appeared / did not appear", on which
page, and whether the answer stuck.

**Blank out before sending:** Wi-Fi network names, router/device names that identify you, MAC addresses (`aa:bb:cc:…`), IP
addresses, serial numbers, your Mac user name and any `/Users/<name>` path, email addresses.
