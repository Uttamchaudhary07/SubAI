from pathlib import Path

ROOT = Path(__file__).parents[1]

def test_accuracy_defaults_are_reasonable():
    text = (ROOT / "src/subtitle_ai/config.py").read_text()
    assert 'whisper_model: str = "small"' in text
    assert 'beam_size: int = 3' in text
    assert 'stream_context_ms: int = 3500' in text

def test_language_lock_exists():
    text = (ROOT / "src/subtitle_ai/pipeline.py").read_text()
    assert '_detected_language' in text
    assert 'lang_for_asr' in text

def test_faster_whisper_uses_context():
    text = (ROOT / "src/subtitle_ai/asr/backend.py").read_text()
    assert 'condition_on_previous_text=use_condition' in text
    assert 'use_condition = False' in text
    assert 'initial_prompt=None' in text

def test_spaces_uses_all_spaces_and_nonactivating():
    text = (ROOT / "src/subtitle_ai/platform/macos_spaces.py").read_text()
    assert 'NSWindowCollectionBehaviorCanJoinAllSpaces' in text
    assert 'NSWindowCollectionBehaviorFullScreenAuxiliary' in text
    assert 'orderFrontRegardless' in text
