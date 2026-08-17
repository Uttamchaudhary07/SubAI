# Subtitle AI v2.1

Standalone local subtitle software with a native whisper.cpp streaming backend.

## macOS

1. Configure Sound Output as a Multi-Output Device containing your normal
   speakers/headphones plus BlackHole 2ch.
2. Run `brew install sdl2`.
3. Run:
   `python -m pip install git+https://github.com/aarnphm/whispercpp.git`
4. Run:
   `python -m pip install -e .`
5. Start:
   `subtitle-ai`

Select `BlackHole 2ch` as the capture source.

The default ASR engine is now **Whisper.cpp native streaming**. Faster-Whisper
remains available as a fallback engine in the UI.

The overlay remains a separate non-activating macOS window and keeps the
existing Spaces support.
