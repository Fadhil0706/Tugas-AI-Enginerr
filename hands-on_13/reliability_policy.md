# Kebijakan Reliability — `POST /api/v1/review-insights`

Berlaku untuk adapter Ollama Cloud. Angka ada di `app/config.py`.

## 1. Lima keputusan

| Aspek | Keputusan |
|---|---|
| **Timeout** | Koneksi **3 s**, baca **20 s**, berlaku **per percobaan**. Anggaran retry **30 s** (diukur dari percobaan pertama): sebelum tidur, jika `jeda ≥ sisa anggaran`, retry dihentikan. Anggaran ini **hanya menghentikan penjadwalan retry, bukan batas total yang ketat**: percobaan yang sudah berjalan tidak dipotong. Batas atas praktis ≈ 30 s + 23 s (satu percobaan terakhir) ≈ **53 s**. Dipilih agar timeout 20 s tidak dipotong sehingga jawaban yang hampir selesai tidak terbuang; bila butuh batas ketat, turunkan read timeout menjadi `min(20, sisa anggaran)`. |
| **Retry** | Maks. **3 percobaan** (termasuk pertama). Di-retry: provider **429**, **500/502/503/504**, **timeout**, **gangguan koneksi**. Tidak di-retry: 401, 403, 400/404/422 provider, body 200 yang tak terbaca, dan keluaran yang ditolak validasi (JSON rusak, ID bukti asing). Backoff **1 s lalu 2 s** + jitter 0–10%. `Retry-After` (format detik) dihormati: jeda = `max(backoff, Retry-After)`; nilai tak valid diabaikan. Berhenti saat: sukses, error non-retryable, 3 percobaan habis, atau jeda ≥ sisa anggaran (dicek **sebelum** menunggu). |
| **Fallback** | Retry habis/anggaran habis → **503** dengan `request_id`, pesan "analisis belum tersedia", dan `fallback.original_reviews_available: true`. Tidak ada tema buatan. Analisis adalah lapisan turunan; ulasan asli tetap dibaca dari daftar ulasan produk (sumber data yang tidak bergantung pada LLM), sehingga UI hanya menyembunyikan panel insight dan menampilkan pesan + ulasan mentah. |
| **Fair usage** | **Token bucket per pengguna**: kapasitas **5**, isi ulang **1 token / 10 s**, 1 request = 1 token. **Kunci bucket** = ID pengguna terautentikasi (di lab: header `X-User-Id`; tanpa itu `anonymous`). Habis → **429** + `Retry-After` (detik), **0 panggilan provider**. Request invalid (422) ditolak lebih dulu dan tidak memakai token. Beda dengan **batas request bersamaan** (membatasi jumlah request yang *sedang berjalan* untuk melindungi thread/memori server, tanpa melihat laju) dan **kuota provider** (batas akun/organisasi di sisi Ollama, terlihat sebagai 429 provider → di-retry, bila habis menjadi 503). Limiter lokal = keadilan antar pengguna; kuota provider = kapasitas bersama. State in-memory (1 proses); multi-instance perlu penyimpanan bersama (mis. Redis) dan pembersihan bucket idle. |
| **Penggunaan & biaya** | Dua jenis log. **Operasi** (1 per request): `request_id, operation, model_id, status, latency_ms, attempts, retry_count, input_tokens, output_tokens, estimated_cost_usd` + `outcome, reason, usage_status, usage_uncertain_attempts`. **Percobaan** (1 per panggilan provider): `attempt, status, outcome, latency_ms, retry_after_s, planned_delay_ms, stop_reason, tokens, usage_certainty`. Token dari `prompt_eval_count`/`eval_count`; yang tidak diketahui = **`null`** (bukan 0), biaya `null`. Hanya sebagian percobaan melapor → `usage_status="partial"`, angka = yang diketahui. Agregasi anggaran: nilai `null`/partial diisi estimasi konservatif (rata-rata token per panggilan 7 hari terakhir) dan diberi label *estimated*. **Tindakan** saat pemakaian mencapai **80%** anggaran bulanan: kirim alert dan **matikan retry untuk timeout** (satu-satunya retry yang mungkin ditagih ganda). |

## 2. Pemetaan status

| Kondisi | Retry? | Status endpoint | Panggilan provider |
|---|---|---|---|
| Sukses, tema + ID bukti valid | – | **200** | 1–3 |
| Request tidak valid | – | **422** | 0 |
| Jatah lokal habis | – | **429** (+`Retry-After`) | 0 |
| Provider 429/5xx/timeout/koneksi, retry habis atau anggaran habis | ya | **503** (fallback) | 1–3 |
| Provider 401/403/4xx lain | tidak | **502** (pesan aman) | 1 |
| Provider 200 tetapi JSON/skema rusak atau ID bukti asing | tidak | **502** | 1 |
| Kesalahan tak terduga | – | **500** | – |

Urutan gerbang: **validasi → limiter → provider**. Status `status` di event operasi = hasil akhir endpoint; `status` di log percobaan = status HTTP provider (`null` bila timeout/koneksi).

## 3. Batas waktu dan retry (ringkas)

`connect 3 s | read 20 s | max 3 percobaan | backoff 1 s, 2 s (+0–10%) | anggaran retry 30 s (soft) | Retry-After detik dihormati`.
Latency event operasi dihitung dari jam yang sama dengan jeda: di produksi memuat jeda **nyata**, di simulasi memuat jeda **simulasi** (jam palsu maju sebesar jeda).
Log tidak memuat API key, header auth, prompt, maupun teks ulasan (field dibangun eksplisit + daftar kunci terlarang).
