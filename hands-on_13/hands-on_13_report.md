# Hands-on 13 — Laporan

Semua bukti dihasilkan oleh simulasi lokal (`python -m simulation.run`, `python -m pytest -q` → 19 lulus).
Provider, jam, dan fungsi tunggu diganti stub; route dan service identik dengan jalur normal.
`request_id` dibuat acak tiap eksekusi, jadi nilai di bawah disingkat dan akan berbeda saat dijalankan ulang.

## 1. Hasil simulasi dan status HTTP lokal

Skenario wajib:

| # | Skenario | Status endpoint | Panggilan provider | Jeda terencana (s) | Tema dikembalikan? |
|---|---|---|---|---|---|
| 1 | Provider 429 `Retry-After: 3` → 200 valid | **200** | 2 | 3.0 | Ya (3 tema, ID bukti tervalidasi) |
| 2 | Provider 503 ×3 | **503** (fallback) | 3 | 1.026 dan 2.137 | Tidak |
| 3 | Provider 401 | **502** | 1 | – | Tidak |
| 4 | Provider 200, tema mengutip `r999` | **502** | 1 | – | Tidak |
| 5 | Request invalid (`reviews: []`) | **422** | **0** | – | Tidak |
| 6 | Jatah lokal habis (stub limiter) | **429** + `Retry-After: 7` | **0** | – | Tidak |
| 7 | 429 `Retry-After: 60` (melebihi anggaran) | **503** (fallback) | **1** | – (tidak menunggu) | Tidak |

Skenario tambahan:

| Skenario | Status | Panggilan | Jeda (s) | Catatan |
|---|---|---|---|---|
| Timeout → 200 | 200 | 2 | 1.026 | `usage_status=partial`, 1 percobaan tak pasti |
| Timeout ×2 lalu anggaran habis | 503 | **2** | 1.026 | Percobaan ke-3 tidak dijadwalkan (`retry_budget_exhausted`, elapsed 41 s > 30 s) |
| Gangguan koneksi → 200 | 200 | 2 | 1.026 | Gangguan koneksi di-retry |

Body fallback 503 (skenario 2) — tanpa tema buatan, dengan `request_id`:

```json
{"request_id":"6ee60ea9…","error":{"code":"analysis_unavailable",
 "message":"Analisis ulasan belum tersedia saat ini. Silakan coba lagi nanti; ulasan asli tetap dapat dibaca dari daftar ulasan produk."},
 "fallback":{"original_reviews_available":true}}
```

### Bukti untuk pemeriksaan akhir

- **Retry berhenti pada batasnya:** skenario 2 berhenti tepat di 3 panggilan (`stop_reason: max_attempts_reached`, tidak ada jeda setelah percobaan ke-3). Skenario 7: `Retry-After: 60` ≥ sisa anggaran 29,85 s → **1 panggilan, 0 detik tidur**, 503. Skenario timeout ×2: berhenti di 2 panggilan karena anggaran habis.
- **Invalid dan limit lokal sebelum provider:** skenario 5 dan 6 memiliki `provider_calls = 0`; transport skrip kosong akan melempar `AssertionError` bila dipanggil, dan tes memeriksa ini. Skenario 6 juga membuktikan `limiter_calls = 1`.
- **Fallback punya status jelas:** 503 + `error.code=analysis_unavailable` + `request_id`; berbeda dari 502 (integrasi/keluaran provider ditolak), 429 (jatah lokal), dan 422 (input).
- Token bucket nyata diuji terpisah (`tests/test_limiter_and_cost.py`): 5 request lolos, ke-6 ditolak dengan `retry_after=10 s`, bucket pengguna lain terpisah, setelah 10 s ada 1 token lagi.

## 2. Cuplikan telemetry (disamarkan)

Disamarkan: `request_id` dipotong, `ts` diset tetap oleh simulasi. Tidak ada API key, header auth, prompt, atau teks ulasan; tes `test_logs_never_contain_secrets_or_review_text` memeriksa seluruh skenario.

**429 → 200** (satu `request_id` di semua baris)

```json
{"event":"provider_attempt","request_id":"5df2de63…","attempt":1,"status":429,"outcome":"retryable_http","latency_ms":150,"retry_after_s":3.0,"planned_delay_ms":3000,"stop_reason":null,"input_tokens":null,"output_tokens":null,"usage_certainty":"none_expected"}
{"event":"provider_attempt","request_id":"5df2de63…","attempt":2,"status":200,"outcome":"success","latency_ms":800,"input_tokens":1500,"output_tokens":500,"usage_certainty":"reported"}
{"event":"operation","request_id":"5df2de63…","operation":"review_insights.generate","model_id":"gpt-oss:120b","status":200,"outcome":"success","latency_ms":3950,"attempts":2,"retry_count":1,"input_tokens":1500,"output_tokens":500,"estimated_cost_usd":0.00175,"usage_status":"partial","usage_uncertain_attempts":0}
```

**503 ×3**

```json
{"event":"provider_attempt","request_id":"6ee60ea9…","attempt":1,"status":503,"outcome":"retryable_http","latency_ms":150,"planned_delay_ms":1026,"usage_certainty":"uncertain"}
{"event":"provider_attempt","request_id":"6ee60ea9…","attempt":2,"status":503,"outcome":"retryable_http","latency_ms":150,"planned_delay_ms":2137,"usage_certainty":"uncertain"}
{"event":"provider_attempt","request_id":"6ee60ea9…","attempt":3,"status":503,"outcome":"retryable_http","latency_ms":150,"planned_delay_ms":null,"stop_reason":"max_attempts_reached","usage_certainty":"uncertain"}
{"event":"operation","request_id":"6ee60ea9…","operation":"review_insights.generate","model_id":"gpt-oss:120b","status":503,"outcome":"fallback","reason":"max_attempts_reached","latency_ms":3613,"attempts":3,"retry_count":2,"input_tokens":null,"output_tokens":null,"estimated_cost_usd":null,"usage_status":"unknown","usage_uncertain_attempts":3}
```

**401**

```json
{"event":"provider_attempt","request_id":"5c7b57fb…","attempt":1,"status":401,"outcome":"fatal_http","latency_ms":150,"stop_reason":"non_retryable_401","usage_certainty":"none_expected"}
{"event":"operation","request_id":"5c7b57fb…","operation":"review_insights.generate","model_id":"gpt-oss:120b","status":502,"outcome":"integration_error","reason":"non_retryable_401","latency_ms":150,"attempts":1,"retry_count":0,"input_tokens":null,"output_tokens":null,"estimated_cost_usd":null,"usage_status":"unknown","usage_uncertain_attempts":0}
```

Penjelasan:

- **`status` di event operasi** adalah hasil akhir endpoint (200/503/502/…); **`status` di log percobaan** adalah status HTTP dari provider, `null` bila timeout atau koneksi putus.
- **Latency memuat jeda simulasi.** Di simulasi, `sleep` palsu memajukan jam palsu sebesar jeda, jadi 3950 ms = 150 + 3000 + 800. Di produksi jam dan tidur nyata, sehingga latency memuat jeda nyata.
- **Token:** `null` = tidak diketahui (bukan 0). Pada 429 → 200 hanya percobaan terakhir melapor token, maka `usage_status="partial"`; `usage_uncertain_attempts=0` menandakan percobaan lain ditolak sebelum diproses, sehingga angkanya praktis lengkap. Pada 503 ×3 tidak ada metadata → `unknown`, biaya `null`, 3 percobaan tak pasti. Pada timeout, provider mungkin sudah memproses sehingga percobaan itu ditandai `uncertain`.
- Skenario 4 (ID asing) mencatat `usage_status=complete` dan biaya terisi: token sudah terpakai walau hasilnya dibuang, karena itu validasi keluaran tidak di-retry otomatis (retry akan menggandakan biaya).

## 3. Perhitungan biaya (tarif fiktif dari slide latihan)

Tarif: USD 0,50 / 1 juta token input; USD 2,00 / 1 juta token output. Asumsi: 1.500 token input + 500 token output per panggilan.

| Komponen | Perhitungan | Hasil |
|---|---|---|
| Biaya input | 1.500 × 0,50 / 1.000.000 | **USD 0,00075** |
| Biaya output | 500 × 2,00 / 1.000.000 | **USD 0,00100** |
| Total per panggilan | 0,00075 + 0,00100 | **USD 0,00175** |

| Skenario bulanan | Panggilan | Biaya |
|---|---|---|
| Dasar | 10.000 | 10.000 × 0,00175 = **USD 17,50** |
| Dasar + 20% retry | 10.000 + 2.000 = 12.000 | 12.000 × 0,00175 = **USD 21,00** (+USD 3,50, +20%) |

Asumsi: semua panggilan (termasuk retry) memakai token yang sama dan semuanya ditagih. Ini batas atas: 429 dan 401 biasanya ditolak sebelum diproses, sedangkan timeout dan 5xx mungkin ditagih.

**Mengapa biaya log aktual bisa berbeda.** Percobaan gagal (503, timeout, koneksi putus) tidak mengembalikan `prompt_eval_count`/`eval_count`. Log hanya menjumlahkan token yang dilaporkan, sehingga bila percobaan gagal itu sebenarnya ditagih (terutama timeout setelah provider mulai memproses), biaya di log **lebih rendah** dari tagihan. Sebaliknya, retry yang ditolak sebelum diproses (429) tidak ditagih sehingga model "semua panggilan ditagih" **melebihkan**. Karena itu event diberi `usage_status` dan `usage_uncertain_attempts`, dan nilai `null` tidak dijumlahkan sebagai nol.

**Indikator yang dipantau: retry rate** = Σ `retry_count` / jumlah event operasi, jendela 15 menit.
Ambang usulan: **> 10%**. Pada ambang ini overhead biaya retry setidaknya ±10% (skenario di atas: 20% retry = +20%). Tindakan: kirim alert, turunkan `max_attempts` dari 3 ke 2, lalu periksa status provider dan kuota. Pemulihan otomatis bila retry rate < 5% selama 30 menit.

## 4. Catatan dan keterbatasan

- Kode Hands-on 12 tidak tersedia saat membuat ini; skema respons, prompt, dan sumber ulasan adalah stand-in dan perlu disesuaikan dengan proyekmu (lihat README).
- Anggaran retry 30 s bersifat soft: batas atas praktis ≈ 53 s (30 s + satu percobaan terakhir 23 s). Skenario "timeout ×2" menunjukkan total 41 s sebelum berhenti.
- `Retry-After` hanya dalam detik; format tanggal HTTP diabaikan (dipakai backoff biasa).
- `httpx` read timeout berlaku per pembacaan data, bukan total respons; dengan `stream=False` Ollama tidak mengirim byte sampai selesai sehingga perilakunya mendekati batas total 20 s.
- Limiter in-memory untuk satu proses; kunci `X-User-Id` hanya untuk lab. Produksi harus memakai identitas dari token autentikasi.
