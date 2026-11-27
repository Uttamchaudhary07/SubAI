#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

cd "$ROOT_DIR"

PYTHON="${ROOT_DIR}/.venv/bin/python"
if [ ! -f "$PYTHON" ]; then
    PYTHON="python3"
fi

echo "==> Using Python: $PYTHON"
"$PYTHON" -m pip install -e .
"$PYTHON" -m pip install pyinstaller

rm -rf build dist

echo "==> Building Subtitle AI.app with PyInstaller..."
"$PYTHON" -m PyInstaller \
  --noconfirm \
  --windowed \
  --name "Subtitle AI" \
  --osx-bundle-identifier "com.subtitle_ai.v3" \
  --collect-all PySide6 \
  --collect-all faster_whisper \
  --collect-all whispercpp \
  --collect-all ctranslate2 \
  --collect-all silero_vad \
  --collect-all torch \
  --collect-all torchaudio \
  --collect-all onnxruntime \
  --collect-all sounddevice \
  packaging/macos_launcher.py

APP_PATH="dist/Subtitle AI.app"
PLIST="${APP_PATH}/Contents/Info.plist"

echo "==> Injecting macOS Info.plist permissions..."
if [ -f "$PLIST" ]; then
    /usr/libexec/PlistBuddy -c "Add :NSMicrophoneUsageDescription string 'Subtitle AI requires microphone access to transcribe live subtitles.'" "$PLIST" 2>/dev/null || \
    /usr/libexec/PlistBuddy -c "Set :NSMicrophoneUsageDescription 'Subtitle AI requires microphone access to transcribe live subtitles.'" "$PLIST"

    /usr/libexec/PlistBuddy -c "Add :NSSupportsAutomaticGraphicsSwitching bool true" "$PLIST" 2>/dev/null || true
fi

echo "==> Signing Subtitle AI.app with entitlements..."
ENTITLEMENTS="${SCRIPT_DIR}/entitlements.plist"
if [ -f "$ENTITLEMENTS" ]; then
    codesign --force --deep --sign - --entitlements "$ENTITLEMENTS" "$APP_PATH"
else
    codesign --force --deep --sign - "$APP_PATH"
fi

echo
echo "==> Successfully built and signed: ${APP_PATH}"
codesign -dv --verbose=2 "$APP_PATH"
