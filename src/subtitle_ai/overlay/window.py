from __future__ import annotations

import sys

from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout, QApplication

from subtitle_ai.platform.macos_spaces import (
    configure_spaces,
    show_without_activating,
    set_click_through,
)


class SubtitleOverlay(QWidget):
    """Independent, movable, non-activating subtitle panel."""

    def __init__(self, settings):
        flags = (
            Qt.FramelessWindowHint
            | Qt.Tool
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus
        )
        super().__init__(None, flags)

        self.s = settings
        self._drag_offset = None
        self._user_positioned = False
        self._started = False

        self.setAttribute(Qt.WA_TranslucentBackground, True)
        # Qt.Tool windows are hidden by macOS when the owning application
        # becomes inactive unless this attribute is enabled. That is exactly
        # what happens when the user swipes from the Subtitle AI Space to the
        # Brave/video Space. Keep the overlay visible while the controller app
        # is inactive; do not activate or move the controller window.
        if sys.platform == "darwin":
            self.setAttribute(Qt.WA_MacAlwaysShowToolWindow, True)
        # The overlay is a standalone top-level window. On macOS the native
        # NSWindow is configured by configure_spaces() after it is shown.
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)

        self.label = QLabel()
        self.label.setWordWrap(True)
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setTextInteractionFlags(Qt.NoTextInteraction)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 10, 18, 10)
        layout.addWidget(self.label)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.clear)

        self._apply_style()
        self.hide()

    def _apply_style(self):
        opacity = max(0, min(255, int(self.s.background_opacity / 100 * 255)))
        self.setStyleSheet(
            f"QWidget{{background:rgba(0,0,0,{opacity});border-radius:14px;}}"
            f"QLabel{{color:white;font-size:{self.s.font_size}px;font-weight:500;}}"
        )
        self.setFixedWidth(self.s.overlay_width)
        self.setWindowFlag(Qt.WindowTransparentForInput, bool(self.s.click_through))
        set_click_through(self, bool(self.s.click_through))

    def set_settings(self, settings):
        self.s = settings
        self._apply_style()
        if self.isVisible():
            configure_spaces(self, self.s.desktop_mode)

    @Slot()
    def show_panel(self):
        self._started = True
        self._apply_style()

        # Do not move a panel the user has manually positioned.
        if not self._user_positioned:
            self.label.clear()
            self.adjustSize()
            self._position_if_needed()

        self.show()
        configure_spaces(self, self.s.desktop_mode)
        show_without_activating(self)

    @Slot(str)
    def show_subtitle(self, text):
        text = str(text).strip()
        if not text:
            return

        self._started = True
        self.label.setText(text)
        self._apply_style()
        self.adjustSize()
        self._position_if_needed()
        self.show()
        configure_spaces(self, self.s.desktop_mode)
        show_without_activating(self)
        self._timer.start(max(800, int(self.s.reading_ms)))

    @Slot()
    def show_preview(self):
        self.show_panel()
        self.label.setText("Subtitle AI preview — live subtitles appear here")
        self.adjustSize()
        self._position_if_needed(force=True)
        show_without_activating(self)
        self._timer.start(2000)

    def _position_if_needed(self, force=False):
        if self._user_positioned and not force:
            return

        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        if screen is None:
            return

        geometry = screen.availableGeometry()
        margin = 40
        w, h = self.width(), self.height()

        x = geometry.x() + (geometry.width() - w) // 2
        y = geometry.y() + geometry.height() - h - margin

        pos = self.s.overlay_position
        if pos.endswith("left"):
            x = geometry.x() + margin
        elif pos.endswith("right"):
            x = geometry.x() + geometry.width() - w - margin

        if pos.startswith("top"):
            y = geometry.y() + margin
        elif pos.startswith("middle"):
            y = geometry.y() + (geometry.height() - h) // 2

        self.move(x, y)

    def mousePressEvent(self, event):
        if not self.s.click_through and event.button() == Qt.LeftButton:
            self._drag_offset = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
            event.accept()
            return
        event.ignore()

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and not self.s.click_through:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            self._user_positioned = True
            event.accept()
            return
        event.ignore()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_offset = None
            event.accept()
            return
        event.ignore()

    @Slot()
    def clear(self):
        self._timer.stop()
        if self._started:
            self.label.clear()
            show_without_activating(self)

    @Slot()
    def stop_panel(self):
        self._timer.stop()
        self._started = False
        self.hide()
