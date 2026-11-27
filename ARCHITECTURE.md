# System Architecture (ARCHITECTURE.md)

## Subtitle AI Mac v3.0

---

## 1. High-Level Architecture Diagram

```mermaid
flowchart TD
    subgraph macOS Audio Layer
        A1[System Audio / Browser / Video App] -->|CoreAudio Output| A2[Multi-Output Device]
        A2 -->|Hardware Output| A3[Headphones / Speakers]
        A2 -->|Loopback Route| A4[BlackHole 2ch]
    end

    subgraph Audio Capture Subsystem
        A4 -->|CoreAudio Stream| B1[SoundDeviceSource]
        B1 -->|PortAudio C Callback| B2[RingBuffer Queue]
    end

    subgraph Live ASR Engine Pipeline
        B2 -->|Pull Chunks| C1[SpeechGate VAD]
        C1 -->|Speech Detected + Hangover| C2[Audio Windowing 3.5s]
        C2 -->|Pre-speech Normalization| C3[Faster-Whisper int8]
        C3 -->|Raw Text & Tokens| C4[Noise & Hallucination Filter]
        C4 -->|Filtered Text| C5[WordStabilizer & CJK Merger]
    end

    subgraph Presentation Subsystem
        C5 -->|Qt Queued Connection| D1[SubtitleOverlay]
        D1 -->|AppKit Non-Activating| D2[macOS Spaces Screen Display]
    end
```

---

## 2. Concurrency & Threading Architecture

To maintain zero UI freeze and zero audio dropouts, Subtitle AI operates with 4 isolated execution tiers:

```mermaid
sequenceDiagram
    participant PA as PortAudio C Thread
    participant Q as Thread-Safe Queue (maxsize=32)
    participant Worker as Pipeline Worker Thread
    participant QtEngine as EngineWorker (QThread)
    participant UI as Qt Main GUI Thread

    PA->>Q: push(pcm_chunk) [non-blocking put_nowait]
    loop Run Loop (40ms polling)
        Worker->>Q: drain all chunks into RingBuffer
        Worker->>Worker: VAD evaluation (Silero ONNX)
        alt Speech Active & Interval Met
            Worker->>Worker: Faster-Whisper ASR inference
            Worker->>Worker: Hypothesis stabilization & CJK merge
            Worker->>QtEngine: emit subtitle_event signal
            QtEngine->>UI: show_subtitle(text) [QueuedConnection]
            UI->>UI: in-place label update & reading timer reset
        end
    end
```

### Thread Safety Invariants
1. **PortAudio C Callback**:
   - Executes inside CoreAudio HAL real-time thread.
   - Absolutely no lock contention, no allocations, and no Python GIL blocking.
   - Simply calls `q.put_nowait(chunk)`.
2. **Pipeline Worker Thread (`subtitle-asr-worker`)**:
   - Single-owner thread for `RingBuffer`, `SpeechGate`, and `WhisperModel`.
   - Drains queue in batches, preventing queue buildup.
3. **EngineWorker (`QThread`)**:
   - Bridges worker events to the Qt signal/slot event loop.
4. **Main GUI Thread**:
   - Sole owner of `MainWindow`, `SubtitleOverlay`, and AppKit window references.

---

## 3. Subsystem Breakdown

### 3.1 Audio Ingress (`audio/`)
- Discovers system devices using `sounddevice.query_devices()`.
- Identifies BlackHole by name (`"blackhole 2ch"`).
- Sets `blocksize=512` at 16 kHz (32 ms buffer) with `latency="low"` to minimize hardware latency.

### 3.2 Speech Gate & VAD (`asr/vad.py`)
- Silero VAD (ONNX runtime) evaluates 32 ms to 64 ms audio slices.
- 4-frame hangover buffer prevents plosive pauses from cutting words in half.

### 3.3 ASR Model Execution (`asr/backend.py`)
- Powered by `CTranslate2` running OpenAI Whisper weights with `int8` quantization.
- Invokes `without_timestamps=True`, `beam_size=1` (greedy) or `3`, `temperature=0.0`, and `condition_on_previous_text=False`.
- Collects `avg_logprob`, `no_speech_prob`, and `compression_ratio` for diagnostic filtering.

### 3.4 Stabilization & Hypothesis Merger (`pipeline.py`)
- Emits provisional text as soon as initial speech threshold is crossed.
- Merges rolling window updates:
  - CJK text (> 30% CJK characters): direct replacement to prevent space-splitting errors.
  - Latin text: suffix-prefix overlap calculation to prevent duplicate words (`"we should"` + `"should go"` -> `"we should go"`).

### 3.5 Overlay Presentation (`overlay/window.py` & `platform/macos_spaces.py`)
- Standalone `QWidget` configured with `Qt.WA_ShowWithoutActivating` and `Qt.WA_MacAlwaysShowToolWindow`.
- AppKit bridge calls `setLevel:NSFloatingWindowLevel`, `setStyleMask:NSWindowStyleMaskNonactivatingPanel`, and `setCollectionBehavior:NSWindowCollectionBehaviorCanJoinAllSpaces`.
