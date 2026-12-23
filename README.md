# Subtitle AI Mac v3.0

> **Universal, low-latency, real-time live subtitles for macOS with non-activating Spaces overlay, neural VAD, and hallucination-free Whisper speech recognition.**

[![macOS](https://img.shields.io/badge/Platform-macOS%2012%2B%20(Apple%20Silicon%20%26%20Intel)-black?logo=apple)](https://apple.com)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python)](https://python.org)
[![Tests Passing](https://img.shields.io/badge/Tests-102%2F102%20Passing-brightgreen)](tests/)
[![CTranslate2 Faster-Whisper](https://img.shields.io/badge/ASR-Faster--Whisper%20(int8)-orange)](https://github.com/guillaumekln/faster-whisper)
[![Silero VAD](https://img.shields.io/badge/VAD-Silero%20ONNX-blueviolet)](https://github.com/snakers4/silero-vad)

---

## Official website and downloads

Visit [subai-mac.vercel.app](https://subai-mac.vercel.app/) for the current stable macOS download, Windows x64 builds, caption demo, and installation guides. The website is maintained in [SubAI-web](https://github.com/Uttamchaudhary07/SubAI-web); this repository remains the source of truth for the application and [GitHub releases](https://github.com/Uttamchaudhary07/SubAI/releases). The old GitHub Pages URL redirects to the official site.

## 1. Overview

**Subtitle AI Mac v3.0** captures live system and browser audio on macOS and renders accurate, real-time multilingual subtitles directly over any application, fullscreen video, browser window, or macOS Space.

It solves the critical issues of live speech recognition:
- **Zero Window Focus Stealing**: Subtitle overlay uses native AppKit non-activating panel flags (`NSWindowStyleMaskNonactivatingPanel`) and joins all macOS Spaces (`NSWindowCollectionBehaviorCanJoinAllSpaces`).
- **No Hallucination Loops**: Triple-layer noise gate (Silero ONNX VAD, Whisper `no_speech_prob > 0.55`, `avg_logprob < -1.15`, degenerate repetition regex, and YouTube hallucination blocklist).
- **Pause & Break Continuity**: Subtitles remain on screen for a comfortable reading duration (4.0s) during natural speaker pauses rather than flickering or vanishing prematurely.
- **Ultra-Low Latency**: Optimized single-pass greedy decoding, `without_timestamps=True`, 4-thread CPU SIMD execution, and instant in-place overlay updates.
- **6 Core Target Languages**: English (`en`), Hindi (`hi`), Nepali (`ne`), Japanese (`ja`), Korean (`ko`), and Chinese (`zh`), plus an intelligent Auto-Detect mode.

---

## 2. Key Architecture

```
[System / Browser Audio]
          │
          ▼
   [BlackHole 2ch] (Virtual Audio Driver, 16 kHz Mono Float32)
          │
          ▼
  [SoundDeviceSource] (PortAudio, latency="low", blocksize=512)
          │
          ▼
   [RingBuffer] (Fixed-capacity rolling float32 buffer)
          │
          ▼
   [SpeechGate] (Silero ONNX VAD + 4-frame hangover buffer)
          │
          ▼
  [Faster-Whisper] (CTranslate2, int8, beam_size=1 or 3, without_timestamps=True)
          │
          ▼
  [WordStabilizer & Merger] (CJK-aware token merger & repetition filter)
          │
          ▼
  [SubtitleOverlay] (PySide6 Frameless Non-Activating Tool Window)
```

---

## 3. Quick Start (Presentation / Demo)

### Prerequisites
1. **macOS** with Apple Silicon (M1/M2/M3/M4) or Intel Core.
2. **BlackHole 2ch** installed:
   ```bash
   brew install blackhole-2ch
   ```
3. **Multi-Output Device** configured in `Audio MIDI Setup` containing:
   - Your physical Headphones or Speakers (Master Device, Drift Correction unchecked)
   - **BlackHole 2ch** (Drift Correction checked)

### Running the App
```bash
# 1. Navigate to workspace
cd ~/learn/Learning/Subtitle-AI-Mac-v3.0-new

# 2. Activate virtual environment
source .venv/bin/activate

# 3. Launch application
subtitle-ai
```

### In-App Recommended Settings for Presentation
- **Capture source**: `BlackHole 2ch`
- **ASR engine**: `Faster-Whisper live accuracy`
- **Whisper model**: `base` (ultra-fast, ~300ms) or `small` (higher accuracy)
- **Input language**: Select language directly (`English`, `Japanese`, `Hindi`, etc.) for lowest latency (~650ms start), or `Auto detect`
- **Subtitle language**: `Original` (or target language)
- Click **Start subtitles**

---

## 4. Documentation Index

Comprehensive project documentation is provided in the repository root:

| File | Purpose |
|---|---|
| [PRD.md](PRD.md) | Product Requirements Document & Feature Specifications |
| [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) | Background, scope, user constraints, and project context |
| [AGENTS.md](AGENTS.md) | Autonomous agents and multi-agent development guidelines |
| [TECH_STACK.md](TECH_STACK.md) | Detailed technology stack, libraries, and frameworks |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Complete system architecture and pipeline data flow |
| [SYSTEM_DESIGN.md](SYSTEM_DESIGN.md) | Component-level system design and thread concurrency model |
| [DATABASE.md](DATABASE.md) | State management, local settings persistence, and buffer storage |
| [API.md](API.md) | IPC, WebSocket audio ingress, and internal module APIs |
| [ROADMAP.md](ROADMAP.md) | Development roadmap, upcoming milestones, and v3.1+ plans |
| [TASKS.md](TASKS.md) | Task breakdown, sprint tracking, and backlog |
| [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) | Engineering implementation strategy and execution plan |
| [PROGRESS.md](PROGRESS.md) | Historical and current progress tracking |
| [CHANGELOG.md](CHANGELOG.md) | Detailed release notes and version history (v1.0 → v3.0.1) |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Developer guidelines, code style, and PR workflow |
| [DECISIONS.md](DECISIONS.md) | Architectural Decision Records (ADRs) |
| [SECURITY.md](SECURITY.md) | Threat model, permissions, IPC safety, and sandbox posture |
| [TESTING.md](TESTING.md) | Test suites, regression matrix, and verification instructions |
| [DEPLOYMENT.md](DEPLOYMENT.md) | Presentation deployment, packaging, and py2app instructions |
| [ENVIRONMENT.md](ENVIRONMENT.md) | Environment setup, Python virtual environment, and macOS config |
| [ERROR_HANDLING.md](ERROR_HANDLING.md) | Error handling, fail-safes, and auto-recovery mechanisms |
| [PERFORMANCE.md](PERFORMANCE.md) | Latency benchmarks, memory footprint, and optimization techniques |
| [MONITORING.md](MONITORING.md) | Profiling metrics, stall diagnostics, and observability |
| [KNOWN_ISSUES.md](KNOWN_ISSUES.md) | Documented edge cases, limitations, and workarounds |
| [GLOSSARY.md](GLOSSARY.md) | Technical terms, abbreviations, and concepts |
| [BUGS.md](BUGS.md) | Resolved bugs, investigations, and root-cause analyses |
| [AI_WORKFLOW.md](AI_WORKFLOW.md) | Antigravity AI agent instructions and engineering guidelines |

---

## 5. Verification & Testing

The test suite runs 102 comprehensive automated tests covering all core modules, concurrency, regression guards, and multilingual processing:

```bash
source .venv/bin/activate
pytest -q
```
**Output**: `102 passed in 6.05s`

---

## 6. License & Credits

Built with:
- [Faster-Whisper](https://github.com/guillaumekln/faster-whisper) (CTranslate2)
- [Silero VAD](https://github.com/snakers4/silero-vad)
- [PySide6](https://wiki.qt.io/Qt_for_Python)
- [SoundDevice & PortAudio](https://python-sounddevice.readthedocs.io/)
- [BlackHole macOS Virtual Audio Driver](https://github.com/ExistentialAudio/BlackHole)
