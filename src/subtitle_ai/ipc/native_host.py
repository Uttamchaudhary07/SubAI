from __future__ import annotations

import json
import os
import socket
import struct
import sys
import threading
from pathlib import Path

from .protocol import decode_line

HOST = os.getenv("SUBTITLE_AI_IPC", "~/.subtitle-ai/v3.sock")
HOST = str(Path(HOST).expanduser())


def read_native_message(stream) -> dict:
    header = stream.read(4)
    if len(header) != 4:
        raise EOFError
    length = struct.unpack("<I", header)[0]
    # Chrome's Native Messaging protocol caps messages at 1 MB.
    # Messages larger than this are invalid and we refuse them (F-18).
    if length > 1_048_576:
        raise ValueError("native message too large (> 1 MB)")
    payload = stream.read(length)
    if len(payload) != length:
        raise EOFError
    obj = json.loads(payload.decode("utf-8"))
    if not isinstance(obj, dict):
        raise ValueError("native message must be object")
    return obj


def write_native_message(obj: dict) -> None:
    payload = json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("<I", len(payload)))
    sys.stdout.buffer.write(payload)
    sys.stdout.buffer.flush()


def main() -> int:
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.connect(HOST)
    except OSError as exc:
        write_native_message({"type": "error", "error": f"Subtitle AI app is not running: {exc}"})
        return 2

    def forward_app_to_browser():
        buf = b""
        try:
            while True:
                data = sock.recv(65536)
                if not data:
                    break
                buf += data
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if line:
                        write_native_message(json.loads(line.decode("utf-8")))
        except Exception:
            pass

    threading.Thread(target=forward_app_to_browser, daemon=True).start()
    try:
        while True:
            msg = read_native_message(sys.stdin.buffer)
            sock.sendall((json.dumps(msg, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8"))
    except EOFError:
        return 0
    except Exception as exc:
        try:
            write_native_message({"type": "error", "error": str(exc)})
        except Exception:
            pass
        return 1
    finally:
        try:
            sock.close()
        except OSError:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
