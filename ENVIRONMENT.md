# Environment & Setup Guide (ENVIRONMENT.md)

## Subtitle AI Mac v3.0

---

## 1. System Requirements

### Hardware
- **Processor**:
  - **Apple Silicon (Recommended)**: M1, M2, M3, M4 (Base, Pro, Max, Ultra). Leverages ARM NEON vector instructions in CTranslate2.
  - **Intel Core**: x86_64 Mac with AVX2 support.
- **Memory (RAM)**:
  - 8 GB RAM minimum (with `base` model).
  - 16 GB RAM recommended (with `small` or `medium` models).
- **Disk Space**: ~2 GB free space for Whisper models and dependencies.

### Software
- **Operating System**: macOS 12 (Monterey), macOS 13 (Ventura), macOS 14 (Sonoma), or macOS 15+ (Sequoia).
- **Python**: Python `3.10.x` or `3.11.x` (recommended installed via Homebrew).
- **Audio Driver**: BlackHole 2ch (`brew install blackhole-2ch`).

---

## 2. Python Environment Setup

```bash
# 1. Install Homebrew if not installed
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# 2. Install Python 3.10 and BlackHole
brew install python@3.10 blackhole-2ch

# 3. Create virtual environment
python3.10 -m venv .venv
source .venv/bin/activate

# 4. Install dependencies in editable mode
pip install --upgrade pip setuptools wheel
pip install -e ".[dev]"
```

---

## 3. Environment Variables

| Variable | Default Value | Description |
|---|---|---|
| `SUBTITLE_AI_CONFIG` | `~/.subtitle-ai/settings.json` | Path to persistent JSON configuration file |
| `SUBTITLE_AI_LOG_LEVEL` | `INFO` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |
| `CT2_VERBOSE` | `0` | Enable detailed CTranslate2 execution logging |
