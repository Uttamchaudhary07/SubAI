# Architecture

See `V30_ARCHITECTURE.md` for the current architecture.

At a high level:

```text
source adapter -> audio engine -> VAD -> ASR -> subtitle intelligence -> timeline -> overlay
                         ^                                      |
                         |                                      v
                   system audio                         optional player bridge
```

The native desktop core is the universal path. Browser/player integrations are optional adapters. Predictive playback is gated on genuine future-media prefetch capability.
