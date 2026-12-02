from __future__ import annotations

import numpy as np

from .base import AudioDevice


def list_windows_loopbacks() -> list[AudioDevice]:
    """List Windows playback captures, preferring the default output."""
    import pyaudiowpatch as pa

    with pa.PyAudio() as audio:
        try:
            default_index = audio.get_default_wasapi_loopback()["index"]
        except (OSError, LookupError):
            default_index = None
        devices = [
            AudioDevice(
                info["index"], info["name"], "Windows WASAPI",
                info["maxInputChannels"], 0, info["defaultSampleRate"],
            )
            for info in audio.get_device_info_generator()
            if info["isLoopbackDevice"] and info["maxInputChannels"] > 0
        ]
    return sorted(devices, key=lambda device: device.index != default_index)


class WindowsLoopbackSource:
    def __init__(self, device: int, target_rate: int = 16000):
        self.device = device
        self.target_rate = target_rate
        self._audio = None
        self._stream = None

    def start(self, callback):
        import pyaudiowpatch as pa

        self.close()
        self._audio = pa.PyAudio()
        try:
            info = self._audio.get_device_info_by_index(self.device)
            if not info["isLoopbackDevice"]:
                raise RuntimeError("Select a Windows playback capture device.")
            channels = info["maxInputChannels"]
            rate = int(info["defaultSampleRate"])
            # A 20 ms block maps to 320 samples at 16 kHz, including at 44.1 kHz.
            block_size = round(rate / 50)
            source_grid = np.arange(block_size)
            target_grid = np.arange(round(block_size * self.target_rate / rate)) * rate / self.target_rate

            def on_audio(data, frame_count, time_info, status):
                frames = np.frombuffer(data, dtype=np.float32).reshape(-1, channels)
                if frame_count:
                    mono = frames.mean(axis=1)
                    if rate != self.target_rate:
                        mono = np.interp(
                            target_grid[target_grid < frame_count], source_grid[:frame_count], mono,
                        ).astype(np.float32)
                    np.nan_to_num(mono, copy=False, nan=0.0, posinf=0.0, neginf=0.0)
                    callback(mono)
                return None, pa.paContinue

            self._stream = self._audio.open(
                format=pa.paFloat32,
                channels=channels,
                rate=rate,
                input=True,
                input_device_index=self.device,
                frames_per_buffer=block_size,
                stream_callback=on_audio,
            )
        except Exception:
            self.close()
            raise

    def stop(self):
        if self._stream and self._stream.is_active():
            self._stream.stop_stream()

    def close(self):
        try:
            if self._stream:
                self._stream.close()
        finally:
            self._stream = None
            if self._audio:
                self._audio.terminate()
                self._audio = None
