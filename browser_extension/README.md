# Subtitle AI Browser Bridge v3

This is an optional Chromium/Brave integration. The native desktop application remains the universal engine and system-audio path, so the project does not depend on an extension.

## What it does

- Detects the active page's primary `<video>` element.
- Reports media position, play/pause, playback rate, duration and fullscreen state.
- Uses Chrome/Chromium `tabCapture` after an explicit user action to stream 16 kHz mono PCM to the local app.
- Uses native messaging for low-overhead control and playback commands.
- Leaves Brave Tor/private windows usable through the universal system-audio path if the extension is unavailable.

## What it deliberately does NOT claim

The browser bridge does not pretend that every DRM/protected player can expose future media bytes. The true ASR-ahead-of-playback controller is gated on a source reporting `can_prefetch_media=true`. v3 includes the synchronization core and tests for that future-capable adapter, but the shipped generic browser bridge reports `false` for prefetch capability.

This avoids a deadlock where pausing a browser player also stops the audio needed by ASR.

## Install on macOS

1. Start the Subtitle AI app once so its Unix socket is created.
2. Load this folder as an unpacked extension in a Chromium-compatible browser.
3. Copy the extension ID.
4. Run:

```bash
./browser_extension/install_native_host_macos.sh <extension-id>
```

5. Reload the extension and start Subtitle AI.
6. Use **Enable tab audio** only when you want browser tab capture.

Native messaging requires a registered host and an exact extension origin; wildcards are not accepted by Chromium's native messaging manifest.
