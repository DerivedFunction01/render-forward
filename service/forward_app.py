"""Forward listeners: HTTP responder and SOCKS5 server, stdlib only.
HTTP answers wake pings and the health check on $PORT; SOCKS5 is the forward
endpoint, reached by tailnet peers through tailscaled's userspace forwarding.
It dials out through the container's egress; access is tailnet membership.
"""

from __future__ import annotations

import os
import select
import socket
import struct
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SOCKS_VERSION = 5
METHOD_NO_AUTH = 0
CMD_CONNECT = 1
ATYP_IPV4 = 1
ATYP_DOMAIN = 3
ATYP_IPV6 = 4
REP_SUCCEEDED = 0
REP_GENERAL_FAILURE = 1
REP_COMMAND_NOT_SUPPORTED = 7
REP_ADDRESS_TYPE_NOT_SUPPORTED = 8

_RELAY_BUFFER = 65536
_RELAY_IDLE_SECS = 300


def _recv_exact(conn: socket.socket, count: int) -> bytes:
    data = b""
    while len(data) < count:
        chunk = conn.recv(count - len(data))
        if not chunk:
            raise ConnectionError("connection closed mid-message")
        data += chunk
    return data


def _read_target(conn: socket.socket) -> tuple[str, int]:
    atyp = _recv_exact(conn, 1)[0]
    if atyp == ATYP_IPV4:
        host = socket.inet_ntoa(_recv_exact(conn, 4))
    elif atyp == ATYP_DOMAIN:
        length = _recv_exact(conn, 1)[0]
        host = _recv_exact(conn, length).decode("idna")
    elif atyp == ATYP_IPV6:
        host = socket.inet_ntop(socket.AF_INET6, _recv_exact(conn, 16))
    else:
        raise ValueError(f"address type not supported: {atyp}")
    port = struct.unpack(">H", _recv_exact(conn, 2))[0]
    return host, port


def _reply(conn: socket.socket, rep: int) -> None:
    conn.sendall(
        struct.pack(">BBBB", SOCKS_VERSION, rep, 0, ATYP_IPV4)
        + socket.inet_aton("0.0.0.0")
        + struct.pack(">H", 0)
    )


def _relay(left: socket.socket, right: socket.socket) -> None:
    sockets = [left, right]
    while True:
        readable, _, _ = select.select(sockets, [], [], _RELAY_IDLE_SECS)
        if not readable:
            return
        for source in readable:
            data = source.recv(_RELAY_BUFFER)
            if not data:
                return
            dest = right if source is left else left
            dest.sendall(data)


def handle_socks_client(conn: socket.socket) -> None:
    """Run one SOCKS5 CONNECT session on an accepted connection."""
    try:
        _run_socks_client(conn)
    except (ConnectionError, OSError):
        return
    finally:
        conn.close()


def _run_socks_client(conn: socket.socket) -> None:
    with conn:
        header = _recv_exact(conn, 2)
        if header[0] != SOCKS_VERSION:
            return
        methods = _recv_exact(conn, header[1])
        if METHOD_NO_AUTH not in methods:
            conn.sendall(struct.pack(">BB", SOCKS_VERSION, 0xFF))
            return
        conn.sendall(struct.pack(">BB", SOCKS_VERSION, METHOD_NO_AUTH))
        request = _recv_exact(conn, 3)
        if request[0] != SOCKS_VERSION:
            return
        if request[1] != CMD_CONNECT:
            _reply(conn, REP_COMMAND_NOT_SUPPORTED)
            return
        try:
            host, port = _read_target(conn)
        except ValueError:
            _reply(conn, REP_ADDRESS_TYPE_NOT_SUPPORTED)
            return
        try:
            upstream = socket.create_connection((host, port), timeout=30)
        except OSError:
            _reply(conn, REP_GENERAL_FAILURE)
            return
        with upstream:
            _reply(conn, REP_SUCCEEDED)
            _relay(conn, upstream)


class SocksServer:
    """A threaded SOCKS5 listener on one address."""

    def __init__(self, host: str, port: int) -> None:
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._socket.bind((host, port))
        self._socket.listen(128)
        self._socket.settimeout(0.5)
        self._stopped = False
        self.host, self.port = self._socket.getsockname()[:2]

    def serve_forever(self) -> None:
        while not self._stopped:
            try:
                conn, _ = self._socket.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            thread = threading.Thread(
                target=handle_socks_client, args=(conn,), daemon=True
            )
            thread.start()

    def close(self) -> None:
        self._stopped = True
        try:
            self._socket.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self._socket.close()


class _HttpHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - stdlib handler name
        if self.path in ("/", "/healthz"):
            body = b"ok\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        sys.stderr.write("http: %s\n" % (format % args))


def main() -> int:
    http_port = int(os.environ.get("PORT", "10000"))
    socks_port = int(os.environ.get("FORWARD_SOCKS_PORT", "1055"))
    socks = SocksServer("0.0.0.0", socks_port)
    socks_thread = threading.Thread(target=socks.serve_forever, daemon=True)
    socks_thread.start()
    print(f"socks5 listening on 0.0.0.0:{socks.port}", flush=True)
    http = ThreadingHTTPServer(("0.0.0.0", http_port), _HttpHandler)
    print(f"http listening on 0.0.0.0:{http_port}", flush=True)
    http.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
