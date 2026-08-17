import numpy as np
from subtitle_ai.asr.vad import SpeechGate


def test_quiet_nonzero_virtual_audio_is_not_rejected():
    gate = SpeechGate(16000)
    # Simulates a quiet BlackHole/CoreAudio speech stream. The test is about the
    # gate's energy fallback, not about requiring the optional Silero model.
    gate._silero = None
    gate._get_timestamps = None
    t = np.arange(16000, dtype=np.float32) / 16000.0
    audio = (0.004 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    assert gate.has_speech(audio)
