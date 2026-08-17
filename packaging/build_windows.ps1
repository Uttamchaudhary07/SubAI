$ErrorActionPreference = 'Stop'
python -m pip install -e .
python -m pip install pyinstaller
pyinstaller --noconfirm --windowed --name "Subtitle AI" --collect-all PySide6 --collect-all faster_whisper --collect-all ctranslate2 src/subtitle_ai/main.py
