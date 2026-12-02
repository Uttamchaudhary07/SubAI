from __future__ import annotations

import sys
import time

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QThread, QTimer, Signal, QObject, Qt, Slot

from .config import Settings
from .ui.main_window import MainWindow
from .overlay.window import SubtitleOverlay
from .app import EngineWorker
from .core.media import PlaybackState, MediaClock
from .core.sync import PlaybackCoordinator, SyncMode
from .ipc.server import LocalIPCServer
from .ipc.audio_server import BrowserAudioServer


class ControlBridge(QObject):
    stop_worker = Signal()


class SubtitleEventRelay(QObject):
    """Receives subtitle_event from the worker thread and dispatches IPC
    broadcast on the main thread.

    Qt signals connected to a slot whose owner lives in a different thread
    use QueuedConnection automatically — the slot executes in the owner's
    event loop, not in the emitting thread.  By placing this QObject in the
    main thread (no moveToThread call) we guarantee that ipc.broadcast() and
    coordinator mutations never run on the ASR worker thread.
    """

    # Re-emitted on the main thread so any further chained connections are
    # also main-thread-safe.
    dispatched = Signal(object)

    def __init__(self, ipc_server, coordinator, parent=None):
        super().__init__(parent)
        self._ipc = ipc_server
        self._coordinator = coordinator

    @staticmethod
    def _slot_type():
        """Return Qt.AutoConnection — becomes QueuedConnection across threads."""
        return Qt.AutoConnection

    def connect_worker(self, worker):
        worker.subtitle_event.connect(self._on_event, type=Qt.AutoConnection)

    @staticmethod
    def _safe_float(value):
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @Slot(object)
    def _on_event(self, event):
        """Always executes on the main thread (queued from worker thread)."""
        if isinstance(event, dict):
            media_time = self._safe_float(event.get("media_time"))
            if media_time is not None:
                self._coordinator.ready_until = max(
                    self._coordinator.ready_until, media_time
                )
        self._ipc.broadcast(event)

    @Slot()
    def on_ready(self):
        """Always executes on the main thread (queued from worker thread) (NF-02)."""
        self._ipc.broadcast({"type": "engine.ready", "protocol": 1})


def main(*, smoke_test=False):
    app = QApplication(sys.argv)
    app.setApplicationName("Subtitle AI")
    # There is no menu-bar or tray controller, so closing the only window must
    # quit the application rather than leave an invisible process behind.
    app.setQuitOnLastWindowClosed(True)

    settings = Settings.load()
    win = MainWindow(settings)
    overlay = SubtitleOverlay(settings)

    state = {"thread": None, "worker": None, "browser_capabilities": None, "browser_client": None}
    media_clock = MediaClock()
    coordinator = PlaybackCoordinator(
        settings.predictive_target_lead_s,
        settings.predictive_min_lead_s,
    )

    def handle_ipc(message, reply):
        msg_type = message.get("type")
        if msg_type == "hello":
            state["browser_client"] = True
            reply({"type": "hello.ack", "protocol": 1, "app": "subtitle-ai", "version": "3.0.0"})
        elif msg_type == "capabilities":
            state["browser_capabilities"] = dict(message)
            predictive = bool(message.get("can_read_playback_state") and message.get("can_control_playback") and message.get("can_capture_tab_audio") and message.get("can_prefetch_media"))
            requested = state.get("integration_mode", settings.integration_mode)
            if requested == "predictive" and predictive:
                coordinator.set_mode(SyncMode.PLAYBACK_AWARE)
            elif requested == "auto" and predictive:
                coordinator.set_mode(SyncMode.PLAYBACK_AWARE)
            else:
                coordinator.set_mode(SyncMode.UNIVERSAL)
            reply({"type": "capabilities.ack", "mode": coordinator.mode.value, "predictive_ready": predictive})
        elif msg_type == "playback.state":
            try:
                normalized = dict(message)
                # Browser clocks are not the same clock domain as Python's
                # monotonic clock. Timestamp on receipt to keep synchronization
                # math in one domain.
                normalized["captured_at"] = time.monotonic()
                playback = PlaybackState.from_dict(normalized)
                media_clock.update(playback)
                if playback.media_id and playback.position + 2 < coordinator.last_position:
                    coordinator.seek(playback.position)
                health = coordinator.update(playback.position, coordinator.ready_until)
                reply({"type": "playback.health", "action": health.action, "lead": health.lead_seconds, "ready_until": health.ready_until})
                if health.action in ("pause", "resume"):
                    ipc.broadcast({"type": "playback.command", "command": health.action})
            except Exception as exc:
                reply({"type": "error", "error": f"invalid playback.state: {exc}"})
        elif msg_type == "playback.command.ack":
            reply({"type": "ack"})
        elif msg_type == "audio.mode":
            mode = str(message.get("mode", "system"))
            worker = state.get("worker")
            if worker is not None:
                worker.set_external_audio_mode(mode == "browser_tab")
            reply({"type": "audio.mode.ack", "mode": mode})
        else:
            reply({"type": "error", "error": f"unknown message type: {msg_type}"})

    ipc = LocalIPCServer(settings.browser_ipc_path, handle_ipc)

    browser_audio = BrowserAudioServer(
        settings.browser_audio_host,
        settings.browser_audio_port,
        lambda audio: state["worker"].push_external_audio(audio) if state["worker"] is not None else None,
        win.set_status,
    )
    # The extension control channel uses Unix sockets. Desktop capture on
    # Windows runs independently through WASAPI.
    if sys.platform != "win32":
        ipc.start()
        browser_audio.start()
    bridge = ControlBridge()

    # The relay lives on the main thread (no moveToThread).  When the worker
    # emits subtitle_event from its thread, Qt uses QueuedConnection, so
    # _on_event() runs in the main event loop — safe for IPC socket I/O.
    relay = SubtitleEventRelay(ipc, coordinator)

    def start():
        if state["thread"] is not None:
            return

        settings = win.collect()
        state["integration_mode"] = settings.integration_mode
        coordinator.target_lead = settings.predictive_target_lead_s
        coordinator.minimum_lead = settings.predictive_min_lead_s
        overlay.set_settings(settings)

        # The panel is created before the ASR engine starts, so the user can
        # position it immediately and it is already registered with macOS Spaces.
        overlay.show_panel()

        thread = QThread()
        worker = EngineWorker(settings)
        worker.set_media_time_provider(media_clock.media_position_at)
        worker.moveToThread(thread)

        thread.started.connect(worker.start)
        bridge.stop_worker.connect(worker.stop, type=Qt.QueuedConnection)
        win.language_changed.connect(worker.update_languages, type=Qt.QueuedConnection)

        worker.ready.connect(win.set_running)
        worker.status.connect(win.set_status)
        worker.level.connect(win.set_level)
        worker.subtitle.connect(overlay.show_subtitle)

        # Route subtitle_event through the main-thread relay (F-04).
        relay.connect_worker(worker)

        # engine.ready must also broadcast from the main thread via relay slot (NF-02).
        worker.ready.connect(relay.on_ready, type=Qt.AutoConnection)
        worker.error.connect(win.set_error)
        worker.stopped.connect(thread.quit)
        worker.stopped.connect(win.set_idle)

        def thread_finished():
            state["thread"] = None
            state["worker"] = None
            overlay.show_panel()

        thread.finished.connect(thread_finished)
        thread.finished.connect(worker.deleteLater)

        state["thread"] = thread
        state["worker"] = worker
        thread.start()

    def stop():
        if state["worker"] is not None:
            bridge.stop_worker.emit()
        else:
            overlay.stop_panel()
            win.set_idle()

    def shutdown():
        if state["worker"] is not None:
            bridge.stop_worker.emit()
            thread = state["thread"]
            if thread is not None:
                # Let worker.stop finish its cleanup and emit stopped, which
                # quits the QThread. Only force the event loop down on timeout.
                if not thread.wait(6000):
                    thread.quit()
                    thread.wait(1000)
        overlay.stop_panel()


    win.start_requested.connect(start)
    win.stop_requested.connect(stop)
    win.preview_requested.connect(overlay.show_preview)
    app.aboutToQuit.connect(shutdown)
    if sys.platform != "win32":
        app.aboutToQuit.connect(ipc.stop)
        app.aboutToQuit.connect(browser_audio.stop)

    win.show()
    if smoke_test:
        QTimer.singleShot(0, app.quit)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
