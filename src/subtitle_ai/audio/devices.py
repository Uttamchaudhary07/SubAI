from __future__ import annotations
import sounddevice as sd
from .base import AudioDevice

def list_devices(input_only: bool = False) -> list[AudioDevice]:
    result=[]
    for i,d in enumerate(sd.query_devices()):
        if input_only and not d["max_input_channels"]:
            continue
        if d["max_input_channels"] or d["max_output_channels"]:
            result.append(AudioDevice(i,d["name"],sd.query_hostapis(d["hostapi"])["name"],int(d["max_input_channels"]),int(d["max_output_channels"]),float(d["default_samplerate"])))
    return result
