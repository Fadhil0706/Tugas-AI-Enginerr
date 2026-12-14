"""Adapter Ollama Cloud dengan timeout, retry, backoff+jitter, Retry-After, dan anggaran."""
from __future__ import annotations

import random
import time
from dataclasses import dataclass, field

import httpx

from .config import OLLAMA_BASE_URL, RetryPolicy
from .errors import ProviderIntegrationError, ProviderUnavailable
from .telemetry import Telemetry, attempt_event


@dataclass(frozen=True)
class Timeout:
    connect: float
    read: float


@dataclass
class TransportResponse:
    status_code: int
    headers: dict
    body: dict | None


class ProviderTimeout(Exception):
    """Batas koneksi atau baca terlampaui."""


class ProviderConnectionError(Exception):
    """Gangguan koneksi sementara (DNS, reset, dsb.)."""


@dataclass
class AttemptRecord:
    attempt: int
    status: int | None
    outcome: str            # success | retryable_http | timeout | connection_error | fatal_http | bad_body
    latency_ms: int
    usage_certainty: str    # reported | none_expected | uncertain
    input_tokens: int | None = None
    output_tokens: int | None = None
    retry_after_s: float | None = None
    planned_delay_ms: int | None = None
    stop_reason: str | None = None


@dataclass
class ProviderResult:
    content: str
    attempts: list[AttemptRecord] = field(default_factory=list)


def parse_retry_after(headers: dict) -> float | None:
    """Hanya format detik (delta-seconds). Nilai lain dianggap tidak valid -> pakai backoff."""
    raw = next((v for k, v in headers.items() if k.lower() == "retry-after"), None)
    if raw is None:
        return None
    raw = str(raw).strip()
    return float(int(raw)) if raw.isdigit() else None


def make_httpx_transport(api_key: str | None, base_url: str = OLLAMA_BASE_URL):
    """Transport nyata. Dalam simulasi diganti ScriptedTransport."""
    client = httpx.Client(base_url=base_url)

    def send(payload: dict, timeout: Timeout) -> TransportResponse:
        try:
            r = client.post("/api/chat", json=payload,
                            headers={"Authorization": f"Bearer {api_key}"},
                            timeout=httpx.Timeout(timeout.read, connect=timeout.connect))
        except httpx.TimeoutException as exc:
            raise ProviderTimeout() from exc
        except httpx.TransportError as exc:
            raise ProviderConnectionError() from exc
        try:
            body = r.json()
        except ValueError:
            body = None
        return TransportResponse(r.status_code, dict(r.headers), body)

    return send


def _int_or_none(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


class OllamaCloudAdapter:
    def __init__(self, transport, telemetry: Telemetry, model_id: str,
                 policy: RetryPolicy = RetryPolicy(), clock=time.monotonic,
                 sleep=time.sleep, rng: random.Random | None = None):
        self._transport = transport
        self._telemetry = telemetry
        self.model_id = model_id
        self._policy = policy
        self._clock = clock
        self._sleep = sleep
        self._rng = rng or random.Random()

    # ---- util -------------------------------------------------------------
    def _ms(self, t0: float) -> int:
        return round((self._clock() - t0) * 1000)

    def _next_delay(self, attempt: int, retry_after: float | None) -> float:
        p = self._policy
        backoff = p.backoff_base_s * (2 ** (attempt - 1))          # 1 s, 2 s
        delay = backoff + backoff * p.jitter_ratio * self._rng.random()
        return max(delay, retry_after) if retry_after is not None else delay

    def _classify(self, n: int, resp: TransportResponse, t0: float):
        """-> (record, retryable, content)"""
        st = resp.status_code
        if st == 200:
            msg = (resp.body or {}).get("message") if isinstance(resp.body, dict) else None
            content = msg.get("content") if isinstance(msg, dict) else None
            if not isinstance(content, str):
                return AttemptRecord(n, st, "bad_body", self._ms(t0), "uncertain"), False, None
            i, o = _int_or_none(resp.body.get("prompt_eval_count")), _int_or_none(resp.body.get("eval_count"))
            cert = "reported" if i is not None and o is not None else "uncertain"
            return AttemptRecord(n, st, "success", self._ms(t0), cert, i, o), False, content
        ra = parse_retry_after(resp.headers)
        if st in self._policy.retryable_statuses:
            cert = "none_expected" if st == 429 else "uncertain"   # 429 ditolak sebelum diproses
            return AttemptRecord(n, st, "retryable_http", self._ms(t0), cert, retry_after_s=ra), True, None
        return AttemptRecord(n, st, "fatal_http", self._ms(t0), "none_expected"), False, None

    def _log(self, request_id: str, rec: AttemptRecord) -> None:
        self._telemetry.emit(attempt_event(request_id, self.model_id, rec))

    # ---- panggilan utama --------------------------------------------------
    def chat(self, request_id: str, messages: list[dict]) -> ProviderResult:
        p = self._policy
        payload = {"model": self.model_id, "messages": messages, "stream": False, "format": "json"}
        timeout = Timeout(p.connect_timeout_s, p.read_timeout_s)
        started = self._clock()
        attempts: list[AttemptRecord] = []

        for n in range(1, p.max_attempts + 1):
            t0 = self._clock()
            content = None
            try:
                resp = self._transport(payload, timeout)
            except ProviderTimeout:
                # Provider mungkin sudah memproses: pemakaian tidak pasti.
                rec, retryable = AttemptRecord(n, None, "timeout", self._ms(t0), "uncertain"), True
            except ProviderConnectionError:
                rec, retryable = AttemptRecord(n, None, "connection_error", self._ms(t0), "uncertain"), True
            else:
                rec, retryable, content = self._classify(n, resp, t0)
            attempts.append(rec)

            if rec.outcome == "success":
                self._log(request_id, rec)
                return ProviderResult(content, attempts)

            if not retryable:
                rec.stop_reason = f"non_retryable_{rec.status or rec.outcome}"
                self._log(request_id, rec)
                raise ProviderIntegrationError(rec.stop_reason, attempts)

            if n == p.max_attempts:
                rec.stop_reason = "max_attempts_reached"
                self._log(request_id, rec)
                raise ProviderUnavailable(rec.stop_reason, attempts)

            delay = self._next_delay(n, rec.retry_after_s)
            remaining = p.retry_budget_s - (self._clock() - started)
            if delay >= remaining:      # jangan menunggu / memulai percobaan berikutnya
                rec.stop_reason = "retry_budget_exhausted"
                self._log(request_id, rec)
                raise ProviderUnavailable(rec.stop_reason, attempts)

            rec.planned_delay_ms = round(delay * 1000)
            self._log(request_id, rec)
            self._sleep(delay)

        raise AssertionError("unreachable")  # pragma: no cover
