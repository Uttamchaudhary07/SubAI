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


# Known Whisper hallucination phrases produced on near-silence or common
# YouTube audio (subscribe prompts, end cards, etc.).  Any ASR output that
# matches one of these patterns exactly (case-insensitive) is silently dropped.
# The list is deliberately short and exact — do not add partial matches.
_HALLUCINATION_BLOCKLIST: frozenset[str] = frozenset({
    "subscribe",
    "please subscribe",
    "please subscribe to my channel",
    "like and subscribe",
    "like, comment and subscribe",
    "thank you for watching",
    "thanks for watching",
    "thank you for watching!",
    "thanks for watching!",
    "don't forget to subscribe",
    "don't forget to like and subscribe",
    "subtitles by",
    "subtitles by dothraki",
    "www.mooji.org",
    "translated by",
    "transcript by",
    "transcribed by",
    "amara.org",
    "♪",
    "♪♪",
    "[music]",
    "[applause]",
    "[laughter]",
    "[ music ]",
    "[ applause ]",
})


def _has_excessive_repetition(text: str) -> bool:
    """Return True if text contains degenerate character or word repetition loops."""
    # Check if text contains CJK characters (Hiragana, Katakana, Han ideographs, Hangul)
    is_cjk = bool(re.search(r'[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]', text))
    if is_cjk:
        # Spoken Japanese/Chinese commonly repeats 1-2 morphemes/words naturally
        # (e.g. 'そうそうそうそう', 'はいはいはいはい', 'だんだんだんだん').
        # Only flag if 1 to 4 characters repeat 5+ times total (initial + 4 repeats).
        if re.search(r'([\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]{1,4}?)\1{4,}', text):
            return True
    else:
        # Non-CJK: 1 to 4 characters/syllables repeating 4+ times total (initial + 3 repeats)
        if re.search(r'(.{1,4}?)\1{3,}', text):
            return True
    # 3+ identical consecutive words
    tokens = text.strip().split()
    if len(tokens) >= 3:
        for i in range(len(tokens) - 2):
            if tokens[i].casefold() == tokens[i+1].casefold() == tokens[i+2].casefold():
                return True
    return False


def _is_hallucination(text: str) -> bool:
    """Return True if text is a known Whisper hallucination artifact or degenerate loop."""
    t = text.strip().strip(".,!?…").casefold()
    if t in _HALLUCINATION_BLOCKLIST:
        return True
    return _has_excessive_repetition(text)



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
        self.hop_samples = int(self.s.stream_hop_ms * sr / 1000)
        self.start_samples = int(self.s.stream_start_ms * sr / 1000)
        self.context_samples = int(self.s.stream_context_ms * sr / 1000)
        self.max_samples = int(self.s.stream_max_ms * sr / 1000)
        if self.s.input_language == "auto":
            self.start_samples = max(self.start_samples, 3 * sr)
            self.context_samples = max(self.context_samples, self.start_samples)
            self.max_samples = max(self.max_samples, self.context_samples + sr)
        self.buffer = RingBuffer(max(self.max_samples, sr))

        self.silence_flush = self.s.stream_silence_ms / 1000.0
        self.min_speech = self.s.stream_min_speech_ms / 1000.0
        self.inference_interval = self.s.stream_inference_ms / 1000.0

        self.speech_seen = False
        self.speech_start = 0.0
        self.last_voice_time = 0.0
        self.last_inference = 0.0

        self.stabilizer = WordStabilizer(self.s.stabilization_repeats)
        self._pending_drops = 0
        self._last_visible = ""
        self._last_original = ""
        self._last_language = "unknown"
        self._detected_language = None
        self._lang_candidate: str | None = None
        self._lang_candidate_count: int = 0

        self._last_subtitle_time = None
        self._metrics = {
            "audio_seconds": 0.0,
            "dropped_audio_chunks": 0,
            "queue_stalls": 0,
            "stalls_recovered": 0,
            "asr_calls": 0,
            "subtitle_count": 0,
            "vad_ms": 0.0,
            "last_asr_ms": 0.0,
            "avg_asr_ms": 0.0,
            "merge_ms": 0.0,
            "e2e_latency_ms": 0.0,
            "queue_depth": 0,
            "buffer_ms": 0.0,
            "time_since_last_subtitle": 0.0,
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

        # Do NOT call _metric() here: _metric() acquires _metrics_lock, which
        # involves GIL contention and a Python lock acquisition from inside the
        # PortAudio C callback thread.  This adds non-deterministic latency to
        # the real-time audio path.  Metrics are updated in _run() instead.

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
            # Record the drop on the ASR worker thread (via _run), not here.
            # Simple integer increment is lock-free and thread-safe in CPython (NF-03).
            self._pending_drops += 1

    def stop(self):
        # Signal the run loop to exit.
        self.stop_event.set()

        # Drain the queue so the worker unblocks from q.get() immediately.
        # Send a small silent sentinel to ensure the worker wakes up if it is
        # blocked on q.get(timeout=...).
        try:
            self.q.put_nowait(np.zeros(1, dtype=np.float32))
        except queue.Full:
            pass

        # Wait for the worker to exit.  ASR inference on a large model can
        # take several seconds; 5 s gives it time to finish the current window
        # without leaving a dangling thread that holds the model.
        thread_exited = True
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=5.0)
            if self.thread.is_alive():
                thread_exited = False
                # Thread did not finish in time.  Log but do not crash; the
                # thread is a daemon and will be killed at process exit.
                import logging
                logging.getLogger(__name__).warning(
                    "ASR worker thread did not stop within 5 s; "
                    "deferring ASR close to avoid tearing down active inference (NF-05)."
                )
        self.thread = None

        # Only close the ASR model if the thread has actually exited (NF-05).
        # Closing while the thread is still executing inside CTranslate2 /
        # FasterWhisper can cause a segmentation fault or native abort.
        if thread_exited and self.asr:
            try:
                self.asr.close()
            finally:
                self.asr = None

        self.buffer.clear()
        self.stabilizer.reset()
        self.speech_seen = False
        self._detected_language = None
        self._lang_candidate = None
        self._lang_candidate_count = 0

    def set_languages(self, input_lang: str, subtitle_lang: str):
        self.s.input_language = input_lang
        self.s.subtitle_language = subtitle_lang
        sr = self.s.sample_rate
        if input_lang == "auto":
            self.start_samples = max(int(self.s.stream_start_ms * sr / 1000), 3 * sr)
            self.context_samples = max(int(self.s.stream_context_ms * sr / 1000), self.start_samples)
            self.max_samples = max(int(self.s.stream_max_ms * sr / 1000), self.context_samples + sr)
            self._detected_language = None
            self._lang_candidate = None
            self._lang_candidate_count = 0
        else:
            self.start_samples = int(self.s.stream_start_ms * sr / 1000)
            self.context_samples = int(self.s.stream_context_ms * sr / 1000)
            self.max_samples = int(self.s.stream_max_ms * sr / 1000)
            self._detected_language = input_lang
            self._lang_candidate = input_lang
            self._lang_candidate_count = 2

    def _run(self):
        import logging
        log = logging.getLogger(__name__)

        while not self.stop_event.is_set():
            try:
                first_chunk = self.q.get(timeout=0.04)
            except queue.Empty:
                if self.stop_event.is_set():
                    break
                now = time.monotonic()
                if self._last_subtitle_time:
                    self._metric("time_since_last_subtitle", value=now - self._last_subtitle_time)
                continue

            if self.stop_event.is_set():
                break

            chunks = [first_chunk]
            while True:
                try:
                    chunks.append(self.q.get_nowait())
                except queue.Empty:
                    break

            # Bounded queue & fresh audio prioritization:
            # During normal ASR inference (300-800 ms), 10-30 chunks accumulate.
            # Never drop normal chunks. Only drop if queue backlog exceeds 120 chunks
            # (~3.8 s severe system stall) to prevent memory runaway.
            if len(chunks) > 120:
                dropped = len(chunks) - 50
                self._pending_drops += dropped
                chunks = chunks[-50:]
                self._metric("queue_stalls", add=1)

            total_added = 0
            for chunk in chunks:
                self.buffer.append(chunk)
                total_added += len(chunk)

            now = time.monotonic()
            if self._last_subtitle_time:
                self._metric("time_since_last_subtitle", value=now - self._last_subtitle_time)

            chunk_seconds = total_added / self.s.sample_rate
            self._metric("audio_seconds", add=chunk_seconds)
            self._metric("queue_depth", value=self.q.qsize())
            self._metric("buffer_ms", value=self.buffer.size * 1000.0 / self.s.sample_rate)

            # Drain any drop counts recorded by push()
            if self._pending_drops:
                drops = self._pending_drops
                self._pending_drops = 0
                self._metric("dropped_audio_chunks", add=drops)

            vad_t0 = time.perf_counter()
            hop = self.buffer.tail(max(self.hop_samples, self.s.sample_rate // 20))
            voice = self.vad.has_speech(hop)
            vad_dur = (time.perf_counter() - vad_t0) * 1000.0
            self._metric("vad_ms", value=vad_dur)

            if voice:
                if not self.speech_seen:
                    self.speech_seen = True
                    self.speech_start = now
                    self.stabilizer.reset()
                    self._last_original = ""
                self.last_voice_time = now

            if not self.speech_seen:
                continue

            speech_age = now - self.speech_start
            silence_age = now - self.last_voice_time

            # Reset locked language after prolonged silence (> 12 s)
            if silence_age > 12.0 and self._detected_language is not None:
                self._detected_language = None
                self._lang_candidate = None
                self._lang_candidate_count = 0

            # Rolling transcription (Items 7, 17):
            # Transcribe as soon as start_samples is reached, then continuously every inference_interval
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
                elif self.s.input_language == "auto":
                    self._status("Auto detect needs more speech — select a language for short clips")
                # Preserve a 400 ms pre-speech tail (Item 2) so the next phrase onset is not lost
                pre_tail = self.buffer.tail(int(0.4 * self.s.sample_rate))
                self.buffer.clear()
                self.buffer.append(pre_tail)
                self.speech_seen = False
                self.stabilizer.reset()
                self._last_original = ""
            elif hard_limit:
                # Retain a full context_samples tail (Item 18) to preserve words straddling boundaries
                tail = self.buffer.tail(self.context_samples)
                self.buffer = RingBuffer(self.max_samples)
                self.buffer.append(tail)

            # Stall diagnostics & auto-recovery (Items 24, 25):
            # If speech is ongoing and buffer has audio but inference hasn't run in > 3.5s
            if (
                self.speech_seen
                and (now - self.last_inference > 3.5)
                and self.buffer.size >= self.start_samples
            ):
                time_since_sub = (now - self._last_subtitle_time) if self._last_subtitle_time else 0.0
                hop_rms = float(np.sqrt(np.mean(hop * hop) + 1e-12))
                log.warning(
                    f"[STALL DIAGNOSTIC] ASR stall detected: queue_size={self.q.qsize()}, "
                    f"buffer_ms={self.buffer.size * 1000.0 / self.s.sample_rate:.0f}, "
                    f"audio_rms={hop_rms:.4f}, silence_age={silence_age:.2f}s, "
                    f"time_since_last_sub={time_since_sub:.2f}s, "
                    f"last_asr_ms={self._metrics.get('last_asr_ms', 0):.0f}"
                )
                self._metric("stalls_recovered", add=1)
                self.last_inference = now
                self._transcribe(self.buffer.tail(self.context_samples))

    def _transcribe(self, audio):
        if self.stop_event.is_set() or self.asr is None:
            return

        try:
            self._status("Transcribing…")
            prepared = self._prepare_asr_audio(audio)
            started = time.perf_counter()

            # Auto must inspect current audio, including after a video/language
            # change. Forcing the old detected ID makes change detection impossible.
            lang_for_asr = self.s.input_language

            result = self.asr.transcribe_result(
                prepared,
                lang_for_asr,
                self.s.subtitle_language,
                self._last_original,
            )
            elapsed = (time.perf_counter() - started) * 1000.0

            # Silence / Noise Rejection:
            # 1. Reject if Whisper confidence indicates non-speech.
            # Non-Latin / CJK languages (ja, zh, ko, hi, ne) naturally produce higher
            # no_speech_probability scores (0.45-0.65) on conversational speech.
            # Only reject if probability is genuinely indicating non-speech.
            lang_hint = result.language or self.s.input_language
            is_multilingual = lang_hint in ("ja", "zh", "ko", "hi", "ne")
            no_speech_limit = 0.70 if is_multilingual else 0.65
            if result.no_speech_probability > no_speech_limit:
                self._status("Listening")
                return

            # 2. Reject if average log probability is low (unconfident guess on noise).
            # CJK / non-Latin models distribute probability across a much larger subword
            # vocabulary and translation entropy; avg_logprob between -1.15 and -1.45 is
            # typical and valid for Japanese/Chinese.
            logprob_limit = -1.50 if is_multilingual else -1.25
            if getattr(result, "avg_logprob", 0.0) < logprob_limit:
                self._status("Listening")
                return

            # 3. Reject if compression ratio indicates degenerate repetition
            if getattr(result, "compression_ratio", 1.0) > 2.4:
                self._status("Listening")
                return

            text = normalize_text(result.text)
            if not text:
                self._status("Listening")
                return
            # Drop known Whisper hallucination artifacts or repetitive loops
            if _is_hallucination(text):
                self._status("Listening")
                return

            self._metric("asr_calls", add=1)
            self._metric("last_asr_ms", value=elapsed)
            with self._metrics_lock:
                prev = self._metrics["avg_asr_ms"]
                calls = self._metrics["asr_calls"]
                self._metrics["avg_asr_ms"] = ((prev * (calls - 1)) + elapsed) / calls

            lang = result.language or "unknown"
            # In auto mode, only accept the 6 supported languages; reject rare hallucinatory languages
            supported_langs = {"en", "hi", "ne", "ja", "ko", "zh"}
            if self.s.input_language == "auto" and lang not in supported_langs:
                self._status("Listening")
                return
            # Language locking: require two consecutive windows to agree on the
            # same non-trivial language before committing.  This prevents a
            # single short window (e.g. the first 0.65 s of a clip) from locking
            # onto the wrong language and producing garbage for the entire session.
            if self.s.input_language == "auto" and lang not in ("unknown", ""):
                if self._detected_language is not None:
                    if lang != self._detected_language:
                        if lang == self._lang_candidate:
                            self._lang_candidate_count += 1
                            if self._lang_candidate_count >= 2:
                                self._detected_language = lang
                        else:
                            self._lang_candidate = lang
                            self._lang_candidate_count = 1
                else:
                    if lang == self._lang_candidate:
                        self._lang_candidate_count += 1
                        if self._lang_candidate_count >= 2:
                            self._detected_language = lang
                    else:
                        self._lang_candidate = lang
                        self._lang_candidate_count = 1

            merge_start = time.perf_counter()
            # Stabilization remains available for future commit/rollback logic, but it must never truncate the live hypothesis.
            _stable, _partial = self.stabilizer.update(text)
            visible = self._merge_hypothesis(text)
            merge_elapsed = (time.perf_counter() - merge_start) * 1000.0
            self._metric("merge_ms", value=merge_elapsed)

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

            vad_time = self._metrics.get("vad_ms", 0.0)
            e2e_ms = elapsed + merge_elapsed + vad_time
            self._metric("e2e_latency_ms", value=e2e_ms)
            self._metric("time_since_last_subtitle", value=0.0)
            self._last_subtitle_time = time.monotonic()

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
                    "e2e_ms": e2e_ms,
                    "vad_ms": vad_time,
                    "merge_ms": merge_elapsed,
                })
            self._status(f"Live · {elapsed:.0f} ms ASR (E2E: {e2e_ms:.0f} ms)")

        except Exception as exc:
            self._status(f"Transcription error: {exc}")

    def _merge_hypothesis(self, current: str) -> str:
        # CJK scripts (Japanese, Chinese, Korean) have no word spaces, so the
        # space-split overlap logic produces garbage and truncates sentences.
        # For any text that is predominantly CJK, just return the new hypothesis
        # directly — the ASR output is already the best we have.
        _CJK_RE = re.compile(
            r'[\u3000-\u9fff\ua000-\ua4ff\uac00-\ud7ff\uf900-\ufaff'
            r'\ufe30-\ufe4f\uff00-\uffef\u3400-\u4dbf\U00020000-\U0002a6df]'
        )
        cjk_chars = len(_CJK_RE.findall(current))
        total_chars = len(current.replace(" ", ""))
        if total_chars > 0 and cjk_chars / total_chars > 0.3:
            return current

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
        # Only normalize speech that is already audible (RMS 0.003–0.03).
        # Below 0.003 is background noise or silence — boosting it amplifies noise
        # into hallucination territory.
        if 0.003 <= rms < 0.03:
            gain = min(3.5, 0.025 / max(rms, 1e-6))
            x = np.clip(x * gain, -1.0, 1.0)
        return x

    def _status(self, text):
        if self.status_emit:
            self.status_emit(text)
