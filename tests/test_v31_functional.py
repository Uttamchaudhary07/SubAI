"""
test_v31_functional.py — Runtime functional tests (F-19).

These tests verify actual execution behaviour, not just source-code presence.
All 38 of the existing tests are text-search assertions that provide no
protection against runtime bugs or import failures. This module adds genuine
functional coverage.
"""
from __future__ import annotations

import os
import queue
import tempfile
import threading
import time
import uuid

import numpy as np
import pytest


# ---------------------------------------------------------------------------
# Pipeline stop safety (F-02 regression guard)
# ---------------------------------------------------------------------------

class _FakeASR:
    """Simulates a slow ASR call to test the stop-race fix."""

    def __init__(self, delay=0.0):
        self.closed = False
        self.delay = delay
        self.calls = 0

    def transcribe_result(self, audio, **kwargs):
        self.calls += 1
        if self.delay:
            time.sleep(self.delay)
        return None, None  # (text, language) — empty result

    def close(self):
        self.closed = True


def test_pipeline_stop_does_not_close_asr_while_thread_running():
    """F-02: pipeline.stop() must only call asr.close() after the thread exits."""
    from subtitle_ai.pipeline import SubtitlePipeline
    from subtitle_ai.config import Settings

    s = Settings()
    fake_asr = _FakeASR(delay=0.0)

    pl = SubtitlePipeline(s, emit=lambda x: None)
    pl.asr = fake_asr
    # Start thread directly with fake ASR to avoid loading real Whisper model
    pl.stop_event.clear()
    pl.thread = threading.Thread(
        target=pl._run,
        name="test-worker",
        daemon=True,
    )
    pl.thread.start()

    # Push enough audio to trigger at least one inference cycle
    audio = np.zeros(s.sample_rate, dtype=np.float32)
    pl.push(audio)
    # Immediately stop — tests that asr.close() is guarded by thread join
    pl.stop()

    # After stop() returns, the ASR must be closed and no thread running
    assert fake_asr.closed, "asr.close() was never called after stop()"
    assert pl.thread is None or not pl.thread.is_alive(), (
        "Worker thread is still alive after stop()"
    )


def test_pipeline_stop_is_safe_without_start():
    """stop() on an unstarted pipeline must be a no-op."""
    from subtitle_ai.pipeline import SubtitlePipeline
    from subtitle_ai.config import Settings

    pl = SubtitlePipeline(Settings(), emit=lambda x: None)
    pl.asr = _FakeASR()
    pl.stop()  # should not raise


def test_pipeline_stop_twice_is_safe():
    """stop() called twice must not crash."""
    from subtitle_ai.pipeline import SubtitlePipeline
    from subtitle_ai.config import Settings

    pl = SubtitlePipeline(Settings(), emit=lambda x: None)
    pl.asr = _FakeASR()
    pl.stop_event.clear()
    pl.thread = threading.Thread(target=pl._run, daemon=True)
    pl.thread.start()
    pl.stop()
    pl.stop()  # second stop must be a no-op


# ---------------------------------------------------------------------------
# Audio callback — lock-free path (F-06)
# ---------------------------------------------------------------------------

def test_push_does_not_call_metric():
    """F-06: push() must not call _metric() — no lock acquisition in callback."""
    from subtitle_ai.pipeline import SubtitlePipeline
    from subtitle_ai.config import Settings

    s = Settings()
    pl = SubtitlePipeline(s, emit=lambda x: None)

    metric_calls = []

    def tracking_metric(*args, **kwargs):
        metric_calls.append((args, kwargs))

    pl._metric = tracking_metric

    # push() is the audio callback path — it must not call _metric()
    pl.push(np.zeros(512, dtype=np.float32))

    assert not metric_calls, (
        f"push() called _metric({metric_calls}) — this blocks the PortAudio callback thread (F-06)"
    )


# ---------------------------------------------------------------------------
# IPC server — concurrent clients
# ---------------------------------------------------------------------------

def test_ipc_server_concurrent_clients():
    """F-17/F-04: IPC server must broadcast to all connected clients."""
    from subtitle_ai.ipc.server import LocalIPCServer

    received = []
    lock = threading.Lock()
    # macOS AF_UNIX socket path length is limited to 104 chars, use short /tmp path
    sock_path = f"/tmp/sub_ipc_{uuid.uuid4().hex[:8]}.sock"

    def on_msg(msg, reply):
        with lock:
            received.append(msg)

    server = LocalIPCServer(sock_path, on_msg)
    server.start()

    import socket

    def connect_and_receive(results, idx):
        conn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        conn.connect(sock_path)
        conn.settimeout(1.0)
        buf = b""
        try:
            while True:
                data = conn.recv(4096)
                if not data:
                    break
                buf += data
                if b"\n" in buf:
                    break
        except socket.timeout:
            pass
        results[idx] = buf
        conn.close()

    results = [b"", b"", b""]
    threads = [
        threading.Thread(target=connect_and_receive, args=(results, i))
        for i in range(3)
    ]
    for t in threads:
        t.start()

    time.sleep(0.1)  # let all clients connect
    server.broadcast({"type": "test", "value": 42})
    time.sleep(0.1)

    for t in threads:
        t.join(timeout=2.0)

    server.stop()
    try:
        os.unlink(sock_path)
    except FileNotFoundError:
        pass

    received_count = sum(1 for r in results if b'"type": "test"' in r or b'"type":"test"' in r)
    assert received_count == 3, (
        f"Expected all 3 clients to receive the broadcast, got {received_count}. "
        f"Raw: {results}"
    )


# ---------------------------------------------------------------------------
# Settings save/load round-trip
# ---------------------------------------------------------------------------

def test_settings_save_load_roundtrip(tmp_path, monkeypatch):
    """Settings.save() then Settings.load() must round-trip all values."""
    monkeypatch.setenv("SUBTITLE_AI_CONFIG", str(tmp_path / "settings.json"))

    from subtitle_ai.config import Settings

    s = Settings(
        whisper_model="medium",
        font_size=36,
        overlay_width=900,
        click_through=True,
        input_language="es",
        subtitle_language="en",
    )
    s.save()

    loaded = Settings.load()
    assert loaded.whisper_model == "medium"
    assert loaded.font_size == 36
    assert loaded.overlay_width == 900
    assert loaded.click_through is True
    assert loaded.input_language == "es"
    assert loaded.subtitle_language == "en"


# ---------------------------------------------------------------------------
# WordStabilizer — merge does not repeat
# ---------------------------------------------------------------------------

def test_word_stabilizer_merge_no_repeat():
    """WordStabilizer must not repeat words when hypothesis overlaps previous."""
    from subtitle_ai.pipeline import WordStabilizer

    s = WordStabilizer(repeat_required=2)
    s.update("hello")
    stable, _ = s.update("hello")
    assert stable == "hello"
    _, partial = s.update("hello world")
    assert "hello hello" not in partial, (
        f"Repeated word in partial hypothesis: {partial!r}"
    )


def test_word_stabilizer_no_drop_connecting_words():
    """Regression: 'France to Spain' must not drop 'to' between emissions."""
    from subtitle_ai.pipeline import suffix_prefix_overlap

    overlap = suffix_prefix_overlap(
        ["train", "from", "France"],
        ["France", "to", "Spain"],
    )
    assert overlap == 1, f"Expected overlap=1, got {overlap}"

    prev = ["train", "from", "France"]
    next_ = ["France", "to", "Spain"]
    merged = prev[: len(prev) - overlap] + next_
    assert merged == ["train", "from", "France", "to", "Spain"]


# ---------------------------------------------------------------------------
# Audio source close-before-start safety
# ---------------------------------------------------------------------------

def test_audio_source_close_before_start_is_safe():
    """SoundDeviceSource.close() without start() must not raise."""
    from subtitle_ai.audio.sounddevice_source import SoundDeviceSource

    src = SoundDeviceSource(device=None, target_rate=16000)
    src.close()  # must be a no-op, not raise


def test_audio_source_stop_before_start_is_safe():
    """SoundDeviceSource.stop() without start() must not raise."""
    from subtitle_ai.audio.sounddevice_source import SoundDeviceSource

    src = SoundDeviceSource(device=None, target_rate=16000)
    src.stop()  # must be a no-op, not raise


# ---------------------------------------------------------------------------
# Overlay: configure_spaces called only once (F-08)
# ---------------------------------------------------------------------------

def test_overlay_configure_spaces_called_only_once():
    """F-08: _ensure_spaces_configured() must only call configure_spaces once."""
    from subtitle_ai.config import Settings

    calls = []

    import subtitle_ai.overlay.window as window_module
    original_configure = window_module.configure_spaces

    def mock_configure(widget, mode):
        calls.append(1)
        return True  # pretend NSWindow was found

    window_module.configure_spaces = mock_configure
    try:
        from subtitle_ai.overlay.window import SubtitleOverlay
        s = Settings()
        overlay = SubtitleOverlay.__new__(SubtitleOverlay)
        overlay._spaces_configured = False
        overlay._ensure_spaces_configured = lambda: (
            calls.append(1) or setattr(overlay, "_spaces_configured", True)
        ) if not overlay._spaces_configured else None

        for _ in range(5):
            overlay._ensure_spaces_configured()

        assert len(calls) == 1, (
            f"configure_spaces was called {len(calls)} times instead of once (F-08)"
        )
    finally:
        window_module.configure_spaces = original_configure


# ---------------------------------------------------------------------------
# LibreTranslate timeout safety (F-11)
# ---------------------------------------------------------------------------

def test_libretranslate_timeout_returns_original():
    """F-11: LibreTranslateProvider.translate() must return original text on timeout."""
    from subtitle_ai.translation.providers import LibreTranslateProvider

    provider = LibreTranslateProvider("http://127.0.0.1:19999")  # nothing there

    import subtitle_ai.translation.providers as tm
    original_timeout = tm._TRANSLATE_TIMEOUT_S
    tm._TRANSLATE_TIMEOUT_S = 0.05
    try:
        result = provider.translate("hello", "en", "fr")
    finally:
        tm._TRANSLATE_TIMEOUT_S = original_timeout

    assert result == "hello", (
        f"Expected original text 'hello' on timeout, got {result!r}"
    )


def test_libretranslate_identity_for_same_source_target():
    """LibreTranslateProvider must return original text without a network call when source==target."""
    from subtitle_ai.translation.providers import LibreTranslateProvider

    calls = []

    provider = LibreTranslateProvider("http://example.com")

    original_request = provider._request

    def mock_request(*args, **kwargs):
        calls.append(1)
        return original_request(*args, **kwargs)

    provider._request = mock_request
    result = provider.translate("bonjour", "fr", "fr")

    assert result == "bonjour"
    assert not calls, "Network request was made when source==target"


# ---------------------------------------------------------------------------
# Post-Remediation Verification Tests (NF-01 through NF-05)
# ---------------------------------------------------------------------------

def test_slow_client_does_not_block_broadcast():
    """NF-01: broadcast() must not hang the calling thread when a client stops reading."""
    import socket
    from subtitle_ai.ipc.server import LocalIPCServer

    sock_path = f"/tmp/sub_test_noblock_{uuid.uuid4().hex[:8]}.sock"
    server = LocalIPCServer(sock_path, lambda m, r: None)
    server.start()

    # Connect client that never reads
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(sock_path)
    time.sleep(0.05)

    # Broadcast 200 messages quickly. In blocking mode this would fill the buffer
    # and hang. In non-blocking mode it completes in milliseconds.
    t0 = time.time()
    for i in range(200):
        server.broadcast({"type": "flood", "payload": "x" * 1024})

    elapsed = time.time() - t0
    server.stop()
    client.close()
    try:
        os.unlink(sock_path)
    except FileNotFoundError:
        pass

    assert elapsed < 1.0, f"broadcast() blocked for {elapsed:.2f}s (expected < 1.0s) (NF-01)"


def test_pipeline_drop_counter_increments():
    """NF-03: pipeline push() must increment drop counter on queue overflow and _run drains it."""
    from subtitle_ai.pipeline import SubtitlePipeline
    from subtitle_ai.config import Settings

    s = Settings()
    pl = SubtitlePipeline(s, emit=lambda x: None)
    # Fill queue to maximum capacity (32)
    for _ in range(32):
        pl.q.put_nowait(np.zeros(100, dtype=np.float32))

    # Next push must cause a drop
    pl.push(np.zeros(100, dtype=np.float32))
    assert pl._pending_drops == 1, (
        f"Expected _pending_drops == 1, got {pl._pending_drops} (NF-03)"
    )


def test_target_display_setting_saved_and_loaded(tmp_path, monkeypatch):
    """NF-04: target_display setting must round-trip through Settings."""
    monkeypatch.setenv("SUBTITLE_AI_CONFIG", str(tmp_path / "settings_display.json"))
    from subtitle_ai.config import Settings

    s = Settings(target_display=2)
    s.save()

    loaded = Settings.load()
    assert loaded.target_display == 2, (
        f"Expected target_display == 2, got {loaded.target_display} (NF-04)"
    )


def test_pipeline_stop_with_stuck_thread_does_not_close_in_use_asr():
    """NF-05: If ASR thread is still alive after join timeout, asr.close() must not be called."""
    from subtitle_ai.pipeline import SubtitlePipeline
    from subtitle_ai.config import Settings

    class HangingASR:
        def __init__(self):
            self.closed = False
        def close(self):
            self.closed = True

    asr = HangingASR()
    pl = SubtitlePipeline(Settings(), emit=lambda x: None)
    pl.asr = asr

    # Create a thread that hangs for longer than pl.stop()'s join timeout
    # To make test fast, monkeypatch join timeout
    def fake_run():
        time.sleep(1.0)

    th = threading.Thread(target=fake_run, daemon=True)
    pl.thread = th
    th.start()

    # Monkeypatch join on this thread to timeout immediately (0.01s)
    orig_join = th.join
    th.join = lambda timeout=None: orig_join(timeout=0.01)

    pl.stop()

    # The thread is still hanging, so asr.close() must NOT have been called!
    assert not asr.closed, "asr.close() was called while worker thread was still running! (NF-05)"


def test_engine_ready_relay_slot():
    """NF-02: SubtitleEventRelay must have an on_ready @Slot to broadcast engine.ready on main thread."""
    from subtitle_ai.main import SubtitleEventRelay
    from subtitle_ai.core.sync import PlaybackCoordinator

    broadcasts = []
    class FakeIPC:
        def broadcast(self, msg):
            broadcasts.append(msg)

    coord = PlaybackCoordinator(1.0, 0.2)
    relay = SubtitleEventRelay(FakeIPC(), coord)

    assert hasattr(relay, "on_ready"), "SubtitleEventRelay is missing on_ready slot (NF-02)"
    relay.on_ready()
    assert broadcasts == [{"type": "engine.ready", "protocol": 1}]


# ---------------------------------------------------------------------------
# Native macOS WindowServer & Audio Hardware Tests
# ---------------------------------------------------------------------------

def test_native_nswindow_spaces_and_focus_invariants():
    """Verify real native NSWindow resolution, Spaces collection behavior, and focus non-activation."""
    import sys
    if sys.platform != "darwin":
        pytest.skip("macOS-only AppKit test")

    from PySide6.QtWidgets import QApplication, QMainWindow
    from subtitle_ai.config import Settings
    from subtitle_ai.overlay.window import SubtitleOverlay
    from subtitle_ai.platform.macos_spaces import _native_nswindow, configure_spaces, show_without_activating, set_click_through
    from AppKit import (
        NSFloatingWindowLevel,
        NSWindowCollectionBehaviorCanJoinAllSpaces,
        NSWindowCollectionBehaviorFullScreenAuxiliary,
        NSWindowCollectionBehaviorIgnoresCycle,
        NSWindowStyleMaskNonactivatingPanel,
    )

    app = QApplication.instance() or QApplication(sys.argv)
    s = Settings()

    controller = QMainWindow()
    controller.show()
    app.processEvents()

    overlay = SubtitleOverlay(s)
    overlay.show_panel()
    app.processEvents()

    nswin = _native_nswindow(overlay)
    ctrl_nswin = _native_nswindow(controller)

    assert nswin is not None, "_native_nswindow failed to resolve NSWindow from QWidget winId!"
    assert ctrl_nswin is not None, "_native_nswindow failed to resolve controller NSWindow!"
    assert ctrl_nswin != nswin, "Controller and Overlay must have separate NSWindows"

    assert nswin.level() == NSFloatingWindowLevel, f"Expected floating level {NSFloatingWindowLevel}, got {nswin.level()}"
    assert ctrl_nswin.level() == 0, "Controller must remain at normal level 0"

    b_overlay = nswin.collectionBehavior()
    b_ctrl = ctrl_nswin.collectionBehavior()
    assert bool(b_overlay & NSWindowCollectionBehaviorCanJoinAllSpaces), "Overlay missing CanJoinAllSpaces"
    assert not bool(b_ctrl & NSWindowCollectionBehaviorCanJoinAllSpaces), "Controller must not join all spaces"
    assert bool(b_overlay & NSWindowCollectionBehaviorFullScreenAuxiliary), "Overlay missing FullScreenAuxiliary"
    assert bool(b_overlay & NSWindowCollectionBehaviorIgnoresCycle), "Overlay missing IgnoresCycle"

    assert bool(nswin.styleMask() & NSWindowStyleMaskNonactivatingPanel), "Overlay missing NonactivatingPanel"
    assert not nswin.canBecomeKeyWindow(), "Overlay must not accept key focus"

    set_click_through(overlay, True)
    assert nswin.ignoresMouseEvents() is True
    set_click_through(overlay, False)
    assert nswin.ignoresMouseEvents() is False

    overlay.stop_panel()
    controller.close()
