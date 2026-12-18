# Health Multitool: stack choices

Moved out of ARCHITECTURE.md section 2 to keep that file short. Each part with the reason and what was rejected. If this page and the code disagree, the code and ARCHITECTURE.md win.

| Part | Choice | Why | Rejected |
|---|---|---|---|
| Language + UI | Python 3.12 or newer (CI tests 3.12 and 3.15; packages are built with 3.15), PySide6 6.12 | Same as Audio Multitool; its shell (jobs, setup, language, theme, Run tests) is proven | Electron/web UI: heavier, new stack |
| System numbers | psutil | CPU, RAM, disks, network, processes on both OSes from one library | Separate per-OS code for every number |
| DNS (M2) | dnspython | Lookups and resolver comparison without reading `nslookup` text, which changes with the Windows language; also reads the computer's own DNS servers | Parsing `nslookup` |
| Speed test (M3) | librespeed-cli 1.0.15 (installed by the setup window, Settings or the Speed test page), `--json-stream` output | Open, uses public LibreSpeed servers, small binary for both OSes; one JSON object per line, nothing parsed from text | Ookla (owner's rule); iperf3 parked (needs a second machine) |
| Disk health (M8) | Windows: storage queries through ctypes on a drive opened with no access rights (NVMe health log, temperature) + the Windows health flag (`MSFT_PhysicalDisk` via PowerShell `Get-CimInstance` JSON); Mac: `diskutil` + `system_profiler`; `smartctl` only when the owner installed it | Full NVMe numbers without admin (risk 5) | Installing smartmontools (admin-only installer, no SHA-256: risk 6) |
| Battery (M8) | psutil (charge); Windows: the battery driver through ctypes (SetupAPI + `IOCTL_BATTERY_*`); Mac: `ioreg` + `system_profiler SPPowerDataType` | No admin, nothing written, no translated text | WMI (no library, PowerShell slow), `powercfg /batteryreport` (writes a file) |
| GPU (Windows) | `nvidia-smi` | Ships with the NVIDIA driver; usage and temperature without admin | Vendor SDKs |
| GPU (Mac) | `ioreg -c IOAccelerator` ("Device Utilization %") | No admin needed; else "not available on this Mac" | `powermetrics` (needs admin) |
| Charts | Qt's built-in charts (`PySide6.QtCharts`), used by the Latency timeline. Risk 9 tested: a full hour of 1-second samples (3600 points ×2, worst case with many lost pings) redraws in about 60 ms per second, so no pyqtgraph | No new dependency | pyqtgraph (not needed) |
| Ping (M2) | Windows: `IcmpSendEcho` from `iphlpapi` through ctypes; Mac/Linux: an unprivileged ICMP socket, then the `ping` program as fallback | No admin and no translated text (risk 1): the OS answers with numbers | Parsing `ping` output on Windows (translated) |
| History (M2, M3) | SQLite (Python built-in), file `history.db`, `core/history.py` | Many small timed records, queries by date; latency summaries (M2) and speed tests (M3) | JSON files (slow to search as history grows) |
| Packaging (M5) | Native PyInstaller directory builds, Windows x64 and macOS arm64 | Fast launch, independent replacement helper | A self-extracting main app |
