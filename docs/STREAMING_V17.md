# v1.7 streaming engine

The live path is now incremental rather than sentence-sized chunk based:

```text
CoreAudio / BlackHole
        ↓
1024-frame callback
        ↓
16 kHz mono fast-path resampling
        ↓
queue + bounded rolling buffer
        ↓
Silero VAD (short hop)
        ↓
~650 ms first decode
        ↓
~380 ms rolling inference cadence
        ↓
bounded 1.8 s ASR context
        ↓
word-level Faster-Whisper result
        ↓
hypothesis stabilizer
        ↓
overlay
```

### Latency safeguards

- The Whisper model is loaded and warmed once.
- Audio is never written to disk.
- The capture callback uses a smaller 1024-frame block.
- 48 kHz -> 16 kHz uses a cheap decimation path when the ratio is exact.
- ASR uses a bounded rolling context.
- New audio is preferred over stale queued audio.
- Inference is serialized so multiple Whisper calls cannot pile up.
- Word timestamps are requested for future synchronization/segmentation.
- Partial hypotheses are stabilized before being displayed.
- The UI and overlay remain outside the ASR worker.

### Benchmark

On the target Mac, benchmark model sizes with:

```bash
python scripts/benchmark_asr.py path/to/sample.wav --models tiny base small
```

This reports wall-clock inference time and real-time factor. It intentionally does not claim that MLX or whisper.cpp is faster without measuring them on the actual machine.

### macOS Spaces

`All desktops / Spaces` uses a non-activating native macOS window and no longer uses
`Stationary`. This keeps the panel available across Spaces while allowing it to be
dragged when click-through is disabled. `Current desktop / Space` leaves Space
placement to Mission Control without activating the Subtitle AI control window.
