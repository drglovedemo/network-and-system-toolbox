# Health Multitool: one paragraph per tool

Moved out of ARCHITECTURE.md section 5 to keep that file short. The short form of what each tool does when used; the full step-by-step with every threshold is in [FLOWS.md](FLOWS.md). If this page and the code disagree, the code and ARCHITECTURE.md win.

- **Latency:** `Ticker` 1 s while visible → router + public server pinged together (`core.checks.ping` limits) → the
  side with the problem named (home network or beyond the router); one summary per minute saved in `latency`.
- **DNS:** a job: `lookup` (A + AAAA) or `compare` (own servers + Cloudflare, Google, Quad9, 3 times each, at the same
  time, `core.checks.dns`). The page's **Fixes** section (M11): clear DNS cache, switch DNS server, renew IP address, and
  Recent fixes with Undo (also offered by the wizard after a DNS / router / internet verdict).
- **Speed test (M3):** Start → a job → `platform.stream_program(librespeed-cli --json-stream --concurrent 6)` → one
  JSON object per line (phase, progress, result) → a `SpeedRow` saved in `core.history` → verdict by what the speed is
  good for (`core.checks.speed.assess`). Missing program → Limited + Install.
- **Install a helper program:** Install → a job → pinned https download → SHA-256 check → only the program copied into
  `programs/`; Cancel or a failure leaves nothing behind.
- **Slow-internet wizard (M4):** one job, checks in order, stopping at the first clear cause: connection (+ the Wi-Fi
  signal, `core.checks.wifi`), router, internet (pings, `core.checks.ping`), DNS (`core.checks.dns`), speed (compared
  with your usual). The verdict is the cause + "What to do"; it changes nothing.
- **Traceroute (M6):** three probes per hop at once (`platform.probe`), up to 30 hops or 8 silent; the verdict names where it slows down.
- **Public IP and leak check (M6):** this computer's side first (`platform.route_to`: VPN? which DNS servers go where), then one HTTPS question to Cloudflare; a DNS server reached outside the VPN = DNS leak. Never saved.
- **Connections (M6):** a job on first show and Refresh (`platform.connections()`); a Mac hides other users' programs → Limited with the reason.
- **Wi-Fi (M7):** a Ticker while visible (5 s) → `platform.wifi_details()`; Scan → signal and crowded-channel verdict with a quieter channel. Names and hardware addresses never read; nothing saved.
- **Home devices (M7):** Scan → a job: an empty UDP message to each address of the home network (private, at most a /24), then the neighbour table and reverse names. Nothing saved.
- **Disk health (M8):** a job: `platform.drive_health()` (+ smartctl when found) joined by serial → `judge` per drive → one row per drive in `disk_health` (never the serial). Only the OS flag readable → Limited.
- **Battery (M8):** a job → `platform.battery()` → health % (≥ 80 good, 60-79 warning, < 60 critical); the first reading of each day is saved. No battery → Limited.
- **Storage (M9):** Scan → one job walks the folder (Cancel, progress; links never followed; another drive not entered) → biggest first, drill down. "Show in Explorer / Finder" → `platform.reveal`. Only `storage_folder` is saved.
- **Safe fix (M11):** read → preview → Confirm (the only way to get the engine's ticket) → re-check, journal, ONE command,
  read-back, automatic rollback; Undo restores exactly the earlier setting. Details: docs/FLOWS.md, docs/FIXES.md.
- **Benchmark (M10):** a job: CPU, memory, a 128 MiB scratch file (always removed); judged against the last 5 runs. Details: docs/FLOWS.md.
- **Health report (M10):** a job gathers every section (a failing one is "Not measured"), masks private values, writes one
  HTML file in `reports/`. Details: docs/FLOWS.md, docs/BENCHMARK-REPORT.md.
- **Tray mode and alerts (M12):** with the setting on, closing the window hides it and the icon stays; one background thread reads
  every 30 s (pings; drives and battery every 2 min) and the `Engine` announces a problem once, then "recovered". Details:
  docs/FLOWS.md, docs/ALERTS.md. Installing an update always does a real exit: `update_box._exit_for_update` calls
  `TrayController.quit()` (bypasses hide-to-tray, stops the watch and icon) before the helper swaps folders; if the app
  is still alive after 15 s it says so. The saved tray setting is untouched, so the new version comes back in tray mode.
- **Startup apps (M9):** a job → `platform.startup_items()` and `background_programs()`; the verdict only counts; unreadable parts get a Limited note. Nothing saved, nothing turned on or off.
