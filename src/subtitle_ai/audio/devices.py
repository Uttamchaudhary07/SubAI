from __future__ import annotations

import logging

import sounddevice as sd

from .base import AudioDevice

_log = logging.getLogger(__name__)


def list_devices(input_only: bool = False) -> list[AudioDevice]:
    """Return available audio devices, skipping any that cannot be queried.

    PortAudio occasionally returns malformed host API indices or devices with
    missing keys (e.g. when a USB device is disconnecting).  Rather than
    letting one bad entry crash the whole device list, we log and skip it.
    """
    result: list[AudioDevice] = []
    try:
        all_devices = sd.query_devices()
    except Exception as exc:
        _log.warning("Could not query audio devices: %s", exc)
        return result

    for i, d in enumerate(all_devices):
        try:
            max_in = int(d.get("max_input_channels", 0))
            max_out = int(d.get("max_output_channels", 0))
            if input_only and not max_in:
                continue
            if not (max_in or max_out):
                continue
            host_api_name = sd.query_hostapis(d["hostapi"])["name"]
            result.append(AudioDevice(
                index=i,
                name=str(d["name"]),
                hostapi=host_api_name,
                max_input_channels=max_in,
                max_output_channels=max_out,
                default_samplerate=float(d.get("default_samplerate", 44100.0)),
            ))
        except Exception as exc:
            _log.warning("Skipping device %d (%s): %s", i, d.get("name", "?"), exc)

    return result


def list_windows_loopbacks() -> list[AudioDevice]:
    """List WASAPI playback captures, with the system default output first."""
    devices = [
        device for device in list_devices(input_only=True)
        if device.hostapi == "Windows WASAPI"
        and sd._lib.PaWasapi_IsLoopback(device.index) == 1
    ]
    if not devices:
        return devices

    wasapi = next(host for host in sd.query_hostapis() if host["name"] == "Windows WASAPI")
    default_index = wasapi["default_output_device"]
    if default_index >= 0:
        default_name = sd.query_devices(default_index)["name"].casefold()
        devices.sort(key=lambda device: device.name.casefold() != default_name + " [loopback]")
    return devices
