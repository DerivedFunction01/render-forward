"""Tests for the tailnet bootstrap: stale-node pick, key minting."""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "service"))

from tailnet_bootstrap import bootstrap, stale_device_ids  # noqa: E402


def test_stale_pick_matches_base_and_suffixed_labels() -> None:
    devices = [
        {"id": "1", "name": "render-forward.tail.example.ts.net"},
        {"id": "2", "name": "render-forward-1.tail.example.ts.net"},
        {"id": "3", "name": "render-forward-2.tail.example.ts.net"},
        {"id": "4", "name": "other-host.tail.example.ts.net"},
        {"id": "5", "name": "render-forwardx.tail.example.ts.net"},
    ]
    assert stale_device_ids(devices, "render-forward") == ["1", "2", "3"]


class _Response(io.BytesIO):
    def __enter__(self) -> _Response:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


def test_bootstrap_deletes_stale_then_mints(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("TS_OAUTH_CLIENT_ID", "client-id")
    monkeypatch.setenv("TS_OAUTH_CLIENT_SECRET", "client-secret")
    monkeypatch.setenv("TS_HOSTNAME", "render-forward")
    calls: list[tuple[str, str]] = []

    def opener(request, timeout: int = 0) -> _Response:  # type: ignore[no-untyped-def]
        url = request.full_url
        calls.append((request.get_method(), url))
        if url.endswith("/oauth/token"):
            payload = {"access_token": "token-1"}
        elif url.endswith("/tailnet/-/devices"):
            payload = {
                "devices": [
                    {"id": "9", "name": "render-forward-1.x.ts.net"},
                    {"id": "7", "name": "laptop.x.ts.net"},
                ]
            }
        elif "/device/" in url:
            payload = {}
        elif url.endswith("/tailnet/-/keys"):
            body = json.loads(request.data)
            create = body["capabilities"]["devices"]["create"]
            assert create["preauthorized"] is True
            assert create["reusable"] is False
            payload = {"key": "tskey-auth-fake"}
        else:  # pragma: no cover - guard against surprise calls
            raise AssertionError(url)
        return _Response(json.dumps(payload).encode())

    assert bootstrap(opener=opener) == "tskey-auth-fake"
    methods = [method for method, _ in calls]
    assert methods == ["POST", "GET", "DELETE", "POST"]
    assert calls[2][1].endswith("/device/9")
