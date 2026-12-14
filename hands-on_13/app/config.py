"""Kebijakan reliability, fair usage, dan tarif (fiktif) di satu tempat."""
from __future__ import annotations

import os
from dataclasses import dataclass

MODEL_ID = os.getenv("OLLAMA_MODEL", "gpt-oss:120b")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "https://ollama.com")
OPERATION = "review_insights.generate"


@dataclass(frozen=True)
class RetryPolicy:
    connect_timeout_s: float = 3.0      # per percobaan
    read_timeout_s: float = 20.0        # per percobaan
    max_attempts: int = 3               # termasuk panggilan pertama
    backoff_base_s: float = 1.0         # 1 s, lalu 2 s (x2 tiap percobaan)
    jitter_ratio: float = 0.1           # jitter 0-10% dari backoff
    retry_budget_s: float = 30.0        # anggaran penjadwalan retry (soft)
    retryable_statuses: frozenset = frozenset({429, 500, 502, 503, 504})


@dataclass(frozen=True)
class RateLimitPolicy:
    capacity: int = 5                   # token bucket per pengguna
    refill_interval_s: float = 10.0     # 1 token per 10 detik


@dataclass(frozen=True)
class Pricing:
    """Tarif FIKTIF dari slide latihan (USD per 1 juta token)."""
    input_usd_per_million: float = 0.50
    output_usd_per_million: float = 2.00
