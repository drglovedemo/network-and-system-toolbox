# Benchmark and Health report (M10)

Two tools in the "Computer" group: `features/benchmark` and `features/report`.

## Benchmark

- Quick test, about 10 to 20 seconds, run as a background job with a progress bar and a Cancel button.
- Measures CPU (one core and all cores), memory (copy and read) and disk (sequential write and read of a 128 MiB scratch
  file). The scratch file lives in `core/paths.py` `temp_dir()`, is always deleted (also on Cancel or error), and
  leftovers (`benchmark-*.tmp`) are removed at the next start. The user's own files are never touched.
- Results are plain speeds in decimal MB/s or GB/s. There is no made-up composite score.
- Every finished run is saved in the history database (`benchmark` table, schema version 4). Cancel saves nothing.
- "Your usual" is the median of the last 5 earlier runs. A result at least 20% slower than that is a Warning. Absolute
  floors: disk 40 MB/s, memory 1000 MB/s (Warning). The first run is only the starting point.
- The disk read is uncached where the OS allows it (Windows `FILE_FLAG_NO_BUFFERING`, Mac `F_NOCACHE`), in
  `core/platform/uncached.py`. If that is not possible the row says "cached", because the number may be flattered.
- Keep the window idle while it runs: a busy main thread slows the Python worker threads and lowers the CPU numbers.

## Health report

- One "Export health report" button. It gathers overview, network (from saved latency history), DNS (configured servers
  only), speed history, disk health, battery, storage, startup apps and the last benchmark. A section with no data shows
  "Not measured"; it never stops the export. The report starts no network traffic of its own.
- Output: one self-contained HTML file (inline CSS and icons, no fonts, scripts or images from outside, a print
  stylesheet for "Save as PDF"). It goes into a new file in `core/paths.py` `reports_dir()`, named
  `health-report-YYYY-MM-DD-HHMMSS.html`, and never overwrites an older one. The text follows the app language.
- "Hide IP addresses and device names" (default on) is enforced by `features/report/mask.py`. Always removed, hidden
  or not: the user name and home paths. While hiding: IPv4 and IPv6 addresses, MAC addresses, the computer name and
  the router and DNS values (not written at all). Everything written goes through `Masker.text` as a last safety net.
  The tests export a report with known secrets and check the file text for each of them.
- `features/report/sources.py` is the one deliberate place that reads other tools' `logic` modules (guarded
  `importlib` imports, "Not measured" if one is missing). Features otherwise never import each other.

## Mac

Mac-only checks are in `docs/MAC-CHECKLIST.md`, section J.
