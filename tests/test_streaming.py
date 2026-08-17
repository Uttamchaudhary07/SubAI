from subtitle_ai.pipeline import WordStabilizer


def test_stabilizer_repeated_hypothesis_becomes_stable():
    s = WordStabilizer(repeat_required=2)
    stable1, partial1 = s.update("hello my")
    stable2, partial2 = s.update("hello my")
    assert partial1 == "hello my"
    assert stable2 == "hello my"


def test_stabilizer_handles_expanding_hypothesis():
    s = WordStabilizer(repeat_required=2)
    s.update("hello")
    stable, partial = s.update("hello my name")
    assert partial == "hello my name"
    assert stable.startswith("hello")


def test_streaming_settings_exist():
    from subtitle_ai.config import Settings
    s = Settings()
    assert s.stream_start_ms < s.stream_context_ms
    assert s.stream_inference_ms < 1000
