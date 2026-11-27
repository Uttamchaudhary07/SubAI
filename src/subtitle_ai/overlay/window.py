from __future__ import annotations

import sys

from PySide6.QtCore import Qt, QTimer, QSize, QPropertyAnimation, QEasingCurve, Slot, QPoint
from PySide6.QtGui import QCursor, QPainter, QColor, QPainterPath
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout, QHBoxLayout, QApplication

from subtitle_ai.platform.macos_spaces import (
    configure_spaces,
    show_without_activating,
    set_click_through,
)

# Idle pill dimensions — matches iPhone Dynamic Island proportions
_ISLAND_W = 126
_ISLAND_H = 36
_ISLAND_RADIUS = 18
_ISLAND_INDICATOR_RADIUS = 5   # the small live-dot radius


class SubtitleOverlay(QWidget):
    """Independent, movable, non-activating subtitle panel.

    When no subtitle is active the window collapses to a small pill (Dynamic
    Island-style indicator).  When a subtitle arrives it expands smoothly to
    the configured overlay width.  Dragging is always available via left-click
    drag regardless of the collapse state.
    """

    def __init__(self, settings):
        flags = (
            Qt.FramelessWindowHint
            | Qt.Tool
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus
        )
        super().__init__(None, flags)
        self.setObjectName("SubtitleOverlay")

        self.s = settings
        self._drag_offset = None
        self._user_positioned = False
        self._started = False
        self._is_island = True   # True = idle pill / False = subtitle expanded

        # F-08: configure_spaces() iterates NSApp.windows() and sets
        # AppKit properties.  This only needs to happen once after the native
        # NSWindow has been created (i.e. after the first show()).  Subsequent
        # subtitle updates must NOT re-run it.
        self._spaces_configured = False

        # F-09: Track which settings affect visual appearance.  _apply_style()
        # triggers a full Qt stylesheet re-resolve and layout pass — expensive
        # at 2–4 subtitles/second.  Only call it when something actually changed.
        self._style_key = None
        self._last_rendered_text = ""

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

        # ── Island pill widget (always present as background) ────────────────
        self._island = QWidget(self)
        self._island.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        island_layout = QHBoxLayout(self._island)
        island_layout.setContentsMargins(12, 0, 14, 0)
        island_layout.setSpacing(8)

        self._dot = QWidget()
        self._dot.setFixedSize(_ISLAND_INDICATOR_RADIUS * 2, _ISLAND_INDICATOR_RADIUS * 2)
        self._dot.setStyleSheet(
            f"background:#34C759;border-radius:{_ISLAND_INDICATOR_RADIUS}px;"
        )

        self._island_label = QLabel("● Live")
        self._island_label.setStyleSheet(
            "color:rgba(255,255,255,0.55);font-size:11px;font-weight:600;"
            "background:transparent;"
        )

        island_layout.addWidget(self._dot, 0, Qt.AlignVCenter)
        island_layout.addStretch()
        island_layout.addWidget(self._island_label, 0, Qt.AlignVCenter)

        # ── Subtitle label ───────────────────────────────────────────────────
        self.label = QLabel(self)
        self.label.setWordWrap(True)
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setTextInteractionFlags(Qt.NoTextInteraction)
        self.label.hide()

        # Main layout — label fills the bottom when expanded
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._island)
        layout.addWidget(self.label)

        # ── Subtitle-reading timer ───────────────────────────────────────────
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.clear)

        # ── Size animation ───────────────────────────────────────────────────
        self._anim = QPropertyAnimation(self, b"maximumSize")
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.setDuration(220)

        # Start in island (idle) state
        self._enter_island_mode()
        self.hide()

    # ── Style key caching (F-09) ─────────────────────────────────────────────

    def _current_style_key(self):
        return (
            self.s.background_opacity,
            self.s.font_size,
            self.s.overlay_width,
            self.s.click_through,
        )

    def _apply_style(self):
        key = self._current_style_key()
        if key == self._style_key:
            return  # nothing changed — skip the expensive Qt stylesheet pass
        self._style_key = key

        opacity = max(0, min(255, int(self.s.background_opacity / 100 * 255)))
        self.label.setStyleSheet(
            f"color:white;font-size:{self.s.font_size}px;font-weight:500;"
            f"padding:10px 18px;"
        )
        self.setWindowFlag(Qt.WindowTransparentForInput, bool(self.s.click_through))
        set_click_through(self, bool(self.s.click_through))
        if not self.s.click_through:
            self.setCursor(Qt.SizeAllCursor)
        else:
            self.unsetCursor()

    # ── Island ↔ expanded transitions ────────────────────────────────────────

    def _enter_island_mode(self):
        """Shrink to pill."""
        self._is_island = True
        self.label.hide()
        self._island.show()
        self._island.setFixedSize(_ISLAND_W, _ISLAND_H)
        self.setFixedSize(_ISLAND_W, _ISLAND_H)
        self._apply_island_stylesheet()

    def _enter_expanded_mode(self, text: str):
        """Expand to full subtitle width."""
        self._is_island = False
        self.label.setText(text)

        self._apply_subtitle_stylesheet()

        # Compute target height: island pill on top + label below.
        self.label.show()
        self._island.setFixedHeight(_ISLAND_H)
        self.label.setFixedWidth(self.s.overlay_width)
        self.label.adjustSize()
        target_h = _ISLAND_H + self.label.sizeHint().height()
        target_w = self.s.overlay_width

        # Animated resize
        self._anim.stop()
        self._anim.setStartValue(QSize(self.width(), self.height()))
        self._anim.setEndValue(QSize(target_w, target_h))
        self._anim.start()
        self.setFixedSize(target_w, target_h)
        self._island.setFixedWidth(target_w)

    def _apply_island_stylesheet(self):
        """Pill style: near-black, fully rounded."""
        self.setStyleSheet(
            f"QWidget#SubtitleOverlay{{background:rgba(10,10,10,0.92);"
            f"border-radius:{_ISLAND_RADIUS}px;"
            f"border:1px solid rgba(255,255,255,0.14);}}"
        )

    def _apply_subtitle_stylesheet(self):
        """Expanded style: semi-transparent with softer corners."""
        opacity = max(0, min(255, int(self.s.background_opacity / 100 * 255)))
        radius = 20
        self.setStyleSheet(
            f"QWidget#SubtitleOverlay{{background:rgba(0,0,0,{opacity});"
            f"border-radius:{radius}px;}}"
        )

    # ── Custom paint: rounded rect so WA_TranslucentBackground is respected ──

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()

        if self._is_island:
            radius = _ISLAND_RADIUS
            color = QColor(10, 10, 10, 235)
        else:
            radius = 20
            alpha = max(0, min(255, int(self.s.background_opacity / 100 * 255)))
            color = QColor(0, 0, 0, alpha)

        path = QPainterPath()
        path.addRoundedRect(rect.x(), rect.y(), rect.width(), rect.height(), radius, radius)
        painter.fillPath(path, color)

    # ── Spaces ────────────────────────────────────────────────────────────────

    def _ensure_spaces_configured(self):
        """Call configure_spaces() once after the native NSWindow exists (F-08)."""
        if not self._spaces_configured:
            if configure_spaces(self, self.s.desktop_mode):
                self._spaces_configured = True

    def set_settings(self, settings):
        self.s = settings
        # Settings changed — force both style and Spaces to re-apply once.
        self._style_key = None
        self._spaces_configured = False
        self._apply_style()
        if self.isVisible():
            self._ensure_spaces_configured()

    # ── Public slots ──────────────────────────────────────────────────────────

    @Slot()
    def show_panel(self):
        """Show in idle island mode."""
        self._started = True
        self._apply_style()

        if not self._user_positioned:
            self._enter_island_mode()
            self._position_if_needed()

        self.show()
        self._ensure_spaces_configured()
        show_without_activating(self)

    @Slot(str)
    def show_subtitle(self, text):
        text = str(text).strip()
        if not text:
            return

        self._started = True

        # Optimization: if text has not changed and overlay is already expanded,
        # simply extend the reading timer without triggering layout or stylesheet passes.
        reading_time = max(1000, int(self.s.reading_ms))
        if text == self._last_rendered_text and not self._is_island and self.isVisible():
            self._timer.start(reading_time)
            return

        self._last_rendered_text = text

        # If already expanded and visible, update text directly. This avoids
        # re-running stylesheets, animations, and AppKit space hooks on every live chunk.
        if not self._is_island and self.isVisible():
            self.label.setText(text)
            self.label.adjustSize()
            target_h = _ISLAND_H + self.label.sizeHint().height()
            target_w = self.s.overlay_width
            if self.height() != target_h or self.width() != target_w:
                self.setFixedSize(target_w, target_h)
                self._island.setFixedWidth(target_w)
                if not self._user_positioned:
                    self._position_if_needed()
            self._timer.start(reading_time)
            return

        # First expansion from idle island mode
        self._apply_style()
        self._enter_expanded_mode(text)

        # Re-position only if the user hasn't moved it manually, or if it just
        # transitioned from island (width changed).
        if not self._user_positioned:
            self._position_if_needed()

        self.show()
        # configure_spaces() is called only once after first show (F-08).
        self._ensure_spaces_configured()
        show_without_activating(self)
        self._timer.start(reading_time)

    @Slot()
    def show_preview(self):
        self.show_panel()
        self._enter_expanded_mode("Subtitle AI preview — live subtitles appear here")
        self._position_if_needed(force=True)
        show_without_activating(self)
        self._timer.start(2000)

    # ── Positioning ───────────────────────────────────────────────────────────

    def _position_if_needed(self, force=False):
        if self._user_positioned and not force:
            return

        # F-15: Use the user-selected target display if configured; otherwise
        # fall back to the screen under the cursor (original behaviour).
        target = getattr(self.s, "target_display", -1)
        screen = None
        if target is not None and int(target) >= 0:
            screens = QApplication.screens()
            if int(target) < len(screens):
                screen = screens[int(target)]
        if screen is None:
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

    # ── Mouse drag ────────────────────────────────────────────────────────────

    def mousePressEvent(self, event):
        if not self.s.click_through and event.button() == Qt.LeftButton:
            self._drag_offset = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
            self.setCursor(Qt.ClosedHandCursor)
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
            if not self.s.click_through:
                self.setCursor(Qt.SizeAllCursor)
            event.accept()
            return
        event.ignore()

    # ── Clear / stop ──────────────────────────────────────────────────────────

    @Slot()
    def clear(self):
        """Subtitle reading time elapsed — return to idle island pill."""
        self._timer.stop()
        self._last_rendered_text = ""
        if self._started:
            self.label.clear()
            self._enter_island_mode()
            # Recentre the now-smaller pill (unless user moved it).
            if not self._user_positioned:
                self._position_if_needed()
            show_without_activating(self)

    @Slot()
    def stop_panel(self):
        self._timer.stop()
        self._started = False
        # Reset the Spaces configuration flag so it re-applies on the next
        # show_panel() call (e.g. after Stop → Start).
        self._spaces_configured = False
        self._enter_island_mode()
        self.hide()
