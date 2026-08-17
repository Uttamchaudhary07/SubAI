from pathlib import Path

ROOT = Path(__file__).parents[1]

def test_native_stream_backend_exists():
    text = (ROOT / "src/subtitle_ai/asr/whispercpp_stream.py").read_text()
    assert "WhisperCppStreamingSession" in text
    assert "stream_transcribe" in text
    assert "on_new_segment" in text

def test_native_stream_does_not_call_python_transcribe():
    text = (ROOT / "src/subtitle_ai/asr/whispercpp_stream.py").read_text()
    assert ".transcribe(" not in text

def test_native_stream_is_default():
    text = (ROOT / "src/subtitle_ai/config.py").read_text()
    assert 'asr_engine: str = "whispercpp_stream"' in text

def test_engine_switch_is_wired():
    text = (ROOT / "src/subtitle_ai/app.py").read_text()
    assert "WhisperCppStreamingSession" in text
    assert 'self.s.asr_engine == "whispercpp_stream"' in text

def test_python_310_supported():
    text = (ROOT / "pyproject.toml").read_text()
    assert 'requires-python = ">=3.10,<3.14"' in text
