from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QThread, Signal, QObject, Qt

from .config import Settings
from .ui.main_window import MainWindow
from .overlay.window import SubtitleOverlay
from .app import EngineWorker


class ControlBridge(QObject):
    stop_worker = Signal()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Subtitle AI")
    app.setQuitOnLastWindowClosed(False)

    settings = Settings.load()
    win = MainWindow(settings)
    overlay = SubtitleOverlay(settings)

    state = {"thread": None, "worker": None}
    bridge = ControlBridge()

    def start():
        if state["thread"] is not None:
            return

        settings = win.collect()
        overlay.set_settings(settings)

        # The panel is created before the ASR engine starts, so the user can
        # position it immediately and it is already registered with macOS Spaces.
        overlay.show_panel()

        thread = QThread()
        worker = EngineWorker(settings)
        worker.moveToThread(thread)

        thread.started.connect(worker.start)
        bridge.stop_worker.connect(worker.stop, type=Qt.QueuedConnection)

        worker.ready.connect(win.set_running)
        worker.status.connect(win.set_status)
        worker.level.connect(win.set_level)
        worker.subtitle.connect(overlay.show_subtitle)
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

    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
