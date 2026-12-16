"""M11 safe fixes, shared by the tools that offer them (DNS page, slow-internet wizard). docs/FIXES.md explains the
safety design.

- ``engine.py``: look → plan → (confirmation) → apply with read-back and automatic rollback; no Qt.
- ``journal.py``: the undo journal (``core.paths.fixes_journal``); no Qt.
- ``words.py``: the preview, notes, outcome and list in plain words; no Qt.
- ``ui.py``: FixDialog (confirm, Cancel is the default), FixesPanel (buttons + Recent fixes with Undo), fix_button.
- OS commands live only in ``core/platform/netconfig*.py``.
"""
