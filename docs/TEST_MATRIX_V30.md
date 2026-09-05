# v3.0 Test Matrix

## Automated in this release

| Area | Test | Result target |
|---|---|---|
| Python syntax | `compileall` | pass |
| Unit/regression | `python -m pytest -q` | pass |
| Ring buffer | bounded + latest-tail | pass |
| Transcript merge | overlap + regression cases | pass |
| Subtitle timeline | bounded + point lookup | pass |
| Playback coordinator | pause/resume threshold | pass |
| Unix IPC | client/server round trip | pass |
| Native host | stdio -> Unix socket forwarding | pass |
| Browser JS | `node --check` all JS | pass |
| Manifest | MV3/nativeMessaging/tabCapture | pass |

## Hardware/integration tests required on a real Mac

These cannot be truthfully simulated inside a generic Linux build environment:

1. BlackHole 2ch receives the Multi-Output Device signal.
2. Normal headphones/speakers still hear the source while BlackHole receives it.
3. Brave normal window works with the browser bridge.
4. Brave Private/Tor window falls back cleanly if extension capture is unavailable.
5. Fullscreen video and macOS Spaces keep the subtitle overlay visible without focus stealing.
6. Tab audio capture can start only after explicit user invocation.
7. Browser capture does not mute the user's playback; the extension re-routes captured audio to the destination.
8. Browser/native IPC reconnects after app restart.
9. Seeking resets subtitle/media synchronization.
10. ASR performance is benchmarked on the actual Apple Silicon machine with the chosen model.
11. Long-form video does not grow memory or latency without bound.
12. Protected/DRM players remain on the universal system-audio path rather than entering an unsafe predictive state.

## Important limitation

A generic browser adapter must not claim future-media prefetch merely because it can see a `<video>` element or capture current tab audio. The predictive controller therefore remains disabled until an adapter proves a genuine future-audio source.
