from types import SimpleNamespace

import numpy as np

from subtitle_ai import app
from subtitle_ai.config import Settings
from subtitle_ai.pipeline import SubtitlePipeline
from subtitle_ai.asr.whispercpp_stream import _run_native_stream


def test_auto_uses_faster_whisper_without_requiring_native_backend(monkeypatch):
    statuses = []
    pipeline = SimpleNamespace(start=lambda: None, push=lambda audio: None, stop=lambda: None)
    source = SimpleNamespace(start=lambda callback: callback(np.zeros(1024)), stop=lambda: None, close=lambda: None)
    monkeypatch.setattr(app, "SubtitlePipeline", lambda *args: pipeline)
    monkeypatch.setattr(app, "SoundDeviceSource", lambda *args: source)
    monkeypatch.setattr(app, "native_stream_available", lambda: False)
    worker = app.EngineWorker(Settings(asr_engine="whispercpp_stream", input_language="auto"))
    worker.status.connect(statuses.append)
    worker.start()
    assert worker.pipeline is pipeline
    assert worker.native_stream is None
    assert statuses[-1] == "Listening — Faster-Whisper · Auto language detection"
    worker.stop()


def test_direct_native_auto_fails_with_actionable_message():
    events = []
    _run_native_stream({"input_language": "auto"}, SimpleNamespace(send=events.append, close=lambda: None))
    assert any("Use Faster-Whisper for Auto detect" in event[1] for event in events if event[0] == "status")
    assert events[-1] == ("stopped",)


def test_auto_collects_context_with_legacy_short_settings():
    pipeline = SubtitlePipeline(Settings(input_language="auto", stream_context_ms=1800,
        stream_max_ms=2600), emit=lambda text: None)
    assert pipeline.start_samples >= 3 * pipeline.s.sample_rate
    assert pipeline.context_samples >= pipeline.start_samples
    assert pipeline.buffer.capacity >= pipeline.context_samples


def test_explicit_language_keeps_original_latency_settings():
    pipeline = SubtitlePipeline(Settings(input_language="ja", stream_start_ms=650,
        stream_context_ms=1800), emit=lambda text: None)
    assert pipeline.start_samples == 10400
    assert pipeline.context_samples == 28800
