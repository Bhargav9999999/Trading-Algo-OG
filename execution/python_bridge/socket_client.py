"""Optional low-latency socket client for the C++ bridge (fallback: direct MT5)."""
import socket
import json
import struct

# Binary framing: 4-byte length + UTF-8 JSON payload


class SocketBridgeClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 9090):
        self.sock = socket.create_connection((host, port), timeout=2.0)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    def send_order(self, payload: dict) -> dict:
        data = json.dumps(payload).encode("utf-8")
        self.sock.sendall(struct.pack(">I", len(data)) + data)
        raw_len = self._recv_exact(4)
        (length,) = struct.unpack(">I", raw_len)
        return json.loads(self._recv_exact(length).decode("utf-8"))

    def _recv_exact(self, n: int) -> bytes:
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("Socket closed")
            buf += chunk
        return buf

    def close(self):
        self.sock.close()