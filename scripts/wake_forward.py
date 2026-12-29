"""Wake the forward service and wait until its SOCKS endpoint answers.

The service sleeps when idle. This client pings its public URL
(which starts the spin-up), then probes the SOCKS endpoint over
the tailnet, all inside one budget (default 90 seconds: about a
minute of platform spin-up plus the tailnet join).

Environment:
  FORWARD_PUBLIC_URL    public URL of the service (wake target)
  FORWARD_TAILNET_HOST  tailnet address of the node (probe target)
  FORWARD_SOCKS_PORT    SOCKS port on the node (default 1055)
  WAKE_BUDGET_SECS      total budget in seconds (default 90)

Exit code 0 means the forward answered a SOCKS5 greeting inside
the budget; 1 means the budget expired.
"""

from __future__ import annotations

import os
import socket
import sys
import time
import urllib.request

POLL_SECS = 3.0
PROBE_TIMEOUT_SECS = 5.0


def ping_public(url: str, timeout: float = PROBE_TIMEOUT_SECS) -> bool:
    """True when the public HTTP responder answers at all."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status < 500
    except Exception:
        return False


def probe_socks(host: str, port: int, timeout: float = PROBE_TIMEOUT_SECS) -> bool:
    """True when a SOCKS5 no-auth greeting is accepted at host:port."""
    try:
        with socket.create_connection((host, port), timeout=timeout) as conn:
            conn.settimeout(timeout)
            conn.sendall(b"\x05\x01\x00")
            reply = conn.recv(2)
            return reply == b"\x05\x00"
    except OSError:
        return False


def wake(
    public_url: str,
    tailnet_host: str,
    socks_port: int,
    budget_secs: float,
    sleep=time.sleep,
    now=time.monotonic,
) -> bool:
    """Ping, then probe, until the forward answers or time runs out."""
    deadline = now() + budget_secs
    ping_public(public_url)
    while now() < deadline:
        if probe_socks(tailnet_host, socks_port):
            return True
        # Keep the service awake while waiting for its tailnet join.
        ping_public(public_url)
        sleep(POLL_SECS)
    return probe_socks(tailnet_host, socks_port)


def main() -> int:
    public_url = os.environ.get("FORWARD_PUBLIC_URL", "")
    tailnet_host = os.environ.get("FORWARD_TAILNET_HOST", "")
    if not public_url or not tailnet_host:
        print(
            "FORWARD_PUBLIC_URL and FORWARD_TAILNET_HOST must be set",
            file=sys.stderr,
        )
        return 2
    socks_port = int(os.environ.get("FORWARD_SOCKS_PORT", "1055"))
    budget = float(os.environ.get("WAKE_BUDGET_SECS", "90"))
    started = time.monotonic()
    ok = wake(public_url, tailnet_host, socks_port, budget)
    elapsed = time.monotonic() - started
    if ok:
        print(f"forward reachable after {elapsed:.1f}s")
        return 0
    print(f"forward not reachable within {budget:.0f}s budget", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
