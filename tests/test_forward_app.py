"""Tests for the SOCKS5 forward endpoint and the HTTP responder.

Everything runs on loopback with fake destinations: no tailnet,
no external network, no sleeps.
"""

from __future__ import annotations

import socket
import struct
import sys
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "service"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import forward_app  # noqa: E402
import wake_forward  # noqa: E402


def _echo_server() -> tuple[socket.socket, int]:
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]

    def run() -> None:
        conn, _ = server.accept()
        with conn:
            data = conn.recv(4096)
            conn.sendall(b"echo:" + data)

    threading.Thread(target=run, daemon=True).start()
    return server, port


def _socks_connect(socks_port: int, dest_host: str, dest_port: int) -> socket.socket:
    conn = socket.create_connection(("127.0.0.1", socks_port), timeout=5)
    conn.sendall(b"\x05\x01\x00")
    assert conn.recv(2) == b"\x05\x00"
    conn.sendall(
        b"\x05\x01\x00\x01"
        + socket.inet_aton(dest_host)
        + struct.pack(">H", dest_port)
    )
    reply = conn.recv(10)
    assert reply[1] == 0
    return conn


def test_socks_round_trip_through_forward() -> None:
    echo, echo_port = _echo_server()
    socks = forward_app.SocksServer("127.0.0.1", 0)
    threading.Thread(target=socks.serve_forever, daemon=True).start()
    try:
        with _socks_connect(socks.port, "127.0.0.1", echo_port) as conn:
            conn.sendall(b"ping")
            assert conn.recv(64) == b"echo:ping"
    finally:
        socks.close()
        echo.close()


def test_socks_probe_matches_wake_client() -> None:
    socks = forward_app.SocksServer("127.0.0.1", 0)
    threading.Thread(target=socks.serve_forever, daemon=True).start()
    try:
        assert wake_forward.probe_socks("127.0.0.1", socks.port) is True
    finally:
        socks.close()
    assert wake_forward.probe_socks("127.0.0.1", socks.port) is False


def test_http_responder_healthz() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), forward_app._HttpHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        port = server.server_address[1]
        conn = HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("GET", "/healthz")
        response = conn.getresponse()
        assert response.status == 200
        assert response.read() == b"ok\n"
        conn.request("GET", "/nope")
        assert conn.getresponse().status == 404
    finally:
        server.shutdown()
        server.server_close()
