"""Ringkasan penggunaan token dan estimasi biaya dari catatan percobaan."""
from __future__ import annotations

from dataclasses import dataclass

from .config import Pricing


@dataclass(frozen=True)
class UsageSummary:
    input_tokens: int | None
    output_tokens: int | None
    status: str                 # complete | partial | unknown | not_applicable
    uncertain_attempts: int     # percobaan yang mungkin memakai token tanpa metadata


def summarize_usage(attempts: list) -> UsageSummary:
    if not attempts:  # ditolak sebelum provider (422 / 429 lokal): tidak ada pemakaian
        return UsageSummary(0, 0, "not_applicable", 0)
    reported = [a for a in attempts if a.usage_certainty == "reported"]
    uncertain = sum(1 for a in attempts if a.usage_certainty == "uncertain")
    if not reported:
        return UsageSummary(None, None, "unknown", uncertain)
    status = "complete" if len(reported) == len(attempts) else "partial"
    return UsageSummary(
        sum(a.input_tokens for a in reported),
        sum(a.output_tokens for a in reported),
        status,
        uncertain,
    )


def estimate_cost(input_tokens: int | None, output_tokens: int | None,
                  pricing: Pricing = Pricing()) -> float | None:
    if input_tokens is None or output_tokens is None:
        return None
    usd = (input_tokens * pricing.input_usd_per_million
           + output_tokens * pricing.output_usd_per_million) / 1_000_000
    return round(usd, 8)
