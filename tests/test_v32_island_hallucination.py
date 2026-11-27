from pathlib import Path
from PySide6.QtWidgets import QApplication
from subtitle_ai.config import Settings
from subtitle_ai.overlay.window import SubtitleOverlay, _ISLAND_W, _ISLAND_H
from subtitle_ai.pipeline import SubtitlePipeline
from subtitle_ai.asr.backend import ASRResult
import sys

ROOT = Path(__file__).parents[1]


def test_overlay_dynamic_island_dimensions_and_mode_switching():
    app = QApplication.instance() or QApplication(sys.argv)
    s = Settings()
    overlay = SubtitleOverlay(s)
    
    # 1. Overlay starts in idle island pill mode
    assert overlay._is_island is True
    assert overlay.width() == _ISLAND_W
    assert overlay.height() == _ISLAND_H

    # 2. When subtitle arrives, it enters expanded mode
    overlay.show_subtitle("Hello world! This is a test subtitle.")
    assert overlay._is_island is False
    assert overlay.width() == s.overlay_width
    assert overlay.label.text() == "Hello world! This is a test subtitle."

    # 3. When cleared, it returns to Dynamic Island mode with label cleared
    overlay.clear()
    assert overlay._is_island is True
    assert overlay.width() == _ISLAND_W
    assert overlay.height() == _ISLAND_H
    assert overlay.label.text() == ""


def test_pipeline_filters_hallucinated_no_speech_and_requires_consecutive_language():
    s = Settings()
    emitted = []
    pipe = SubtitlePipeline(s, emit=lambda txt: emitted.append(txt))

    class MockASR:
        def __init__(self):
            self.calls = 0

        def transcribe_result(self, audio, lang, target_lang, prev_text):
            self.calls += 1
            if self.calls == 1:
                # First call: silent frame with hallucinated text and high no-speech prob
                return ASRResult(
                    text="Thank you for watching.",
                    language="en",
                    no_speech_probability=0.75,
                )
            elif self.calls == 2:
                # Second call: first detection of a new language (e.g. Hindi)
                return ASRResult(
                    text="namaste dosto",
                    language="hi",
                    no_speech_probability=0.10,
                )
            elif self.calls == 3:
                # Third call: second consecutive detection of Hindi
                return ASRResult(
                    text="namaste dosto aapka swagat hai",
                    language="hi",
                    no_speech_probability=0.05,
                )

    pipe.asr = MockASR()
    
    # 1. High no-speech probability result must be discarded (no hallucination emitted)
    pipe._transcribe([0.0] * 16000)
    assert len(emitted) == 0

    # 2. First language detection must NOT immediately lock _detected_language
    pipe._transcribe([0.1] * 16000)
    assert pipe._detected_language is None
    assert pipe._lang_candidate == "hi"
    assert pipe._lang_candidate_count == 1
    assert len(emitted) == 1

    # 3. Second consecutive detection locks the language
    pipe._transcribe([0.1] * 16000)
    assert pipe._detected_language == "hi"
    assert pipe._lang_candidate_count == 2
    assert len(emitted) == 2
