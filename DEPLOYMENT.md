# Deployment & Presentation Runbook (DEPLOYMENT.md)

## Subtitle AI Mac v3.0

This runbook provides step-by-step instructions to deploy, run, and present Subtitle AI Mac with zero errors during live demonstrations.

---

## 1. Quick Presentation Runbook (5-Minute Setup)

### Step 1: Verify BlackHole Audio Loopback
Ensure BlackHole 2ch is installed:
```bash
brew install blackhole-2ch
```

### Step 2: Configure macOS Sound Output
1. Open **Audio MIDI Setup** (press `Cmd + Space`, type `Audio MIDI Setup`).
2. Click the `+` icon at the bottom-left → **Create Multi-Output Device**.
3. In the device list on the right, check:
   - ✅ **Your physical headphones or speakers** (set as **Master Device**, Drift Correction **unchecked**).
   - ✅ **BlackHole 2ch** (Drift Correction **checked**).
4. Click the Apple menu () → **System Settings → Sound → Output** → Select **Multi-Output Device**.
   *(Audio will now play through your headphones AND route into BlackHole simultaneously).*

### Step 3: Launch Subtitle AI
```bash
cd ~/learn/Learning/Subtitle-AI-Mac-v3.0-new
source .venv/bin/activate
subtitle-ai
```

### Step 4: Configure & Start
1. **Capture source**: Select `BlackHole 2ch`.
2. **ASR engine**: `Faster-Whisper live accuracy`.
3. **Whisper model**: Select `base` (ultra-fast, ~300ms) or `small` (high accuracy).
4. **Input language**: Select `Auto detect` or choose directly (`English`, `Japanese`, `Hindi`, `Nepali`, `Korean`, `Chinese`).
5. Click **Start subtitles**.
6. The green `● Live` pill appears on screen. Start playing your media!

---

## 2. Packaging as a Standalone macOS App (`.app`)

To build a standalone macOS application bundle:

```bash
source .venv/bin/activate
pip install py2app
python packaging/setup_mac.py py2app
```

The resulting `Subtitle AI.app` will be created in the `dist/` directory.

---

## 3. Emergency Troubleshooting for Live Demos

| Symptom | Root Cause | Instant Fix |
|---|---|---|
| **No audio level meter movement** | macOS Output is set directly to headphones, not Multi-Output Device | Go to System Settings → Sound → Output → Select **Multi-Output Device** |
| **Microphone Permission Denied** | Terminal or Subtitle AI lacks microphone access | Go to System Settings → Privacy & Security → Microphone → Enable Terminal / Subtitle AI |
| **Subtitle does not show on pause** | Speaker paused; normal behavior | Subtitle stays visible for 4.0s before shrinking to the island pill |
| **Model loading takes ~20s** | First-time model download / warmup | Normal on first launch. Pre-warm the app before the audience arrives |
