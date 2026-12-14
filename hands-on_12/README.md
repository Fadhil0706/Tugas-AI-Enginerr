# Hands-on 12 — Product Review Insights API (FastAPI)

Endpoint lokal `POST /api/v1/review-insights`: menerima ulasan satu produk, meminta model (Ollama Cloud) mengusulkan maksimal 3 tema, lalu **memastikan setiap ID bukti berasal dari ulasan yang dikirim** sebelum hasil dikembalikan.

Field nama tema memakai **`name`** (bukan `label` seperti pada brief Hands-on 11), dan `summary_status` bernilai `"completed"` pada respons 200.

## Struktur

| File | Tanggung jawab |
|---|---|
| `app/main.py` | Inisialisasi FastAPI, route tipis, pemetaan exception → 502/503 |
| `app/schemas.py` | Model Pydantic: `ReviewInput`, `InsightRequest`, `Theme`, `ThemeCandidates`, `InsightResponse`, `ErrorResponse` |
| `app/services/insights.py` | Susun pesan, parse & validasi kandidat tema, periksa ID bukti |
| `app/clients/llm.py` | Konfigurasi + panggilan Ollama Cloud, stub simulasi; mengembalikan teks jawaban |
| `scripts/verify_paths.py` | Verifikasi otomatis jalur 200/422/502/503 (semua via stub → **simulasi**) |

## 1. Instalasi dan menjalankan

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # lalu isi nilainya (jangan di-commit)
python -m uvicorn app.main:app --reload
```

Swagger UI: <http://127.0.0.1:8000/docs> (terbuka tanpa kredensial).

**Environment variable** (hanya nama; nilai diisi di `.env` / shell, tidak ada di source code):

| Nama | Wajib | Keterangan |
|---|---|---|
| `OLLAMA_API_KEY` | ya (mode nyata) | kunci API Ollama Cloud |
| `OLLAMA_MODEL` | ya (mode nyata) | nama model yang tersedia di akun kelas |
| `OLLAMA_BASE_URL` | tidak | bawaan `https://ollama.com` |
| `LLM_STUB_MODE` | tidak | simulasi provider: `ok`, `bad_id`, `malformed`, `timeout`, `unreachable`. Kosong = panggil Ollama Cloud |

Bila `OLLAMA_API_KEY`/`OLLAMA_MODEL` kosong dan stub tidak aktif, endpoint menjawab 503 (aman, tanpa detail).

## 2. Request yang bisa dijalankan ulang

**Valid** — simpan sebagai `valid.json`:

```json
{
  "product_id": "P-42",
  "reviews": [
    {"review_id": "r101", "text": "Layar mudah dibaca di luar ruangan."},
    {"review_id": "r102", "text": "Baterai habis sebelum sore."},
    {"review_id": "r103", "text": "Baterai cepat habis saat dipakai."}
  ]
}
```

**Invalid** — simpan sebagai `invalid.json` (teks kosong):

```json
{"product_id": "P-42", "reviews": [{"review_id": "r101", "text": ""}]}
```

```bash
curl -s -w "\nHTTP %{http_code}\n" -X POST http://127.0.0.1:8000/api/v1/review-insights \
  -H "Content-Type: application/json" -d @valid.json
```

Verifikasi otomatis semua jalur (stub): `python -m scripts.verify_paths`

### Bukti status HTTP

Semua baris di bawah memakai **stub adapter ⇒ SIMULASI**, dijalankan lewat `uvicorn` + `curl` yang sama (route → service → adapter yang sama dengan mode nyata). Mode stub dipilih dengan `LLM_STUB_MODE` saat server dijalankan.

| Status | Skenario | Stub? | Ringkasan body | Bukti |
|---|---|---|---|---|
| **200** | `valid.json` | **simulasi** (`ok`) | `{"product_id":"P-42","themes":[{"name":"Baterai cepat habis","supporting_review_ids":["r102","r103"]}],"summary_status":"completed"}` | `r102`,`r103` ⊂ {r101,r102,r103}; log: `adapter dipanggil (call #1)` |
| **422** | `invalid.json` (teks `""`) | adapter tidak terpanggil | `{"detail":[{"type":"string_too_short","loc":["body","reviews",0,"text"],...}]}` | log server **tanpa baris `app.llm`**; di `verify_paths.py`: `adapter calls: 0` untuk `reviews: []`, teks hanya spasi, dan `review_id` duplikat |
| **502** | stub mengembalikan ID `r999` | **simulasi** (`bad_id`) | `{"detail":"Layanan AI mengembalikan hasil yang tidak dapat digunakan.","error_code":"upstream_invalid_output"}` | log: `kandidat mengutip ID asing: ['r999']` (detail hanya di log server) |
| **502** | stub mengembalikan teks bukan JSON | **simulasi** (`malformed`) | body sama seperti di atas | log: `kandidat model bukan JSON/bentuk yang valid` |
| **503** | timeout | **simulasi** (`timeout`) | `{"detail":"Layanan AI tidak tersedia.","error_code":"upstream_unavailable"}` | log: `timeout dari provider: Timeout` |
| **503** | provider tidak terjangkau | **simulasi** (`unreachable`) | body sama seperti di atas | log: `provider tidak dapat dijangkau: ConnectionError` |

Pemetaan status pada adapter nyata (`app/clients/llm.py`): timeout / gagal konek / belum dikonfigurasi / provider 429 atau 5xx → **503**; envelope tidak dikenali, konten kosong, atau status 4xx lain dari provider (mis. API key salah) → **502**. Body error tidak pernah memuat header autentikasi, body mentah provider, atau traceback.

### Jalur 200 dengan Ollama Cloud (nyata)

> **Isi bagian ini setelah menjalankan dengan akses kelas.** Saya belum memverifikasinya; bukti 200 di atas adalah simulasi.
>
> - Tanggal/waktu dijalankan: `…`
> - Model (`OLLAMA_MODEL`): `…`
> - Status & body aktual: `…`
> - Hasil pemeriksaan manual: apakah teks ulasan benar-benar mendukung tiap tema? `…`
> - Jika gagal, tuliskan kegagalan aktualnya (status/pesan) di sini: `…`

## 3. Penjelasan singkat

**Letak validasi request.** Di batas HTTP, oleh Pydantic (`app/schemas.py`) sebelum fungsi route berjalan: `product_id`/`review_id`/`text` tidak boleh kosong atau hanya spasi, `reviews` minimal 1 item, `review_id` unik dalam satu request. Pelanggaran → **422** dan adapter tidak pernah dipanggil, sehingga tidak ada biaya/latensi model untuk input yang pasti salah.

**Tempat pemeriksaan ID.** Di service (`validate_evidence_ids` pada `app/services/insights.py`), setelah teks model di-parse dan divalidasi bentuk/tipenya. Setiap `supporting_review_id` harus ada di himpunan `review_id` pada request; satu ID asing menolak **seluruh** kandidat (→ 502). `product_id` pada respons diambil dari request yang sudah tervalidasi dan `summary_status` ditetapkan aplikasi, bukan dari model.

**Mengapa ID yang valid masih perlu dicocokkan dengan isi ulasan.** Pemeriksaan ID hanya membuktikan bahwa *rujukannya ada*, bukan bahwa *rujukannya mendukung klaim*. Model bisa mengutip `r101` (ulasan tentang layar) untuk tema "Baterai cepat habis": ID-nya sah, kontraknya terpenuhi, tetapi buktinya tidak relevan. Kesesuaian makna antara tema dan teks ulasan tidak bisa dijamin oleh kode deterministik pada tahap ini, jadi harus dicek manual (seperti pada kasus 200 di atas) dan dinilai secara sistematis pada pertemuan berikutnya.

## Asumsi yang perlu disetujui

- Batas ukuran: maksimal 100 ulasan per request, teks ≤ 2000 karakter, `review_id`/`product_id` ≤ 64 karakter.
- Kandidat dengan lebih dari 3 tema ditolak (502), tidak dipotong diam-diam.
- Daftar `themes` kosong dianggap sah (200, `completed`) bila ulasan tidak mendukung tema.
- ID ganda di dalam satu tema dibersihkan (dedupe) sebelum dikembalikan.
- Stub `ok` berisi jawaban tetap yang cocok dengan sampel P-42 (`r102`, `r103`); untuk data lain pakai mode nyata.
