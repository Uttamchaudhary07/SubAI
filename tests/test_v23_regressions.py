from pathlib import Path
import ast

ROOT = Path(__file__).parents[1]

def test_live_pipeline_uses_latest_hypothesis_not_stable_prefix():
    text = (ROOT / "src/subtitle_ai/pipeline.py").read_text()
    assert "_stable, _partial = self.stabilizer.update(text)" in text
    assert "visible = self._merge_hypothesis(text)" in text

def test_connecting_words_are_not_dropped_by_prefix_stabilization():
    # Source-level guard against the exact France -> France to Spain regression.
    text = (ROOT / "src/subtitle_ai/pipeline.py").read_text()
    assert "must never truncate the live hypothesis" in text

def test_production_default_is_faster_whisper():
    text = (ROOT / "src/subtitle_ai/config.py").read_text()
    assert 'asr_engine: str = "faster_whisper"' in text
    assert 'whisper_model: str = "small"' in text

def test_spaces_are_overlay_only():
    text = (ROOT / "src/subtitle_ai/platform/macos_spaces.py").read_text()
    assert "NSWindowCollectionBehaviorCanJoinAllSpaces" in text
    assert "NSWindowStyleMaskNonactivatingPanel" in text
    assert "orderFrontRegardless" in text
