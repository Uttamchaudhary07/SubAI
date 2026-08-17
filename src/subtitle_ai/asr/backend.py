from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
import time
import numpy as np


@dataclass(frozen=True)
class ASRResult:
    text: str
    language: str
    words: tuple[dict, ...] = ()
    inference_ms: float = 0.0
    no_speech_probability: float = 0.0


class ASREngine(Protocol):
    def warmup(self) -> None: ...
    def transcribe(
        self,
        audio: np.ndarray,
        language: str = "auto",
        target_language: str = "original",
        previous_text: str = "",
    ) -> ASRResult: ...
    def close(self) -> None: ...


class FasterWhisperBackend:
    """Production baseline ASR backend.

    The backend is deliberately isolated behind ASREngine so a measured
    whisper.cpp/MLX implementation can replace it without touching audio,
    stabilization, translation, or the overlay.
    """

    name = "faster-whisper"

    def __init__(self, model_name="base", device="auto", compute_type="int8", beam_size=2):
        from faster_whisper import WhisperModel

        if device == "auto":
            device = "cpu"
        self.model_name = model_name
        self.beam_size = max(1, min(5, int(beam_size)))
        self.model = WhisperModel(
            model_name,
            device=device,
            compute_type=compute_type,
        )

    def warmup(self) -> None:
        silent = np.zeros(16000, dtype=np.float32)
        try:
            self.transcribe(silent, "en", "original")
        except Exception:
            pass

    def transcribe(
        self,
        audio: np.ndarray,
        language: str = "auto",
        target_language: str = "original",
        previous_text: str = "",
    ) -> ASRResult:
        audio = np.asarray(audio, dtype=np.float32).reshape(-1)
        lang = None if language in ("auto", "original", "") else language
        task = "translate" if target_language == "en" else "transcribe"

        started = time.perf_counter()
        segments, info = self.model.transcribe(
            audio,
            language=lang,
            task=task,
            beam_size=self.beam_size,
            best_of=1,
            temperature=0.0,
            condition_on_previous_text=False,
            initial_prompt=(previous_text[-240:] if previous_text else None),
            vad_filter=False,
            word_timestamps=True,
            no_speech_threshold=0.55,
            log_prob_threshold=-1.0,
            compression_ratio_threshold=2.4,
        )

        parts = []
        words = []
        no_speech = 0.0

        for segment in segments:
            if segment.text:
                parts.append(segment.text.strip())
            no_speech = max(
                no_speech,
                float(getattr(segment, "no_speech_prob", 0.0) or 0.0),
            )
            for word in getattr(segment, "words", None) or ():
                words.append({
                    "text": str(word.word).strip(),
                    "start": float(word.start),
                    "end": float(word.end),
                    "confidence": float(getattr(word, "probability", 0.0)),
                })

        elapsed = (time.perf_counter() - started) * 1000.0
        return ASRResult(
            text=" ".join(parts).strip(),
            language=info.language or "unknown",
            words=tuple(words),
            inference_ms=elapsed,
            no_speech_probability=no_speech,
        )

    def close(self) -> None:
        self.model = None


def create_asr(
    model_name: str,
    device: str = "auto",
    compute_type: str = "int8",
    beam_size: int = 2,
) -> ASREngine:
    return FasterWhisperBackend(model_name, device, compute_type, beam_size)
