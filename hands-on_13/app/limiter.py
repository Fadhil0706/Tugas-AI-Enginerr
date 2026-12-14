"""Token bucket per pengguna (fair usage lokal)."""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class LimitDecision:
    allowed: bool
    retry_after_s: float = 0.0


class TokenBucketLimiter:
    """Kapasitas `capacity`, isi ulang 1 token per `refill_interval_s`.

    Kunci bucket = identitas pengguna terautentikasi. Satu request = 1 token.
    State disimpan in-memory (cukup untuk 1 proses; pakai Redis bila multi-instance).
    """

    def __init__(self, capacity: int = 5, refill_interval_s: float = 10.0, clock=time.monotonic):
        self._cap = float(capacity)
        self._rate = 1.0 / refill_interval_s
        self._clock = clock
        self._buckets: dict[str, tuple[float, float]] = {}
        self._lock = threading.Lock()

    def acquire(self, key: str, cost: float = 1.0) -> LimitDecision:
        now = self._clock()
        with self._lock:
            tokens, last = self._buckets.get(key, (self._cap, now))
            tokens = min(self._cap, tokens + (now - last) * self._rate)
            if tokens >= cost:
                self._buckets[key] = (tokens - cost, now)
                return LimitDecision(True)
            self._buckets[key] = (tokens, now)
            return LimitDecision(False, (cost - tokens) / self._rate)
