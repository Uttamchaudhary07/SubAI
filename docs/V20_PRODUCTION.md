# v2.0 Production Architecture

Subtitle AI v2.0 is a standalone desktop application. The browser/player is not
integrated with the application; the software captures system audio and renders
an independent overlay.

## Runtime pipeline

```text
CoreAudio / BlackHole
        |
        v
PortAudio callback
        |
        v
bounded queue
        |
        v
fixed ring buffer
        |
        +--> short-hop VAD
        |
        v
rolling ASR context
        |
        v
Faster-Whisper backend
        |
        v
word/hypothesis stabilization
        |
        v
overlap-aware hypothesis merge
        |
        v
translation provider
        |
        v
native non-activating macOS overlay
```

## Latency safeguards

- 1024-frame CoreAudio callback.
- No ML or blocking operations inside the audio callback.
- Bounded queue with stale-audio dropping.
- Fixed-capacity ring buffer.
- Short VAD hops.
- Early first ASR window.
- Bounded rolling context.
- Single-flight ASR worker.
- Warmed model before audio capture begins.
- No temporary audio files.
- Explicit ASR shutdown.
- Optional translation has a short timeout.

## Accuracy safeguards

- Silero VAD when available.
- Quiet BlackHole fallback.
- Beam search is configurable (default 2).
- `initial_prompt` carries a short previous-text context.
- Word timestamps remain enabled.
- Rolling hypotheses are stabilized.
- Suffix/prefix overlap is removed before a new hypothesis is shown.
- No-speech and compression-ratio filters remain enabled.

## macOS Spaces

The subtitle panel is a separate Qt window configured through AppKit as:

- non-activating panel
- floating level
- `CanJoinAllSpaces`
- `FullScreenAuxiliary`
- `IgnoresCycle`

The application never activates the control window when a subtitle arrives.

With **All desktops / Spaces**, the panel is visible on every Space. To move it,
temporarily disable click-through and drag it to the desired screen position.
The position is retained for the session.

## Audio

Recommended macOS routing:

```text
System Output
      |
      v
Multi-Output Device
   |            |
   v            v
Buds/Speakers  BlackHole 2ch
                    |
                    v
               Subtitle AI
```

Subtitle AI does not perform playback. macOS owns playback.

## Benchmarking

Before choosing a faster Apple-Silicon backend, benchmark the actual machine:

```bash
python scripts/benchmark_asr.py sample.wav --models tiny base small
```

The backend interface is intentionally isolated so future `whisper.cpp` or MLX
implementations can be added without rewriting the audio, subtitle, translation,
or overlay layers.
