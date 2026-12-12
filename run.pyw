"""Double-click (or use the desktop shortcut) to start Health Multitool without a console window.
Also works as ``python run.pyw``."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

if getattr(sys, 'frozen', False):
    from core.platform.bundle import trust_roots
    trust_roots()

if getattr(sys, 'frozen', False) and sys.argv[1:2] == ['--package-check']:
    from app.package_check import main
else:
    from app.main import main

sys.exit(main())
