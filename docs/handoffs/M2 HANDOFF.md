# Handoff - Health Multitool (network-and-system-toolbox) - 12 December 2026

## Feed this to
Model: Sonnet (Claude) or GPT-6.2 Sol (Codex)   Effort: high
Why: M2 is two normal features built on a finished shell. That's code work (high), not hard enough for Opus. The plan
also lists M2 as Sonnet · high.
How: open a NEW session in the project folder (Windows `%USERPROFILE%\Documents\Claude Code Projects\network-and-system-toolbox`,
Mac `~/Documents/Claude Code Projects/network-and-system-toolbox`) and paste the prompt below.

## Prompt (copy everything in the box)
```
You are building milestone M2 (version v.0.2.0) of Health Multitool: a Python + PySide6 desktop app for Windows and
Mac that answers "Why is my internet slow?" and "Is my computer healthy?" in plain language. M1 (v.0.1.0: app shell +
Overview) is finished and merged. This session's one task: build M2 = the Latency monitor and DNS tools.

Read first: CLAUDE.md (AGENTS.md for Codex), ARCHITECTURE.md (all of it: files, ground rules, flows, "Add a tool"),
docs/handoffs/M2 HANDOFF.md. Read PROJECT-PLAN.md sections 4, 8, 9 (risks 1, 8, 9) and 10 (M2 row) only.
Use features/overview/ as the model for a tool (feature.py, logic.py without Qt, ui.py, texts.py + texts_es_mx.py,
tests/). Load the `design` skill before building any screen. The palette and look are already in ARCHITECTURE.md
section 7: don't redo the research.

Build on a new branch v0.2.0-latency-dns:
1. Ask the owner ONE question first (genuinely open): should "Flush DNS" be in M2, or wait for the safe-fixes milestone
   M11 (PROJECT-PLAN.md open question 1 lists it there; it changes the system's DNS cache, and on a Mac it needs the
   admin password)? Build the rest meanwhile.
2. Platform layer (core/platform/ only; tools never run OS commands): default gateway (router) address, and a ping
   that works WITHOUT admin and doesn't depend on the Windows language (risk 1: ping text is translated on a Spanish
   Windows). Test that first. Prefer asking the OS directly over reading translated text: on Windows the ICMP API
   (IcmpSendEcho through ctypes) or a language-neutral command, on a Mac an unprivileged ICMP socket or `ping` (whose
   output is not translated). Unreachable or timed out = a result, not an error.
3. features/latency/: pings the router and one public server (the default targets; changeable in Settings per
   PROJECT-PLAN.md section 8) once a second in the background (core.jobs.Ticker). Live timeline of delay and packet
   loss with Qt's built-in charts (PySide6.QtCharts; pyqtgraph only if a 1-hour run of 1-second samples stutters:
   risk 9, test it). Plain verdict that says which side is bad: your home network/router vs your internet provider.
   Thresholds as plain named constants in logic.py, like the Overview's.
4. History: core/history.py (SQLite at core.paths.history_db(), standard library only). Latency summaries per minute
   (not every ping), each with time and connection type; keep 1 year by default. The wizard (M4) will read it.
5. features/dns/: lookup (name → addresses, with the time it took) and comparing resolvers (the system's own plus
   a few public ones: speed and whether the answers match), with dnspython (add it to requirements.txt). Flush only
   if the owner says yes in step 1.
6. Every new texts module gets a Spanish (Mexico) version and goes into TEXT_MODULES in tests/test_language.py.
   Tests with fake OS answers (saved outputs, a fake clock) for everything in logic.py and core/platform/.
7. Docs: ARCHITECTURE.md (new files, flows, data), README (what's new), CHANGELOG v.0.2.0, PROJECT-PLAN.md M2
   "v.0.2.0", core/__init__.py __version__ = '0.2.0'.
Done means: all tests pass (python -m pytest -q), the app starts from the Windows desktop shortcut, the latency
timeline moves live without freezing the window, Spanish works, Settings -> Advanced -> Run tests passes. Then commit
"v.0.2.0: ...", push, merge into main, push, tag main v.0.2.0 (annotated) and push the tag.

Decisions already made (don't ask again): read-only by default, safe fixes only in M11; the app never runs as admin
(anything that needs it shows the grey "Limited" badge with a plain reason); no tray until M12; no made-up health
score; status always colour + symbol + word (core.verdict, core.widgets.StatusBadge); every data path from
core/paths.py; OS-specific code only in core/platform/; features never import each other. Don't build the speed
test (M3), the wizard (M4) or packaging (M5).

Follow the owner's global rules: Effort/Model first line, safety rules, git flow, plain-language errors. Ask only if
genuinely unclear. Finish with a short summary: what changed, what to try, what is not done or not checked (the Mac
can't be run from the Windows PC: say so).
```

## Status at a glance
v.0.1.0 / branch main / last commit a46b8e8 "v.0.1.0: merge app shell and Overview (M1)", tagged v.0.1.0 and pushed ·
Tests: `python -m pytest -q` 107 passed (also passed from Settings -> Run tests in the real app) · Uncommitted: no

## Done this session
- Built M1: app shell (sidebar, tool registry with error pages, jobs + live Ticker, settings, platform layer for
  Windows and Mac, status scale, setup window, English / Spanish (Mexico), Run tests, launchers) and the Overview.
- Checked on the Windows PC from the desktop shortcut: setup window, Spanish, live Overview, Run tests, language
  change with Restart now.
- Docs finished: ARCHITECTURE.md, README, CHANGELOG v.0.1.0, PROJECT-PLAN.md M1 "v.0.1.0".
- Removed the settings file the test run made in %APPDATA%\Health Multitool, so the owner gets a real first start.

## Left to do (in order)
1. M2: latency monitor + DNS tools (the prompt above), v.0.2.0.
2. M3-M12 as in PROJECT-PLAN.md section 10, each started only when the owner says so.

## Decisions (don't revisit unless the owner asks)
- Setup window opens BEFORE the main window on first start, because widgets keep the language they were built with.
- Drive sizes follow each OS's file manager (Windows 1024s, Mac 1000s); memory is always in 1024s.
- The Overview's GPU reading is NVIDIA only on Windows (nvidia-smi); other cards show "Limited". Mac: ioreg, no admin.
- Usage bars are neutral grey; status colours only appear in badges and the verdict.
- The Ticker runs only while its page is visible, so hidden pages cost nothing.
- pytest's own summary line inside Run tests stays English (it is pytest's text).

## Tried and didn't work
- Qt's off-screen rendering (used for screenshots in tests) shows boxes instead of text unless
  `QT_QPA_FONTDIR=C:/Windows/Fonts` is set. Only matters for screenshots.
- Custom page widgets didn't paint their background until `WA_StyledBackground` was switched on. Do the same for new
  pages (see features/overview/ui.py).
- Clicking in the app's window with background computer-use isn't possible (Qt windows only take real mouse input).
  Checking by hand needs full-screen control.

## Not checked / risks
- Mac: nothing has run on a Mac yet. The launcher, the look and the ioreg GPU reading are untested; the parse test
  uses made-up ioreg output. The Mac startup drive is always labelled "Macintosh HD".
- Risks 1 (ping on a Spanish Windows, without admin), 8 (flush DNS needs admin on a Mac) and 9 (live charts stutter)
  all apply to M2 and are untested.
- Leftover branches on GitHub, both already merged: v0.1.0-setup and handoff-paths.

## Owner must do (if anything)
- Nothing before M2. Optional, on the MacBook, to try M1 there (Terminal). If the folder isn't on the Mac yet:
  `cd ~/Documents/Claude\ Code\ Projects && gh repo clone drglovedemo/network-and-system-toolbox`
  then (or if it is already there, start here):
  `cd ~/Documents/Claude\ Code\ Projects/network-and-system-toolbox && git pull && python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt`
  then double-click `Start Health Multitool.command` (first time: right-click → Open → Open).
