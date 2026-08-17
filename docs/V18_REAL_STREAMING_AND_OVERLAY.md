# v1.8 Real Streaming + Native macOS Overlay

## What changed

- Subtitle overlay is created as soon as Start is pressed, before the first subtitle arrives.
- macOS overlay uses a non-activating native window configuration and `orderFrontRegardless()` so subtitle updates do not activate Subtitle AI.
- `All desktops / Spaces` uses `CanJoinAllSpaces + FullScreenAuxiliary + IgnoresCycle`.
- The overlay remains alive after a subtitle times out; only the text is cleared.
- Click-through is applied at both Qt and native macOS levels.
- When click-through is disabled before starting, the overlay can be dragged and its position is retained.
- Streaming defaults are lower latency: 500 ms start, 260 ms inference cadence, 1.4 s rolling context, 160 ms silence flush.
- Audio buffering avoids repeated `np.concatenate()` on every callback by batching chunks and only materializing a snapshot for VAD/ASR.

## macOS usage

1. Set macOS Sound Output to a Multi-Output Device containing your normal headphones/speakers and BlackHole 2ch.
2. In Subtitle AI choose `BlackHole 2ch` as Capture source.
3. Choose `All desktops / Spaces` for the overlay.
4. To position the overlay, disable `Click-through overlay` before pressing Start, then drag the panel on the Space where you want to watch. Re-enable click-through afterwards.
5. The Subtitle AI control window can stay on another Space. The subtitle panel is independent.

## Important

The project remains backend-compatible with Faster-Whisper. A true MLX/whisper.cpp backend still requires a device benchmark on the target Mac before selecting it as the default. v1.8 therefore improves the streaming/orchestration path without claiming unmeasured Apple-Silicon inference gains.
