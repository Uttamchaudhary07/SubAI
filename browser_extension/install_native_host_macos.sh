#!/bin/bash
set -euo pipefail

EXTENSION_ID="${1:-}"
PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
HOST_DIR="$HOME/Library/Application Support/SubtitleAI/native-host"
MANIFEST_DIR="$HOME/Library/Application Support/Google/Chrome/NativeMessagingHosts"
BRAVE_MANIFEST_DIR="$HOME/Library/Application Support/BraveSoftware/Brave-Browser/NativeMessagingHosts"
HOST="$HOST_DIR/subtitle-ai-native-host"

if [[ -z "$EXTENSION_ID" ]]; then
  echo "Usage: $0 <extension-id>" >&2
  exit 2
fi

mkdir -p "$HOST_DIR" "$MANIFEST_DIR" "$BRAVE_MANIFEST_DIR"
cat > "$HOST" <<EOF
#!/bin/sh
exec "$(command -v python3)" -m subtitle_ai.ipc.native_host
EOF
chmod +x "$HOST"

PYTHONPATH="$PROJECT_DIR/src" python3 - <<PY
import json, pathlib
host = pathlib.Path(r'''$HOST''')
for directory in [pathlib.Path(r'''$MANIFEST_DIR'''), pathlib.Path(r'''$BRAVE_MANIFEST_DIR''')]:
    manifest = {
        "name": "com.subtitle_ai.v3",
        "description": "Subtitle AI v3 native bridge",
        "path": str(host),
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{r'''$EXTENSION_ID'''}/"],
    }
    (directory / "com.subtitle_ai.v3.json").write_text(json.dumps(manifest, indent=2) + "\n")
print("Installed native messaging manifests for Chrome and Brave.")
print("Host:", host)
PY

echo "Load browser_extension/ as an unpacked MV3 extension, then rerun this script with its extension ID."
