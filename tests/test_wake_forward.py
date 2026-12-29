"""Tests for the wake client's budget loop, on a fake clock."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import wake_forward  # noqa: E402


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0

    def now(self) -> float:
        return self.t

    def sleep(self, secs: float) -> None:
        self.t += secs


def test_wake_returns_true_when_probe_answers(monkeypatch) -> None:
    clock = FakeClock()
    attempts = {"n": 0}

    def probe(host: str, port: int) -> bool:
        attempts["n"] += 1
        return attempts["n"] >= 3

    monkeypatch.setattr(wake_forward, "probe_socks", probe)
    monkeypatch.setattr(wake_forward, "ping_public", lambda url: True)
    assert wake_forward.wake("https://x", "node", 1055, 90, clock.sleep, clock.now)
    assert clock.t < 90


def test_wake_gives_up_at_budget(monkeypatch) -> None:
    clock = FakeClock()
    monkeypatch.setattr(wake_forward, "probe_socks", lambda h, p: False)
    monkeypatch.setattr(wake_forward, "ping_public", lambda url: False)
    assert not wake_forward.wake("https://x", "node", 1055, 90, clock.sleep, clock.now)
    assert clock.t >= 90
