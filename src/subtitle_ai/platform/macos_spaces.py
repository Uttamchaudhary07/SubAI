from __future__ import annotations

import sys


def _native_nswindow(widget):
    if sys.platform != "darwin":
        return None
    try:
        from AppKit import NSApp
        wid = int(widget.winId())
        for window in NSApp.windows():
            if int(window.windowNumber()) == wid:
                return window
    except Exception:
        return None
    return None


def configure_spaces(widget, mode="all"):
    """Configure a Qt window as a non-activating native macOS subtitle panel."""
    if sys.platform != "darwin":
        return False

    try:
        from AppKit import (
            NSWindowCollectionBehaviorCanJoinAllSpaces,
            NSWindowCollectionBehaviorFullScreenAuxiliary,
            NSWindowCollectionBehaviorIgnoresCycle,
            NSWindowStyleMaskNonactivatingPanel,
            NSFloatingWindowLevel,
        )

        nswindow = _native_nswindow(widget)
        if nswindow is None:
            return False

        style = nswindow.styleMask()
        nswindow.setStyleMask_(style | NSWindowStyleMaskNonactivatingPanel)
        nswindow.setLevel_(NSFloatingWindowLevel)
        nswindow.setHidesOnDeactivate_(False)
        nswindow.setReleasedWhenClosed_(False)
        nswindow.setCanHide_(False)
        nswindow.setWorksWhenModal_(True)

        if mode == "all":
            behavior = (
                NSWindowCollectionBehaviorCanJoinAllSpaces
                | NSWindowCollectionBehaviorFullScreenAuxiliary
                | NSWindowCollectionBehaviorIgnoresCycle
            )
        else:
            behavior = (
                NSWindowCollectionBehaviorFullScreenAuxiliary
                | NSWindowCollectionBehaviorIgnoresCycle
            )

        nswindow.setCollectionBehavior_(behavior)
        return True
    except Exception:
        return False


def show_without_activating(widget):
    """Bring only the panel forward without activating the application."""
    if sys.platform != "darwin":
        widget.show()
        return

    try:
        nswindow = _native_nswindow(widget)
        if nswindow is not None:
            nswindow.orderFrontRegardless()
            return
    except Exception:
        pass

    widget.show()


def set_click_through(widget, enabled: bool):
    if sys.platform != "darwin":
        return
    try:
        nswindow = _native_nswindow(widget)
        if nswindow is not None:
            nswindow.setIgnoresMouseEvents_(bool(enabled))
    except Exception:
        pass


def move_to_active_screen(widget):
    """Move an explicitly repositioned panel to the screen containing the cursor."""
    try:
        from PySide6.QtGui import QCursor
        from PySide6.QtWidgets import QApplication
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        return screen.availableGeometry()
    except Exception:
        return None
