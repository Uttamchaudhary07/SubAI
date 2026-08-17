from subtitle_ai.pipeline import SubtitlePipeline, Subtitle

def test_subtitle_dataclass_has_text():
    s = Subtitle("hello", "en", "hello")
    assert s.text == "hello"
