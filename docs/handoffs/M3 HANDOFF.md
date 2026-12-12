# Handoff - Health Multitool (network-and-system-toolbox) - 12 December 2026

## Feed this to
Model: Sonnet (Claude) or GPT-6.2 Sol (Codex)   Effort: high
Why: M3 is one normal feature (speed test + history chart + installing a helper program) on a finished shell. Code work
(high), not hard enough for Opus. PROJECT-PLAN.md lists M3 as Sonnet · high.
How: open a NEW session in the project folder (Windows `%USERPROFILE%\Documents\Claude Code Projects\network-and-system-toolbox`,
Mac `~/Documents/Claude Code Projects/network-and-system-toolbox`) and paste the prompt below.

## Prompt (copy everything in the box)
```
You are building milestone M3 (version v.0.3.0) of Health Multitool: a Python + PySide6 desktop app for Windows and Mac
that answers "Why is my internet slow?" and "Is my computer healthy?" in plain language. M1 (shell + Overview) and M2
(Latency monitor + DNS tools, now v.0.2.1) are finished and merged. This session's one task: M3 = the Speed test with
history; the setup window installs librespeed-cli.

Read first: CLAUDE.md (AGENTS.md for Codex), ARCHITECTURE.md (all of it), docs/handoffs/M3 HANDOFF.md. Read
PROJECT-PLAN.md sections 4, 8, 9 (risks 2, 6) and 10 (M3 row), and 13 question 2, only. Use features/latency/ as the
model for a tool with history and a chart (feature.py, logic.py without Qt, ui.py, timeline.py, texts.py +
texts_es_mx.py, tests/), and core/history.py (add a speed-test table there), core/programs.py + app/setup/window.py for
the helper-program install. Load the `design` skill before building any screen; the look is in ARCHITECTURE.md section 7.

Build on a new branch v0.3.0-speedtest:
1. Ask the owner ONE question first, only if still open: Should history save the Wi-Fi network's name (PROJECT-PLAN
   question 2: useful to compare home vs elsewhere, but private)? Recommend: no, keep only the connection type
   (wifi/wired/other) that M2 already saves. Build the rest meanwhile.
2. Helper program: add librespeed-cli to core/programs.py as installable (Windows and Mac, Apple Silicon). The setup
   window (app/setup/window.py) downloads it from the publisher's GitHub release into core.paths.programs_dir()
   (pinned version, SHA-256 checksum checked, never system-wide, never admin). Find the real release assets and checksums
   yourself; risk 6 is about smartctl, not this. Without the program the Speed test page shows "Limited" with a plain
   reason and a button that runs the install. Downloads only after the owner clicks; say what, from where, how big.
3. Platform layer (core/platform/ only): where the program lives per OS; running it goes through core.platform.process
   (no shell, no console window, Cancel stops it). Tools never run OS commands themselves.
4. features/speedtest/: run librespeed-cli (JSON output, no language-dependent parsing) as a core.jobs Job with progress
   and Cancel: download, upload, ping, jitter, server used. Plain verdict ("Your connection is fine for X" or not);
   thresholds as named constants in logic.py. Server: automatic, or picked in Settings (PROJECT-PLAN section 8) through
   a settings_section(ctx) in feature.py, like features/latency/.
5. History: new table in core/history.py (time, connection type, server, download, upload, ping, jitter). Chart of past
   results with Qt's built-in charts (as features/latency/timeline.py). Keep history_days (365) pruning working for
   both tables. The wizard (M4) will compare a new test to this history.
6. Risk 2: run librespeed-cli 3 times against a browser speed test and note the result in PROJECT-PLAN.md; LibreSpeed
   public servers may under-report fast connections. Say so plainly in the page if it applies.
7. Texts in English and Spanish (Mexico); add every new texts module to TEXT_MODULES in tests/test_language.py. Tests with
   fake program output (saved JSON), a fake clock and a fake download; no test connects to the network.
8. Docs: ARCHITECTURE.md (files, flows, data, settings keys), README, CHANGELOG v.0.3.0, PROJECT-PLAN.md M3 "v.0.3.0",
   core/__init__.py __version__ = '0.3.0' (and tests/test_core.py).
Done means: python -m pytest -q passes, the app starts from the Windows desktop shortcut, a real speed test runs and is
saved and charted, Cancel works, the window never freezes, Spanish works, Settings -> Advanced -> Run tests passes. Then
commit "v.0.3.0: ...", push, merge into main, push, tag main v.0.3.0 (annotated), push the tag.

Decisions already made (don't ask again): read-only by default, safe fixes only in M11; never runs as admin (anything
needing it shows the grey "Limited" badge with a plain reason); no tray until M12 (so no scheduled speed tests); no
made-up health score; status always colour + symbol + word (core.verdict, core.widgets.StatusBadge); every data path
from core/paths.py; OS-specific code only in core/platform/; features never import each other; Ookla is out
(librespeed only); Flush DNS waits for M11. Don't build the wizard (M4) or packaging (M5).

Known traps: new page widgets need WA_StyledBackground (see features/overview/ui.py). Python is 3.15 in .venv; use
.venv\Scripts\python. Off-screen screenshots need QT_QPA_FONTDIR=C:/Windows/Fonts. `rm -rf` is blocked by the owner's
rules: don't delete files; temp files go in your scratchpad. A pytest run touches no real data (conftest isolates it).

Follow the owner's global rules: Effort/Model first line, safety rules, git flow, plain-language errors. Ask only if
genuinely unclear. Finish with a short summary: what changed, what to try, what is not done or not checked (the Mac
can't be run from the Windows PC: say so).
```

## Status at a glance
v.0.2.1 / branch main / last commit 4a6d03f "v.0.2.1: merge taskbar icon fix", tags v.0.2.0 and v.0.2.1 pushed ·
Tests: `python -m pytest -q` 301 passed · Uncommitted: no (this handoff file is the only new file)

## Done this session (M2 and a fix)
- M2: platform ping/router/connection type/DNS servers without admin (Windows IP Helper via ctypes, Mac ICMP socket
  then `ping`), core/history.py (per-minute latency summaries, 1 year), features/latency (live QtCharts timeline,
  home-network vs provider verdict, targets in Settings), features/dns (lookup, compare), Settings sections per tool.
- v.0.2.1: own AppUserModelID so the Windows taskbar shows the app's icon, not Python's.
- Checked on this Windows PC: started from the desktop shortcut, live Latency against the real network (UI never
  paused more than 34 ms), history saved, Spanish, in-app Run tests code path (300 then 301 tests).

## Left to do (in order)
1. M3 (the prompt above), v.0.3.0. Then M4-M12 per PROJECT-PLAN.md section 10, each only when the owner says so.

## Decisions (don't revisit unless the owner asks)
- Flush DNS waits for M11 - the owner chose this.
- Latency pings only while its page is open (Ticker rule); history therefore only records then - tray mode (M12) changes it.
- Latency targets are IPv4 addresses only (no names) - keeps pings simple and DNS out of the latency numbers.
- Charts: Qt's built-in; 1 hour of 1 s samples redraws in ~60 ms, so no pyqtgraph.
- Comparing DNS: two servers "match" if they share at least one address (big sites rotate addresses).

## Tried and didn't work
- `rm -rf` of a scratch folder was denied by the owner's rules; leave temp files.
- Off-screen chart text looks thin/odd (font fallback); judge fonts in the real window.

## Not checked / risks
- Mac: nothing from M2 has run on a Mac (ICMP socket, `route`, `networksetup`, `ping` fallback use fake outputs).
- Real window not clicked through by Claude (no full-screen control); taskbar icon fix not seen by eye.
- Ping/DNS on a Spanish Windows not run (nothing is parsed from text, so no difference expected).
- history_days has no Settings control yet.
- Leftover branches on GitHub, already merged: v0.1.0-setup, handoff-paths, v0.2.0-latency-dns, app-icon.

## Owner must do (if anything)
- Nothing before M3. To pick up M2/M2.1 on the MacBook (Terminal):
  `cd ~/Documents/Claude\ Code\ Projects/network-and-system-toolbox && git pull && .venv/bin/python -m pip install -r requirements.txt`
