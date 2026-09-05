#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/dist"
rm -f "$ROOT/dist/subtitle-ai-browser-bridge-v3.0.0.zip"
cd "$ROOT/browser_extension"
zip -qr "$ROOT/dist/subtitle-ai-browser-bridge-v3.0.0.zip" . -x '*.DS_Store'
echo "Built: dist/subtitle-ai-browser-bridge-v3.0.0.zip"
