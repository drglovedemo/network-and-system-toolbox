# Handoff - Health Multitool - 12 December 2026

## Feed this to
Model: Astra 6.3 (owner-confirmed picker name)   Effort: xhigh
Why: full M5 connects two-platform packaging, installation and safe app replacement while preserving data.
How: start a NEW Codex session in this project with workspace-write enabled and paste the prompt below.
Windows folder: `%USERPROFILE%\Documents\Claude Code Projects\network-and-system-toolbox`.
Mac folder: `~/Documents/Claude Code Projects/network-and-system-toolbox` (verify where the clone actually lives).

## Prompt (copy everything in the box)
```text
Complete milestone 5 (planned v.0.5.0) of Health Multitool, a Python/PySide6 network and computer-health desktop app for Windows and Apple Silicon Mac. M1-M4 are implemented; current version is v.0.4.0. The owner authorizes development of the WHOLE milestone: packaged apps, install/launch, packaged tests, GitHub-release self-update and release preparation. Use Astra 6.3 at xhigh effort.

Read first: AGENTS.md if present, otherwise CLAUDE.md; ARCHITECTURE.md; docs/handoffs/M5 HANDOFF.md. Then PROJECT-PLAN.md sections 5, 9 risk 10, and 10 M5. Inspect existing launchers, run.pyw, app/main.py, app/registry.py, core/paths.py, core/platform/, app/selftest.py, settings/setup, language modules and .github/workflows/tests.yml as needed. The older M4 handoff describes preparing M4; do not redo it. Invoke the design skill before visible UI changes. Check current official packaging documentation before choosing Python/build dependencies.

The owner reports ChatGPT uses their allowance about 10x faster than Claude; a larger model may last one message. Work autonomously with focused reads and concise output. No subagents. Give a short plain-language plan, then implement. Complete what the environment supports; leave an exact continuation if blocked or out of context, and never claim unperformed checks passed.

1. Inspect git state and existing work, start a codex/ branch, and preserve M1-M4 behavior. Earlier branch creation failed because the sandbox made .git read-only. The owner explicitly changed the app to Full access and authorized a retry; codex/m5-handoff was then created successfully. This handoff is documentation only; create a separate development branch for M5. Respect the owner's written safety rules regardless of the app permission mode.
2. Implement repeatable PyInstaller builds for Windows and Apple Silicon macOS, with project-local dependencies/output and appropriate GitHub Actions builds. Verify Python compatibility: the local .venv is reported as Python 3.15, while tests CI specifies 3.12. Bundle dynamically discovered tools, both languages, QtCharts and needed icons/resources. Keep source launchers usable. Windows target: %LOCALAPPDATA%\Programs\Health Multitool; Mac target: /Applications/Health Multitool.app. Add appropriate Mac identity/permission declarations. An unsigned app's permission prompts and Gatekeeper behavior require real Mac checks; do not promise they work from metadata alone.
3. Provide a simple install/launch flow for each OS without running the whole app as admin or installing global development programs. Keep app files separate from existing settings, history and helper programs. Never overwrite or move more than a handful of existing files without the owner's required review/OK; stage artifacts and test with new isolated folders instead. Packaging permission is not blanket authorization to modify personal files or system settings.
4. Make Settings -> Advanced -> Run tests useful in packaged copies with plain-language results. It is currently deliberately disabled by app/selftest.py when frozen. Choose a small appropriate packaged diagnostic/test mechanism; do not treat a frozen executable as a Python interpreter or call it with '-m pytest'. Keep the existing source test runner working and clearly describe what packaged diagnostics cover.
5. Implement self-update from this repo's GitHub Releases: github.com/drglovedemo/network-and-system-toolbox. Use its v.X.Y.Z tag style, select the correct OS/architecture, show available updates and progress/errors in English and Spanish, and keep network/file work off the UI thread. Validate version/asset/download integrity, reject unsafe archive paths and unsupported packages, stage before replacement, wait for app exit where necessary, and handle interruption/failure with recovery. Preserve all settings/history/helper programs. Follow existing install/platform/path abstractions. Do not add telemetry or automatic destructive replacement. Validate replacement/recovery in isolated test folders, not over the owner's installed app.
6. The approved reference is Audio Multitool (github.com/drglovedemo/audio-multitool); adapt its approach if useful, especially its different tag style V8.4.2. Do not access a separate personal checkout without authorization or copy secrets/settings. Prefer current project code and built-ins; add only needed project-local build dependencies.
7. Add meaningful automated tests for version/asset selection, integrity/archive checks, failed/cancelled updates and data preservation, plus packaging-specific behavior. Run the full existing suite with .venv\Scripts\python -m pytest -q (or the actual project-local interpreter), real Windows build and isolated smoke tests. Use HEALTH_MULTITOOL_DATA pointing at a NEW temporary folder. Verify startup, feature discovery, QtCharts, EN/ES-MX, packaged diagnostics and clean exit as tools permit. Do not trigger real speed tests/downloads unnecessarily. Mac builds run on macOS; record remote CI results if available and explicitly separate those from actual MacBook installation/permission testing.
8. Update ARCHITECTURE.md, plain-language Windows/Mac README instructions, CHANGELOG.md, app version and relevant tests for v.0.5.0. Mark M5 shipped only when supported by actual completion evidence; otherwise document pending checks. Follow the owner's branch/commit/push/merge rules, never merge failing checks, and tag the merged version with annotated v.0.5.0, pushing it without moving existing tags. Prepare release assets/checksums and repeatable release instructions/workflow. Check whether GitHub Releases already exist before calling this the first one; it is intended as the first packaged downloadable release. Do not publish a GitHub Release until required checks pass and publication authorization is clear; prepare a concrete reviewable draft if publication needs approval.

Decisions: read-only diagnostics; no system/network fixes until M11, no M6+ tools or tray until M12. No admin/global installs/system-setting changes. Every data path through core/paths.py and OS-specific code through core/platform/. Features never import each other. English and Spanish (Mexico). No saved network names, secrets, personal home paths or real network details in this public repo. Preserve user data. 1.0.0 only when the owner says stable. Existing app data locations are documented in ARCHITECTURE section 6.

Traps: dynamic feature/language imports may be missed by PyInstaller; sys._MEIPASS and sys.frozen are already used in core/paths.py. QWidget method names must not be shadowed by attributes; job signals should connect to bound page methods. Normal app starts can write real data unless HEALTH_MULTITOOL_DATA is overridden. Never bypass refused commands, permanently delete files or rewrite Git history. Invoke relevant skills per owner rules. Finish with what changed, exact steps to try, actual test/build results and remaining Mac/manual checks; leave a numbered M5 handoff if needed.
```

## Status at a glance
- v.0.4.0 / main / fd3b44f `v.0.4.0: Add the slow-internet wizard` at start of this handoff.
- Working tree initially clean; no unmerged local branches or commits ahead of origin/main.
- Local tags v.0.1.0, v.0.2.0, v.0.2.1, v.0.3.0, v.0.4.0 exist; remote freshness not checked.
- Tests/build not run this session (handoff only). ARCHITECTURE.md documents 481 tests; this is not a fresh pass result.
- Tests workflow exists for Windows/macOS, Python 3.12; remote CI status not checked.
- Only this handoff added on codex/m5-handoff for commit/push/merge; no app changes.
- Git writes now work after the owner explicitly selected Full access in the app.
- No app code, settings, installed programs or user data changed.

## Done this session
- Read roadmap/current architecture and explained M5: packaging, install/launch, self-update, preserve data.
- Owner explicitly authorized continuing M5; then requested a handoff before development.
- Initially proposed bounded Sol/High work; owner then explicitly chose Astra 6.3 for ALL of M5. Recommend xhigh.
- Confirmed packaged Run tests is currently unavailable; no PyInstaller spec/build/update files found by targeted search.

## Left to do (in order)
1. Full M5 implementation per prompt above; start with repeatable builds and isolated smoke tests.
2. Packaged diagnostics/Run tests and Windows installation/launcher.
3. macOS build/installation and actual Apple Silicon permission tests.
4. Self-update with version checks, verified downloads, safe replacement/recovery and data preservation.
5. End-to-end checks, release assets/instructions and M5 completion/version/tag per project rules.

## Decisions (don't revisit unless the owner asks)
- PyInstaller is the approved packaging direction; reuse the Audio Multitool approach where suitable.
- Data stays at existing core.paths locations, separate from replaceable app files.
- M5 is intended as the first packaged downloadable release, not a declaration of 1.0 stability.
- Project rules override the handoff skill's root-file advice: handoffs live in docs/handoffs and are committed.

## Tried and didn't work
- No app development/build attempts. PowerShell printed an InitializeDefaultDrives warning; reads succeeded.
- git switch -c codex/m5-handoff failed: cannot lock ref, unable to create directory under .git/refs/heads.
- Initially stopped Git mutations. Owner requested a retry, which failed again under the sandbox.
- Owner then explicitly selected Full access and requested another retry; branch creation succeeded.
- This resolved the Git permissions block. No source tests/builds were run for this documentation-only handoff.

## Not checked / risks
- PyInstaller/Python 3.15 compatibility, real frozen feature loading, packaged tests and update behavior.
- Mac build, Gatekeeper/signing, actual Local Network/Location prompt behavior; do not promise unsigned prompts will work.
- GitHub Releases, current remote tags/CI and available Actions minutes. No remote queries made in this session.
- Older M4 HANDOFF describes preparing M4 from v.0.3.0; current code is already v.0.4.0. Do not redo M4.

## Owner must do (if anything)
- Start a fresh project chat with Astra 6.3, xhigh effort, and paste the prompt above.
