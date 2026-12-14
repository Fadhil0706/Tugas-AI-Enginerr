"""Route FastAPI. Urutan gerbang: validasi (422) -> limiter lokal (429) -> service/provider."""
from __future__ import annotations

import math
import os
import time
import uuid

from fastapi import FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .adapter import OllamaCloudAdapter, make_httpx_transport
from .config import MODEL_ID, RateLimitPolicy
from .errors import InvalidProviderOutput, ProviderIntegrationError, ProviderUnavailable
from .limiter import TokenBucketLimiter
from .schemas import ReviewInsightsRequest
from .service import ReviewInsightsService
from .telemetry import Telemetry, operation_event

MSG_FALLBACK = ("Analisis ulasan belum tersedia saat ini. Silakan coba lagi nanti; "
                "ulasan asli tetap dapat dibaca dari daftar ulasan produk.")
MSG_INTEGRATION = "Terjadi kesalahan integrasi dengan layanan analisis. Tim kami sudah dicatat."
MSG_RATE = "Batas penggunaan Anda sementara habis. Coba lagi setelah beberapa detik."


def create_app(*, adapter=None, limiter=None, telemetry=None, clock=time.monotonic) -> FastAPI:
    telemetry = telemetry or Telemetry()
    if adapter is None:
        adapter = OllamaCloudAdapter(make_httpx_transport(os.getenv("OLLAMA_API_KEY")),
                                     telemetry, MODEL_ID, clock=clock)
    rl = RateLimitPolicy()
    limiter = limiter or TokenBucketLimiter(rl.capacity, rl.refill_interval_s, clock)
    service = ReviewInsightsService(adapter)
    app = FastAPI(title="Review Insights")

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request.state.request_id = uuid.uuid4().hex
        request.state.t0 = clock()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    def finish(request: Request, status: int, body: dict, *, attempts: list, outcome: str,
               reason: str | None = None, headers: dict | None = None) -> JSONResponse:
        latency_ms = round((clock() - request.state.t0) * 1000)
        telemetry.emit(operation_event(request_id=request.state.request_id, model_id=service.model_id,
                                       status=status, latency_ms=latency_ms, attempts=attempts,
                                       outcome=outcome, reason=reason))
        return JSONResponse(body, status_code=status, headers=headers)

    def err(request: Request, code: str, message: str, **extra) -> dict:
        return {"request_id": request.state.request_id, "error": {"code": code, "message": message}, **extra}

    @app.exception_handler(RequestValidationError)
    async def on_invalid(request: Request, exc: RequestValidationError):
        # Hanya `loc` dan `msg`; nilai input (teks ulasan) tidak diteruskan.
        details = [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
        return finish(request, 422, err(request, "invalid_request", "Permintaan tidak valid.", details=details),
                      attempts=[], outcome="invalid_request")

    @app.exception_handler(Exception)
    async def on_unexpected(request: Request, exc: Exception):
        return finish(request, 500, err(request, "internal_error", "Terjadi kesalahan internal."),
                      attempts=[], outcome="internal_error")

    @app.post("/api/v1/review-insights")
    def review_insights(body: ReviewInsightsRequest, request: Request,
                        x_user_id: str | None = Header(default=None)):
        rid = request.state.request_id
        decision = limiter.acquire((x_user_id or "anonymous")[:128])      # kunci bucket = pengguna
        if not decision.allowed:
            return finish(request, 429, err(request, "rate_limited", MSG_RATE), attempts=[],
                          outcome="rate_limited",
                          headers={"Retry-After": str(max(1, math.ceil(decision.retry_after_s)))})
        try:
            result = service.analyze(rid, body)
        except ProviderUnavailable as exc:
            return finish(request, 503,
                          err(request, "analysis_unavailable", MSG_FALLBACK,
                              fallback={"original_reviews_available": True}),
                          attempts=exc.attempts, outcome="fallback", reason=exc.reason)
        except ProviderIntegrationError as exc:
            return finish(request, 502, err(request, "integration_error", MSG_INTEGRATION),
                          attempts=exc.attempts, outcome="integration_error", reason=exc.reason)
        except InvalidProviderOutput as exc:
            return finish(request, 502, err(request, "integration_error", MSG_INTEGRATION),
                          attempts=exc.attempts, outcome="invalid_provider_output", reason=exc.reason)
        return finish(request, 200,
                      {"request_id": rid, "themes": [t.model_dump() for t in result.themes]},
                      attempts=result.attempts, outcome="success")

    return app
