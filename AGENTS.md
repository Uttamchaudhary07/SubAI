# Agent Guidelines (AGENTS.md)

## Subtitle AI Mac v3.0

This document defines strict operational rules, architectural boundaries, and verification procedures for any AI agent modifying or maintaining this codebase.

---

## 1. Core Principles for AI Agents

1. **Strict Scope Enforcement**:
   - Only modify files directly relevant to the user request.
   - Do NOT touch macOS Spaces code (`src/subtitle_ai/platform/macos_spaces.py`) or window focus attributes without explicit instructions.
2. **Deterministic Test Verification**:
   - After any modification, ALWAYS run the full test suite:
     ```bash
     cd ~/learn/Learning/Subtitle-AI-Mac-v3.0-new && .venv/bin/pytest -q
     ```
   - All 102 tests must pass with 0 failures before finishing a turn.
3. **No Unintentional Breaking Changes**:
   - Respect regression tests. Tests like `test_v15_changes.py`, `test_v18_changes.py`, `test_v22_accuracy_spaces.py`, and `test_v23_regressions.py` assert specific architectural contracts.
   - Do not remove or alter comments marked with NF tags (`NF-03`, `NF-05`, `F-08`, etc.).
4. **Real-Time Safety in PortAudio Callback**:
   - `SoundDeviceSource.on_audio` runs on a real-time C callback thread.
   - **NEVER** acquire Python locks, perform file I/O, allocate dynamic heap grids, or invoke network calls inside this callback.
   - Audio must be copied cleanly once and placed onto `queue.Queue`.

---

## 2. Component Guidelines

### Audio Subsystem
- Sample rate: Standardized to 16,000 Hz float32 mono across all internal components.
- Blocksize: Default is 512 frames (32 ms) or 1024 frames (64 ms).
- Device Selection: Always look up devices by name (`"BlackHole 2ch"`) rather than fragile static integer indices.

### VAD & Speech Gate
- Trust Silero VAD when loaded. Do not introduce naive RMS fallbacks that override Silero's neural decisions on silence or room noise.
- Maintain hangover frames (default 4 frames, ~250–350 ms) to bridge short unvoiced consonants.

### Faster-Whisper ASR
- Quantization: Always use `compute_type="int8"` on CPU for optimal speed and memory efficiency.
- CPU Threads: Limit thread pool to `min(4, os.cpu_count() or 4)` to prevent core thrashing.
- Decoding: Use `without_timestamps=True` for streaming unless word-level timeline alignment is explicitly required.
- Do NOT enable `condition_on_previous_text` on rolling streaming windows—it causes repetitive hallucination spirals.

### Overlay Window
- The overlay is an independent `Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus` panel.
- On macOS, `configure_spaces(self)` must only be called once upon initial window creation. Do not re-invoke AppKit APIs on every subtitle tick.
- Update text in-place when already in expanded mode to avoid expensive Qt stylesheet recalculations.

---

## 3. Mandatory Checklist Before Finishing

- [ ] `.venv/bin/pytest -q` returns 102 passed.
- [ ] No regression in language support (`en`, `hi`, `ne`, `ja`, `ko`, `zh`, `auto`).
- [ ] No regression in hallucination blocking (repetition loops and YouTube phrases rejected).
- [ ] Settings version migration remains intact in `src/subtitle_ai/config.py`.
