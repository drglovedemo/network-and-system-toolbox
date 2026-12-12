# Handoff - Health Multitool (network-and-system-toolbox) - 12 December 2026

## Feed this to
Model: Claude Opus   Effort: high
Why: M1 builds many connected parts at once (shell, jobs, platform layer, setup window, two languages, Run tests,
Overview), but most of it copies Audio Multitool's proven shell, so high is enough. Go to xhigh only if it stalls.
How: open a NEW session in the project folder and paste the prompt below. Windows:
`C:\Users\user\Documents\Claude Code Projects\network-and-system-toolbox` · Mac:
`~/Documents/Claude Code Projects/network-and-system-toolbox`. Best on Windows (the NVIDIA GPU part of the Overview
can only be checked there).

## Prompt (copy everything in the box)
```
You are building milestone M1 (first version, v.0.1.0) of Health Multitool: a Python + PySide6 desktop app for
Windows and Mac that answers "Why is my internet slow?" and "Is my computer healthy?" in plain language.
This session's one task: build M1 = the app shell + the Overview tool.

Read first: CLAUDE.md, ARCHITECTURE.md, docs/handoffs/M1 HANDOFF.md. Read PROJECT-PLAN.md sections 4, 5, 7, 8 and 10 (M1 row).
Reference app (copy its patterns, don't import from it): the audio-multitool folder next to this project
(../audio-multitool) - read its ARCHITECTURE.md sections 9 (jobs), 11 (look), 12 (tests), 15 (Windows/macOS) and only the files you need
(core/jobs.py, core/theme.py, app/selftest.py, app/setup/, the language files; docs/translation.md for the EN/ES approach).

Load the `new-project` skill and follow its sections 4 (desktop app), 5, 6, 7.2-7.3 and 8. Already done, skip: folder,
git, .gitignore/.gitattributes, the private GitHub repo (origin is set), PROJECT-PLAN.md, the ARCHITECTURE.md outline
with the palette, CLAUDE.md. Load the `design` skill before building any screen; the palette and direction are already
chosen in ARCHITECTURE.md section 7 (don't redo the research).

Build, on a new branch v0.1.0-setup:
1. Shell: window with sidebar, tool registry (features/<name>/ folders; a broken tool shows an error page), background
   jobs, settings (JSON in the user data folder), Settings page with language (English / Spanish Mexico) and
   Advanced -> Run tests (pytest in a background subprocess, plain-language result), version v.0.1.0 in the title.
2. core/paths.py: every data path (settings, history.db, programs/) from the user data folder, so the app is
   packaging-ready (packaging itself is M5, not now).
3. core/platform/: the ONLY place with OS-specific code (windows.py, mac.py, shared interface). Tools never run OS
   commands themselves.
4. core/verdict.py: status scale good / warning / critical / limited, always colour + symbol + word.
5. Setup window: first-run language step + the helper-program check framework (no installs needed in M1; nvidia-smi
   comes with the NVIDIA driver, just detect it).
6. Overview tool: live CPU, RAM, GPU (nvidia-smi on Windows; on Mac try ioreg without admin, else "not available on
   this Mac"), disks (space), network (current up/down); one-line verdict at the top left; a "Limited" badge with a
   plain reason for anything that needs admin. Sampling runs off the GUI thread; the window never freezes.
7. Tests: core, jobs, platform layer with fake OS answers, verdict rules, every text has a Spanish version, Overview
   logic. Launchers: make_shortcut.py (Windows) and "Start Health Multitool.command" (Mac, executable).
8. Docs: finish ARCHITECTURE.md (real files, remove "planned" marks), full README (install/start on Windows and Mac),
   CHANGELOG entry v.0.1.0, mark M1 "Shipped in: v.0.1.0" in PROJECT-PLAN.md.
Done means: all tests pass, the app starts from the Windows shortcut, the Overview updates live, Spanish works,
Run tests works. Then commit "v.0.1.0: ...", push, merge into main, push (owner's git rules), then tag main as
v.0.1.0 and push the tag (rule in CLAUDE.md).

Decisions already made (don't ask again): name Health Multitool (folder/repo keep network-and-system-toolbox); read-only
by default, safe fixes only in M11; no tray until M12; one app, network tools first; app never runs as admin; no
made-up health score; Qt's built-in charts first, pyqtgraph only if live charts stutter; history in SQLite.
Don't build anything beyond M1 (no speed test, latency, DNS, wizard, packaging yet).

Follow the owner's global rules: Effort/Model first line, safety rules, git flow, plain-language errors. Ask only if
genuinely unclear. Finish with a short summary: what changed, what to try, what is not done or not checked (Mac
can't be run from the Windows PC: say so).
```

## Status at a glance
No version yet (M1 = v.0.1.0) / branch main / last commit 44c03cc "v.0.1.0 setup: project plan, architecture outline,
docs (no app code yet)" · Tests: none exist yet (not run) · Uncommitted: no (handoffs are kept in docs/handoffs/ and committed)

## Done this session
- Planned the app with the project-planner skill; owner approved it (PROJECT-PLAN.md).
- Added the packaged app as milestone M5 (owner asked) and made "packaging-ready from M1" a rule.
- Chose the look: cool graphite + muted steel-blue accent, separate status colours (ARCHITECTURE.md section 7);
  added status-dashboard research to ~/.claude/design-notes.md.
- Wrote ARCHITECTURE.md outline, CLAUDE.md, CHANGELOG.md, README.md; pushed to the existing private repo, merged to main.

## Left to do (in order)
1. M1: app shell + Overview (the prompt above).
2. M2-M12 as listed in PROJECT-PLAN.md section 10, each started only when the owner says so.

## Decisions (don't revisit unless the owner asks)
- Read-only + safe fixes (M11) - owner chose; fixes are confirmed, explained, undoable.
- Window-only until tray mode (M12) - owner chose; less start-up and battery work.
- One app, network first - owner chose; one shell costs less than splitting later.
- Name Health Multitool - owner chose; quick search found no clash.
- Packaged app as M5, before Wi-Fi/home devices - Mac permissions only attach properly to a real .app.
- Copy Audio Multitool's shell, don't share code - the two apps can never break each other.

## Tried and didn't work
- Nothing yet (no code written).

## Not checked / risks
- All 10 risks in PROJECT-PLAN.md section 9 are untested; M1 touches risk 7 (Mac GPU without admin) and risk 9
  (live charts stutter).
- Mac can only be checked on the MacBook.
- Effort note: the owner's global rule says xhigh for 3+ connected parts; high is recommended because the shell is copied.

## Owner must do (if anything)
- Nothing before M1. Install Python 3.12+ if it isn't installed (the next session will check).
