from __future__ import annotations

import sys
import threading
import numpy as np
import sounddevice as sd


class SoundDeviceSource:
    """Low-latency device capture.

    The PortAudio callback performs only bounded numeric work and hands mono
    16 kHz frames to the pipeline. No ML, disk I/O, or blocking queue operations
    happen inside the callback.
    """

    def __init__(self, device, loopback=False, target_rate=16000):
        self.device = device
        self.loopback = bool(loopback)
        self.target_rate = int(target_rate)
        self.stream = None
        self._callback = None
        self._last_callback_error = None
        self._frames = 0
        self._lock = threading.Lock()
        self.native_samplerate = 48000
        self.native_channels = 1

    @property
    def frames_received(self) -> int:
        with self._lock:
            return self._frames

    @property
    def last_callback_error(self):
        return self._last_callback_error

    def start(self, callback):
        self._callback = callback
        if self.device is None:
            raise RuntimeError("No audio source selected. Select BlackHole 2ch on macOS.")

        is_macos = sys.platform == "darwin"
        use_wasapi_loopback = bool(self.loopback and not is_macos)

        if is_macos:
            info = sd.query_devices(self.device)
            channels = int(info.get("max_input_channels", 0))
            if channels < 1:
                raise RuntimeError(
                    f"'{info.get('name', 'Unknown')}' has no input channels. "
                    "Select BlackHole 2ch as the capture source."
                )
            native = int(round(float(info.get("default_samplerate") or 48000)))
            channels = min(2, channels)
            extra = None
        else:
            direction = "output" if use_wasapi_loopback else "input"
            info = sd.query_devices(self.device, direction)
            native = int(round(float(info.get("default_samplerate") or 48000)))
            channels = int(info.get("max_input_channels", 0))
            if use_wasapi_loopback:
                channels = int(info.get("max_output_channels", 0)) or channels
            channels = min(2, channels)
            if channels < 1:
                raise RuntimeError(
                    f"Selected audio source '{info.get('name', 'Unknown')}' cannot be captured."
                )
            extra = None
            if use_wasapi_loopback:
                try:
                    host = sd.query_hostapis(info["hostapi"])["name"].upper()
                    if "WASAPI" in host:
                        extra = sd.WasapiSettings(loopback=True)
                except Exception:
                    extra = None

        self.native_samplerate = native
        self.native_channels = channels

        def on_audio(indata, frames, time_info, status):
            if status:
                self._last_callback_error = str(status)

            try:
                raw = np.asarray(indata, dtype=np.float32)
                if raw.ndim == 2:
                    x = raw.mean(axis=1)
                else:
                    x = raw.reshape(-1)

                if native != self.target_rate and len(x):
                    if native % self.target_rate == 0:
                        ratio = native // self.target_rate
                        x = x[::ratio]
                    else:
                        new_len = max(1, int(round(len(x) * self.target_rate / native)))
                        old_grid = np.linspace(0.0, 1.0, len(x), endpoint=False)
                        new_grid = np.linspace(0.0, 1.0, new_len, endpoint=False)
                        x = np.interp(new_grid, old_grid, x)

                x = np.asarray(x, dtype=np.float32)
                np.nan_to_num(x, copy=False, nan=0.0, posinf=0.0, neginf=0.0)

                with self._lock:
                    self._frames += len(x)

                # One copy transfers ownership away from PortAudio's callback buffer.
                callback(x.copy())
            except Exception as exc:
                self._last_callback_error = repr(exc)

        try:
            self.stream = sd.InputStream(
                device=self.device,
                samplerate=native,
                channels=channels,
                dtype="float32",
                blocksize=1024,
                callback=on_audio,
                extra_settings=extra,
            )
            self.stream.start()
        except Exception as exc:
            raise RuntimeError(f"Could not open audio source: {exc}") from exc

    def stop(self):
        if self.stream:
            try:
                self.stream.stop()
            except Exception:
                pass

    def close(self):
        if self.stream:
            try:
                self.stream.close()
            finally:
                self.stream = None
