# Architecture

`AudioSource -> SpeechGate -> WhisperEngine -> TranslationProvider -> SubtitleOverlay`

- AudioSource is the only OS-sensitive layer.
- Silero VAD is preferred when the optional ML dependency is installed; the code has a conservative energy fallback so setup and UI remain usable.
- Faster Whisper is the selected ASR family and is configurable per user need.
- TranslationProvider is replaceable.
- Overlay is a native PySide6 window. macOS Spaces behavior is isolated in `platform/macos_spaces.py`.
- The UI contains configuration only; it never owns audio/ML logic.

## Mobile
The shared interfaces are intentionally small enough to map to Kotlin/Swift clients. Android/iOS system audio capture and floating overlay APIs must be implemented with each platform's native permission model; desktop code is not copied into mobile clients.


## v2.0 production streaming path

`AudioSource -> bounded queue -> rolling buffer -> SpeechGate -> reusable ASR backend -> WordStabilizer -> TranslationProvider -> SubtitleOverlay`.

The live ASR context is bounded and old queued audio is dropped under backpressure so latency does not grow indefinitely. The ASR backend is abstracted so Faster-Whisper remains the fallback while measured whisper.cpp/MLX candidates can be added without rewriting the pipeline.
