from pathlib import Path
import numpy as np

ROOT = Path(__file__).parents[1]


def test_ring_buffer_is_bounded():
    from subtitle_ai.pipeline import RingBuffer
    rb = RingBuffer(8)
    rb.append(np.arange(20, dtype=np.float32))
    assert rb.size == 8
    assert np.allclose(rb.tail(4), [16, 17, 18, 19])


def test_overlap_merge_does_not_duplicate_words():
    from subtitle_ai.pipeline import suffix_prefix_overlap
    assert suffix_prefix_overlap(
        ["I", "don't", "think", "we", "should"],
        ["we", "should", "go", "there"],
    ) == 2


def test_settings_are_bounded():
    from subtitle_ai.config import Settings
    s = Settings(
        overlay_width=99999,
        font_size=999,
        stream_hop_ms=1,
        stream_context_ms=10,
        beam_size=99,
    ).normalized()
    assert s.overlay_width <= 1800
    assert s.font_size <= 72
    assert s.stream_hop_ms >= 80
    assert s.stream_context_ms >= 900
    assert s.beam_size == 5


def test_asr_backend_isolated():
    text = (ROOT / "src/subtitle_ai/asr/backend.py").read_text()
    assert "class ASREngine" in text
    assert "create_asr" in text
    assert "initial_prompt" in text


def test_native_overlay_is_non_activating():
    text = (ROOT / "src/subtitle_ai/platform/macos_spaces.py").read_text()
    assert "NSWindowStyleMaskNonactivatingPanel" in text
    assert "NSWindowCollectionBehaviorCanJoinAllSpaces" in text
    assert "orderFrontRegardless" in text
    assert "QApplication.activateWindow" not in text


def test_audio_callback_has_no_blocking_queue():
    text = (ROOT / "src/subtitle_ai/audio/sounddevice_source.py").read_text()
    assert "queue" not in text.split("def on_audio", 1)[1].split("try:", 1)[0]


def test_pipeline_closes_asr():
    text = (ROOT / "src/subtitle_ai/pipeline.py").read_text()
    assert "self.asr.close()" in text


def test_version_is_2():
    text = (ROOT / "pyproject.toml").read_text()
    assert 'version = "2.1.0"' in text
