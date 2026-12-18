# Health Multitool: settings keys and history tables

Moved out of ARCHITECTURE.md section 6 to keep that file short. The folder table (where each file lives) stays in ARCHITECTURE.md. If this page and the code disagree, the code and ARCHITECTURE.md win.

Settings keys: `language` (`en`, `es-MX`, null until chosen), `setup_done`, `history_days` (365; no screen yet),
`latency_router` (`''` = the computer's router) and `latency_public` (`1.1.1.1`), edited in Settings → Latency monitor
and also read by the wizard (`core.checks.ping`); `speedtest_server` (`''` = automatic, else LibreSpeed's number) and
`speedtest_server_name` (only to show it), edited in Settings → Speed test; `appearance` (`system` / `light` / `dark`, v.0.10.0); `storage_folder` (M9: the last folder chosen
in Storage, no default). Tray / alerts (M12): `tray_enabled`, `tray_explained`, `alert_minutes`, `alert_slow_ms`,
`alert_disk_percent`, `alert_battery_percent` and the switches `alert_router`, `alert_internet`, `alert_slow`, `alert_disk`,
`alert_battery_low`, `alert_battery_worn` (defaults live in `core/alerts/rules.py`, not in `core/settings.py`). `fixes.json` (M11) sits beside `settings.json`: the undo journal, newest first, at most 50
entries (id, kind, time, status, target, before / after, choice); written before each fix runs, replaced in one step; a
damaged file is kept aside as `fixes.broken-<date>.json`; a `started` entry from an earlier run reads as interrupted. History tables (`PRAGMA user_version` = 4; an older file gets new tables when opened; pruning
by `history_days` covers every table: `History.prune`, `TABLES`):
- `latency`: one row per minute per target (`time`, `target`, `address`, `connection`, `sent`, `lost`, `avg_ms`, `max_ms`).
- `speedtest`: one row per test (`time`, `connection` = wifi / wired / other / unknown, `server` name, `download` /
  `upload` Mbps, `ping` / `jitter` ms); never the Wi-Fi network's name or the computer's address (owner's decision, M3).
- `disk_health` (M8): one row per drive per check (`time`, `drive` = model + 8 hex of the serial's SHA-256, `kind`,
  `status`, `os_status`, `source`, temperature, power-on hours, % used, spare, media errors, reallocated, pending,
  uncorrectable). `battery` (M8): one row per local day (`day`, `time`, `health` %, `cycles`). `benchmark` (M10): one
  row per finished run (CPU single / all cores, memory copy / read, disk write / read speeds, whether the read was cached).
Storage and Startup apps (M9) save nothing else. `HEALTH_MULTITOOL_DATA` replaces the data folder (tests: a temp one).
