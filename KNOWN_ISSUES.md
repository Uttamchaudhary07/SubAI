# Known Issues & Edge Cases (KNOWN_ISSUES.md)

## Subtitle AI Mac v3.0

---

## 1. Documented Edge Cases & Workarounds

### 1.1 Brave Tor Window Audio Capture
- **Issue**: The browser extension bridge cannot capture audio inside Brave Tor windows.
- **Cause**: The Chromium Tor implementation deliberately blocks all browser extension audio capture APIs to prevent browser fingerprinting and audio side-channel tracking.
- **Workaround**: Standard system audio capture via BlackHole 2ch operates at the macOS kernel/HAL level and captures Brave Tor audio with zero issues.

### 1.2 Multi-Output Device Audio Drift on macOS
- **Issue**: After prolonged playback (several hours), audio may exhibit subtle crackling or phase drift.
- **Cause**: Physical headphones and virtual BlackHole run on separate hardware clocks.
- **Resolution**: In macOS **Audio MIDI Setup**, ensure **Drift Correction** is **checked** for BlackHole 2ch, but **unchecked** for your physical headphones (master device).

### 1.3 First-Time Model Warmup Delay
- **Issue**: When launching the application for the very first time with a newly selected model (e.g. `small` or `medium`), the status displays `Loading model…` for 20–40 seconds.
- **Cause**: CTranslate2 downloads and caches model weights from Hugging Face (`~/.cache/huggingface/hub/`) and initializes the memory layout.
- **Resolution**: Subsequent launches load instantly from the local SSD cache (~1.5–3.0 seconds). Pre-launch the app once before live presentations.

### 1.4 macOS Microphone Permission Prompt
- **Issue**: On fresh macOS installations, running from Terminal prompts `Terminal would like to access the microphone`.
- **Cause**: macOS TCC (Transparency, Consent, and Control) security framework gates all audio input access (including virtual loopback drivers).
- **Resolution**: Click **Allow**. If denied, enable in `System Settings → Privacy & Security → Microphone`.
