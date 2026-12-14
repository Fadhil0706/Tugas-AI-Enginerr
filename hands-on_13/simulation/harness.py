"""Stub provider, jam palsu, dan fungsi tunggu palsu. Tidak ada jaringan, tidak ada tunggu nyata."""
from __future__ import annotations

from app.adapter import ProviderConnectionError, ProviderTimeout, TransportResponse


class FakeClock:
    def __init__(self, start: float = 1000.0):
        self.t = start

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


class FakeSleeper:
    """Mencatat jeda yang direncanakan dan memajukan jam palsu (latency memuat jeda simulasi)."""

    def __init__(self, clock: FakeClock):
        self.clock = clock
        self.delays: list[float] = []

    def __call__(self, seconds: float) -> None:
        self.delays.append(round(seconds, 3))
        self.clock.advance(seconds)


class ScriptedTransport:
    """Menjawab panggilan provider sesuai skrip. Panggilan ekstra = AssertionError."""

    def __init__(self, clock: FakeClock, steps: list[dict]):
        self.clock, self.steps, self.calls = clock, steps, 0

    def __call__(self, payload, timeout):
        if self.calls >= len(self.steps):
            raise AssertionError("panggilan provider tak terduga (melebihi skrip)")
        step = self.steps[self.calls]
        self.calls += 1
        self.clock.advance(step.get("elapsed", 0.2))
        exc = step.get("exc")
        if exc == "timeout":
            raise ProviderTimeout()
        if exc == "connection":
            raise ProviderConnectionError()
        return TransportResponse(step["status"], step.get("headers", {}), step.get("body"))


class DenyLimiter:
    """Stub keputusan limiter: jatah lokal habis."""

    def __init__(self, retry_after_s: float = 7.0):
        self.retry_after_s, self.calls = retry_after_s, 0

    def acquire(self, key: str, cost: float = 1.0):
        from app.limiter import LimitDecision
        self.calls += 1
        return LimitDecision(False, self.retry_after_s)
