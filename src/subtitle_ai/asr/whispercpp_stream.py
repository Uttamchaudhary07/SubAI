from __future__ import annotations

import ctypes
import multiprocessing
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.request import Request, urlopen


class WhisperCppStreamingError(RuntimeError):
    pass


@dataclass(frozen=True)
class StreamDevice:
    index: int
    name: str


def _use_public_model_urls(utils) -> None:
    """Correct the legacy dataset URLs shipped by whispercpp 0.0.17."""
    legacy = "https://huggingface.co/datasets/ggerganov/whisper.cpp"
    public = "https://huggingface.co/ggerganov/whisper.cpp"
    for name, url in utils.MODELS_URL.items():
        if url.startswith(legacy):
            utils.MODELS_URL[name] = public + url[len(legacy):]


def _ensure_complete_model(utils, model_name: str, status=None) -> Path:
    """Download/resume a model under a lock, exposing only a complete file."""
    model_dir = Path(utils._data_home) / "whispercpp"
    model_dir.mkdir(parents=True, exist_ok=True)
    model_path = model_dir / f"ggml-{model_name}.bin"
    partial_path = model_path.with_suffix(".bin.part")
    lock_path = model_path.with_suffix(".bin.lock")
    size_path = model_path.with_suffix(".bin.size")
    url = utils.MODELS_URL[model_name]

    import fcntl

    with lock_path.open("a+b") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        # A previously verified local model should work without the network.
        try:
            verified_size = int(size_path.read_text())
        except (OSError, ValueError):
            verified_size = 0
        if verified_size > 0 and model_path.exists() and model_path.stat().st_size == verified_size:
            return model_path
        with urlopen(Request(url, method="HEAD"), timeout=30) as response:
            expected = int(response.headers["Content-Length"])

        if model_path.exists() and model_path.stat().st_size == expected:
            size_path.write_text(str(expected))
            return model_path

        if model_path.exists():
            if not partial_path.exists() or model_path.stat().st_size > partial_path.stat().st_size:
                os.replace(model_path, partial_path)
            else:
                model_path.unlink()

        downloaded = partial_path.stat().st_size if partial_path.exists() else 0
        headers = {"Range": f"bytes={downloaded}-"} if downloaded else {}
        with urlopen(Request(url, headers=headers), timeout=60) as response:
            append = downloaded > 0 and getattr(response, "status", None) == 206
            if not append:
                downloaded = 0
            mode = "ab" if append else "wb"
            with partial_path.open(mode) as output:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)
                    downloaded += len(chunk)
                    if status and downloaded % (32 * 1024 * 1024) < len(chunk):
                        status(f"Downloading {model_name} model… {downloaded * 100 // expected}%")

        actual = partial_path.stat().st_size
        if actual != expected:
            raise WhisperCppStreamingError(
                f"Native model download incomplete ({actual} of {expected} bytes). Retry Start."
            )
        os.replace(partial_path, model_path)
        size_path.write_text(str(expected))
        return model_path


def available_stream_devices() -> list[StreamDevice]:
    try:
        from whispercpp import audio, utils
    except Exception as exc:
        raise WhisperCppStreamingError(
            "Native streaming backend is not installed. "
            "Install whispercpp from its current GitHub source."
        ) from exc

    raw = utils.available_audio_devices()
    # Query the same SDL instance used by whispercpp; its numeric list omits
    # names and is not interchangeable with PortAudio device indices.
    sdl = ctypes.CDLL(audio.__file__)
    get_name = sdl.SDL_GetAudioDeviceName
    get_name.argtypes = [ctypes.c_int, ctypes.c_int]
    get_name.restype = ctypes.c_char_p
    result = []
    for i, item in enumerate(raw or []):
        if isinstance(item, dict):
            idx = int(item.get("index", item.get("id", i)))
            name = str(item.get("name", item))
        else:
            idx = int(item)
            raw_name = get_name(idx, 1)
            name = raw_name.decode("utf-8") if raw_name else ""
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
            if dn and not dn.isdigit() and (wanted in dn or dn in wanted):
                return d.index

    names = ", ".join(f"{d.index}:{d.name}" for d in devices)
    raise WhisperCppStreamingError(
        f"Could not map the selected audio source to whispercpp. "
        f"Available native devices: {names or 'none'}"
    )


def _run_native_stream(config: dict, events) -> None:
    """Run whispercpp outside the UI process.

    whispercpp 0.0.17's ``stream_transcribe`` binding does not release the
    Python GIL while its continuous C++ loop is active. A Python thread would
    therefore freeze Qt, including the Stop button and window close handling.
    """
    started = time.perf_counter()
    try:
        if config["input_language"] in ("auto", "", "original"):
            raise WhisperCppStreamingError(
                "Native SDL streaming needs a fixed input language. "
                "Use Faster-Whisper for Auto detect."
            )
        from whispercpp import Whisper, audio, utils

        events.send(("status", "Loading native Whisper stream…"))
        _use_public_model_urls(utils)
        _ensure_complete_model(
            utils,
            config["model_name"],
            lambda text: events.send(("status", text)),
        )
        whisper = Whisper.from_pretrained(config["model_name"])
        params = whisper.params

        for method, attribute, value in (
            ("with_print_progress", "print_progress", False),
            ("with_print_realtime", "print_realtime", False),
            ("with_print_timestamps", "print_timestamps", False),
            ("with_num_threads", "num_threads", config["threads"]),
            ("with_no_context", "no_context", True),
            ("with_single_segment", "single_segment", False),
            ("with_suppress_blank", "suppress_blank", True),
            ("with_suppress_non_speech_tokens", "suppress_non_speech_tokens", True),
            ("with_no_speech_threshold", "no_speech_threshold", 0.6),
        ):
            try:
                getattr(params, method)(value)
            except Exception:
                try:
                    setattr(params, attribute, value)
                except Exception:
                    pass

        language = config["input_language"]
        native_language = "auto" if language in ("auto", "", "original") else language
        translate = config["subtitle_language"] == "en" and native_language != "en"
        try:
            params.with_language(native_language)
        except Exception:
            params.language = native_language
        try:
            params.with_translate(translate)
        except Exception:
            params.translate = translate

        device_id = resolve_stream_device(config["sounddevice_index"])
        import sounddevice as sd
        device_name = sd.query_devices(config["sounddevice_index"])["name"]

        capture = audio.AudioCapture(config["length_ms"])
        if not capture.init_device(device_id, 16000):
            raise WhisperCppStreamingError(
                f"whispercpp could not open native audio device {device_id}"
            )
        events.send(("status", f"Native streaming ASR · {config['model_name']} · {device_name}"))

        def on_new_segment(ctx, n_new, _data=None):
            try:
                total = int(ctx.full_n_segments())
                begin = max(0, total - int(n_new))
                for i in range(begin, total):
                    text = " ".join(
                        str(ctx.full_get_segment_text(i) or "").split()
                    )
                    if text and text.casefold() not in {
                        "[ silence ]", "[silence]", "[ blank_audio ]", "[blank_audio]"
                    }:
                        events.send(("text", text, native_language))
            except Exception as exc:
                events.send(("status", f"Stream callback error: {exc}"))

        try:
            params.on_new_segment(on_new_segment, None)
        except TypeError:
            params.on_new_segment(on_new_segment)

        capture.stream_transcribe(
            whisper.context,
            params,
            length_ms=config["length_ms"],
            # The legacy loop keeps only the last step plus one previous step.
            # Sub-second steps starve multilingual recognition of context.
            step_ms=max(3000, config["step_ms"]),
            language=native_language,
            translate=translate,
            n_threads=config["threads"],
            no_context=True,
            max_tokens=128,
        )

        elapsed = (time.perf_counter() - started) * 1000
        events.send(("status", f"Native stream stopped · startup {elapsed:.0f} ms"))
    except Exception as exc:
        events.send(("status", f"Native streaming error: {exc}"))
    finally:
        try:
            events.send(("stopped",))
        except (BrokenPipeError, EOFError, OSError):
            pass
        events.close()


class WhisperCppStreamingSession:
    """Responsive process wrapper around whisper.cpp's native stream loop."""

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
        self._process = None
        self._monitor_thread = None
        self._events = None

    def start(self):
        if self._process and self._process.is_alive():
            return
        context = multiprocessing.get_context("spawn")
        # Queue.put() relies on a Python feeder thread. The native stream holds
        # the GIL, so callback messages can stay buffered forever. A one-way
        # Pipe sends each callback synchronously.
        self._events, sender = context.Pipe(duplex=False)
        config = {
            "model_name": self.model_name,
            "input_language": self.input_language,
            "subtitle_language": self.subtitle_language,
            "sounddevice_index": self.sounddevice_index,
            "length_ms": self.length_ms,
            "step_ms": self.step_ms,
            "threads": self.threads,
        }
        self._process = context.Process(
            target=_run_native_stream,
            args=(config, sender),
            name="whispercpp-native-stream",
            daemon=True,
        )
        self._process.start()
        sender.close()
        self._monitor_thread = threading.Thread(
            target=self._monitor,
            args=(self._process, self._events),
            name="whispercpp-native-events",
            daemon=True,
        )
        self._monitor_thread.start()

    def stop(self):
        process = self._process
        if process and process.is_alive():
            process.terminate()
            process.join(timeout=3.0)
            if process.is_alive() and hasattr(process, "kill"):
                process.kill()
                process.join(timeout=1.0)
        self._process = None

        monitor = self._monitor_thread
        if monitor and monitor.is_alive():
            monitor.join(timeout=1.0)
        self._monitor_thread = None

        events = self._events
        self._events = None
        if events is not None:
            try:
                events.close()
            except (OSError, ValueError):
                pass

    def _monitor(self, process, events):
        while True:
            try:
                if not events.poll(0.2):
                    if not process.is_alive():
                        break
                    continue
                event = events.recv()
            except (EOFError, OSError, ValueError):
                break

            kind = event[0]
            if kind == "status":
                self._status(event[1])
            elif kind == "text" and self.on_text:
                self.on_text(event[1], event[2])
            elif kind == "stopped":
                break

    def _status(self, text):
        if self.on_status:
            self.on_status(str(text))


def is_available() -> bool:
    try:
        import whispercpp
        return True
    except Exception:
        return False
