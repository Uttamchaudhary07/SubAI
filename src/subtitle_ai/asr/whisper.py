from __future__ import annotations

import numpy as np
from .backend import create_asr


class WhisperEngine:
    def __init__(self, model_name="base", device="auto", compute_type="int8", beam_size=2):
        self.backend = create_asr(model_name, device, compute_type, beam_size)

    @property
    def name(self):
        return getattr(self.backend, "name", "unknown")

    def warmup(self):
        self.backend.warmup()

    def transcribe(self, audio, language="auto", target_language="original", previous_text=""):
        result = self.backend.transcribe(audio, language, target_language, previous_text)
        return result.text, result.language

    def transcribe_result(self, audio, language="auto", target_language="original", previous_text=""):
        return self.backend.transcribe(audio, language, target_language, previous_text)

    def close(self):
        try:
            self.backend.close()
        finally:
            self.backend = None
