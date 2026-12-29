"""Mint a one-off auth key via OAuth and clear stale nodes.
Each start is a new node (ephemeral state); stale nodes under
the service hostname are deleted first to keep the name stable.
Fail-soft: errors exit nonzero, caller falls back to TS_AUTHKEY.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request

API_BASE = "https://api.tailscale.com/api/v2"
KEY_EXPIRY_SECONDS = 3600


def _call(opener, method: str, path: str, token: str | None, body=None):
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(
        API_BASE + path, data=data, headers=headers, method=method
    )
    with opener(request, timeout=20) as response:
        raw = response.read()
    return json.loads(raw) if raw else {}


def _oauth_token(opener, client_id: str, client_secret: str) -> str:
    form = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "grant_type": "client_credentials",
        }
    ).encode()
    request = urllib.request.Request(
        API_BASE + "/oauth/token",
        data=form,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with opener(request, timeout=20) as response:
        return json.loads(response.read())["access_token"]


def stale_device_ids(devices: list[dict], hostname: str) -> list[str]:
    """Ids of devices named for this service, suffixed ones included.

    Suffixed labels are earlier starts whose containers are gone;
    at bootstrap time this start has not joined, so all are stale.
    """
    ids = []
    for device in devices:
        label = device.get("name", "").split(".", 1)[0]
        if label == hostname or label.startswith(hostname + "-"):
            ids.append(device["id"])
    return ids


def _delete_stale(opener, token: str, hostname: str) -> None:
    listing = _call(opener, "GET", "/tailnet/-/devices", token)
    for device_id in stale_device_ids(listing.get("devices", []), hostname):
        _call(opener, "DELETE", f"/device/{device_id}", token)


def _mint_key(opener, token: str) -> str:
    create = {
        "reusable": False,
        "ephemeral": False,
        "preauthorized": True,
    }
    tag = os.environ.get("TS_DEVICE_TAG", "")
    if tag:
        # A tagged OAuth client may only mint keys carrying its
        # own tags; the joined node is then owned by the tag.
        create["tags"] = [tag]
    body = {
        "capabilities": {"devices": {"create": create}},
        "expirySeconds": KEY_EXPIRY_SECONDS,
    }
    return _call(opener, "POST", "/tailnet/-/keys", token, body)["key"]


def bootstrap(opener=urllib.request.urlopen) -> str:
    """Delete stale nodes and return a one-off auth key."""
    token = _oauth_token(
        opener,
        os.environ["TS_OAUTH_CLIENT_ID"],
        os.environ["TS_OAUTH_CLIENT_SECRET"],
    )
    hostname = os.environ.get("TS_HOSTNAME", "")
    if hostname:
        _delete_stale(opener, token, hostname)
    return _mint_key(opener, token)


def main() -> int:
    try:
        print(bootstrap())
    except Exception as error:  # fail-soft: caller falls back
        print(f"tailnet bootstrap failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
