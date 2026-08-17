# macOS setup

## 1. Install and run

Use Python 3.11-3.13:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
subtitle-ai
```

## 2. Route playback into BlackHole

macOS normally exposes another application's playback as an output, not as a microphone input. For system-wide subtitles, route playback through a CoreAudio loopback device such as BlackHole.

In **Audio MIDI Setup** create or verify a **Multi-Output Device** containing:

- your normal speakers/headphones (for example MacBook Air Speakers or 968BT)
- **BlackHole 2ch**

Keep your normal speakers/headphones as the primary clock device and enable drift correction for BlackHole if Audio MIDI Setup exposes it.

Then set **System Settings -> Sound -> Output** to that Multi-Output Device.

In Subtitle AI select:

```text
Audio source: BlackHole 2ch
```

Do not select `MacBook Air Speakers` as the capture source; that is an output device.

## 3. Verify routing before Whisper

With a video playing:

```bash
python scripts/mac_audio_check.py
python scripts/test_audio_level.py --device <BLACKHOLE_INDEX> --seconds 10
```

The RMS value should be non-zero while the video has audio.

## 4. Start Subtitle AI

Use:

- Input language: Auto detect
- Subtitle language: English
- Whisper model: tiny for the first test, then small for accuracy
- Translation: Whisper native -> English
- Desktop: All desktops / Spaces
- Click-through: enabled

The UI meter must move first. If it does not, do not debug Whisper yet; fix the macOS Multi-Output routing.
