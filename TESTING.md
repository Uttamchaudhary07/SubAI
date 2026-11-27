# Testing Guide & Verification (TESTING.md)

## Subtitle AI Mac v3.0

---

## 1. Testing Philosophy

Subtitle AI uses deterministic automated testing alongside simulated audio streams to ensure that:
1. Real-time audio ingestion never crashes or blocks.
2. Latency regression guards are strictly enforced.
3. Multi-language output (English, Hindi, Nepali, Japanese, Korean, Chinese) is preserved.
4. macOS Cocoa / AppKit window properties remain non-activating and space-invariant.

---

## 2. Running Automated Tests

Run the full automated test suite:
```bash
cd ~/learn/Learning/Subtitle-AI-Mac-v3.0-new
source .venv/bin/activate
pytest -q
```
**Expected Output**: `102 passed in ~6.0s`

### Running Individual Test Suites
```bash
# Architecture & IPC tests
pytest tests/test_v30_architecture.py -v

# Real-time pipeline performance & queue tests
pytest tests/test_pipeline_performance.py -v

# Multilingual CJK & language routing tests
pytest tests/test_multilingual_accuracy.py -v

# Functional & regression guards
pytest tests/test_v31_functional.py -v
```

---

## 3. Test Suites Breakdown (102 Tests)

| Test File | Tests | Focus Area |
|---|---|---|
| `test_auto_language_routing.py` | 3 | Context window collection in Auto-Detect mode |
| `test_browser_audio_server.py` | 8 | WebSocket PCM server (port 8765) and tab audio pause/resume |
| `test_device_resolution.py` | 4 | Name-based audio device resolution for BlackHole 2ch |
| `test_multilingual_accuracy.py` | 6 | CJK space suppression, language list checks, language switching |
| `test_pipeline_performance.py` | 11 | RingBuffer tailing, atomic queue push, VAD execution timings |
| `test_v15_changes.py` | 5 | Focus invariance, AppKit panel styles, decoding parameters |
| `test_v18_changes.py` | 4 | Overlay lifecycle, independent window ordering, latency defaults |
| `test_v22_accuracy_spaces.py` | 4 | Settings clamping, language locking, All-Spaces behavior |
| `test_v23_regressions.py` | 4 | France -> France to Spain merger guard, faster-whisper default |
| `test_v30_architecture.py` | 20 | Control socket, playback timeline, pause coordinator |
| `test_v31_functional.py` | 33 | Complete integration, queue drop counters, stall recovery |

---

## 4. Live Verification Procedure (Manual Presentation Check)

1. **Audio Routing Verification**:
   - Play a YouTube video or audio file in Brave / Chrome.
   - Open macOS `System Settings → Sound → Input → BlackHole 2ch`.
   - Verify that the input level meter moves with the audio.
2. **App Launch**:
   ```bash
   subtitle-ai
   ```
3. **Capture Source**: Ensure `BlackHole 2ch` is selected.
4. **Click Start**:
   - Subtitle AI displays `● Live` island pill.
   - Within 0.5–1.0s of speech, floating subtitle expands and renders live text.
   - When the speaker pauses, verify text remains visible for 4.0s before smoothly returning to the pill.
