"""macOS: show or hide this app's Dock icon (M12 tray mode). A tray app on a Mac lives in the menu bar only while its
window is closed: no Dock icon, no menu bar of its own ("accessory" activation policy); when the window opens again the
Dock icon returns ("regular"). Done through the Objective-C runtime with ctypes (no extra library). Any failure just
means the Dock icon stays as it is. Cannot be tested away from a Mac: docs/MAC-CHECKLIST.md lists the steps."""
from __future__ import annotations

import ctypes
import ctypes.util

POLICY_REGULAR, POLICY_ACCESSORY = 0, 1


def load_runtime():
    """The Objective-C runtime library (None when it cannot be loaded)."""
    path = ctypes.util.find_library('objc')
    return ctypes.cdll.LoadLibrary(path) if path else None


def set_dock_icon(visible: bool, runtime=None) -> bool:
    """True when macOS accepted the change. ``runtime`` is a fake in tests."""
    try:
        objc = runtime or load_runtime()
        if objc is None:
            return False
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]
        address = ctypes.cast(objc.objc_msgSend, ctypes.c_void_p).value
        shared = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(address)
        change = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long)(address)
        app = shared(objc.objc_getClass(b'NSApplication'), objc.sel_registerName(b'sharedApplication'))
        return bool(change(app, objc.sel_registerName(b'setActivationPolicy:'),
                           POLICY_REGULAR if visible else POLICY_ACCESSORY))
    except (OSError, AttributeError, ValueError, TypeError, ctypes.ArgumentError):
        return False
