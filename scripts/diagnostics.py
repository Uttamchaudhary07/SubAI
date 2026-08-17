#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import platform
import sys
import time

try:
    import sounddevice as sd
except Exception:
    sd = None


def main():
    result = {
        "timestamp": time.time(),
        "python": sys.version,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python_implementation": platform.python_implementation(),
        "dependencies": {
            name: bool(importlib.util.find_spec(name))
            for name in ("PySide6", "numpy", "sounddevice", "faster_whisper", "silero_vad", "torch")
        },
    }

    if sd is not None:
        devices = []
        for i, d in enumerate(sd.query_devices()):
            devices.append({
                "index": i,
                "name": d["name"],
                "hostapi": int(d["hostapi"]),
                "inputs": int(d["max_input_channels"]),
                "outputs": int(d["max_output_channels"]),
                "default_samplerate": d["default_samplerate"],
            })
        result["audio_devices"] = devices

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
