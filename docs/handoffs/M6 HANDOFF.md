# Handoff - Health Multitool - 12 December 2026 (start of milestone 6)

## Feed this to
Model: Claude Sonnet 5.5 (Codex: GPT-6.2 Sol)   Effort: high
Why: PROJECT-PLAN.md rates M6 "Sonnet · high": three new tools that follow patterns already in the code. If the
connections tool turns into an admin-rights puzzle, finish the other two first and tell the owner.
How: open a NEW session in the project folder and paste the prompt below.
Mac: `~/Misc/Claude Code Projects/network-and-system-toolbox` (verify). Windows: usually
`%USERPROFILE%\Documents\Claude Code Projects\network-and-system-toolbox` (verify).

## Prompt (copy everything in the box)

```text
Build milestone 6 (planned v.0.6.0) of Health Multitool, a Python/PySide6 network and computer-health desktop app for
Windows and Apple Silicon Mac: three new tools, Traceroute, Public IP and leak check, and Connections. M1-M5 are done
(current version v.0.5.0, published as a GitHub release). The owner authorizes the whole of M6 development, but not
publishing a release.

Read first: CLAUDE.md, ARCHITECTURE.md (sections 3-5: files, ground rules, flows), docs/handoffs/M6 HANDOFF.md, then
PROJECT-PLAN.md sections 4, 9 (risk 4) and 10 only. Copy the shape of features/dns/ (feature.py, logic.py, ui.py,
texts.py + texts_es_mx.py, tests/) and the OS layer in core/platform/ (common.py, windows.py, mac.py, process.py).

Steps, one tool at a time, tests green after each:
1. Traceroute (features/traceroute, ORDER 50): path to a site the owner types, plain "where it slows down" verdict
   (which hop the delay jumps at, whether it is the home network or beyond the router). Windows `tracert` and Mac
   `traceroute` print words that change with the Windows language, so prefer building it the way ping already is:
   one probe per TTL through the platform layer (Windows IcmpSendEcho with a TTL; Mac unprivileged ICMP socket).
   Hops that don't answer are normal, never an error. Cancel must work. Reverse names are optional.
2. Public IP and leak check (features/public_ip, ORDER 60): public IP, whether a VPN looks on (platform layer: the
   default route / interface), and whether DNS queries leave through the VPN. BEFORE writing this one, ask the owner
   which outside service to use and say exactly what it would see. It is a new outbound connection: add it to the list
   in ARCHITECTURE.md rule 8. Runs only when a button is clicked. Never saved to history.
3. Connections (features/connections, ORDER 70): which programs use which ports or connections. psutil usually refuses
   this without admin on a Mac (and for other users' programs on Windows). Test what each OS really gives a normal
   user (risk 4 in the plan), show what is visible with a "Limited" badge and a plain reason
   (`Unavailable(reason)`), never ask for admin. Read-only.
4. Finish: every text in English and Spanish (Mexico); tests for new logic with saved/fake OS answers (look at how
   tests/test_network_platform.py does it); version to v.0.6.0 in core/__init__.py; CHANGELOG entry (plain words);
   update ARCHITECTURE.md, README.md and the milestone table in PROJECT-PLAN.md in the same commit; run
   `.venv/bin/python -m pytest -q` (Windows: `.venv\Scripts\python -m pytest -q`); open each new page in the app.
5. Git: new branch, commit messages start `v.0.6.0: `, merge into main only if all tests pass, push, then tag
   `v.0.6.0` (annotated) and push the tag. The tag starts the package builds; check that run. Do NOT publish a GitHub
   release without the owner's explicit OK.

Decisions already made (don't ask again): read-only tools, the app never runs as admin; OS-specific code only in
core/platform/; features never import each other (a rule two tools need goes in core/checks/); logic has no Qt and
slow work runs as a Job; no telemetry; Flush DNS and any fix wait for M11. The repo is public: never put the owner's
email, username, home paths or real IP/network details in files, tests, samples or commit messages (use documentation
addresses such as 203.0.113.x and 192.0.2.x). Commits use the noreply email already set in this clone's git config.

Traps: Windows prints tool output in the Windows language (that is why ping uses system calls); history saves only the
connection type, never a Wi-Fi name; tests must not touch the real network or the owner's data folder (conftest.py
already redirects it).

Follow the owner's global rules: first line of your first reply `Effort: <level> (...) · Model: <name> fits`, ask
only when genuinely unclear, finish with a short plain-language summary: what changed, what to try, what is not
done or not checked (say which parts were not tried on a Mac or on Windows).
```

## Status at a glance
v.0.5.0 · branch `main` · last code commit before this handoff: `d1935e4` (Mac launcher app) · Tests (Mac, Python
3.14.6): 548 passed, 3 skipped · Uncommitted: nothing except this file · Release v.0.5.0 is on GitHub.

## Done this session
- Ran the packaged Mac app from the release: opens, works, no permission prompts. README updated (first real Mac check).
- Fixed the Mac source run: certificate step added to README (`Install Certificates.command`, python.org Python).
- `Start Health Multitool.command` replaced by `Start Health Multitool.app` (no Terminal window); docs updated.
- This Mac's clone now uses the GitHub noreply email (GitHub refused pushes with the personal one).
- Privacy scan of files and history: nothing personal found.

## Left to do (in order)
1. M5 is not yet marked shipped in PROJECT-PLAN.md (the "Shipped in" cell for M5 is empty). Needs the owner's two last
   Mac checks (below), then fill it with v.0.5.0 and update the M5 status line at the top of ARCHITECTURE.md.
2. M6 steps 1-5 from the prompt.
3. A live self-update test is only possible once a newer release exists: that will be v.0.6.0.

## Decisions (don't revisit unless the owner asks)
- The Mac source launcher is an app, not a `.command` file - the owner wanted no Terminal window.
- No version bump for the launcher or README changes - they are not app code.
- Public IP / leak service: not chosen yet; the owner decides (step 2).

## Tried and didn't work
- GitHub rejected a push because the commit used the owner's personal email; fixed by setting the noreply email.
- python.org Python on a Mac has no certificate list until `Install Certificates.command` runs; the source run's
  speed-test install failed with "certificate verify failed" (packaged app is unaffected). Optional code fix
  (bundle certifi when running from source, clearer message) was left out as not worth a version.

## Not checked / risks
- Not yet checked in the installed Mac app: Settings → Advanced → Run tests, and the Spanish language switch.
- The "not set up yet" dialog of the new Mac launcher was never triggered; a downloaded source zip may need
  right-click → Open the first time.
- Whether psutil can list connections without admin on either OS is untested (expected: limited on Mac).
- Traceroute probes with a TTL on Windows (IcmpSendEcho) and Mac (ICMP socket) are untested ideas, not facts.

## Owner must do (if anything)
- In the installed Mac app: Settings → Advanced → Run tests (should pass), then switch to Español (México) and
  check the app restarts in Spanish. Tell the next session the result.
- Answer the question about the public IP / leak service when asked in step 2.
