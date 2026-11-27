# API Reference (API.md)

## Subtitle AI Mac v3.0

---

## 1. Local WebSocket PCM Audio Ingress

Provides real-time browser tab audio streaming into Subtitle AI from Chrome, Brave, or external audio bridges.

- **Endpoint**: `ws://127.0.0.1:8765`
- **Protocol**: Raw binary WebSocket stream.
- **Audio Format**:
  - Sample Rate: `16,000 Hz`
  - Channels: `1` (Mono)
  - Data Type: `32-bit Float Little-Endian (float32 LE)`
- **Behavior**:
  - Upon connection, incoming binary frames are pushed directly into `EngineWorker.push_external_audio()`.
  - While active, physical CoreAudio capture is automatically paused to avoid dual-stream echo.
  - Upon client disconnect, CoreAudio capture seamlessly resumes.

---

## 2. UNIX Domain Socket Control Protocol

Used by browser extensions and native host bridges to synchronize media playback and timeline alignment.

- **Socket Path**: `~/.subtitle-ai/v3.sock`
- **Framing**: Line-delimited JSON (`\n`).

### 2.1 Request: Ping / Capability Query
```json
{
  "type": "ping",
  "client": "chrome-extension://subtitle-ai"
}
```

**Response**:
```json
{
  "type": "pong",
  "status": "ready",
  "version": "3.0.1",
  "capabilities": {
    "read_playback_state": true,
    "control_playback": true,
    "capture_audio": true,
    "prefetch": false
  }
}
```

### 2.2 Event: Media State Update
```json
{
  "type": "media.state",
  "media_time": 42.15,
  "paused": false,
  "rate": 1.0,
  "duration": 360.0,
  "url": "https://youtube.com/watch?v=..."
}
```

---

## 3. Internal Python Component APIs

### 3.1 `SubtitlePipeline`
```python
class SubtitlePipeline:
    def __init__(
        self,
        settings: Settings,
        emit: Callable[[str], None],
        level_emit: Callable[[float], None] | None = None,
        status_emit: Callable[[str], None] | None = None,
        event_emit: Callable[[dict], None] | None = None,
        media_time_fn: Callable[[], float | None] | None = None,
    ): ...

    def start(self) -> None:
        """Start worker thread and initialize Whisper model."""

    def push(self, audio: np.ndarray) -> None:
        """Push raw float32 PCM chunk from PortAudio callback."""

    def stop(self) -> None:
        """Stop worker thread, drain queue, and close model."""
```

### 3.2 `FasterWhisperBackend`
```python
class FasterWhisperBackend:
    def __init__(
        self,
        model_name: str = "base",
        device: str = "auto",
        compute_type: str = "int8",
        beam_size: int = 1,
    ): ...

    def transcribe(
        self,
        audio: np.ndarray,
        language: str = "auto",
        target_language: str = "original",
        previous_text: str = "",
    ) -> ASRResult: ...
```

### 3.3 `SpeechGate`
```python
class SpeechGate:
    def __init__(self, sample_rate: int = 16000, threshold: float = 0.35): ...

    def has_speech(self, audio: np.ndarray) -> bool:
        """Return True if speech detected via Silero VAD or active hangover."""
```
