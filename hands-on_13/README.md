# Hands-on 13 — Reliability dan kontrol biaya untuk Review Insights

Lanjutan `POST /api/v1/review-insights` (Hands-on 12). Skema respons sukses
(`request_id` + `themes[]` dengan `evidence_ids`) dan validasi ID bukti dipertahankan.
Ditambahkan: timeout, retry + backoff/jitter + `Retry-After`, anggaran retry, fallback 503,
limiter token bucket per pengguna, dan telemetry JSON.

## Menjalankan ulang (tanpa jaringan, tanpa API key)

```bash
pip install -r requirements.txt
python -m pytest -q            # 19 tes: semua skenario + limiter + biaya
python -m simulation.run       # tabel skenario + evidence/scenario_results.json
                               #   + evidence/telemetry_samples.jsonl
python -m simulation.cost      # perhitungan biaya (tarif fiktif)
```

Semua skenario memakai stub provider (`ScriptedTransport`), jam palsu (`FakeClock`), dan fungsi
tunggu palsu (`FakeSleeper`). Route, service, dan validasi sama persis dengan jalur normal;
hanya `transport`, `clock`, dan `sleep` yang diganti lewat dependency injection.

## Menjalankan server sungguhan

```bash
export OLLAMA_API_KEY=...            # jangan di-commit
uvicorn app.main:app --reload
curl -X POST localhost:8000/api/v1/review-insights -H 'X-User-Id: u1' \
  -H 'Content-Type: application/json' \
  -d '{"product_id":"p1","reviews":[{"id":"r1","text":"Enak dan wangi"}]}'
```

## Struktur

| Berkas | Peran |
|---|---|
| `app/adapter.py` | Adapter Ollama Cloud: timeout 3 s/20 s, retry, backoff, `Retry-After`, anggaran |
| `app/service.py` | Prompt, parsing, validasi tema dan ID bukti |
| `app/api.py` | Route, urutan gerbang 422 → 429 → provider, pemetaan status, event operasi |
| `app/limiter.py` | Token bucket per pengguna (kapasitas 5, +1 token/10 s) |
| `app/telemetry.py`, `app/usage.py` | Event JSON, ringkasan token, estimasi biaya |
| `simulation/` | Harness, skenario, runner, kalkulator biaya |
| `reliability_policy.md`, `hands-on_13_report.md` | Dokumen pengumpulan |

## Menyesuaikan dengan proyek Hands-on 12

Skema di `app/schemas.py` dan prompt di `app/service.py` adalah stand-in. Ganti dengan milikmu;
lapisan reliability (`adapter.py`, `limiter.py`, `telemetry.py`, urutan gerbang di `api.py`) tidak
bergantung pada isi skema.
