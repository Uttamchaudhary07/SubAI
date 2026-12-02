from __future__ import annotations

import sys

import numpy as np
from PySide6.QtCore import QObject, Signal, Slot

from .audio.sounddevice_source import SoundDeviceSource
from .audio.windows_loopback import WindowsLoopbackSource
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

    def set_media_time_provider(self, provider):
        """Set the callable used to retrieve the current media position.

        Called directly from main.py before moveToThread() — not via a signal
        connection.  No @Slot decorator is needed (F-20).
        """
        self._media_time_fn = provider

    def push_external_audio(self, audio):
        if self.pipeline is not None:
            self.pipeline.push(audio)

    @Slot(str, str)
    def update_languages(self, input_lang: str, subtitle_lang: str):
        self.s.input_language = input_lang
        self.s.subtitle_language = subtitle_lang
        if self.pipeline is not None:
            self.pipeline.set_languages(input_lang, subtitle_lang)
        auto_language = input_lang in ("auto", "", "original")
        self.status.emit(
            "Listening — Faster-Whisper · Auto language detection"
            if auto_language else f"Listening — Faster-Whisper · {input_lang.upper()}"
        )

    def set_external_audio_mode(self, enabled: bool):
        if self.native_stream is not None:
            # Native ASR continues to capture system audio via BlackHole.
            return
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

    def _emit_native_level(self, audio):
        rms = float(np.sqrt(np.mean(audio * audio) + 1e-12)) if len(audio) else 0.0
        self.level.emit(min(1.0, rms * 18.0))

    @Slot()
    def start(self):
        try:
            auto_language = self.s.input_language in ("auto", "", "original")
            if sys.platform != "win32" and self.s.asr_engine == "whispercpp_stream" and not auto_language:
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
                # whispercpp does not expose captured PCM levels. Mirror the
                # selected input with a lightweight stream for the UI meter.
                self.audio = SoundDeviceSource(
                    self.s.audio_device,
                    self.s.audio_loopback,
                    self.s.sample_rate,
                )
                self.audio.start(self._emit_native_level)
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

            if sys.platform == "win32":
                self.audio = WindowsLoopbackSource(self.s.audio_device, self.s.sample_rate)
            else:
                self.audio = SoundDeviceSource(
                    self.s.audio_device,
                    self.s.audio_loopback,
                    self.s.sample_rate,
                )
            self.audio.start(self.pipeline.push)

            self.ready.emit()
            self.status.emit(
                "Listening — Faster-Whisper · Auto language detection"
                if auto_language else "Listening — Faster-Whisper"
            )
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
        # Stop audio capture first so no new data enters the pipeline
        # while it is shutting down.
        if self.audio:
            self.audio.stop()
            self.audio.close()
            self.audio = None
        # Stop the native streaming session (blocks up to 2.5 s for the
        # native stream_transcribe call to return).
        if self.native_stream:
            self.native_stream.stop()
            self.native_stream = None
        # Stop the Python pipeline (blocks up to 5 s for ASR inference).
        if self.pipeline:
            self.pipeline.stop()
            self.pipeline = None
        # Clear the media-time callback after both audio sources are gone.
        self._media_time_fn = None
