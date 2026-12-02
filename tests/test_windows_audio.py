import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np

from subtitle_ai.audio.windows_loopback import WindowsLoopbackSource, list_windows_loopbacks


def mock_backend(monkeypatch):
    audio = MagicMock()
    audio.__enter__.return_value = audio
    backend = SimpleNamespace(PyAudio=lambda: audio, paFloat32=1, paContinue=0)
    monkeypatch.setitem(sys.modules, "pyaudiowpatch", backend)
    return audio


def test_windows_lists_default_playback_first(monkeypatch):
    audio = mock_backend(monkeypatch)
    audio.get_default_wasapi_loopback.return_value = {"index": 3}
    audio.get_device_info_generator.return_value = [
        {"index": index, "name": name, "maxInputChannels": 2, "defaultSampleRate": 48000,
         "isLoopbackDevice": loopback}
        for index, name, loopback in [(1, "Microphone", False), (2, "Speakers", True), (3, "Headset", True)]
    ]

    assert [device.index for device in list_windows_loopbacks()] == [3, 2]


def test_windows_captures_and_resamples_stereo_playback(monkeypatch):
    audio = mock_backend(monkeypatch)
    audio.get_device_info_by_index.return_value = {
        "isLoopbackDevice": True, "maxInputChannels": 2, "defaultSampleRate": 44100,
    }
    received = []
    source = WindowsLoopbackSource(3)
    source.start(received.append)

    options = audio.open.call_args.kwargs
    assert options["input_device_index"] == 3
    assert options["rate"] == 44100
    assert options["frames_per_buffer"] == 882
    pcm = np.tile(np.array([.5, -.25], dtype=np.float32), (882, 1))
    options["stream_callback"](pcm.tobytes(), 882, None, None)
    assert received[0].shape == (320,)
    assert received[0].dtype == np.float32
    np.testing.assert_allclose(received[0], .125)
    source.stop()
    source.close()
    audio.open.return_value.stop_stream.assert_called_once()
    audio.open.return_value.close.assert_called_once()
    audio.terminate.assert_called_once()



def test_windows_allows_launch_without_an_audio_output(monkeypatch):
    audio = mock_backend(monkeypatch)
    audio.get_default_wasapi_loopback.side_effect = LookupError("No default loopback")
    assert list_windows_loopbacks() == []
