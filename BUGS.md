# Bug Investigation & Resolution Log (BUGS.md)

## Subtitle AI Mac v3.0

---

## 1. Deep Dive Investigation: "Slow and Generates Random Words"

During testing, two core user-reported issues were thoroughly investigated across the 6 major pipeline subsystems:
1. **System was perceived as slow or lagging behind real-time.**
2. **System generated random words or repetitive syllables during silence.**

### 1.1 Audio Capture and Buffering
- **Root Cause Discovered**:
  - In `src/subtitle_ai/pipeline.py:389`, the worker loop had a guard: `if len(chunks) > 12: dropped = len(chunks) - 6`.
  - PortAudio delivers chunks of 512 samples (32 ms). When Whisper transcribes on CPU, inference takes 600–900 ms.
  - During that inference window, 20–28 chunks naturally accumulated in `self.q`.
  - Upon waking up, the worker dropped 14–22 chunks (~450–700 ms of spoken audio!) every single cycle!
  - **Symptom**: Words were sliced in half, sentences were missing, and chopped phonemes sounded like foreign noise to Whisper.
- **Resolution**:
  - Increased `queue.Queue` maxsize to 32 and relaxed backlog drop threshold to `120 chunks` (> 3.8s).
  - During normal Whisper execution, **zero audio frames are dropped**.

---

### 1.2 Voice Activity Detection (VAD)
- **Root Cause Discovered**:
  - In `src/subtitle_ai/asr/vad.py:66`, the code contained: `detected = (rms >= 0.0028)`.
  - Even when Silero VAD correctly evaluated audio and found **zero human speech**, this fallback line overrode Silero whenever RMS exceeded 0.0028.
  - Normal room noise, fan hiss, or low video audio is easily RMS 0.003–0.006.
  - **Symptom**: `SpeechGate` reported active speech continuously on ambient silence, keeping the pipeline busy transcribing room noise.
- **Resolution**:
  - Removed the naive RMS override when Silero is loaded. Silero's neural detection is trusted explicitly.
  - Added a 4-frame hangover buffer (~250–350 ms) to bridge unvoiced plosive consonants without cutting off words.

---

### 1.3 Whisper Inference Time
- **Root Cause Discovered**:
  - Faster-Whisper was decoding with timestamp tokens enabled.
  - Timestamp generation requires cross-attention token-to-spectrogram alignment across all decoder layers.
- **Resolution**:
  - Enabled `without_timestamps=True` on `model.transcribe()`.
  - **Result**: Inference time dropped from ~1,029 ms down to **~795 ms (23% speedup)** on the small model, and **~308 ms** on the base model.
  - Pinned thread pool to `min(4, os.cpu_count() or 4)` to eliminate CPU core oversubscription.

---

### 1.4 Audio Segmentation & Transcription Scheduling
- **Root Cause Discovered**:
  - Rolling windows were truncated to half-size on `max_samples` limits, causing boundary phonemes to be severed.
  - In Auto-Detect mode, passing tiny windows (< 1s) caused Whisper's language identifier to guess obscure languages (e.g. `nn` Norwegian Nynorsk, `si` Sinhala).
- **Resolution**:
  - Preserved a full `context_samples` tail on buffer overflow.
  - Required 3.0s initial context in Auto-Detect mode to ensure high confidence language locking.
  - Restricted Auto-Detect to the 6 core supported languages (`EN`, `HI`, `NE`, `JA`, `KO`, `ZH`).

---

### 1.5 Text Decoding & Subtitle Stabilization
- **Root Cause Discovered**:
  - Whisper's `no_speech_probability` was gated by `and audio_rms < 0.003`. Because `_prepare_asr_audio` boosted faint audio up to 0.012, this check was never triggered, allowing Whisper hallucinations to be displayed.
  - Greedily decoded noise produced repeating unicode loops (e.g., `സിവിവിവിവി...`).
- **Resolution**:
  - Ungated noise rejection: drop if `no_speech_probability > 0.55` or `avg_logprob < -1.15`.
  - Implemented multi-script regex loop detector: `re.search(r'(.{1,4}?)\1{3,}', text)`.
  - Restricted gain boost floor: do not amplify audio below RMS 0.007.

---

### 1.6 Communication Between Transcription Engine and Overlay
- **Root Cause Discovered**:
  - On every subtitle update (2–4 times/second), `SubtitleOverlay` was recalculating full Qt stylesheets, re-triggering resize animations, and re-invoking AppKit Cocoa `configure_spaces()` calls.
  - This caused noticeable UI stutter and high main-thread CPU usage.
- **Resolution**:
  - Implemented `_last_rendered_text` tracking.
  - Updates text directly via `self.label.setText()` in-place when already in expanded mode.
  - `configure_spaces()` executes only once on window creation.

---

### 1.7 Japanese Detection Delay, Missing Lines & Translation Formatting
- **Root Causes Discovered**:
  1. **English Word Joining Bug in Translation**: In `FasterWhisperBackend`, segment joining used `"" if info.language in ("ja", "zh") else " "`. When translating Japanese to English (`target_language == "en"`), `info.language` was `"ja"`, causing all translated English words to be concatenated without spaces (e.g., `"ThemeetingstartsattwoPM"`).
  2. **False Noise Rejection on Japanese Speech**: In `SubtitlePipeline`, rejection thresholds (`no_speech_probability > 0.55` and `avg_logprob < -1.15`) were tuned exclusively for English. Japanese subword token log-probabilities are spread across thousands of Kanji/Kana tokens, normally producing `avg_logprob` between -1.15 and -1.45 and `no_speech_probability` around 0.50–0.65 even on clear speech. This resulted in valid Japanese sentences being dropped silently.
  3. **Conversational Repetition False Positive**: Spoken Japanese heavily uses legitimate repetition (e.g., `そうそうそうそう` "yes, exactly", `はいはいはいはい`, `だんだんだんだん`). The regex `r'(.{1,4}?)\1{3,}'` matched these expressions and falsely dropped entire sentences as hallucinations.
  4. **Delayed Switching to Japanese in Auto Mode**: Locking required 3 consecutive windows to agree before switching from a previously detected language, resulting in a 4–6 second lag.
  5. **Static UI Dropdown Settings**: When the user changed the input language dropdown in `MainWindow` while streaming, the running worker and pipeline were not informed of the change.
- **Resolution**:
  1. Updated `FasterWhisperBackend` segment joining: only join without spaces if `info.language in ("ja", "zh") and task != "translate"`. All translations to English are joined with `" "`.
  2. Adjusted rejection thresholds for multilingual and CJK speech: `no_speech_limit = 0.70` and `avg_logprob < -1.50`, preventing dropped speech while still discarding silent hallucinations.
  3. Refined repetition detection with CJK awareness: allow natural 1-4 character repetitions up to 4 times for CJK scripts (`\1{4,}`), while retaining strict protection for non-CJK text.
  4. Reduced auto-detection candidate agreement requirement to 2 consecutive windows for faster language transition.
  5. Added dynamic `MainWindow.language_changed` signal and `EngineWorker.update_languages()` / `SubtitlePipeline.set_languages()` support. Changing dropdowns immediately switches language and lowers `start_samples` to 650 ms in-flight without requiring an app restart.
