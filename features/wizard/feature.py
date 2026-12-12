"""Slow-internet wizard: one button, "Why is my internet slow?". It checks the connection, your router, the internet
beyond it, DNS and the speed (against your own earlier tests), in that order, stops at the first clear cause and says
in plain words what is wrong and what to do. It changes nothing.
"""
ID = 'wizard'
ORDER = 15


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import WizardPage
    return WizardPage(ctx)
