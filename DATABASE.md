# State Management & Persistence (DATABASE.md)

## Subtitle AI Mac v3.0

---

## 1. Overview

Subtitle AI Mac is designed as a zero-cloud, privacy-preserving application. It does not use an external relational database (like PostgreSQL or MySQL) or a cloud database. All persistent state is managed locally through an atomic JSON settings store, while runtime audio data and metrics reside entirely in volatile memory.

---

## 2. Persistent State Store: Settings JSON

### 2.1 File Location
- Default Path: `~/.subtitle-ai/settings.json`
- Override Path: Controlled via environment variable `SUBTITLE_AI_CONFIG`.

### 2.2 Schema & Data Fields

```json
{
  "config_version": 6,
  "input_language": "auto",
  "subtitle_language": "original",
  "whisper_model": "small",
  "asr_engine": "faster_whisper",
  "whisper_device": "auto",
  "compute_type": "int8",
  "beam_size": 3,
  "translation_provider": "identity",
  "translation_endpoint": "",
  "audio_device": null,
  "audio_device_name": "BlackHole 2ch",
  "audio_loopback": false,
  "sample_rate": 16000,
  "overlay_position": "bottom-center",
  "overlay_width": 960,
  "font_size": 28,
  "background_opacity": 78,
  "click_through": false,
  "desktop_mode": "all",
  "target_display": -1,
  "max_lines": 2,
  "reading_ms": 4000,
  "stream_hop_ms": 120,
  "stream_start_ms": 650,
  "stream_context_ms": 3500,
  "stream_max_ms": 4500,
  "stream_silence_ms": 480,
  "stream_min_speech_ms": 180,
  "stream_inference_ms": 520,
  "stabilization_repeats": 2,
  "integration_mode": "auto",
  "predictive_target_lead_s": 1.5,
  "predictive_min_lead_s": 0.35,
  "browser_ipc_path": "~/.subtitle-ai/v3.sock",
  "browser_audio_host": "127.0.0.1",
  "browser_audio_port": 8765,
  "stream_length_ms": 5000,
  "stream_step_ms": 700,
  "stream_threads": 4
}
```

---

## 3. Atomic Write Architecture

To prevent corruption from unexpected power loss or crashes, writes to `settings.json` are performed atomically:

```python
fd, tmp_name = tempfile.mkstemp(prefix=".settings-", suffix=".json", dir=path.parent)
try:
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
    os.replace(tmp_name, path)
finally:
    if os.path.exists(tmp_name):
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
```

1. Data is written and flushed to a hidden temporary file on the same filesystem.
2. `os.replace()` performs an atomic inode swap, ensuring `settings.json` is never half-written.

---

## 4. Version Migrations (v1 to v6)

The application automatically upgrades configuration files across releases:
- **v1–v3**: Upgraded legacy tiny model to base.
- **v4**: Introduced universal desktop mode.
- **v5**: Added browser bridge port configurations.
- **v6 (Current)**: Automatically resets stale output device indices (`audio_device -> None`), resets engine from deprecated `whispercpp_stream` to `faster_whisper`, and enables name-based device resolution.

---

## 5. In-Memory State Stores

| Store | Scope | Capacity | Mutability |
|---|---|---|---|
| `RingBuffer` | `SubtitlePipeline` | ~72,000 float32 (288 KB) | Worker thread only |
| `AudioQueue` (`queue.Queue`) | Inter-thread bridge | 32 audio frames (~1 MB) | Thread-safe bounded |
| `WordStabilizer` | `SubtitlePipeline` | Last 20 tokens | Worker thread only |
| `_metrics` Dict | Application diagnostics | ~16 key-values | Protected by `_metrics_lock` |
