from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
import json
import os
import tempfile


CONFIG_VERSION = 5


@dataclass
class Settings:
    config_version: int = CONFIG_VERSION

    # ASR
    input_language: str = "auto"
    subtitle_language: str = "original"
    whisper_model: str = "small"
    asr_engine: str = "faster_whisper"
    whisper_device: str = "auto"
    compute_type: str = "int8"
    beam_size: int = 3

    # Translation
    translation_provider: str = "identity"
    translation_endpoint: str = ""

    # Audio
    audio_device: int | None = None
    audio_loopback: bool = False
    sample_rate: int = 16000

    # Overlay
    overlay_position: str = "bottom-center"
    overlay_width: int = 960
    font_size: int = 28
    background_opacity: int = 78
    click_through: bool = True
    desktop_mode: str = "all"
    max_lines: int = 2
    reading_ms: int = 2200

    # Streaming / latency
    stream_hop_ms: int = 120
    stream_start_ms: int = 650
    stream_context_ms: int = 2600
    stream_max_ms: int = 3000
    stream_silence_ms: int = 180
    stream_min_speech_ms: int = 180
    stream_inference_ms: int = 520
    stabilization_repeats: int = 2

    # Playback-aware integration
    integration_mode: str = "auto"
    predictive_target_lead_s: float = 1.5
    predictive_min_lead_s: float = 0.35
    browser_ipc_path: str = "~/.subtitle-ai/v3.sock"
    browser_audio_host: str = "127.0.0.1"
    browser_audio_port: int = 8765

    # Native streaming ASR
    stream_length_ms: int = 5000
    stream_step_ms: int = 700
    stream_threads: int = 4

    def normalized(self) -> "Settings":
        self.overlay_width = max(480, min(1800, int(self.overlay_width)))
        self.font_size = max(16, min(72, int(self.font_size)))
        self.background_opacity = max(20, min(100, int(self.background_opacity)))
        self.max_lines = max(1, min(4, int(self.max_lines)))
        self.reading_ms = max(800, min(6000, int(self.reading_ms)))
        self.stream_hop_ms = max(80, min(300, int(self.stream_hop_ms)))
        self.stream_start_ms = max(350, min(1200, int(self.stream_start_ms)))
        self.stream_context_ms = max(900, min(3000, int(self.stream_context_ms)))
        self.stream_max_ms = max(self.stream_context_ms, min(5000, int(self.stream_max_ms)))
        self.stream_silence_ms = max(100, min(500, int(self.stream_silence_ms)))
        self.stream_min_speech_ms = max(100, min(1000, int(self.stream_min_speech_ms)))
        self.stream_inference_ms = max(180, min(1000, int(self.stream_inference_ms)))
        self.stabilization_repeats = max(1, min(3, int(self.stabilization_repeats)))
        self.beam_size = max(1, min(5, int(self.beam_size)))
        if self.asr_engine not in ("whispercpp_stream", "faster_whisper"):
            self.asr_engine = "faster_whisper"
        self.stream_length_ms = max(2000, min(15000, int(self.stream_length_ms)))
        self.stream_step_ms = max(500, min(2000, int(self.stream_step_ms)))
        self.stream_threads = max(1, min(16, int(self.stream_threads)))
        if self.integration_mode not in ("auto", "universal", "predictive"):
            self.integration_mode = "auto"
        self.predictive_target_lead_s = max(0.5, min(5.0, float(self.predictive_target_lead_s)))
        self.predictive_min_lead_s = max(0.15, min(self.predictive_target_lead_s, float(self.predictive_min_lead_s)))
        self.browser_audio_port = max(1024, min(65535, int(self.browser_audio_port)))
        self.config_version = CONFIG_VERSION
        return self

    def save(self) -> None:
        path = Path(
            os.getenv("SUBTITLE_AI_CONFIG", "~/.subtitle-ai/settings.json")
        ).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = asdict(self.normalized())

        # Atomic replace: a crash during save cannot leave a half-written JSON file.
        fd, tmp_name = tempfile.mkstemp(prefix=".settings-", suffix=".json", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2)
                fh.write("\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_name, path)
        finally:
            try:
                os.unlink(tmp_name)
            except FileNotFoundError:
                pass

    @classmethod
    def load(cls) -> "Settings":
        path = Path(
            os.getenv("SUBTITLE_AI_CONFIG", "~/.subtitle-ai/settings.json")
        ).expanduser()
        if not path.exists():
            return cls().normalized()

        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return cls().normalized()

            # Legacy builds promoted tiny to base because tiny was only used for
            # pipeline bring-up. Keep an explicit user selection unchanged.
            if data.get("config_version", 0) < 2 and data.get("whisper_model") == "tiny":
                data["whisper_model"] = "base"
            if data.get("config_version", 0) < 3:
                data.setdefault("asr_engine", "faster_whisper")

            fields = cls.__dataclass_fields__
            cleaned = {k: v for k, v in data.items() if k in fields}
            return cls(**cleaned).normalized()
        except Exception:
            return cls().normalized()
