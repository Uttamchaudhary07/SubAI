from __future__ import annotations

from PySide6.QtCore import QObject, Signal, Slot

from .audio.sounddevice_source import SoundDeviceSource
from .pipeline import SubtitlePipeline
from .asr.whispercpp_stream import WhisperCppStreamingSession, is_available as native_stream_available


class EngineWorker(QObject):
    ready = Signal()
    error = Signal(str)
    subtitle = Signal(str)
    subtitle_event = Signal(object)
    level = Signal(float)
    status = Signal(str)
    stopped = Signal()

    def __init__(self, settings):
        super().__init__()
        self.s = settings
        self.audio = None
        self.pipeline = None
        self.native_stream = None
        self._media_time_fn = None

    @Slot()
    def set_media_time_provider(self, provider):
        self._media_time_fn = provider

    def push_external_audio(self, audio):
        if self.pipeline is not None:
            self.pipeline.push(audio)

    def set_external_audio_mode(self, enabled: bool):
        if self.audio is None:
            return
        if enabled:
            self.audio.stop()
        else:
            try:
                self.audio.start(self.pipeline.push)
            except Exception as exc:
                self.status.emit(f"System audio restart failed: {exc}")

    def _emit_native_text(self, text, language):
        self.subtitle.emit(text)
        try:
            self.subtitle_event.emit({
                "type": "subtitle.event",
                "text": text,
                "original": text,
                "language": language,
                "media_time": self._media_time_fn() if self._media_time_fn else None,
                "inference_ms": None,
            })
        except Exception:
            pass

    @Slot()
    def start(self):
        try:
            if self.s.asr_engine == "whispercpp_stream":
                if not native_stream_available():
                    raise RuntimeError(
                        "Native streaming ASR is not installed.\n\n"
                        "Run:\n"
                        "python -m pip install git+https://github.com/aarnphm/whispercpp.git\n\n"
                        "On macOS also run:\n"
                        "brew install sdl2"
                    )

                self.native_stream = WhisperCppStreamingSession(
                    self.s.whisper_model,
                    self.s.input_language,
                    self.s.subtitle_language,
                    self.s.audio_device,
                    length_ms=self.s.stream_length_ms,
                    step_ms=self.s.stream_step_ms,
                    threads=self.s.stream_threads,
                    on_text=lambda text, language: self._emit_native_text(text, language),
                    on_status=self.status.emit,
                )
                self.native_stream.start()
                self.ready.emit()
                self.status.emit("Listening — native streaming ASR")
                return

            self.pipeline = SubtitlePipeline(
                self.s,
                self.subtitle.emit,
                self.level.emit,
                self.status.emit,
                self.subtitle_event.emit,
                self._media_time_fn,
            )
            self.pipeline.start()

            self.audio = SoundDeviceSource(
                self.s.audio_device,
                self.s.audio_loopback,
                self.s.sample_rate,
            )
            self.audio.start(self.pipeline.push)

            self.ready.emit()
            self.status.emit("Listening — fallback ASR")
        except Exception as exc:
            self._cleanup()
            self.error.emit(str(exc))

    @Slot()
    def stop(self):
        try:
            self._cleanup()
        except Exception as exc:
            self.error.emit(str(exc))
        finally:
            self.stopped.emit()

    def _cleanup(self):
        if self.audio:
            self.audio.stop()
            self.audio.close()
            self.audio = None
        if self.native_stream:
            self.native_stream.stop()
            self.native_stream = None
        self._media_time_fn = None
        if self.pipeline:
            self.pipeline.stop()
            self.pipeline = None
        self.native_stream = None
        self._media_time_fn = None
