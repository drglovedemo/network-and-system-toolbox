# Health Multitool

- Read ARCHITECTURE.md first; read docs/ only when relevant. Read PROJECT-PLAN.md only when planning features.
- Start: desktop shortcut (Windows) or `Start Health Multitool.command` (Mac); from a terminal: `.venv` python `run.pyw`.
- Tests: `python -m pytest -q` (or Settings → Advanced → Run tests).
- OS-specific code goes only in `core/platform/`. Tools never run OS commands themselves.
- The app never runs as admin and never changes system or network settings outside the confirmed, undoable fixes.
- Every data path comes from `core/paths.py` (keeps the app packaging-ready).
- Every user-facing text needs English and Spanish (Mexico).
