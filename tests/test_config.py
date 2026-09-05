from subtitle_ai.config import Settings

def test_defaults():
    s=Settings(); assert s.whisper_model=="small"; assert s.input_language=="auto"; assert s.overlay_position=="bottom-center"
