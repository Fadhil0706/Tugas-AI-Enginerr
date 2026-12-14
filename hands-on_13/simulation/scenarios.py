"""Skenario simulasi lokal. Dipakai bersama oleh pytest dan `python -m simulation.run`."""
from __future__ import annotations

import copy
import json
import random

from fastapi.testclient import TestClient

from app.adapter import OllamaCloudAdapter
from app.api import create_app
from app.config import MODEL_ID, RetryPolicy
from app.limiter import TokenBucketLimiter
from app.telemetry import Telemetry
from .harness import DenyLimiter, FakeClock, FakeSleeper, ScriptedTransport

VALID_BODY = {
    "product_id": "kopi-nusantara-blend",
    "reviews": [
        {"id": "r1", "text": "Aroma kopinya wangi dan rasanya seimbang."},
        {"id": "r2", "text": "Kemasan sampai dalam kondisi penyok, tapi isinya aman."},
        {"id": "r3", "text": "Pengiriman cepat, dua hari sampai."},
        {"id": "r4", "text": "Harganya agak mahal dibanding merek lain."},
    ],
}
GOOD_THEMES = {"themes": [
    {"theme": "Kualitas rasa dan aroma", "sentiment": "positive",
     "summary": "Pembeli memuji aroma dan keseimbangan rasa.", "evidence_ids": ["r1"]},
    {"theme": "Pengemasan dan pengiriman", "sentiment": "mixed",
     "summary": "Pengiriman cepat, tetapi kemasan sempat penyok.", "evidence_ids": ["r2", "r3"]},
    {"theme": "Harga", "sentiment": "negative",
     "summary": "Harga dinilai lebih tinggi daripada pesaing.", "evidence_ids": ["r4"]},
]}


def ok_step(themes=GOOD_THEMES, elapsed=0.8):
    return {"status": 200, "elapsed": elapsed, "body": {
        "model": MODEL_ID, "message": {"role": "assistant", "content": json.dumps(themes)},
        "done": True, "prompt_eval_count": 1500, "eval_count": 500}}


def http_step(status, headers=None, elapsed=0.15):
    return {"status": status, "headers": headers or {}, "elapsed": elapsed, "body": {"error": "x"}}


TIMEOUT_STEP = {"exc": "timeout", "elapsed": 20.0}   # batas baca 20 s tercapai


def run(name, steps, *, body=None, limiter=None, headers=None, policy=None):
    clock = FakeClock()
    sleeper = FakeSleeper(clock)
    telemetry = Telemetry(sink=lambda line: None, capture=True, ts_fn=lambda: "2026-12-14T00:00:00.000Z")
    transport = ScriptedTransport(clock, steps)
    adapter = OllamaCloudAdapter(transport, telemetry, MODEL_ID, policy or RetryPolicy(),
                                 clock=clock, sleep=sleeper, rng=random.Random(13))
    app = create_app(adapter=adapter, limiter=limiter or TokenBucketLimiter(clock=clock),
                     telemetry=telemetry, clock=clock)
    client = TestClient(app)
    resp = client.post("/api/v1/review-insights", json=VALID_BODY if body is None else body,
                       headers=headers or {"X-User-Id": "user-123"})
    data = resp.json()
    ops = [e for e in telemetry.records if e["event"] == "operation"]
    assert len(ops) == 1, "harus tepat satu event operasi per request"
    return {
        "scenario": name,
        "http_status": resp.status_code,
        "provider_calls": transport.calls,
        "planned_delays_s": sleeper.delays,
        "themes_returned": bool(data.get("themes")),
        "response_headers": {k: v for k, v in resp.headers.items() if k.lower() in ("retry-after", "x-request-id")},
        "response_body": data,
        "operation_event": ops[0],
        "attempt_events": [e for e in telemetry.records if e["event"] == "provider_attempt"],
    }


def invalid_body():
    b = copy.deepcopy(VALID_BODY)
    b["reviews"] = []
    return b


def retry_after_then_200():
    return run("429 (Retry-After: 3) -> 200", [http_step(429, {"Retry-After": "3"}), ok_step()])

def provider_503_x3():
    return run("503 x3", [http_step(503), http_step(503), http_step(503)])

def provider_401():
    return run("401", [http_step(401)])

def foreign_evidence_id():
    bad = copy.deepcopy(GOOD_THEMES)
    bad["themes"][0]["evidence_ids"] = ["r999"]
    return run("200 dengan ID bukti asing", [ok_step(bad)])

def invalid_request():
    return run("request invalid (reviews kosong)", [], body=invalid_body())

def local_quota_exhausted():
    limiter = DenyLimiter(7.0)
    out = run("jatah lokal habis", [], limiter=limiter)
    out["limiter_calls"] = limiter.calls
    return out

def retry_after_exceeds_budget():
    return run("429 (Retry-After: 60) melebihi anggaran", [http_step(429, {"Retry-After": "60"})])

def timeout_then_200():
    return run("timeout -> 200", [TIMEOUT_STEP, ok_step()])

def timeout_budget_exhausted():
    return run("timeout x2 lalu anggaran habis", [TIMEOUT_STEP, TIMEOUT_STEP])

def connection_error_then_200():
    return run("gangguan koneksi -> 200", [{"exc": "connection", "elapsed": 0.05}, ok_step()])


REQUIRED = [retry_after_then_200, provider_503_x3, provider_401, foreign_evidence_id,
            invalid_request, local_quota_exhausted, retry_after_exceeds_budget]
EXTRA = [timeout_then_200, timeout_budget_exhausted, connection_error_then_200]
ALL = REQUIRED + EXTRA
