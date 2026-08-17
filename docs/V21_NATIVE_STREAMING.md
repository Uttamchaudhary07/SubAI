# v2.1 Native Streaming ASR

v2.0 used continuous audio capture but the Python pipeline still assembled rolling
windows and repeatedly called Faster-Whisper.

v2.1 makes native whisper.cpp streaming the default:

```text
Multi-Output Device
        |
    BlackHole 2ch
        |
  whisper.cpp AudioCapture
        |
  native stream_transcribe
        |
  new-segment callback
        |
  Subtitle AI overlay
```

The Python application no longer owns the rolling audio buffer for the native path.

## macOS setup

```bash
brew install sdl2
python -m pip install git+https://github.com/aarnphm/whispercpp.git
python -m pip install -e .
subtitle-ai
```

Keep macOS Sound Output set to a Multi-Output Device containing your normal
speakers/headphones plus BlackHole 2ch, then select BlackHole 2ch in Subtitle AI.

Whisper-family live inference still uses a bounded real-time decoding context
internally. The important change is that capture, scheduling and decoding are now
owned by the native streaming engine rather than the application's Python
rolling-window scheduler.

The existing non-activating macOS Spaces overlay is retained.
