"""Event JSON ringkas. Event dibangun dari field eksplisit; kunci sensitif selalu dibuang."""
from __future__ import annotations

import datetime
import json
import logging

from .config import OPERATION
from .usage import estimate_cost, summarize_usage

# Tidak pernah boleh masuk log: kunci API, header auth, prompt, teks ulasan.
FORBIDDEN_KEYS = {"api_key", "authorization", "headers", "prompt", "messages",
                  "text", "review_text", "reviews", "content", "body"}


class Telemetry:
    def __init__(self, sink=None, ts_fn=None, capture: bool = False):
        self._logger = logging.getLogger("review_insights")
        self._sink = sink
        self._ts_fn = ts_fn or (lambda: datetime.datetime.now(datetime.timezone.utc)
                                .isoformat(timespec="milliseconds"))
        self.records: list[dict] | None = [] if capture else None

    def emit(self, event: dict) -> None:
        clean = {"ts": self._ts_fn(),
                 **{k: v for k, v in event.items() if k.lower() not in FORBIDDEN_KEYS}}
        if self.records is not None:
            self.records.append(clean)
        line = json.dumps(clean, ensure_ascii=False, separators=(",", ":"))
        (self._sink or self._logger.info)(line)


def attempt_event(request_id: str, model_id: str, rec) -> dict:
    """Log per percobaan. `status` = status HTTP dari provider (null bila tidak ada respons)."""
    return {
        "event": "provider_attempt", "request_id": request_id, "model_id": model_id,
        "attempt": rec.attempt, "status": rec.status, "outcome": rec.outcome,
        "latency_ms": rec.latency_ms, "retry_after_s": rec.retry_after_s,
        "planned_delay_ms": rec.planned_delay_ms, "stop_reason": rec.stop_reason,
        "input_tokens": rec.input_tokens, "output_tokens": rec.output_tokens,
        "usage_certainty": rec.usage_certainty,
    }


def operation_event(*, request_id: str, model_id: str, status: int, latency_ms: int,
                    attempts: list, outcome: str, reason: str | None = None) -> dict:
    """Satu event per operasi. `status` = status HTTP akhir endpoint."""
    usage = summarize_usage(attempts)
    return {
        "event": "operation", "request_id": request_id, "operation": OPERATION,
        "model_id": model_id, "status": status, "outcome": outcome, "reason": reason,
        "latency_ms": latency_ms, "attempts": len(attempts),
        "retry_count": max(len(attempts) - 1, 0),
        "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens,
        "estimated_cost_usd": estimate_cost(usage.input_tokens, usage.output_tokens),
        "usage_status": usage.status, "usage_uncertain_attempts": usage.uncertain_attempts,
    }
