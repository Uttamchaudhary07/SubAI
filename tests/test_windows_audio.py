from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import sounddevice as sd

from subtitle_ai.audio import devices, sounddevice_source
from subtitle_ai.audio.base import AudioDevice


def test_windows_lists_loopbacks_with_default_playback_first(monkeypatch):
    microphone = AudioDevice(1, "Microphone", "Windows WASAPI", 1, 0, 48000)
    speakers = AudioDevice(2, "Speakers [Loopback]", "Windows WASAPI", 2, 0, 48000)
    headset = AudioDevice(3, "Headset [Loopback]", "Windows WASAPI", 2, 0, 48000)
    monkeypatch.setattr(devices, "list_devices", lambda **_: [microphone, speakers, headset])
    monkeypatch.setattr(devices, "sd", SimpleNamespace(
        _lib=SimpleNamespace(PaWasapi_IsLoopback=lambda index: int(index in (2, 3))),
        query_hostapis=lambda: [{"name": "Windows WASAPI", "default_output_device": 8}],
        query_devices=lambda index: {"name": "Headset"},
    ))

    assert devices.list_windows_loopbacks() == [headset, speakers]


def test_windows_captures_loopback_as_input_and_emits_mono(monkeypatch):
    monkeypatch.setattr(sounddevice_source, "sys", SimpleNamespace(platform="win32"))
    query = Mock(return_value={"max_input_channels": 2, "default_samplerate": 48000})
    stream = Mock()
    open_input = Mock(return_value=stream)
    monkeypatch.setattr(sounddevice_source, "sd", SimpleNamespace(
        query_devices=query, WasapiSettings=sd.WasapiSettings,
        check_input_settings=Mock(), InputStream=open_input,
    ))
    received = []
    source = sounddevice_source.SoundDeviceSource(3)
    source.start(received.append)

    query.assert_called_once_with(3, "input")
    options = open_input.call_args.kwargs
    assert options["device"] == 3
    assert options["samplerate"] == 16000
    options["callback"](np.array([[.5, -.25]], dtype=np.float32), 1, None, None)
    np.testing.assert_allclose(received[0], [.125])
    source.stop()
    source.close()
    stream.stop.assert_called_once()
    stream.close.assert_called_once()
