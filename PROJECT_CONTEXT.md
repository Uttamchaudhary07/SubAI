# Project Context

## Project: Subtitle AI Mac v3.0

---

## 1. Project Background

Subtitle AI Mac was created to bring universal, local, and private real-time speech-to-text subtitles to macOS. Unlike web-based captioning solutions or OS-level captions that are tied to specific players or cloud accounts, Subtitle AI captures the raw CoreAudio stream and transcribes speech locally using neural networks.

### Version Evolution
- **v1.0 - v1.5**: Initial proof-of-concept using basic PySide UI, sounddevice capture, and PyTorch Whisper. High latency (> 3s) and window focus issues.
- **v1.6 - v2.2**: Introduction of CTranslate2 (`faster-whisper`), initial macOS Spaces AppKit integration (`NSWindowCollectionBehaviorCanJoinAllSpaces`), and basic Silero VAD.
- **v2.3 - v2.5**: Fixed word overlap merging, added CJK-specific script detection, and resolved France -> France to Spain regression.
- **v3.0**: Added browser extension bridge, WebSocket audio ingress, timeline synchronization, Dynamic Island pill mode, and robust multi-output device guidance.
- **v3.0.1 (Current)**: Addressed critical presentation stability, elimination of audio queue starvation, removal of VAD noise overrides, sub-800ms Whisper optimization, pause continuity, and multi-lingual verification across 6 core languages (EN, HI, NE, JA, KO, ZH).

---

## 2. Key Constraints & Guiding Principles

1. **Presentation Rock-Solid Reliability**:
   - Zero crashes, zero runtime exceptions during live presentations.
   - All 102 unit/functional tests must pass at all times.
2. **Strict Scope Discipline**:
   - Never alter the proven CoreAudio/BlackHole routing or macOS Spaces overlay mechanics.
   - Any latency or accuracy optimization must be isolated to audio buffering, VAD, ASR decoding, or hypothesis merging.
3. **No "Fake Zero Latency"**:
   - The system acknowledges the boundary between current audio capture and future media prefetch. No artificial delay hiding or playback tampering is allowed unless the media source explicitly supports predictive prefetch.
4. **Zero Window Focus Disruption**:
   - The overlay must never become key window or take focus from video players, keynote presentations, or browsers.

---

## 3. Operating Environment

- **Host Operating System**: macOS 12+ (Apple Silicon M1/M2/M3/M4 and Intel Core x86_64).
- **Audio Capture Layer**:
  - Virtual Loopback: **BlackHole 2ch** (Existential Audio).
  - Native sample rate: 44.1 kHz or 48.0 kHz.
  - CoreAudio resampled directly to 16.0 kHz mono float32.
  - Output Device: macOS System Output set to a **Multi-Output Device** (Headphones + BlackHole 2ch).
- **Python Environment**: Python 3.10 / 3.11 with virtualenv at `.venv`.

---

## 4. Repository Structure

```
Subtitle-AI-Mac-v3.0-new/
├── src/
│   └── subtitle_ai/
│       ├── main.py                 # Application entry point & Qt bootstrap
│       ├── app.py                  # EngineWorker thread & audio orchestration
│       ├── config.py               # Settings dataclass & version migration
│       ├── pipeline.py             # SubtitlePipeline, RingBuffer, Hypothesis Merger
│       ├── asr/
│       │   ├── backend.py          # FasterWhisperBackend (CTranslate2)
│       │   ├── whisper.py          # WhisperEngine wrapper
│       │   ├── vad.py              # SpeechGate (Silero ONNX VAD + Hangover)
│       │   └── whispercpp_stream.py# Optional native stream engine
│       ├── audio/
│       │   ├── sounddevice_source.py # PortAudio non-blocking capture
│       │   └── devices.py          # Device discovery and BlackHole filtering
│       ├── overlay/
│       │   └── window.py           # SubtitleOverlay (PySide6 Tool window)
│       ├── platform/
│       │   └── macos_spaces.py     # AppKit native window configuration
│       ├── ipc/
│       │   ├── server.py           # Local Unix socket control plane
│       │   └── audio_server.py     # Localhost WebSocket PCM ingress (8765)
│       └── translation/
│           └── providers.py        # Passthrough & LibreTranslate providers
├── tests/                          # 102 automated pytest test cases
├── docs/                           # Architecture specifications & notes
├── browser_extension/              # Optional Manifest V3 Chromium/Brave bridge
└── packaging/                      # py2app & build configurations
```
