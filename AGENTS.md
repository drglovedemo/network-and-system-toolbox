# Health Multitool: notes for AI sessions

The owner's general rules apply (`~/.claude/CLAUDE.md` for Claude, `~/.codex/AGENTS.md` for Codex); this file only adds
project specifics. This is the **single** project rules file: Codex reads it directly and `CLAUDE.md` imports it, so edit
rules here only.

- Read ARCHITECTURE.md first; read docs/ only when relevant. Read PROJECT-PLAN.md only when planning features.
- Start: desktop shortcut (Windows) or `Start Health Multitool.app` (Mac); from a terminal: `.venv` python `run.pyw`.
- Tests: `python -m pytest -q` (or Settings → Advanced → Run tests).
- OS-specific code goes only in `core/platform/`. Tools never run OS commands themselves.
- The app never runs as admin and never changes system or network settings outside the confirmed, undoable fixes.
- Every data path comes from `core/paths.py` (keeps the app packaging-ready).
- Every user-facing text needs English and Spanish (Mexico).
- Handoffs (owner's rule for this project): write them to `docs/handoffs/M<n> HANDOFF.md` (e.g. `M2 HANDOFF.md`), never a
  root HANDOFF.md. They stay on this computer only: `docs/handoffs/` is git-ignored, never commit or push them. A second handoff in the same milestone adds a number (`M2 HANDOFF 2.md`); one
  between milestones uses the version (`v.0.2.1 HANDOFF.md`). Never overwrite an older handoff. Write paths relative to
  the project folder; when a full path is needed, give both the Windows and the Mac path.
- Every version gets a git tag (owner's rule): after merging a version into main, tag that commit `v.X.Y.Z` (same as
  the CHANGELOG, e.g. `git tag -a v.0.1.0 -m "v.0.1.0"`) and push it (`git push origin v.0.1.0`). Never move or
  delete a pushed tag.
- Privacy (the repo is public): never write the owner's email, Windows username, full home paths (`C:\Users\<name>\...`,
  `/Users/<name>/...`), tokens or real network details into tracked files or commit messages. Use `%USERPROFILE%` / `~`.
  Commits use the GitHub noreply address set in this repo's git config.
