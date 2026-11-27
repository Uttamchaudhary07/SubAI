from __future__ import annotations

import logging
import sys


log = logging.getLogger(__name__)


def _native_nswindow(widget):
    """Return the AppKit NSWindow backing a Qt widget."""
    if sys.platform != "darwin" or widget is None:
        return None
    try:
        import objc
        wid = int(widget.winId())
        if not wid:
            return None
        # On macOS, Qt widget.winId() returns a pointer to the native QNSView.
        view = objc.objc_object(c_void_p=wid)
        if hasattr(view, "window"):
            win = view.window()
            if win is not None:
                return win
    except Exception:
        pass

    try:
        import objc
        from AppKit import NSApp
        wid = int(widget.winId())
        for window in NSApp.windows():
            cv = window.contentView()
            if cv is not None and int(objc.pyobjc_id(cv)) == wid:
                return window
    except Exception:
        pass
    return None


def configure_spaces(widget, mode="all"):
    """Configure the subtitle window for macOS Spaces without activating the app.

    This deliberately uses only public AppKit window-collection behavior:
    - all mode: the overlay joins every Space, so a video in another Space can
      be subtitled without moving the controller application;
    - current mode: the overlay remains on its current Space, while still being
      available over a full-screen window on that Space.

    The overlay is a Qt top-level window, so the AppKit configuration is applied
    directly to the native NSWindow created by Qt.
    """
    if sys.platform != "darwin":
        return False

    try:
        from AppKit import (
            NSWindowCollectionBehaviorCanJoinAllSpaces,
            NSWindowCollectionBehaviorDefault,
            NSWindowCollectionBehaviorFullScreenAuxiliary,
            NSWindowCollectionBehaviorIgnoresCycle,
            NSWindowStyleMaskNonactivatingPanel,
            NSFloatingWindowLevel,
        )

        nswindow = _native_nswindow(widget)
        if nswindow is None:
            return False

        # Convert the Qt tool window into a non-activating AppKit panel while
        # preserving the existing Qt visual/window behavior.
        style = nswindow.styleMask()
        nswindow.setStyleMask_(style | NSWindowStyleMaskNonactivatingPanel)

        # Keep the subtitle above normal application windows but do not use a
        # screen-wide status/menu level that could interfere with system UI.
        nswindow.setLevel_(NSFloatingWindowLevel)
        nswindow.setHidesOnDeactivate_(False)
        nswindow.setReleasedWhenClosed_(False)
        nswindow.setCanHide_(False)
        nswindow.setWorksWhenModal_(True)

        behavior = (
            NSWindowCollectionBehaviorFullScreenAuxiliary
            | NSWindowCollectionBehaviorIgnoresCycle
        )

        if mode == "all":
            behavior |= NSWindowCollectionBehaviorCanJoinAllSpaces
        else:
            # Explicitly clear the all-Spaces behavior when the user switches
            # back to Current desktop / Space.
            behavior |= NSWindowCollectionBehaviorDefault

        nswindow.setCollectionBehavior_(behavior)

        log.info(
            "[Overlay] Configured macOS Spaces mode=%s level=floating "
            "fullscreen_auxiliary=enabled nonactivating=enabled",
            "all-spaces" if mode == "all" else "current-space",
        )
        return True
    except Exception:
        log.exception("[Overlay] Failed to configure macOS Spaces behavior")
        return False


def show_without_activating(widget):
    """Show/order the overlay without changing the active application."""
    if sys.platform != "darwin":
        widget.show()
        return

    try:
        nswindow = _native_nswindow(widget)
        if nswindow is not None:
            # Apple documents orderFrontRegardless() as bringing a window to
            # the front without changing the key/main window. This is critical
            # because subtitle updates must never steal focus from the video.
            nswindow.orderFrontRegardless()
            return
    except Exception:
        log.exception("[Overlay] Failed to order overlay without activation")

    widget.show()


def set_click_through(widget, enabled: bool):
    """Make the overlay transparent to mouse events on macOS."""
    if sys.platform != "darwin":
        return

    try:
        nswindow = _native_nswindow(widget)
        if nswindow is not None:
            nswindow.setIgnoresMouseEvents_(bool(enabled))
            log.info(
                "[Overlay] Click-through %s",
                "enabled" if enabled else "disabled",
            )
    except Exception:
        log.exception("[Overlay] Failed to set click-through state")


def move_to_active_screen(widget):
    """Return the screen containing the pointer for existing positioning logic."""
    try:
        from PySide6.QtGui import QCursor
        from PySide6.QtWidgets import QApplication

        screen = (
            QApplication.screenAt(QCursor.pos())
            or QApplication.primaryScreen()
        )
        return screen.availableGeometry() if screen else None
    except Exception:
        return None
