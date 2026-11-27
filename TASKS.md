# Task Management & Backlog (TASKS.md)

## Subtitle AI Mac v3.0

---

## 1. Presentation Readiness Checklist

| Item | Status | Verification Command | Notes |
|---|---|---|---|
| Zero test regressions | ✅ Done | `pytest -q` -> 102 passed | All unit & regression tests green |
| Silero VAD noise gate | ✅ Done | Unit verified | Bypassed naive RMS override on silence |
| Whisper `without_timestamps` | ✅ Done | Benchmarked | 23% speedup (~795ms on small model) |
| Audio queue starvation fix | ✅ Done | Unit verified | Backlog threshold relaxed to 120 chunks |
| Pause reading continuity | ✅ Done | UI verified | `reading_ms` set to 4000ms |
| In-place overlay rendering | ✅ Done | UI verified | Zero AppKit/stylesheet recomputation |
| Repetition loop detector | ✅ Done | Regex test verified | Blocks Indic & Latin degenerate loops |

---

## 2. Completed Engineering Tasks (v3.0.1)

- [x] **TASK-01**: Fix `SpeechGate.has_speech` fallback bug that overrode Silero VAD on noise.
- [x] **TASK-02**: Add 4-frame hangover buffer to bridge stop consonants and quiet inter-word breaths.
- [x] **TASK-03**: Optimize `FasterWhisperBackend` with `without_timestamps=True` and 4-thread CPU pool.
- [x] **TASK-04**: Adjust audio queue backlog threshold to prevent dropping speech during inference.
- [x] **TASK-05**: Implement multi-script repetition loop detector regex `(.{1,4}?)\1{3,}`.
- [x] **TASK-06**: Extend subtitle hold timer to 4.0 seconds for speaker breaks.
- [x] **TASK-07**: Optimize `SubtitleOverlay.show_subtitle` for in-place label updates.
- [x] **TASK-08**: Update test suite to align with 6 core languages (EN, HI, NE, JA, KO, ZH).
- [x] **TASK-09**: Validate 102 automated tests passing cleanly.

---

## 3. Active & Upcoming Tasks (v3.1)

- [ ] **TASK-10**: Benchmark Apple MLX Whisper backend on M-series chips for sub-150ms latency.
- [ ] **TASK-11**: Implement audio level visualizer animation smoothing in `MainWindow`.
- [ ] **TASK-12**: Add optional subtitle export to `.srt` / `.vtt` file on session stop.
- [ ] **TASK-13**: Create automated notarized `.dmg` installer using GitHub Actions.

---

## 4. Technical Debt & Code Health

- [x] **TD-01**: Stale configuration keys migrated cleanly via `Settings.load()` v6 migration.
- [x] **TD-02**: Removed unnecessary array allocations in `SoundDeviceSource.on_audio`.
- [ ] **TD-03**: Decouple `LocalIPCServer` asyncio event loop from PySide main thread to dedicated worker thread.
