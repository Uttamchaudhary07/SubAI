# Contributing Guidelines (CONTRIBUTING.md)

## Subtitle AI Mac v3.0

Thank you for contributing to **Subtitle AI Mac**! To maintain ultra-low latency, real-time audio stability, and focus-invariant presentation on macOS, please adhere to these guidelines.

---

## 1. Development Setup

1. **Clone and Setup Virtual Environment**:
   ```bash
   git clone <repo-url>
   cd Subtitle-AI-Mac-v3.0-new
   python3.10 -m venv .venv
   source .venv/bin/activate
   pip install --upgrade pip
   pip install -e ".[dev]"
   ```

2. **System Audio Driver Setup**:
   - Install BlackHole 2ch via Homebrew:
     ```bash
     brew install blackhole-2ch
     ```
   - Open macOS `Audio MIDI Setup` and create a **Multi-Output Device** with your physical speakers/headphones and BlackHole 2ch.

---

## 2. Real-Time Audio Constraints (Critical)

Any code operating in `src/subtitle_ai/audio/sounddevice_source.py` must obey strict real-time programming rules:
- **No Python Locks**: Do NOT acquire threading locks or GIL-heavy locks inside the PortAudio C callback thread.
- **No Disk or Network I/O**: Do NOT write to log files or make network calls in the audio callback.
- **No Dynamic Allocations**: Avoid dynamic array resizing. Use fixed-capacity pre-allocated buffers.

---

## 3. Pull Request Requirements

Before submitting any Pull Request:
1. **Run the Automated Test Suite**:
   ```bash
   source .venv/bin/activate
   pytest -q
   ```
   **All 102 tests must pass with 0 failures.**
2. **Regression Check**:
   - Ensure `tests/test_v15_changes.py`, `tests/test_v18_changes.py`, `tests/test_v22_accuracy_spaces.py`, and `tests/test_v23_regressions.py` pass without modification.
3. **Commit Messages**: Follow standard Conventional Commits:
   - `fix: resolve audio queue overflow during model inference`
   - `perf: optimize Faster-Whisper streaming with without_timestamps`
   - `docs: update PRD and architecture diagrams`
