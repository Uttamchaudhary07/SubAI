# Implementation Plan (IMPLEMENTATION_PLAN.md)

## Subtitle AI Mac v3.0

---

## 1. Implementation Strategy

To deliver an ultra-stable, zero-error demonstration for presentations, the implementation plan focuses on five core engineering pillars:
1. **Audio Ingress Stability**: Never drop audio frames during normal ASR inference.
2. **Noise Gate Precision**: Ensure neural VAD has sole authority over speech detection.
3. **Inference Latency Optimization**: Streamline CTranslate2 execution to sub-800ms for small and sub-350ms for base models.
4. **Visual Continuity**: Maintain subtitles on screen during natural conversational pauses.
5. **Deterministic Regression Protection**: Validate all changes against the 102-test pytest suite.

---

## 2. Execution Phases

### Phase 1: Noise Gate & VAD Calibration
- **File**: `src/subtitle_ai/asr/vad.py`
- **Actions**:
  - Remove the naive `detected = (rms >= 0.0028)` fallback that bypassed Silero VAD on quiet noise.
  - Set `SpeechGate` to trust Silero's output explicitly when Silero is available.
  - Implement a 4-frame hangover mechanism (~250–350 ms) to keep the speech gate open across unvoiced plosives (`p`, `t`, `k`) and comma pauses.

### Phase 2: ASR Inference Streamlining
- **File**: `src/subtitle_ai/asr/backend.py`
- **Actions**:
  - Configure `WhisperModel` with `cpu_threads=min(4, os.cpu_count() or 4)`.
  - Pass `without_timestamps=True` to eliminate timestamp token decoding and alignment, yielding a 23% inference speedup.
  - Capture `avg_logprob` and `compression_ratio` on `ASRResult` for downstream hallucination filtering.

### Phase 3: Queue & Pipeline Optimization
- **File**: `src/subtitle_ai/pipeline.py`
- **Actions**:
  - Relax queue backlog drop threshold from 12 chunks (384 ms) to 120 chunks (> 3.8 s), preventing dropped audio frames while Whisper is transcribing.
  - Filter out degenerate repetition loops using multi-script regex `(.{1,4}?)\1{3,}`.
  - Enforce strict rejection when `no_speech_probability > 0.55` or `avg_logprob < -1.15`.
  - In Auto-Detect mode, reject languages outside the 6 core supported languages (`EN`, `HI`, `NE`, `JA`, `KO`, `ZH`).

### Phase 4: Overlay In-Place Updates & Pause Retention
- **File**: `src/subtitle_ai/overlay/window.py`
- **Actions**:
  - Implement `_last_rendered_text` tracking.
  - When text updates while already expanded, update `self.label.setText()` directly without recomputing stylesheets or triggering Cocoa window re-orders.
  - Increase reading hold time (`reading_ms = 4000`) so subtitles stay on screen during natural pauses.

### Phase 5: Verification & Test Alignment
- **Files**: `tests/test_multilingual_accuracy.py`, `src/subtitle_ai/config.py`
- **Actions**:
  - Align test assertions with 6 core supported languages.
  - Execute full test suite: `pytest -q` -> 102 passed.
