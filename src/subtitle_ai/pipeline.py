from __future__ import annotations

import queue
import threading
import time
import re
import numpy as np
from dataclasses import dataclass

from .asr.vad import SpeechGate
from .asr.whisper import WhisperEngine
from .translation.providers import make_provider


@dataclass(frozen=True)
class Subtitle:
    text: str
    language: str
    original: str


def normalize_text(text: str) -> str:
    return " ".join(str(text).replace("\n", " ").split()).strip()


def word_tokens(text: str) -> list[str]:
    # Keep punctuation attached for natural display while making comparison
    # case-insensitive.
    return [x for x in normalize_text(text).split(" ") if x]


def suffix_prefix_overlap(previous: list[str], current: list[str], max_words: int = 18) -> int:
    """Return the largest suffix(previous) == prefix(current) overlap."""
    previous = previous[-max_words:]
    current = current[:max_words]
    best = 0
    limit = min(len(previous), len(current))
    for n in range(1, limit + 1):
        if [x.lower() for x in previous[-n:]] == [x.lower() for x in current[:n]]:
            best = n
    return best


class WordStabilizer:
    """Stabilize rolling hypotheses without requiring whole-sentence waits."""

    def __init__(self, repeat_required: int = 2):
        self.previous: list[str] = []
        self.stable: list[str] = []
        self.repeat_required = max(1, int(repeat_required))
        self._candidate: list[str] = []
        self._candidate_count = 0

    def update(self, text: str) -> tuple[str, str]:
        current = word_tokens(text)
        if not current:
            return "", ""

        if current == self._candidate:
            self._candidate_count += 1
        else:
            self._candidate = current
            self._candidate_count = 1

        if self._candidate_count >= self.repeat_required:
            self.stable = current[:]
        elif self.previous:
            overlap = suffix_prefix_overlap(self.previous, current)
            prefix_len = min(len(self.previous), len(current))
            common = 0
            while common < prefix_len and self.previous[common].lower() == current[common].lower():
                common += 1
            if common:
                self.stable = current[:common]
            elif overlap:
                self.stable = current[:max(0, len(current) - overlap)]

        self.previous = current
        return normalize_text(" ".join(self.stable)), normalize_text(" ".join(current))

    def reset(self):
        self.previous = []
        self.stable = []
        self._candidate = []
        self._candidate_count = 0


class RingBuffer:
    """Single-owner fixed-capacity float32 ring buffer.

    Only the pipeline worker mutates it, so no lock is required on the hot path.
    """

    def __init__(self, capacity: int):
        self.capacity = int(capacity)
        self.data = np.zeros(self.capacity, dtype=np.float32)
        self.write = 0
        self.size = 0

    def append(self, x: np.ndarray):
        x = np.asarray(x, dtype=np.float32).reshape(-1)
        if not x.size:
            return
        if len(x) >= self.capacity:
            x = x[-self.capacity:]
        n = len(x)
        end = self.write + n
        if end <= self.capacity:
            self.data[self.write:end] = x
        else:
            first = self.capacity - self.write
            self.data[self.write:] = x[:first]
            self.data[: end - self.capacity] = x[first:]
        self.write = end % self.capacity
        self.size = min(self.capacity, self.size + n)

    def tail(self, n: int) -> np.ndarray:
        n = min(int(n), self.size)
        if n <= 0:
            return np.zeros(0, dtype=np.float32)
        start = (self.write - n) % self.capacity
        end = start + n
        if end <= self.capacity:
            return self.data[start:end].copy()
        return np.concatenate((self.data[start:], self.data[:end - self.capacity])).copy()

    def clear(self):
        self.write = 0
        self.size = 0


class SubtitlePipeline:
    """Bounded, low-latency live subtitle engine.

    Design rules:
      * the PortAudio callback never blocks;
      * the queue is bounded;
      * the ASR worker is single-flight;
      * rolling context is bounded;
      * old audio is dropped under backpressure;
      * rolling hypotheses are stabilized/merged;
      * ASR resources are explicitly closed on stop.
    """

    def __init__(self, settings, emit, level_emit=None, status_emit=None, event_emit=None, media_time_fn=None):
        self.s = settings.normalized()
        self.emit = emit
        self.level_emit = level_emit
        self.status_emit = status_emit
        self.event_emit = event_emit
        self.media_time_fn = media_time_fn

        self.q = queue.Queue(maxsize=32)
        self.stop_event = threading.Event()
        self.thread = None
        self.vad = SpeechGate(self.s.sample_rate)
        self.asr = None
        self.translator = make_provider(
            self.s.translation_provider,
            self.s.translation_endpoint,
        )

        sr = self.s.sample_rate
        capacity = int(self.s.stream_max_ms * sr / 1000)
        self.buffer = RingBuffer(max(capacity, sr))
        self.hop_samples = int(self.s.stream_hop_ms * sr / 1000)
        self.start_samples = int(self.s.stream_start_ms * sr / 1000)
        self.context_samples = int(self.s.stream_context_ms * sr / 1000)
        self.max_samples = int(self.s.stream_max_ms * sr / 1000)

        self.silence_flush = self.s.stream_silence_ms / 1000.0
        self.min_speech = self.s.stream_min_speech_ms / 1000.0
        self.inference_interval = self.s.stream_inference_ms / 1000.0

        self.speech_seen = False
        self.speech_start = 0.0
        self.last_voice_time = 0.0
        self.last_inference = 0.0

        self.stabilizer = WordStabilizer(self.s.stabilization_repeats)
        self._last_visible = ""
        self._last_original = ""
        self._last_language = "unknown"
        self._detected_language = None

        self._metrics = {
            "audio_seconds": 0.0,
            "dropped_audio_chunks": 0,
            "asr_calls": 0,
            "subtitle_count": 0,
            "last_asr_ms": 0.0,
            "avg_asr_ms": 0.0,
            "queue_depth": 0,
            "buffer_ms": 0.0,
            "first_audio_at": None,
            "first_subtitle_at": None,
        }
        self._metrics_lock = threading.Lock()

    @property
    def metrics(self):
        with self._metrics_lock:
            return dict(self._metrics)

    def _metric(self, key, value=None, add=0):
        with self._metrics_lock:
            if value is not None:
                self._metrics[key] = value
            if add:
                self._metrics[key] = self._metrics.get(key, 0) + add

    def start(self):
        self._status("Loading ASR model…")
        self.asr = WhisperEngine(
            self.s.whisper_model,
            self.s.whisper_device,
            self.s.compute_type,
            self.s.beam_size,
        )
        self._status("Warming ASR model…")
        self.asr.warmup()

        self.stop_event.clear()
        self.thread = threading.Thread(
            target=self._run,
            name="subtitle-asr-worker",
            daemon=True,
        )
        self.thread.start()
        backend = getattr(self.asr, "name", "ASR")
        vad = "Silero VAD" if self.vad.using_silero else "energy fallback"
        self._status(f"Live · {backend} · {vad}")

    def push(self, audio):
        if self.stop_event.is_set():
            return
        x = np.asarray(audio, dtype=np.float32).reshape(-1)
        if not x.size:
            return

        rms = float(np.sqrt(np.mean(x * x) + 1e-12))
        level = min(1.0, rms * 18.0)
        if self.level_emit is not None:
            # The level meter is UI feedback only; do not use it as VAD state.
            self.level_emit(level)

        self._metric("audio_seconds", add=len(x) / self.s.sample_rate)
        self._metric("queue_depth", value=self.q.qsize())

        try:
            self.q.put_nowait(x)
        except queue.Full:
            try:
                self.q.get_nowait()
            except queue.Empty:
                pass
            try:
                self.q.put_nowait(x)
            except queue.Full:
                pass
            self._metric("dropped_audio_chunks", add=1)

    def stop(self):
        self.stop_event.set()
        try:
            self.q.put_nowait(np.zeros(1, dtype=np.float32))
        except queue.Full:
            pass

        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2.0)
        self.thread = None

        if self.asr:
            try:
                self.asr.close()
            finally:
                self.asr = None

        self.buffer.clear()
        self.stabilizer.reset()
        self.speech_seen = False

    def _run(self):
        while not self.stop_event.is_set():
            try:
                audio = self.q.get(timeout=0.05)
            except queue.Empty:
                continue

            if self.stop_event.is_set():
                break

            self.buffer.append(audio)
            now = time.monotonic()
            self._metric("queue_depth", value=self.q.qsize())
            self._metric("buffer_ms", value=self.buffer.size * 1000.0 / self.s.sample_rate)

            hop = self.buffer.tail(max(self.hop_samples, self.s.sample_rate // 20))
            voice = self.vad.has_speech(hop)

            if voice:
                if not self.speech_seen:
                    self.speech_seen = True
                    self.speech_start = now
                    self.stabilizer.reset()
                    self._detected_language = None
                    self._last_original = ""
                self.last_voice_time = now

            if not self.speech_seen:
                continue

            speech_age = now - self.speech_start
            silence_age = now - self.last_voice_time

            if (
                self.buffer.size >= self.start_samples
                and now - self.last_inference >= self.inference_interval
            ):
                self._transcribe(self.buffer.tail(self.context_samples))
                self.last_inference = time.monotonic()

            speech_ended = silence_age >= self.silence_flush
            hard_limit = self.buffer.size >= self.max_samples

            if speech_ended and speech_age >= self.min_speech:
                if self.buffer.size >= self.start_samples:
                    self._transcribe(self.buffer.tail(self.context_samples))
                self.buffer.clear()
                self.speech_seen = False
                self.stabilizer.reset()
                self._last_original = ""
            elif hard_limit:
                # Retain a short tail to bridge a long sentence without allowing
                # the context or inference cost to grow forever.
                tail = self.buffer.tail(max(self.context_samples // 2, self.start_samples))
                self.buffer = RingBuffer(self.max_samples)
                self.buffer.append(tail)

    def _transcribe(self, audio):
        if self.stop_event.is_set() or self.asr is None:
            return

        try:
            self._status("Transcribing…")
            prepared = self._prepare_asr_audio(audio)
            started = time.perf_counter()
            lang_for_asr = self.s.input_language
            if self.s.input_language == "auto" and self._detected_language:
                lang_for_asr = self._detected_language
            result = self.asr.transcribe_result(
                prepared,
                lang_for_asr,
                self.s.subtitle_language,
                self._last_original,
            )
            elapsed = (time.perf_counter() - started) * 1000.0

            text = normalize_text(result.text)
            if not text:
                self._status("Listening")
                return

            self._metric("asr_calls", add=1)
            self._metric("last_asr_ms", value=elapsed)
            with self._metrics_lock:
                prev = self._metrics["avg_asr_ms"]
                calls = self._metrics["asr_calls"]
                self._metrics["avg_asr_ms"] = ((prev * (calls - 1)) + elapsed) / calls

            lang = result.language or "unknown"
            if self.s.input_language == "auto" and lang not in ("unknown", ""):
                self._detected_language = lang
            # Do NOT display only the stabilizer's common prefix here.
            # That was the source of dropped connecting words such as:
            #   "France" -> "France to Spain"
            # becoming only "France".
            #
            # The ASR window is a hypothesis. Display the newest hypothesis and
            # use the merger only to bridge window shifts / suppress regressions.
            # Stabilization remains available for future commit/rollback logic,
            # but it must never truncate the live hypothesis.
            _stable, _partial = self.stabilizer.update(text)
            visible = self._merge_hypothesis(text)
            if len(word_tokens(visible)) < 1:
                return

            target = self.s.subtitle_language
            if target in ("original", "auto", lang, "unknown"):
                out = visible
            elif target == "en":
                # Native Whisper translation already happens in the backend.
                out = visible
            else:
                out = self.translator.translate(visible, lang, target)

            out = normalize_text(out)
            if not out:
                return

            if out.casefold() == self._last_visible.casefold():
                return

            self._last_visible = out
            self._last_original = text
            self._last_language = lang
            self._metric("subtitle_count", add=1)
            if self.metrics["first_subtitle_at"] is None:
                self._metric("first_subtitle_at", value=time.monotonic())
            self.emit(out)
            if self.event_emit is not None:
                media_time = self.media_time_fn() if self.media_time_fn is not None else None
                self.event_emit({
                    "type": "subtitle.event",
                    "text": out,
                    "original": visible,
                    "language": lang,
                    "media_time": media_time,
                    "inference_ms": elapsed,
                })
            self._status(f"Live · {elapsed:.0f} ms ASR")

        except Exception as exc:
            self._status(f"Transcription error: {exc}")

    def _merge_hypothesis(self, current: str) -> str:
        current_words = word_tokens(current)
        previous_words = word_tokens(self._last_visible)
        if not previous_words:
            return current

        # If the new rolling hypothesis is already a longer version of what
        # we're displaying, replace it. Otherwise merge only a suffix/prefix
        # overlap to avoid "we should / we should go" duplication.
        prev_lower = [x.casefold() for x in previous_words]
        cur_lower = [x.casefold() for x in current_words]

        # A longer hypothesis that preserves the previous prefix should replace
        # the previous display immediately.
        if len(current_words) >= len(previous_words) and cur_lower[:len(prev_lower)] == prev_lower:
            return current

        # If the decoder temporarily returns only a suffix of the previous
        # rolling context, do not throw away already-visible words.
        if len(current_words) < len(previous_words):
            if cur_lower == prev_lower[-len(cur_lower):]:
                return normalize_text(" ".join(previous_words))
            if cur_lower and cur_lower[0] in prev_lower:
                for i in range(len(prev_lower)):
                    if prev_lower[i:] == cur_lower:
                        return normalize_text(" ".join(previous_words))
            # Otherwise it is safer to use the new hypothesis than to repeat
            # unrelated old words.

        overlap = suffix_prefix_overlap(previous_words, current_words)
        if overlap:
            merged = previous_words + current_words[overlap:]
            return normalize_text(" ".join(merged))

        # Independent hypothesis: replace rather than fabricate a sentence.
        return current

    def _prepare_asr_audio(self, audio):
        x = np.asarray(audio, dtype=np.float32).reshape(-1)
        if not x.size:
            return x
        rms = float(np.sqrt(np.mean(x * x) + 1e-12))
        if 0.0015 <= rms < 0.03:
            gain = min(5.0, 0.03 / max(rms, 1e-6))
            x = np.clip(x * gain, -1.0, 1.0)
        return x

    def _status(self, text):
        if self.status_emit:
            self.status_emit(text)
