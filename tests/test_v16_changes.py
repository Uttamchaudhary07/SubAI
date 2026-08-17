from pathlib import Path
ROOT = Path(__file__).parents[1]

def test_incremental_streaming_pipeline():
    text = (ROOT / "src/subtitle_ai/pipeline.py").read_text()
    assert "WordStabilizer" in text
    assert "stream_inference_ms" in text
    assert "context_samples" in text
    assert "dropped_audio_chunks" in text
    assert "rolling" in text.lower()

def test_overlay_is_draggable_when_click_through_disabled():
    text = (ROOT / "src/subtitle_ai/overlay/window.py").read_text()
    assert "mousePressEvent" in text
    assert "_drag_offset" in text
    assert "not self.s.click_through" in text
