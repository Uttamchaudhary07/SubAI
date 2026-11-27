from __future__ import annotations

import numpy as np


class SpeechGate:
    """Fast, quiet-device-tolerant speech detector.

    Silero is preferred. An energy fallback prevents BlackHole from being
    rejected solely because a virtual device has a lower amplitude than a mic.
    Hangover frames ensure brief inter-word pauses or quiet plosives do not
    prematurely truncate continuous speech.
    """

    def __init__(self, sample_rate=16000, threshold=.35):
        self.sample_rate = int(sample_rate)
        self.threshold = float(threshold)
        self.energy_floor = 0.0012
        self._silero = None
        self._get_timestamps = None
        self._hangover_frames = 0
        self._max_hangover_frames = 4  # keep speech gate open across 200–350 ms acoustic dips
        try:
            from silero_vad import load_silero_vad, get_speech_timestamps
            self._silero = load_silero_vad(onnx=True)
            self._get_timestamps = get_speech_timestamps
        except Exception:
            pass

    @property
    def using_silero(self):
        return self._silero is not None

    def has_speech(self, audio: np.ndarray) -> bool:
        audio = np.asarray(audio, dtype=np.float32).reshape(-1)
        minimum = max(512, self.sample_rate // 20)
        if audio.size < minimum:
            return self._check_hangover(False)

        audio = np.nan_to_num(audio, nan=0.0, posinf=0.0, neginf=0.0)
        rms = float(np.sqrt(np.mean(audio * audio) + 1e-12))
        if rms < self.energy_floor:
            return self._check_hangover(False)

        if self._silero is None:
            return self._check_hangover(True)

        try:
            target_rms = 0.035
            gain = min(8.0, max(1.0, target_rms / max(rms, 1e-6)))
            vad_audio = np.clip(audio * gain, -1.0, 1.0)
            timestamps = self._get_timestamps(
                vad_audio,
                self._silero,
                sampling_rate=self.sample_rate,
                threshold=self.threshold,
                min_speech_duration_ms=50,
                min_silence_duration_ms=80,
                return_seconds=False,
            )
            if timestamps:
                return self._check_hangover(True)
            return self._check_hangover(False)
        except Exception:
            # If the optional VAD fails, audio is still valid input. The ASR
            # backend has its own no-speech filtering.
            detected = (rms >= 0.006)
            return self._check_hangover(detected)

    def _check_hangover(self, active: bool) -> bool:
        if active:
            self._hangover_frames = self._max_hangover_frames
            return True
        if self._hangover_frames > 0:
            self._hangover_frames -= 1
            return True
        return False
