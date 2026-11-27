# Product Roadmap (ROADMAP.md)

## Subtitle AI Mac v3.0

---

## 1. Vision & Strategy

Subtitle AI aims to be the standard open, on-device real-time transcription and translation engine for macOS. By running 100% locally with high precision and low latency, it empowers users with accessibility and comprehension across all software ecosystems.

---

## 2. Release Milestones

```mermaid
flowchart LR
    M1[v3.0.1 Presentation Release] --> M2[v3.1 Apple Silicon CoreML / MLX]
    M2 --> M3[v3.2 Local Neural Translation]
    M3 --> M4[v4.0 Built-in HAL Audio Driver]
```

### Milestone 1: v3.0.1 (Current Stable Production Release)
- ✅ Triple-layer hallucination suppression (Silero VAD, logprob gate, repetition regex, YouTube blocklist).
- ✅ Elimination of audio queue starvation and dropped speech during inference.
- ✅ Subtitle pause continuity: retain visible text for 4.0s during natural speech pauses.
- ✅ In-place overlay updates for zero GUI hitching.
- ✅ Full 102/102 test suite pass rate.
- ✅ Multilingual support focused on 6 core languages: `EN`, `HI`, `NE`, `JA`, `KO`, `ZH`.

### Milestone 2: v3.1 (Hardware Acceleration & Efficiency)
- [ ] **Apple Silicon Metal / MLX Engine**: Provide an optional Apple MLX / CoreML Whisper backend to leverage the Apple Neural Engine (ANE) and GPU, dropping inference from 300ms to <120ms.
- [ ] **Custom Styling GUI**: Visual sliders in the overlay for font typography, custom margins, and active word highlighting.
- [ ] **Multi-Display Drag & Snap**: Auto-docking overlay to top/bottom edges of secondary displays.

### Milestone 3: v3.2 (Local Neural Translation & Diarization)
- [ ] **Embedded MarianMT / NLLB Translation**: Completely offline neural translation without external server dependencies.
- [ ] **Speaker Diarization**: Color-code subtitles according to distinct speaker voices.
- [ ] **Vocabulary Boosting**: Allow users to supply custom technical terms, acronyms, and names.

### Milestone 4: v4.0 (Autonomous Zero-Setup Driver)
- [ ] **Integrated CoreAudio System Extension**: Remove the need for external BlackHole driver installation via an integrated Apple System Extension.
- [ ] **Application-Specific Tap**: Selectively capture single applications (e.g. Brave only, Zoom only) without routing system-wide audio.
