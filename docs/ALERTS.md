# Tray mode and alerts (M12)

What it does, how it stays light, every limit, and how to see an alert without waiting for a real outage. The code is
`core/alerts/` (the watch, the rules, the tray) and `features/alerts/` (the Alerts page and its Settings section).

## What the owner gets
- **Settings → Tray mode and alerts → "Keep running in the tray when I close the window"**: OFF by default (closing the
  window quits, as before). The first time it is switched on, a box explains in plain words what will happen
  (`features/alerts/enable.py`); "Not now" leaves it off.
- ON: closing the window hides it. The icon stays in the Windows notification area (Windows 11 may keep it behind the `^`
  arrow next to the clock) or the Mac menu bar. The icon's menu: **Open Health Multitool**, a status line, **Pause /
  Resume monitoring**, **Quit**. Only Quit (or ⌘Q) really exits. Switching tray mode off stops the watch at once.
- The app does **not** start with the computer, changes nothing on it and needs no admin rights.
- An **Alerts** page in the sidebar (top group, next to Slow internet) shows the verdict of the watch, one button (turn on /
  pause / resume) and the last 50 alerts. The list is kept in `alerts.json` in the data folder.

## What is watched (each has its own switch in Settings)
| Alert | Fires when | Limit (Settings) | Where the rule comes from |
|---|---|---|---|
| Router not answering | the router AND the internet got no ping answer for the whole "must last" time | - | `core.checks.ping` targets; a silent router with a working internet is fine (many routers ignore pings), like the Latency tool |
| Internet not answering | the public server got no answer for the whole time while the router is not the cause | - | `core.checks.ping` (Latency monitor's addresses) |
| Internet slow or losing data | average delay at or above the limit, or at least 20 % of pings lost, over the whole time | 100 / 150 / **250** / 400 ms | 250 ms = the Latency tool's "critical" delay for the internet |
| Drive almost full | free space below the limit (each drive on its own) | 5 / **10** / 15 / 20 % | `core.checks.disk` (10 % = the Overview's warning) |
| Battery almost empty | at or below the limit and not on the charger | 10 / **15** / 20 / 30 % | - |
| Battery worn out | health below 60 % of new | fixed | `core.checks.battery` (the Battery page's critical limit) |

"A network problem must last" (Settings, 1 / 2 / **3** / 5 / 10 minutes) applies to the three network alerts, so one lost
packet never alerts. The thresholds that existed before (battery health, drive space) moved into `core/checks/` and the
Battery and Overview tools import them from there, so each number exists once.

## When something is announced
- A problem is announced **once** when it starts. It is not repeated while it lasts.
- When an announced problem ends, one **"recovered"** notification follows.
- A problem that clears and comes back within **10 minutes** of its last announcement stays quiet (no flicker), and its end
  is quiet too. After 10 minutes it is announced again.
- Switching an alert off (or removing a drive) forgets its state silently.
- A computer that slept (a gap of more than 3 readings) starts its readings afresh.

## How light it is
- Network: every **30 seconds** one reading = 4 pings to the router and 4 to the public server (1 s timeout each), on one
  background thread (`core.jobs.Ticker`). Drives and battery: every **4th reading (2 minutes)**, two cheap local reads.
  Only what is switched on is read: with the three network alerts off, nothing is pinged.
- Nothing is sent except those pings. No download, no telemetry.
- A check that raises is logged (`health.alerts` logger) and skipped; the other checks of that reading still count. The
  window thread only judges the numbers; it never waits on the network.
- Measured idle CPU use (15 December 2026, Windows, real pings to the router and 1.1.1.1, real 30 s interval, no window,
  all six alerts on): **0.02 s of CPU in 125 s** (about 0.01 % of one core, 0.001 % of the whole computer), 5 readings,
  no errors. Measured by running `core.alerts.monitor.Monitor` alone and comparing the process's CPU time with the wall
  clock; the tray icon and a real notification were not part of it. Not measured: a Mac, a laptop on battery.

## Notifications
Qt's own tray support (`QSystemTrayIcon.showMessage`) is the notification backend: a Windows toast / a macOS notification
banner, from the tray icon. The only OS-specific code is in `core/platform/`: `menu_bar_tray` (does the icon sit in a menu
bar?) and `dock_icon(visible)` (the Mac Dock icon is hidden while the window is hidden; `tray_mac.py`, through the
Objective-C runtime with ctypes). Notification permission (Mac prompt, Focus modes, Windows "Do not disturb") is the
system's: the app can only say "if nothing appeared, check your notification settings" next to the test button.

## See an alert without waiting for an outage
1. Settings → Tray mode and alerts → switch on; set "A network problem must last" to **1 minute**.
2. Press **Send a test notification**: the whole path (history, notification) runs with a made-up alert.
3. For the real chain: turn Wi-Fi off (or unplug the cable). After about 1-2 minutes: "Your router is not answering" (the
   router and the internet are both gone). To see the internet case instead, set Settings → Latency monitor → "Public
   server" to a documentation address such as `192.0.2.1` (nothing answers there): after the time you chose, "The internet
   is not answering". Put `1.1.1.1` back afterwards ("Use the standard addresses").
4. Restore the connection: "... is back" / "... answers again" follows within 30 seconds.
