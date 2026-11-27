# Monitoring & Observability (MONITORING.md)

## Subtitle AI Mac v3.0

---

## 1. Metrics & Telemetry Subsystem

Subtitle AI maintains an in-memory, lock-free metrics ledger inside `SubtitlePipeline` to monitor audio throughput, queue health, inference duration, and end-to-end latency in real time.

### Metrics Schema (`_metrics` Dict)

| Metric Key | Type | Description |
|---|---|---|
| `audio_seconds` | `float` | Cumulative seconds of raw audio ingested |
| `dropped_audio_chunks` | `int` | Count of dropped audio blocks under extreme backlog |
| `queue_stalls` | `int` | Number of times the audio queue exceeded threshold |
| `stalls_recovered` | `int` | Number of automated stall recoveries triggered |
| `asr_calls` | `int` | Total count of completed Whisper inference passes |
| `subtitle_count` | `int` | Total number of valid subtitles emitted to overlay |
| `vad_ms` | `float` | Duration of last Silero VAD evaluation in milliseconds |
| `last_asr_ms` | `float` | Duration of last Faster-Whisper inference in ms |
| `avg_asr_ms` | `float` | Rolling average Faster-Whisper inference duration |
| `merge_ms` | `float` | Duration of hypothesis stabilization and CJK merge |
| `e2e_latency_ms` | `float` | Estimated end-to-end latency ($T_{\text{vad}} + T_{\text{asr}} + T_{\text{merge}}$) |
| `queue_depth` | `int` | Current number of unread chunks in `self.q` |
| `buffer_ms` | `float` | Milliseconds of audio currently stored in `RingBuffer` |
| `time_since_last_subtitle` | `float` | Seconds elapsed since last subtitle was emitted |

---

## 2. Live Status Reporting

The UI status bar in `MainWindow` provides instant visual feedback of the active pipeline:

- **Idle**: `● Ready`
- **Loading Model**: `● Loading model… (may take 20–60 s first time)`
- **Listening**: `● Listening — Faster-Whisper · Auto language detection`
- **Active Transcription**: `● Live · 308 ms ASR (E2E: 343 ms)`

---

## 3. Structured Stall Diagnostics

If speech is active but inference fails to complete within 3.5 seconds, the watchdog logs a structured diagnostic:

```text
[WARNING] [STALL DIAGNOSTIC] ASR stall detected: queue_size=0, buffer_ms=3500, audio_rms=0.0142, silence_age=0.12s, time_since_last_sub=3.52s, last_asr_ms=795
```

This diagnostic pinpoints whether a delay is caused by audio hardware starvation, VAD misclassification, or slow model execution.
