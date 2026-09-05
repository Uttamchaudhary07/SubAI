# Subtitle AI v3.0

Universal low-latency real-time subtitles for macOS, with an optional Chromium/Brave player bridge.

## What changed in v3.0

- Kept the proven native system-audio path as the universal compatibility layer.
- Added a media clock and subtitle timeline so ASR output can be aligned to player time when a player adapter is available.
- Added a playback coordinator with safe pause/resume logic.
- Added a local Unix-socket control plane.
- Added a Chromium/Brave Manifest V3 bridge for playback state, playback commands, and optional tab audio capture.
- Added a localhost WebSocket PCM ingress for browser tab audio.
- Added a native messaging host and macOS installer helper.
- Preserved the macOS Spaces overlay as an independent, non-activating window.
- Added deterministic v3 architecture and IPC tests.

## Important: no fake zero-latency mode

The project distinguishes **current-audio capture** from **future-media prefetch**. A browser extension can often report the current `<video>` state and, with user permission, capture current tab audio. That does not automatically mean it can read future media bytes.

The predictive controller is therefore gated on four capabilities:

```text
read playback state
control playback
capture audio
prefetch future media
```

The generic browser bridge reports `prefetch=false`, so v3 will not deadlock by pausing a player whose audio it needs to recognize. System-audio mode remains the fallback for Brave Tor, protected media, VLC, and arbitrary desktop sources.

## Run

```bash
python -m pip install -e .
subtitle-ai
```

For development tests:

```bash
python -m pytest -q
```

## macOS audio

Use a Multi-Output Device containing your normal speakers/headphones and BlackHole 2ch. Select BlackHole 2ch as the Subtitle AI capture source.

## Browser bridge

See `browser_extension/README.md` and `docs/V30_ARCHITECTURE.md`.

The browser bridge is an optional accelerator/integration layer, not a dependency of the subtitle engine.
