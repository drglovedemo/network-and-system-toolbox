# Handoff - Health Multitool (network-and-system-toolbox) - 12 December 2026

## Feed this to
Model: Opus (Claude) or GPT-6.3 Astra (Codex)   Effort: high
Why: M4 (the slow-internet wizard) combines four finished tools through `core` and has a real design question (below);
PROJECT-PLAN.md lists it as Opus · high. If the owner prefers Sonnet, use xhigh instead of high.
How: open a NEW session in the project folder (Windows `%USERPROFILE%\Documents\Claude Code Projects\network-and-system-toolbox`,
Mac `~/Documents/Claude Code Projects/network-and-system-toolbox`) and paste the prompt below.

## Prompt (copy everything in the box)
```
You are building milestone M4 (version v.0.4.0) of Health Multitool: a Python + PySide6 desktop app for Windows and Mac
that answers "Why is my internet slow?" and "Is my computer healthy?" in plain language. M1 (shell + Overview), M2
(Latency monitor + DNS tools) and M3 (Speed test with history, v.0.3.0) are finished, merged and tagged. This session's
one task: M4 = the Slow-internet wizard.

Read first: CLAUDE.md (AGENTS.md for Codex), ARCHITECTURE.md (all of it), docs/handoffs/M4 HANDOFF.md. Read
PROJECT-PLAN.md sections 4, 7, 9 (risks 1, 3, 4) and 10 (M4 row) only. Look at features/latency/ and features/speedtest/
as the models (feature.py, logic.py without Qt, ui.py, texts.py + texts_es_mx.py, tests/), core/history.py,
core/platform/ and core/verdict.py. Load the `design` skill before building any screen; the look is in ARCHITECTURE.md
section 7 (the wizard screen is a checklist that fills in, then a verdict and what to do).

What the wizard does (PROJECT-PLAN section 4): one button, "Why is my internet slow?". It runs these checks IN ORDER and
stops at the first clear cause, each shown as a row that fills in with a status badge (colour + symbol + word):
 1. Link: is there a network connection, and what kind (Wi-Fi / cable / other)? Basic Wi-Fi link info (signal) if the
    computer gives it without admin (PROJECT-PLAN risk 3; otherwise a grey "Limited" row with a plain reason).
 2. Router: ping the router (the same rules as the Latency monitor: loss, delay; a router that ignores pings is not a problem).
 3. Internet (ISP): ping the public server; router fine but the internet lossy/slow/down means "beyond your router".
 4. DNS: compare the computer's DNS with public ones (the same rules as the DNS tool).
 5. Speed: run a speed test and compare it with the owner's own history (core.history speedtest rows: typical = median;
    say e.g. "about 40 % below your usual"), and what the speed is good for (the Speed test verdict).
Result: one plain verdict at the top (what is wrong, why, what to do next) with the numbers underneath; "no internet" is a
verdict, not an error. Cancel works at any step; the window never freezes (a Job with progress). Optionally save the
wizard's finished result to history only if it is cheap; otherwise leave it.

THE DESIGN QUESTION to settle first (decide, write it in ARCHITECTURE.md, don't ask the owner unless truly stuck):
features never import each other (ARCHITECTURE section 4), and a tool that combines others "goes through core". But the
rules and the runner for the router/internet checks live in features/latency/logic.py, the DNS rules in
features/dns/logic.py, and running a speed test in features/speedtest/logic.py. Pick one: (a) move the shared pure rules
(thresholds, stats_of/status_of, DNS compare verdict, run_test + assess) into core modules that both the original tool
and the wizard import, with their tests moved along and nothing breaking; or (b) the wizard has its own small checks on
core.platform + core.history. Recommended: (a), moving only what the wizard really reuses, so the thresholds exist once.
Keep every existing test passing.

Also needed: a basic Wi-Fi link reading in core/platform/ (Windows: signal strength without admin and without parsing
translated text if possible, e.g. the WLAN API through ctypes as M2 did for IP Helper; Mac: networksetup / system
information without Location permission, else Unavailable). Tools never run OS commands themselves. Wi-Fi network NAMES
are never saved or shown in saved history (owner's decision); the wizard may show signal quality only.

Build on a new branch v0.4.0-wizard. Done means: python -m pytest -q passes (tests for each rule: given these
measurements, this verdict; fake platform, fake clock, fake speed test; no test connects to the network), the app starts
from the Windows desktop shortcut, a real wizard run works end to end on the real network (and one with the network
forced bad, e.g. a wrong router address in Settings, gives a sensible verdict), Cancel works, the window never freezes,
Spanish works, Settings -> Advanced -> Run tests passes. Texts in English and Spanish (Mexico); add every new texts
module to TEXT_MODULES in tests/test_language.py. Docs: ARCHITECTURE.md (files, flows, rules, settings keys), README,
CHANGELOG v.0.4.0, PROJECT-PLAN.md M4 "v.0.4.0", core/__init__.py __version__ = '0.4.0' (and tests/test_core.py).
Then commit "v.0.4.0: ...", push, merge into main, push, tag main v.0.4.0 (annotated), push the tag.

Decisions already made (don't ask again): read-only by default, safe fixes only in M11 (the wizard SUGGESTS fixes, it
changes nothing); never runs as admin (anything needing it shows the grey "Limited" badge with a plain reason); no tray
until M12; no made-up health score; status always colour + symbol + word (core.verdict, core.widgets.StatusBadge); every
data path from core/paths.py; OS-specific code only in core/platform/; features never import each other; Ookla is out;
Flush DNS waits for M11; history keeps only the connection type, never the Wi-Fi name. Don't build packaging (M5) or
traceroute (M6).

Known traps: new page widgets need WA_StyledBackground (see features/overview/ui.py). Python is 3.15 in .venv; use
.venv\Scripts\python. Off-screen screenshots need QT_QPA_FONTDIR=C:/Windows/Fonts. Do NOT name a widget attribute
`metric`, `font`, `size`, `style` etc.: QWidget has methods with those names (this broke a combo box in M3). A signal
connected to a plain closure is not disconnected when the page is deleted: connect job signals to bound methods of the
page. `rm -rf` is blocked by the owner's rules: don't delete files; temp files go in your scratchpad. A pytest run
touches no real data (conftest isolates it), but a real run through the app writes the owner's real history.db and
programs folder in %APPDATA%\Health Multitool (that is fine for the speed test the owner asked for; say so).
PRIVACY: this GitHub repo is PUBLIC. Never put the owner's email, Windows username, full home paths (use %USERPROFILE% /
~), tokens or real network details (public IP, Wi-Fi names, device names) into any tracked file or commit message.
Commits use the GitHub noreply email already set in this repo's git config; don't change it. Force pushes are blocked
for you by the owner's rules; never work around that.

Follow the owner's global rules: Effort/Model first line, safety rules, git flow, plain-language errors. Ask only if
genuinely unclear. Finish with a short summary: what changed, what to try, what is not done or not checked (the Mac
can't be run from the Windows PC: say so).
```

## Status at a glance
v.0.3.0 / branch main / last commit 97b621f "Merge privacy fixes and tests workflow" (this handoff comes after it), tags
v.0.1.0 to v.0.3.0 pushed · Tests: `python -m pytest -q` 369 passed (Windows, local) · Uncommitted: no (this file only)
GitHub Actions: `.github/workflows/tests.yml` (Windows + Mac, Python 3.12) is on main but has NEVER run: the owner's account
was out of Actions minutes, so the owner is making the repo public. Re-run it from the Actions tab once public.

## Done this session (M3 and after)
- M3 / v.0.3.0: Speed test (librespeed-cli 1.0.15, `--json-stream --concurrent 6`), history table `speedtest`, chart,
  verdict from named thresholds, Settings -> Speed test (server), shared installer `core/install.py` + `InstallBox`
  (setup window, Settings, Speed test page), `platform.program_path` / `stream_program`.
- PROJECT-PLAN risk 2 measured: at about 700 Mbps the CLI read ~10 % below a browser test on the same server; with the
  default 3 connections the upload was 36 % low, so the app uses 6.
- Privacy cleanup: owner's email and Windows username removed from the whole git history (git filter-repo, force-pushed by
  the owner); only `main` and the 4 tags remain on GitHub; privacy rule added to CLAUDE.md.
- Real checks on Windows: install, a real speed test (saved + charted), Cancel in 0.15 s, UI never stalled more than 33 ms,
  desktop shortcut starts the app, in-app Run tests passes. The owner's real history.db now holds 2 real speed tests.

## Left to do (in order)
1. M4 (the prompt above), v.0.4.0. Then M5-M12 per PROJECT-PLAN.md section 10, each only when the owner says so.
2. When the repo is public: re-run the Tests workflow; fix whatever the Mac run shows (first real check of Mac code paths).

## Decisions (don't revisit unless the owner asks)
- History saves the connection type only, never the Wi-Fi name - owner's answer, 12 December 2026.
- Flush DNS waits for M11; no scheduled speed tests until tray mode (M12); Ookla is out.
- librespeed-cli is pinned to 1.0.15 with SHA-256 checks; installs only after the owner clicks.
- The repo is public (so Actions are free); history was rewritten to remove personal data. Never reintroduce any.

## Tried and didn't work
- `rm -rf` and force pushes are blocked by the owner's rules; the owner ran the force push.
- Naming a widget attribute `metric` shadowed QWidget.metric() and crashed painting.
- Closures connected to job signals fired after the page was deleted in tests; use bound methods + `self.sender()`.

## Not checked / risks
- Mac: nothing from M2 or M3 has run on a Mac (Mac download, `darwin_arm64.tar.gz`, running librespeed-cli there, ICMP,
  `route`, `networksetup`). An Intel Mac would get the Apple Silicon file and fail.
- Spanish and the look were checked in off-screen screenshots only; the real window was not clicked through by hand.
- Risk 2 was measured only at about 700 Mbps. Wi-Fi signal without admin (risk 3) is untested on both OSes.
- GitHub may still serve the OLD commits by hash for a while; the owner may ask GitHub Support for a garbage collection.

## Owner must do (if anything)
- Make the repo public (the owner's choice, to get free Actions), then re-run the workflow.
- Delete the scratch backups `backup-before-rewrite.git`, `rewrite.git`, `verify.git` in the old session's scratchpad
  (they contain the removed email/username; `rm -rf` is blocked for Claude).
- Pull on the MacBook (Terminal): `cd ~/Documents/Claude\ Code\ Projects/network-and-system-toolbox && git fetch --force --tags --prune && git checkout -B main origin/main`
  (the history was rewritten, so a plain `git pull` will not work there; a fresh `git clone` is the other option).
