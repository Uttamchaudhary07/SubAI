from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Callable


class WhisperCppStreamingError(RuntimeError):
    pass


@dataclass(frozen=True)
class StreamDevice:
    index: int
    name: str


def available_stream_devices() -> list[StreamDevice]:
    try:
        from whispercpp import utils
    except Exception as exc:
        raise WhisperCppStreamingError(
            "Native streaming backend is not installed. "
            "Install whispercpp from its current GitHub source."
        ) from exc

    raw = utils.available_audio_devices()
    result = []
    for i, item in enumerate(raw or []):
        if isinstance(item, dict):
            idx = int(item.get("index", item.get("id", i)))
            name = str(item.get("name", item))
        else:
            idx = i
            name = str(item)
        result.append(StreamDevice(idx, name))
    return result


def resolve_stream_device(sounddevice_index: int | None) -> int:
    try:
        import sounddevice as sd
        wanted = str(sd.query_devices(sounddevice_index).get("name", "")).strip().casefold()
    except Exception:
        wanted = ""

    devices = available_stream_devices()
    if wanted:
        for d in devices:
            if d.name.strip().casefold() == wanted:
                return d.index
        for d in devices:
            dn = d.name.strip().casefold()
            if wanted in dn or dn in wanted:
                return d.index

    if sounddevice_index is None and devices:
        return devices[0].index

    names = ", ".join(f"{d.index}:{d.name}" for d in devices)
    raise WhisperCppStreamingError(
        f"Could not map the selected audio source to whispercpp. "
        f"Available native devices: {names or 'none'}"
    )


class WhisperCppStreamingSession:
    """Native whisper.cpp streaming session.

    Python does not assemble rolling ASR windows here. whisper.cpp owns the
    continuous capture/stream loop and invokes the segment callback as
    recognition becomes available.
    """

    name = "whisper.cpp native stream"

    def __init__(
        self,
        model_name: str,
        input_language: str,
        subtitle_language: str,
        sounddevice_index: int | None,
        length_ms: int = 5000,
        step_ms: int = 700,
        threads: int = 4,
        on_text: Callable[[str, str], None] | None = None,
        on_status: Callable[[str], None] | None = None,
    ):
        self.model_name = model_name
        self.input_language = input_language
        self.subtitle_language = subtitle_language
        self.sounddevice_index = sounddevice_index
        self.length_ms = int(length_ms)
        self.step_ms = int(step_ms)
        self.threads = int(threads)
        self.on_text = on_text
        self.on_status = on_status
        self._thread = None
        self._stop = threading.Event()
        self._whisper = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run,
            name="whispercpp-native-stream",
            daemon=True,
        )
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.5)
        self._thread = None
        self._whisper = None

    def _run(self):
        started = time.perf_counter()
        try:
            from whispercpp import Whisper, audio

            self._status("Loading native Whisper stream…")
            self._whisper = Whisper.from_pretrained(self.model_name)
            params = self._whisper.params

            self._set(params, "print_progress", False)
            self._set(params, "print_realtime", False)
            self._set(params, "print_timestamps", False)
            self._set(params, "n_threads", self.threads)
            self._set(params, "no_context", False)
            self._set(params, "single_segment", False)
            self._set(params, "no_timestamps", True)

            lang = self.input_language
            self._set(
                params,
                "language",
                "auto" if lang in ("auto", "", "original") else lang,
            )
            self._set(
                params,
                "translate",
                self.subtitle_language == "en" and lang != "en",
            )

            device_id = resolve_stream_device(self.sounddevice_index)
            self._status(
                f"Native streaming ASR · {self.model_name} · device {device_id}"
            )

            capture = audio.AudioCapture(self.length_ms)
            if not capture.init_device(device_id, 16000):
                raise WhisperCppStreamingError(
                    f"whispercpp could not open native audio device {device_id}"
                )

            def on_new_segment(ctx, n_new, _data=None):
                try:
                    total = int(ctx.full_n_segments())
                    begin = max(0, total - int(n_new))
                    for i in range(begin, total):
                        text = " ".join(
                            str(ctx.full_get_segment_text(i) or "").split()
                        )
                        if text and self.on_text:
                            self.on_text(text, self.input_language)
                except Exception as exc:
                    self._status(f"Stream callback error: {exc}")

            try:
                params.on_new_segment(on_new_segment, None)
            except TypeError:
                params.on_new_segment(on_new_segment)

            capture.stream_transcribe(
                self._whisper.context,
                params,
                length_ms=self.length_ms,
                step_ms=self.step_ms,
            )

            elapsed = (time.perf_counter() - started) * 1000
            self._status(f"Native stream stopped · startup {elapsed:.0f} ms")
        except Exception as exc:
            self._status(f"Native streaming error: {exc}")
        finally:
            self._whisper = None

    @staticmethod
    def _set(params, name, value):
        try:
            setattr(params, name, value)
        except Exception:
            pass

    def _status(self, text):
        if self.on_status:
            self.on_status(str(text))


def is_available() -> bool:
    try:
        import whispercpp
        return True
    except Exception:
        return False
