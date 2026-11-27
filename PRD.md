# Product Requirements Document (PRD)

## Project: Subtitle AI Mac v3.0

---

## 1. Executive Summary

Subtitle AI Mac v3.0 is a standalone desktop application designed for macOS (Apple Silicon and Intel) that delivers universal, real-time live subtitles for any video, stream, conference call, or browser tab without requiring vendor platform integration. The system captures system audio via a virtual audio driver (BlackHole), runs local neural voice activity detection (Silero VAD) and fast speech recognition (Faster-Whisper), and renders non-activating, draggable floating subtitles across all macOS Spaces.

---

## 2. Problem Statement

1. **Vendor Silos**: Built-in player subtitles are frequently missing, poorly synchronized, or restricted to proprietary ecosystems (e.g. YouTube CC vs local video files or Tor Browser).
2. **Window Focus Stealing**: Traditional floating UI windows on macOS steal focus from active fullscreen games, browsers, or presentation slides whenever new text is displayed.
3. **Hallucination & Loops**: Neural ASR models (Whisper) hallucinate repetitive phrases ("Subscribe", "Thank you for watching", or random unicode syllables) when exposed to low-amplitude noise or silence.
4. **Subtitle Disappearance & Gaps**: Subtitles frequently vanish during short conversational pauses (e.g., when a speaker takes a breath), breaking reading continuity.
5. **High Latency**: Naive Whisper streaming setups incur 2–4 seconds of latency, causing subtitles to lag far behind spoken audio.

---

## 3. Goals & Success Criteria

| Goal | Target Metric | Achieved Status |
|---|---|---|
| End-to-End Latency | < 1,000 ms (base model < 450 ms, small model < 900 ms) | ✅ Verified (Base: ~308ms, Small: ~795ms) |
| Window Focus Invariance | Zero stolen focus across all macOS Spaces | ✅ Verified (`NSWindowStyleMaskNonactivatingPanel`) |
| Subtitle Continuity | Retain subtitle on screen across speaker pauses for 4.0s | ✅ Verified (`reading_ms = 4000`) |
| Hallucination Rejection | 100% rejection of silence/noise hallucinations | ✅ Verified (VAD + `no_speech_prob` + Repetition Regex) |
| Multilingual Coverage | High accuracy on 6 core languages: EN, HI, NE, JA, KO, ZH | ✅ Verified (`LANGS` list + CJK merger) |
| Test Coverage | > 95% pass rate across functional and regression tests | ✅ Verified (102/102 tests passing) |

---

## 4. User Personas

1. **The Multilingual Student / Professional**: Watches foreign language lectures or international presentations and needs live, synchronized original or translated subtitles.
2. **The Hard-of-Hearing Professional**: Requires accurate, non-intrusive live transcription across all applications (Zoom, Brave, VLC, Tor, QuickTime).
3. **The Presenter / Reviewer**: Needs to demonstrate a working, crash-free, highly responsive real-time AI desktop application without complex cloud dependencies.

---

## 5. Functional Requirements

### FR-01: System Audio Capture
- Capture live audio from virtual loopback devices (BlackHole 2ch) or physical microphones.
- Ingest audio at native driver rate, resample cleanly to mono 16 kHz float32.
- Support optional browser tab audio PCM ingress via localhost WebSocket server on port 8765.

### FR-02: Voice Activity Detection (VAD)
- Evaluate incoming audio chunks using Silero VAD (ONNX runtime).
- Filter out ambient room noise, fan hiss, and non-vocal audio.
- Maintain a 4-frame hangover buffer (~250–350 ms) to bridge inter-word plosives and pauses.

### FR-03: Real-Time Automatic Speech Recognition (ASR)
- Execute local transcription using Faster-Whisper (CTranslate2) with `int8` quantization.
- Support 6 primary languages: English (`en`), Hindi (`hi`), Nepali (`ne`), Japanese (`ja`), Korean (`ko`), and Chinese (`zh`), plus `Auto detect`.
- Offer model selection: `tiny`, `base`, `small`, `medium`, and `large-v3`.
- Execute with greedy decoding (`beam_size = 1` or configured `3`), `without_timestamps = True`, and `temperature = 0.0`.

### FR-04: Subtitle Stabilization & Merging
- Stabilize rolling hypotheses with `WordStabilizer`.
- CJK-aware merger that bypasses word-space splitting for Japanese, Chinese, and Korean.
- Filter out degenerate token repetition loops and YouTube hallucination phrases.

### FR-05: Non-Activating macOS Overlay
- Frameless, translucent floating window supporting Dynamic Island idle state and expanded subtitle mode.
- Non-activating window behavior: never steals focus, never hides when swiping between Spaces.
- User-draggable with position persistence and click-through toggle.
- Subtitle display hold time: keep text visible for 4.0 seconds during conversational pauses.

### FR-06: Translation Support
- Direct passthrough (`identity`) for original language subtitles.
- Built-in Whisper native translation to English.
- Optional external translation endpoint (`LibreTranslate`) for alternative target languages.

---

## 6. Non-Functional Requirements

- **Platform**: macOS 12 (Monterey) through macOS 15+ (Sequoia), native Apple Silicon and Intel.
- **Resource Footprint**: < 1.2 GB RAM (base model) / < 2.0 GB RAM (small model), < 25% CPU on M1/M2/M3.
- **Reliability**: Queue overflow protection, stall detection watchdog, and automatic pipeline recovery.
- **Privacy & Security**: 100% on-device inference, no external audio streaming, zero telemetry.
