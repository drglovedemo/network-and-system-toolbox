#!/bin/bash
# Double-click on a Mac to start Health Multitool (uses the project's own .venv).
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
    echo "Health Multitool is not set up yet. In Terminal, in this folder, run:"
    echo "  python3 -m venv .venv"
    echo "  .venv/bin/python -m pip install -r requirements.txt"
    read -r -p "Press Return to close this window."
    exit 1
fi
exec .venv/bin/python run.pyw
