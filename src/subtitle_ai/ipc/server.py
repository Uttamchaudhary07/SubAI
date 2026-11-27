from __future__ import annotations

import os
import socket
import threading
from pathlib import Path
from typing import Callable

from .protocol import decode_line, encode


class LocalIPCServer:
    """Loopback Unix-socket control plane for browser/player adapters."""

    def __init__(self, path: str, on_message: Callable[[dict, Callable[[dict], None]], None]):
        self.path = str(Path(path).expanduser())
        self.on_message = on_message
        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._clients: set[socket.socket] = set()
        self._lock = threading.Lock()

    def start(self) -> str:
        if self._thread and self._thread.is_alive():
            return self.path
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        try:
            os.unlink(self.path)
        except FileNotFoundError:
            pass
        self._sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._sock.bind(self.path)
        os.chmod(self.path, 0o600)
        self._sock.listen(4)
        self._sock.settimeout(0.5)
        self._stop.clear()
        self._thread = threading.Thread(target=self._serve, name="subtitle-ipc", daemon=True)
        self._thread.start()
        return self.path

    def _serve(self):
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept() if self._sock else (None, None)
            except socket.timeout:
                continue
            except OSError:
                break
            if conn is None:
                continue
            with self._lock:
                self._clients.add(conn)
            threading.Thread(target=self._client, args=(conn,), daemon=True).start()

    def _client(self, conn: socket.socket):
        from .protocol import MAX_LINE
        # If a client sends data without newlines, buf grows unboundedly.  Cap
        # it at MAX_LINE: any client that exceeds this without sending a complete
        # message is misbehaving and gets disconnected (F-17).
        MAX_BUFFER = MAX_LINE
        buf = b""
        try:
            while not self._stop.is_set():
                data = conn.recv(65536)
                if not data:
                    break
                buf += data
                if len(buf) > MAX_BUFFER and b"\n" not in buf:
                    # Buffer overflow without a message terminator — abort.
                    break
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if not line:
                        continue
                    msg = decode_line(line)
                    self.on_message(msg, lambda response: self.send(conn, response))
        except Exception:
            pass
        finally:
            with self._lock:
                self._clients.discard(conn)
            try:
                conn.close()
            except OSError:
                pass

    @staticmethod
    def send(conn: socket.socket, message: dict) -> None:
        try:
            conn.settimeout(0.5)
            conn.sendall(encode(message))
        except OSError:
            pass

    def broadcast(self, message: dict) -> None:
        payload = encode(message)
        with self._lock:
            clients = tuple(self._clients)
        for conn in clients:
            try:
                # Set non-blocking so that if a client's receive buffer is full,
                # the Qt main thread is never stalled waiting for socket buffer space (NF-01).
                conn.setblocking(False)
                conn.sendall(payload)
            except (BlockingIOError, socket.timeout):
                pass
            except OSError:
                pass

    def stop(self):
        self._stop.set()
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        with self._lock:
            clients = tuple(self._clients)
            self._clients.clear()
        for conn in clients:
            try:
                conn.close()
            except OSError:
                pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None
        try:
            os.unlink(self.path)
        except FileNotFoundError:
            pass
