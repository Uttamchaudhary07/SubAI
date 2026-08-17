from pathlib import Path

ROOT = Path(__file__).parents[1]

def test_playback_controls_removed_from_ui():
    text = (ROOT / "src/subtitle_ai/ui/main_window.py").read_text()
    assert "Playback output" not in text
    assert "Pass audio through" not in text
    assert "self.output_device" not in text

def test_overlay_does_not_accept_focus():
    text = (ROOT / "src/subtitle_ai/overlay/window.py").read_text()
    assert "WindowDoesNotAcceptFocus" in text
    assert "self.raise_()" not in text

def test_spaces_use_non_activating_all_spaces_behavior():
    text = (ROOT / "src/subtitle_ai/platform/macos_spaces.py").read_text()
    assert "NSWindowStyleMaskNonactivatingPanel" in text
    assert "NSWindowCollectionBehaviorCanJoinAllSpaces" in text
    assert "NSWindowCollectionBehaviorFullScreenAuxiliary" in text

def test_whisper_accuracy_decoding():
    text = (ROOT / "src/subtitle_ai/asr/backend.py").read_text()
    assert "beam_size=self.beam_size" in text
    assert "best_of=1" in text
    assert "vad_filter=False" in text
    assert "word_timestamps=True" in text

def test_legacy_tiny_promoted_to_base():
    text = (ROOT / "src/subtitle_ai/config.py").read_text()
    assert 'data.get("whisper_model") == "tiny"' in text
    assert 'data["whisper_model"] = "base"' in text
