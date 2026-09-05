from __future__ import annotations

import sys
import time

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QThread, Signal, QObject, Qt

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


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Subtitle AI")
    app.setQuitOnLastWindowClosed(False)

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
    ipc.start()

    browser_audio = BrowserAudioServer(
        settings.browser_audio_host,
        settings.browser_audio_port,
        lambda audio: state["worker"].push_external_audio(audio) if state["worker"] is not None else None,
        win.set_status,
    )
    browser_audio.start()
    bridge = ControlBridge()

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

        worker.ready.connect(win.set_running)
        worker.status.connect(win.set_status)
        worker.level.connect(win.set_level)
        worker.subtitle.connect(overlay.show_subtitle)

        def on_subtitle_event(event):
            media_time = event.get("media_time") if isinstance(event, dict) else None
            if media_time is not None:
                # A subtitle event marks the newest point for which the native
                # engine has a rendered hypothesis. Browser predictive mode can
                # use this as its conservative readiness watermark.
                coordinator.ready_until = max(coordinator.ready_until, float(media_time))
            ipc.broadcast(event)

        worker.subtitle_event.connect(on_subtitle_event)
        worker.ready.connect(lambda: ipc.broadcast({"type": "engine.ready", "protocol": 1}))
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
                thread.quit()
                thread.wait(2500)
        overlay.stop_panel()

    win.start_requested.connect(start)
    win.stop_requested.connect(stop)
    win.preview_requested.connect(overlay.show_preview)
    app.aboutToQuit.connect(shutdown)
    app.aboutToQuit.connect(ipc.stop)
    app.aboutToQuit.connect(browser_audio.stop)

    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
