# Subtitle AI v3.0 Architecture

v3.0 turns the project into a **universal subtitle engine with optional player integrations**.
The desktop/native core remains the compatibility layer. Browser integrations are thin adapters and never become the source of truth for ASR.

## Runtime

```text
                         VIDEO / AUDIO SOURCE
                                  |
               +------------------+------------------+
               |                                     |
        Browser/player adapter                 System audio adapter
               |                                     |
        playback metadata                     BlackHole/CoreAudio
        optional tab PCM                            |
               |                                     |
               +------------------+------------------+
                                  |
                             Audio Engine
                    ring buffer -> VAD -> ASR
                                  |
                           Subtitle Intelligence
                 stabilization -> segmentation -> timing
                                  |
                         Subtitle timeline
                           /                \
                          /                  \
                    macOS overlay       browser bridge
```

## Two modes

### Universal mode

The native app captures system audio. This works when browser integration is unavailable, including private/Tor/protected-player cases where extension APIs may be unavailable or unsuitable.

### Playback-aware mode

The synchronization core can pause/resume a player when the subtitle timeline is not ready. **It is only enabled when an adapter explicitly proves that it can prefetch future media audio.** Merely being able to inspect a `<video>` element or capture current tab audio is not enough; otherwise pausing the player would stop the audio source and create a deadlock.

v3.0 ships the synchronization machinery and a browser tab-audio bridge, but the generic browser adapter reports `can_prefetch_media=false`. This is deliberate: it prevents a fake "zero latency" claim on DRM/protected or otherwise non-prefetchable sites.

## Browser bridge

The Chromium/Brave bridge:

- uses Manifest V3;
- reports video position, duration, play state, rate and fullscreen state;
- uses native messaging for the control plane;
- can optionally use `tabCapture` after an explicit user action;
- sends 16 kHz mono float32 PCM over a localhost WebSocket;
- can receive playback commands from the native app;
- falls back to system audio when the bridge is not usable.

The native messaging host is registered separately because native messaging requires a registered host and exact extension origins.

## Why the architecture is intentionally conservative

A browser can expose current playback state without exposing a safe, future-readable media buffer. DRM and browser security boundaries make universal future prefetch unrealistic. v3 therefore separates these capabilities:

```text
read playback state
control playback
capture current audio
prefetch future media
```

Only the fourth capability unlocks true ASR-ahead-of-playback synchronization.

## Latency model

For universal mode:

```text
capture -> VAD -> ASR -> stabilization -> render
```

For a future-capable predictive adapter:

```text
prefetch future audio -> ASR -> timeline
                                  |
                                  v
                           playback catches up
```

The goal is not literal zero compute time. The goal is **zero visible subtitle lag** by finishing recognition before the viewer reaches the corresponding media timestamp.

## Failure handling

- browser bridge unavailable -> system audio mode;
- browser tab capture unavailable -> system audio mode;
- native messaging disconnected -> extension continues reporting failure and native app remains usable;
- seek -> synchronization state is reset;
- ASR backpressure -> bounded queues prevent unbounded latency;
- app restart -> stale Unix socket is removed and recreated;
- unsupported/protected media -> no predictive claim is made.

## v3.0 test philosophy

The repository contains deterministic tests for:

- bounded ring buffers;
- overlap-aware transcript handling;
- subtitle timeline bounds and lookup;
- playback sync pause/resume logic;
- Unix-socket IPC round trips;
- browser Manifest V3 configuration;
- existing Spaces overlay invariants;
- legacy regression tests.

A real machine test is still required for CoreAudio/BlackHole, Apple Silicon ASR performance, actual Brave/Chrome versions, fullscreen/Spaces behavior, and player-specific media capture.
