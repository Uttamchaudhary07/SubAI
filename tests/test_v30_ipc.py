import json
import os
import socket
import tempfile
import time

from subtitle_ai.ipc.server import LocalIPCServer


def test_local_ipc_round_trip():
    seen = []
    path = os.path.join(tempfile.mkdtemp(), "bridge.sock")
    server = LocalIPCServer(path, lambda msg, reply: (seen.append(msg), reply({"type": "ack"})))
    server.start()
    try:
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        client.connect(path)
        client.sendall(b'{"type":"hello"}\n')
        data = client.recv(1024)
        assert json.loads(data.decode()) == {"type": "ack"}
        assert seen == [{"type": "hello"}]
        client.close()
    finally:
        server.stop()
