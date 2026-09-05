from __future__ import annotations

import asyncio
import threading
from typing import Callable

import numpy as np


class BrowserAudioServer:
    """Optional localhost WebSocket PCM ingress for supported browser adapters."""

    def __init__(self, host: str, port: int, on_audio: Callable[[np.ndarray], None], on_status=None):
        self.host = host
        self.port = int(port)
        self.on_audio = on_audio
        self.on_status = on_status
        self._loop = None
        self._thread = None
        self._server = None
        self._stop = threading.Event()

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="browser-audio-ws", daemon=True)
        self._thread.start()

    def _run(self):
        asyncio.run(self._serve())

    async def _serve(self):
        try:
            from websockets.asyncio.server import serve
        except Exception as exc:
            self._status(f"Browser audio disabled: install websockets ({exc})")
            return

        async def handler(ws):
            self._status("Browser tab audio connected")
            try:
                async for message in ws:
                    if isinstance(message, bytes):
                        # Protocol: little-endian float32 mono PCM at 16 kHz.
                        if len(message) % 4:
                            continue
                        x = np.frombuffer(message, dtype="<f4").astype(np.float32, copy=True)
                        if x.size:
                            self.on_audio(x)
            except Exception as exc:
                self._status(f"Browser audio disconnected: {exc}")

        try:
            self._loop = asyncio.get_running_loop()
            self._server = await serve(handler, self.host, self.port, max_size=2**20)
            self._status(f"Browser audio IPC listening on {self.host}:{self.port}")
            while not self._stop.is_set():
                await asyncio.sleep(0.25)
        except Exception as exc:
            self._status(f"Browser audio server error: {exc}")
        finally:
            if self._server:
                self._server.close()
                await self._server.wait_closed()
            self._server = None

    def _status(self, text):
        if self.on_status:
            self.on_status(text)

    def stop(self):
        self._stop.set()
        if self._loop:
            self._loop.call_soon_threadsafe(lambda: None)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.5)
        self._thread = None
        self._loop = None
