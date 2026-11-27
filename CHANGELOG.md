# Changelog (CHANGELOG.md)

All notable changes to the **Subtitle AI Mac** project will be documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/), and this project adheres to [Semantic Versioning](https://semver.org/).

---

## [3.0.2] - 2026-11-26 (Japanese & Multilingual Latency & Accuracy Release)

### Fixed
- **Japanese-to-English Translation Word Spacing**: Corrected `FasterWhisperBackend` segment joining. When `task == "translate"`, segments are now joined with spaces (`" "`), resolving unspaced, concatenated English output words.
- **Japanese Line Drops (False Noise Rejections)**: Relaxed `no_speech_probability` and `avg_logprob` rejection filters for CJK and multilingual speech (`no_speech_limit = 0.70`, `avg_logprob < -1.50`), preventing valid Japanese utterances from being falsely discarded.
- **Japanese Conversational Repetition Blocking**: Updated repetition filtering with CJK awareness. Natural speech patterns such as `そうそうそうそう` and `はいはいはいはい` are now preserved without triggering hallucination rejection.
- **Live UI Language Switching**: Connected `MainWindow.language_changed` to `EngineWorker.update_languages()` and `SubtitlePipeline.set_languages()`, allowing immediate in-flight language switching from "Auto detect" to "Japanese" (and vice versa) with immediate latency reduction (`start_samples` lowered to 650 ms) without restarting the application.
- **Accelerated Auto-Detect Switching**: Lowered consecutive window agreement requirement from 3 to 2 for language switching, cutting transition latency to Japanese in half.
- **Quiet Conversational Audio Normalization**: Enhanced pre-ASR audio gain boost floor from RMS 0.007 down to 0.003, improving recognition of soft-spoken Japanese speech from BlackHole virtual audio loopback.

---

## [3.0.1] - 2026-11-21 (Presentation Stability Release)

### Added
- **Multi-Script Repetition Detector**: Multi-character regex `(.{1,4}?)\1{3,}` to catch repetitive syllable loops (e.g., Indic scripts, Latin loops).
- **Pause Reading Continuity**: Extended `reading_ms` hold timer to 4.0 seconds, retaining subtitles on screen across speaker breaths.
- **In-Place Overlay Updates**: Text changes now update the label in-place without re-running stylesheet resolution, size animations, or AppKit space hooks.
- **VAD Hangover Buffer**: 4-frame speech sustain buffer (~250–350 ms) to keep speech active across plosives and short pauses.
- **Latency Profiling**: Metrics for `vad_ms`, `last_asr_ms`, `avg_asr_ms`, `merge_ms`, and `e2e_latency_ms`.

### Fixed
- **VAD Noise Override Bug**: Removed `detected = (rms >= 0.0028)` which previously bypassed Silero VAD and triggered continuous hallucinations on room noise.
- **Audio Queue Starvation**: Increased backlog drop threshold from 12 chunks (384 ms) to 120 chunks (> 3.8 s), preventing dropped speech while Whisper transcribes.
- **Noise Boost Amplification**: Restricted dynamic gain boost to audible speech range (RMS $0.007 \le \text{RMS} < 0.03$), preventing silence noise amplification.
- **Language Detection Hallucination**: Restricted Auto-Detect mode to the 6 core supported languages (`EN`, `HI`, `NE`, `JA`, `KO`, `ZH`), dropping rare foreign language hallucinations.
- **Stale Device Migration**: Config v6 migration resets stale output device indices (`audio_device -> None`) and deprecated engines.

### Optimized
- **Whisper Streaming Speed**: Added `without_timestamps=True` to Faster-Whisper, achieving a **23% latency reduction** (~795 ms for small model).
- **CPU Multi-Threading**: Pinned CTranslate2 thread pool to `min(4, os.cpu_count() or 4)`.

---

## [3.0.0] - 2026-09-05

### Added
- **Dynamic Island Overlay Mode**: Subtitle overlay collapses to an elegant idle pill (`126x36px`) with green live indicator dot when audio is idle.
- **Local WebSocket PCM Audio Ingress**: Localhost server on port `8765` for browser tab audio streaming.
- **Local UNIX Domain Socket IPC**: Socket at `~/.subtitle-ai/v3.sock` for playback control and timeline state synchronization.
- **Chromium / Brave Manifest V3 Bridge**: Optional browser extension for playback coordination.
- **Config Migration v5**: Support for browser bridge ports and target display selection.

---

## [2.3.0] - 2026-08-18

### Added
- **CJK-Aware Hypothesis Merger**: Detects Japanese, Chinese, and Korean scripts (> 30% CJK characters) and bypasses word-space splitting logic.
- **WordStabilizer**: Stabilizes unconfirmed words across rolling inference windows.

### Fixed
- **France -> France to Spain Regression**: Resolved bug where hypothesis merger truncated valid connecting words.

---

## [2.0.0] - 2026-07-10

### Added
- **Faster-Whisper Migration**: Migrated baseline ASR engine from PyTorch to CTranslate2 with `int8` quantization.
- **macOS Spaces AppKit Panel**: Implemented `NSWindowStyleMaskNonactivatingPanel` and `NSWindowCollectionBehaviorCanJoinAllSpaces`.
- **Silero VAD Integration**: Added neural voice activity detection via ONNX Runtime.

---

## [1.0.0] - 2026-05-01

### Added
- Initial release: CoreAudio loopback capture via BlackHole 2ch, PySide6 frameless overlay, and offline Whisper transcription.
