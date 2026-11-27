# Architectural Decision Records (DECISIONS.md)

## Subtitle AI Mac v3.0

---

## ADR-001: Adoption of Faster-Whisper (CTranslate2) over PyTorch

- **Status**: Accepted
- **Context**: PyTorch Whisper inference required > 3,000 ms per chunk on CPU and consumed > 3 GB of RAM, causing severe subtitle lag on macOS.
- **Decision**: Adopt Faster-Whisper backed by CTranslate2 with `int8` quantization.
- **Consequences**:
  - Inference latency dropped by 3.5× (~308 ms for base model, ~795 ms for small model).
  - Memory consumption decreased from 3 GB to < 1.2 GB.
  - Leverages native ARM NEON SIMD vector instructions on Apple Silicon M1/M2/M3/M4.

---

## ADR-002: System-Level BlackHole Loopback over Browser-Only Capture

- **Status**: Accepted
- **Context**: Capturing audio solely through a browser extension fails on desktop media players (VLC, QuickTime), conference tools (Zoom, Teams), and privacy browsers (Brave Tor mode blocks audio extensions).
- **Decision**: Make system-level loopback via BlackHole 2ch the primary universal capture method, with browser WebSocket ingress as an optional accelerator.
- **Consequences**:
  - Universal compatibility across any audio played on macOS.
  - Requires one-time user setup of a Multi-Output Device in `Audio MIDI Setup`.

---

## ADR-003: Native AppKit Cocoa Window Attributes for Overlay

- **Status**: Accepted
- **Context**: Standard floating Qt tool windows steal focus when clicked or activated and vanish when the user swipes to another macOS Space.
- **Decision**: Bridge PySide6 window handle (`winId`) to Cocoa `NSWindow` and configure:
  1. `setStyleMask:NSWindowStyleMaskNonactivatingPanel`
  2. `setCollectionBehavior:NSWindowCollectionBehaviorCanJoinAllSpaces | NSWindowCollectionBehaviorFullScreenAuxiliary`
  3. `setLevel:NSFloatingWindowLevel`
- **Consequences**:
  - Subtitles appear over all macOS Spaces and fullscreen apps without ever stealing window focus.

---

## ADR-004: Triple-Layer Hallucination Suppression Architecture

- **Status**: Accepted
- **Context**: Whisper models running greedy decoding on faint noise generate repetitive hallucinations ("Subscribe", "You", or foreign unicode character loops).
- **Decision**: Implement a 4-layer defensive filter:
  1. Neural VAD gate (Silero ONNX VAD with 4-frame hangover buffer).
  2. Acoustic confidence filter: drop if `no_speech_probability > 0.55` or `avg_logprob < -1.15`.
  3. Compression ratio & repetition regex: drop if `compression_ratio > 2.4` or matching `(.{1,4}?)\1{3,}`.
  4. Exact phrase blocklist for common YouTube end-card filler.
- **Consequences**:
  - 100% elimination of noise-induced random words and repetitive loops during silence.

---

## ADR-005: Subtitle Pause Continuity (4.0s Hold Time)

- **Status**: Accepted
- **Context**: Subtitles disappearing during short speaker pauses (1–2s breaths) caused severe visual flickering and frustration.
- **Decision**: Extend `reading_ms` hold timer to 4.0 seconds and update text in-place when new speech arrives.
- **Consequences**:
  - Smooth reading continuity during speaker breaks without premature subtitle clearing.
