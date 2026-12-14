"""Verifikasi 4 jalur HTTP (200/422/502/503) lewat route + service + adapter yang sama.

Semua kasus memakai stub adapter (LLM_STUB_MODE) => berlabel SIMULASI.
Jalankan dari root proyek:  python -m scripts.verify_paths
"""
import json
import os

from fastapi.testclient import TestClient

from app.clients import llm
from app.main import app

client = TestClient(app)
URL = "/api/v1/review-insights"

VALID = {
    "product_id": "P-42",
    "reviews": [
        {"review_id": "r101", "text": "Layar mudah dibaca di luar ruangan."},
        {"review_id": "r102", "text": "Baterai habis sebelum sore."},
        {"review_id": "r103", "text": "Baterai cepat habis saat dipakai."},
    ],
}


def run(label, mode, body):
    if mode:
        os.environ["LLM_STUB_MODE"] = mode
    else:
        os.environ.pop("LLM_STUB_MODE", None)
    before = llm.call_count
    r = client.post(URL, json=body)
    calls = llm.call_count - before
    print(f"\n=== {label} (stub mode: {mode or '-'}) ===")
    print(f"status       : {r.status_code}")
    print(f"adapter calls: {calls}")
    print(f"body         : {json.dumps(r.json(), ensure_ascii=False)[:300]}")
    return r.status_code, calls


results = {
    "200": run("200 valid [SIMULASI]", "ok", VALID),
    "422a": run("422 reviews kosong", "ok", {"product_id": "P-42", "reviews": []}),
    "422b": run("422 teks hanya spasi", "ok",
                {"product_id": "P-42", "reviews": [{"review_id": "r1", "text": "   "}]}),
    "422c": run("422 review_id duplikat", "ok",
                {"product_id": "P-42", "reviews": [{"review_id": "r1", "text": "a"}, {"review_id": "r1", "text": "b"}]}),
    "502a": run("502 ID asing r999 [SIMULASI]", "bad_id", VALID),
    "502b": run("502 JSON model rusak [SIMULASI]", "malformed", VALID),
    "503a": run("503 timeout [SIMULASI]", "timeout", VALID),
    "503b": run("503 provider tidak terjangkau [SIMULASI]", "unreachable", VALID),
}

expected = {"200": (200, 1), "422a": (422, 0), "422b": (422, 0), "422c": (422, 0),
            "502a": (502, 1), "502b": (502, 1), "503a": (503, 1), "503b": (503, 1)}
ok = all(results[k] == v for k, v in expected.items())
print("\nSEMUA SESUAI HARAPAN" if ok else "\nADA YANG TIDAK SESUAI")
raise SystemExit(0 if ok else 1)
