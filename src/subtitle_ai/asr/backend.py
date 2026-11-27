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
    avg_logprob: float = 0.0
    compression_ratio: float = 1.0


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

    def __init__(self, model_name="base", device="auto", compute_type="int8", beam_size=1):
        import os
        from faster_whisper import WhisperModel

        if device == "auto":
            device = "cpu"
        self.model_name = model_name
        self.beam_size = max(1, min(5, int(beam_size)))
        threads = min(4, max(1, os.cpu_count() or 4))
        self.model = WhisperModel(
            model_name,
            device=device,
            compute_type=compute_type,
            cpu_threads=threads,
            num_workers=1,
        )

    def warmup(self) -> None:
        silent = np.zeros(4000, dtype=np.float32)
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

        # Each call already receives an overlapping rolling audio window. Feeding
        # the previous subtitle back as a text prompt can overpower short CJK
        # speech and turn an earlier decoding mistake into repeated wrong text.
        # Decode every window from its audio only.
        use_condition = False

        started = time.perf_counter()
        segments, info = self.model.transcribe(
            audio,
            language=lang,
            task=task,
            beam_size=self.beam_size,
            best_of=1,
            temperature=0.0,
            condition_on_previous_text=use_condition,
            initial_prompt=None,
            vad_filter=False,
            word_timestamps=False, # word_timestamps=True available if token-level sync is required
            without_timestamps=True,
            # Whisper combines this probability with token confidence before
            # declaring silence. Its default is deliberately less aggressive
            # than the old 0.35 value, which dropped valid CJK speech.
            no_speech_threshold=0.6,
            # Looser log_prob_threshold: CJK / non-Latin models legitimately
            # score lower; -1.0 avoids discarding valid low-confidence output.
            log_prob_threshold=-1.0,
            compression_ratio_threshold=2.4,
        )

        parts = []
        words = []
        no_speech = 0.0
        avg_logprob = 0.0
        compression_ratio = 1.0

        for segment in segments:
            seg_no_speech = float(getattr(segment, "no_speech_prob", 0.0) or 0.0)
            no_speech = max(no_speech, seg_no_speech)
            if getattr(segment, "avg_logprob", None) is not None:
                avg_logprob = min(avg_logprob, float(segment.avg_logprob))
            if getattr(segment, "compression_ratio", None) is not None:
                compression_ratio = max(compression_ratio, float(segment.compression_ratio))
            if segment.text:
                parts.append(segment.text.strip())

        elapsed = (time.perf_counter() - started) * 1000.0
        join_char = "" if (info.language in ("ja", "zh") and task != "translate") else " "
        return ASRResult(
            text=join_char.join(parts).strip(),
            language=info.language or "unknown",
            words=(),
            inference_ms=elapsed,
            no_speech_probability=no_speech,
            avg_logprob=avg_logprob,
            compression_ratio=compression_ratio,
        )

    def close(self) -> None:
        self.model = None

    # Alias for uniform ASREngine protocol compatibility
    transcribe_result = transcribe


def create_asr(
    model_name: str,
    device: str = "auto",
    compute_type: str = "int8",
    beam_size: int = 1,
) -> ASREngine:
    return FasterWhisperBackend(model_name, device, compute_type, beam_size)
