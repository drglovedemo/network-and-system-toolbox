# Changelog

Versions follow Semantic Versioning (`MAJOR.MINOR.PATCH`), written `v.X.Y.Z`:
- **PATCH**: a fix or tweak, nothing new.
- **MINOR**: a new or noticeably changed feature that breaks nothing.
- **MAJOR**: a breaking change (old settings or history stop working, or a feature is removed).
- Below 1.0.0, breaking changes bump MINOR. 1.0.0 only when the owner says the app is stable.

Newest first, one entry per version.

## v.0.2.1 - 12 December 2026

- The taskbar now shows the app's own pulse-line icon instead of the Python icon (Windows).

## v.0.2.0 - 12 December 2026

Milestone M2: Latency monitor and DNS tools.

- **Latency:** pings your router and one public server (1.1.1.1 by default) every second, without administrator rights
  and the same on a Spanish Windows. A live timeline of delay and lost pings (last minute, 5 minutes or hour). The
  verdict says which side is bad: "the problem is in your home network" or "beyond your router: your internet
  provider". A router that simply ignores pings is not called a problem. The window stays smooth even with an hour of
  pings on screen.
- **Settings → Latency monitor:** change the router address (empty = the one this computer uses) and the public server.
- **History:** one summary per minute (pings sent and lost, average and highest delay, Wi-Fi or cable) is saved to
  `history.db` while the Latency page is open, and kept for a year. The slow-internet wizard will use it.
- **DNS:** look up a name (IPv4 and IPv6 addresses and the time it took) and compare your computer's DNS servers with
  Cloudflare, Google and Quad9: speed and whether the answers match, with a plain verdict ("your DNS server is the
  problem", "your DNS is slow, Cloudflare answers in 15 ms").
- Flush DNS is not in this version: it changes the system, so it waits for the safe fixes (M11).
- New in the installation: dnspython (`python -m pip install -r requirements.txt` again).
- Not tried on a Mac yet.

## v.0.1.0 - 12 December 2026

First version (milestone M1).

- **Overview:** live processor use, memory, graphics card (NVIDIA on Windows: use, temperature, video memory; Mac: use
  where macOS reports it), free space on each drive, and current download/upload speed, updated every second.
- One plain verdict at the top ("Everything looks normal.", or the worst problem first), and a status badge on every
  line: ✓ Good, ! Warning, ✕ Critical, – Limited. "Limited" says why the app can't see something (for example, the
  processor temperature needs administrator rights, which the app never uses).
- English and Spanish (Mexico): chosen on first start, changeable in Settings (Restart now).
- Setup window on first start: language, then which helper programs this computer has.
- Settings → Advanced → Run tests, with a plain result.
- Desktop shortcut for Windows (`make_shortcut.py`) and `Start Health Multitool.command` for the Mac.
- The window never freezes: readings and tests run in the background.
