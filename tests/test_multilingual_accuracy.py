from types import SimpleNamespace

import numpy as np
import pytest

from subtitle_ai.asr.backend import FasterWhisperBackend
from subtitle_ai.ui.main_window import LANGS


class _FakeModel:
    def __init__(self, segments, language):
        self.segments = segments
        self.language = language
        self.kwargs = None

    def transcribe(self, _audio, **kwargs):
        self.kwargs = kwargs
        info = SimpleNamespace(language=self.language)
        return iter(self.segments), info


def _backend(model):
    backend = FasterWhisperBackend.__new__(FasterWhisperBackend)
    backend.model = model
    backend.beam_size = 3
    return backend


@pytest.mark.parametrize("language", ["ja", "ko", "zh", "es", "en", "ne"])
def test_selected_language_is_passed_to_whisper_without_text_prompt(language):
    model = _FakeModel([], language)
    backend = _backend(model)

    backend.transcribe(np.ones(16000, dtype=np.float32), language, "original", "wrong earlier subtitle")

    assert model.kwargs["language"] == language
    assert model.kwargs["task"] == "transcribe"
    assert model.kwargs["condition_on_previous_text"] is False
    assert model.kwargs["initial_prompt"] is None
    assert model.kwargs["no_speech_threshold"] == 0.6


def test_valid_cjk_segment_is_not_deleted_by_probability_alone():
    segment = SimpleNamespace(
        text="明天的会议下午三点开始。",
        no_speech_prob=0.46,
        words=(),
    )
    result = _backend(_FakeModel([segment], "zh")).transcribe(
        np.ones(16000, dtype=np.float32), "zh", "original"
    )

    assert result.text == "明天的会议下午三点开始。"
    assert result.no_speech_probability == pytest.approx(0.46)


def test_japanese_segments_are_joined_without_inserting_spaces():
    segments = [
        SimpleNamespace(text="明日の会議は", no_speech_prob=0.1, words=()),
        SimpleNamespace(text="午後三時です。", no_speech_prob=0.1, words=()),
    ]
    result = _backend(_FakeModel(segments, "ja")).transcribe(
        np.ones(16000, dtype=np.float32), "ja", "original"
    )

    assert result.text == "明日の会議は午後三時です。"


def test_japanese_translation_segments_are_joined_with_spaces():
    segments = [
        SimpleNamespace(text="Tomorrow's meeting", no_speech_prob=0.1, words=()),
        SimpleNamespace(text="starts at 3 PM.", no_speech_prob=0.1, words=()),
    ]
    result = _backend(_FakeModel(segments, "ja")).transcribe(
        np.ones(16000, dtype=np.float32), "ja", "en"
    )

    assert result.text == "Tomorrow's meeting starts at 3 PM."


def test_japanese_conversational_repetition_is_not_blocked():
    from subtitle_ai.pipeline import _is_hallucination

    # Natural Japanese conversational repetitions must not be dropped
    assert not _is_hallucination("そうそうそうそう、そうです。")
    assert not _is_hallucination("はいはいはいはい、わかりました。")
    assert not _is_hallucination("だんだんだんだん良くなっています。")
    # Infinite degenerate loops must still be caught
    assert _is_hallucination("ああああああああああ")


def test_japanese_speech_with_moderate_no_speech_and_logprob_is_emitted():
    from subtitle_ai.asr.backend import ASRResult
    from subtitle_ai.config import Settings
    from subtitle_ai.pipeline import SubtitlePipeline

    outputs = []
    pipeline = SubtitlePipeline(Settings(input_language="ja"), emit=outputs.append)

    def transcribe(audio, language, target, previous):
        return ASRResult(
            text="はい、明日の会議に参加します。",
            language="ja",
            no_speech_probability=0.62,
            avg_logprob=-1.35,
        )

    pipeline.asr = SimpleNamespace(transcribe_result=transcribe)
    pipeline._transcribe(np.full(16000, 0.05, dtype=np.float32))

    assert len(outputs) == 1
    assert outputs[0] == "はい、明日の会議に参加します。"


def test_pipeline_dynamic_set_languages_lowers_latency():
    from subtitle_ai.config import Settings
    from subtitle_ai.pipeline import SubtitlePipeline

    pipeline = SubtitlePipeline(Settings(input_language="auto"), emit=lambda _: None)
    assert pipeline.start_samples >= 3 * pipeline.s.sample_rate

    pipeline.set_languages("ja", "en")
    assert pipeline.s.input_language == "ja"
    assert pipeline.s.subtitle_language == "en"
    assert pipeline.start_samples == 10400  # 650 ms
    assert pipeline._detected_language == "ja"


def test_ui_language_changed_signal_updates_worker():
    import sys
    from PySide6.QtWidgets import QApplication
    from subtitle_ai.config import Settings
    from subtitle_ai.ui.main_window import MainWindow
    from subtitle_ai.app import EngineWorker

    app = QApplication.instance() or QApplication(sys.argv)
    s = Settings(input_language="auto", subtitle_language="original")
    win = MainWindow(s)
    worker = EngineWorker(s)

    signals_received = []
    win.language_changed.connect(lambda in_l, sub_l: signals_received.append((in_l, sub_l)))
    win.language_changed.connect(worker.update_languages)

    # Change dropdown to Japanese
    ja_idx = win.input.findData("ja")
    assert ja_idx >= 0
    win.input.setCurrentIndex(ja_idx)

    assert len(signals_received) == 1
    assert signals_received[0] == ("ja", "original")
    assert worker.s.input_language == "ja"
    win.close()


def test_ui_only_offers_currently_supported_languages():
    assert LANGS == [
        ("Auto detect", "auto"),
        ("English", "en"),
        ("Hindi", "hi"),
        ("Nepali", "ne"),
        ("Japanese", "ja"),
        ("Korean", "ko"),
        ("Chinese", "zh"),
    ]


def test_auto_does_not_force_the_previous_video_language():
    from subtitle_ai.asr.backend import ASRResult
    from subtitle_ai.config import Settings
    from subtitle_ai.pipeline import SubtitlePipeline

    inputs = []
    outputs = []
    pipeline = SubtitlePipeline(Settings(input_language="auto"), emit=outputs.append)
    pipeline._detected_language = "ja"

    def transcribe(audio, language, target, previous):
        inputs.append(language)
        return ASRResult(text="The video is now in English", language="en")

    pipeline.asr = SimpleNamespace(transcribe_result=transcribe)
    pipeline._transcribe(np.full(80000, .1, dtype=np.float32))
    assert inputs == ["auto"]
    assert pipeline._last_language == "en"
    assert outputs == ["The video is now in English"]
