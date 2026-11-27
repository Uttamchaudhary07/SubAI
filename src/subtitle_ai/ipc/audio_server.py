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
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._server = None
        self._stop_thread = threading.Event()
        # asyncio.Event is created inside the event loop and signalled from
        # outside via call_soon_threadsafe; this avoids polling (F-07).
        self._stop_loop: asyncio.Event | None = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop_thread.clear()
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

        # Create the asyncio stop Event inside the running loop so it is
        # associated with the correct event loop (required on Python 3.10+).
        self._stop_loop = asyncio.Event()
        try:
            # Cache the loop reference before awaiting serve() so stop() can
            # always signal it (F-07).
            self._loop = asyncio.get_running_loop()
            self._server = await serve(handler, self.host, self.port, max_size=2**20)
            self._status(f"Browser audio IPC listening on {self.host}:{self.port}")
            # Wait until stop() signals the event — no polling required.
            await self._stop_loop.wait()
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
        self._stop_thread.set()
        loop = self._loop
        stop_event = self._stop_loop
        if loop is not None and stop_event is not None:
            # Signal the asyncio event from the calling (non-async) thread.
            # call_soon_threadsafe is safe to call from any thread.
            loop.call_soon_threadsafe(stop_event.set)
        if self._thread and self._thread.is_alive():
            # 2 s is sufficient now that the loop wakes immediately on the event.
            self._thread.join(timeout=2.0)
        self._thread = None
        self._loop = None
        self._stop_loop = None

