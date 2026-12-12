# Changelog

Versions follow Semantic Versioning (`MAJOR.MINOR.PATCH`), written `v.X.Y.Z`:
- **PATCH**: a fix or tweak, nothing new.
- **MINOR**: a new or noticeably changed feature that breaks nothing.
- **MAJOR**: a breaking change (old settings or history stop working, or a feature is removed).
- Below 1.0.0, breaking changes bump MINOR. 1.0.0 only when the owner says the app is stable.

Newest first, one entry per version.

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
