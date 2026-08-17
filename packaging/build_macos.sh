#!/usr/bin/env bash
set -euo pipefail

python3 -m pip install -e .
python3 -m pip install pyinstaller

rm -rf build dist

pyinstaller \
  --noconfirm \
  --windowed \
  --name "Subtitle AI" \
  --collect-all PySide6 \
  --collect-all faster_whisper \
  --collect-all ctranslate2 \
  --collect-all silero_vad \
  --collect-all torch \
  src/subtitle_ai/main.py

echo
echo "Built: dist/Subtitle AI.app"
