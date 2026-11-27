from pathlib import Path
from types import SimpleNamespace

import subtitle_ai.asr.whispercpp_stream as native_stream
from subtitle_ai.asr.whispercpp_stream import (
    StreamDevice,
    _ensure_complete_model,
    _use_public_model_urls,
    resolve_stream_device,
)

ROOT = Path(__file__).parents[1]

def test_native_stream_backend_exists():
    text = (ROOT / "src/subtitle_ai/asr/whispercpp_stream.py").read_text()
    assert "WhisperCppStreamingSession" in text
    assert "stream_transcribe" in text
    assert "on_new_segment" in text

def test_native_stream_uses_public_model_repository():
    utils = SimpleNamespace(MODELS_URL={
        "medium": "https://huggingface.co/datasets/ggerganov/whisper.cpp/resolve/main/ggml-medium.bin"
    })

    _use_public_model_urls(utils)

    assert utils.MODELS_URL["medium"] == (
        "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-medium.bin"
    )

def test_native_model_download_resumes_partial_file(tmp_path, monkeypatch):
    payload = b"complete-model"
    model_dir = tmp_path / "whispercpp"
    model_dir.mkdir()
    model_path = model_dir / "ggml-medium.bin"
    model_path.write_bytes(payload[:5])
    requests = []

    class Response:
        def __init__(self, data=b"", status=200, headers=None):
            self.data = data
            self.status = status
            self.headers = headers or {}

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _size=-1):
            data, self.data = self.data, b""
            return data

    def fake_urlopen(request, timeout):
        requests.append((request, timeout))
        if request.get_method() == "HEAD":
            return Response(headers={"Content-Length": str(len(payload))})
        assert request.headers["Range"] == "bytes=5-"
        return Response(payload[5:], status=206)

    monkeypatch.setattr(native_stream, "urlopen", fake_urlopen)
    utils = SimpleNamespace(
        _data_home=str(tmp_path),
        MODELS_URL={"medium": "https://example.test/ggml-medium.bin"},
    )

    result = _ensure_complete_model(utils, "medium")

    assert result.read_bytes() == payload
    assert not result.with_suffix(".bin.part").exists()
    assert len(requests) == 2

def test_native_device_maps_by_name_even_when_sdl_order_differs(monkeypatch):
    import sounddevice as sd

    monkeypatch.setattr(native_stream, "available_stream_devices", lambda: [
        StreamDevice(0, "MacBook microphone"),
        StreamDevice(1, "BlackHole 2ch"),
        StreamDevice(2, "Bluetooth microphone"),
    ])
    devices = [
        {"name": "Bluetooth microphone", "max_input_channels": 1},
        {"name": "Bluetooth output", "max_input_channels": 0},
        {"name": "BlackHole 2ch", "max_input_channels": 2},
        {"name": "MacBook microphone", "max_input_channels": 1},
    ]
    monkeypatch.setattr(
        sd,
        "query_devices",
        lambda index=None: devices if index is None else devices[index],
    )

    assert resolve_stream_device(2) == 1

def test_verified_native_model_starts_without_network(tmp_path, monkeypatch):
    model_dir = tmp_path / "whispercpp"
    model_dir.mkdir()
    model_path = model_dir / "ggml-medium.bin"
    model_path.write_bytes(b"verified-model")
    model_path.with_suffix(".bin.size").write_text(str(model_path.stat().st_size))
    def offline(*args, **kwargs):
        raise OSError("offline")
    monkeypatch.setattr(native_stream, "urlopen", offline)
    utils = SimpleNamespace(_data_home=str(tmp_path), MODELS_URL={"medium": "https://example.test/model"})
    assert _ensure_complete_model(utils, "medium") == model_path

def test_native_device_rejects_empty_sdl_name(monkeypatch):
    import pytest
    import sounddevice as sd
    monkeypatch.setattr(native_stream, "available_stream_devices", lambda: [StreamDevice(0, "")])
    monkeypatch.setattr(sd, "query_devices", lambda _: {"name": "BlackHole 2ch"})
    with pytest.raises(native_stream.WhisperCppStreamingError):
        resolve_stream_device(2)

def test_native_selected_language_and_translation(monkeypatch):
    import sys
    import sounddevice as sd
    values = {}
    params = SimpleNamespace(
        with_language=lambda lang: values.update(language=lang),
        with_translate=lambda enabled: values.update(translate=enabled),
        on_new_segment=lambda callback, _: values.update(callback=callback),
    )
    context = SimpleNamespace(
        full_n_segments=lambda: 1, full_get_segment_text=lambda _: "Hello today",
    )
    class Capture:
        def __init__(self, length): pass
        def init_device(self, device, rate): return device == 1 and rate == 16000
        def stream_transcribe(self, ctx, p, **kwargs):
            assert kwargs["language"] == "ja"
            assert kwargs["translate"]
            assert kwargs["step_ms"] >= 3000
            values["callback"](ctx, 1)
    monkeypatch.setitem(sys.modules, "whispercpp", SimpleNamespace(
        Whisper=SimpleNamespace(from_pretrained=lambda _: SimpleNamespace(params=params, context=context)),
        audio=SimpleNamespace(AudioCapture=Capture), utils=SimpleNamespace(MODELS_URL={}),
    ))
    monkeypatch.setattr(native_stream, "_ensure_complete_model", lambda *args: None)
    monkeypatch.setattr(native_stream, "resolve_stream_device", lambda _: 1)
    monkeypatch.setattr(sd, "query_devices", lambda _: {"name": "BlackHole 2ch", "max_input_channels": 2})
    events = []
    native_stream._run_native_stream(dict(model_name="medium", input_language="ja",
        subtitle_language="en", sounddevice_index=2, length_ms=5000, step_ms=700, threads=4),
        SimpleNamespace(send=events.append, close=lambda: None))
    assert ("text", "Hello today", "ja") in events

def test_native_device_does_not_fall_back_to_wrong_numeric_id(monkeypatch):
    import pytest
    import sounddevice as sd
    monkeypatch.setattr(native_stream, "available_stream_devices", lambda: [
        StreamDevice(2, "MacBook microphone"),
    ])
    monkeypatch.setattr(sd, "query_devices", lambda _: {"name": "BlackHole 2ch"})
    with pytest.raises(native_stream.WhisperCppStreamingError):
        resolve_stream_device(2)

def test_native_stream_does_not_call_python_transcribe():
    text = (ROOT / "src/subtitle_ai/asr/whispercpp_stream.py").read_text()
    assert ".transcribe(" not in text

def test_native_stream_runs_outside_ui_process():
    text = (ROOT / "src/subtitle_ai/asr/whispercpp_stream.py").read_text()
    assert 'multiprocessing.get_context("spawn")' in text
    assert "process.terminate()" in text

def test_native_callback_transport_does_not_need_a_feeder_thread():
    text = (ROOT / "src/subtitle_ai/asr/whispercpp_stream.py").read_text()
    assert "context.Pipe(duplex=False)" in text
    assert 'events.send(("text", text, native_language))' in text

def test_frozen_launcher_enables_multiprocessing():
    text = (ROOT / "packaging/macos_launcher.py").read_text()
    assert "multiprocessing.freeze_support()" in text

def test_closing_last_window_quits_app():
    text = (ROOT / "src/subtitle_ai/main.py").read_text()
    assert "app.setQuitOnLastWindowClosed(True)" in text

def test_native_stream_has_a_real_audio_level_monitor():
    text = (ROOT / "src/subtitle_ai/app.py").read_text()
    assert "self.audio.start(self._emit_native_level)" in text
    assert "self.level.emit(min(1.0, rms * 18.0))" in text

def test_native_stream_is_default():
    text = (ROOT / "src/subtitle_ai/config.py").read_text()
    assert 'asr_engine: str = "faster_whisper"' in text

def test_engine_switch_is_wired():
    text = (ROOT / "src/subtitle_ai/app.py").read_text()
    assert "WhisperCppStreamingSession" in text
    assert 'self.s.asr_engine == "whispercpp_stream"' in text

def test_macos_bundle_includes_native_stream_dependency():
    text = (ROOT / "packaging/build_macos.sh").read_text()
    assert "--collect-all whispercpp" in text
    assert "packaging/macos_launcher.py" in text

def test_python_310_supported():
    text = (ROOT / "pyproject.toml").read_text()
    assert 'requires-python = ">=3.10,<3.14"' in text
