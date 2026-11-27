#!/usr/bin/env bash
# ==============================================================================
# Subtitle AI Mac v3.0 - Unified Launcher
# ==============================================================================
set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

echo "=== Subtitle AI Mac v3.0 ==="

# Check for .venv
if [ -d "$DIR/.venv" ]; then
    VENV_PYTHON="$DIR/.venv/bin/python"
elif [ -d "$DIR/venv" ] && [ -f "$DIR/venv/bin/subtitle-ai" ]; then
    VENV_PYTHON="$DIR/venv/bin/python"
else
    echo "❌ Error: Virtual environment (.venv) not found in $DIR"
    echo "Run: python3 -m venv .venv && source .venv/bin/activate && pip install -e ."
    exit 1
fi

echo "✓ Using Python: $VENV_PYTHON"

# Launch application
exec "$VENV_PYTHON" -m subtitle_ai.main "$@"
