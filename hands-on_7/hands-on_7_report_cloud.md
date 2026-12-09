# Hands-on 7 — Muhammad Fadhil

Lab 1–3: **Cloud aktual**. Lab 4: **SIMULASI**.

- Provider Ollama Cloud, model `deepseek-v4.1-flash:cloud`.
- HTTP `POST https://ollama.com/api/chat`, timeout 180 detik.
- Header `Authorization: Bearer [DISAMARKAN]` dan `Content-Type: application/json`.
- Body memuat `model`, `messages` (satu pesan user), dan `stream: false`.
- Kedua jalur memakai opsi bawaan model. Field `think` tidak dikirim.
- Pesan user: Ringkas tiket ini dalam satu kalimat: Lampu di ruang B-204 mati sejak pagi.

## Lab 1–3 — Perbandingan jalur

| Jalur | Mode | Hasil tiket | Pemeriksaan fakta | Uji model salah |
|---|---|---|---|---|
| HTTP (Lab 1) | Cloud aktual | HTTP 400 · Provider menolak request: Bad Request | — | HTTP 400 · Provider menolak request: Bad Request |
| SDK (Lab 2) | Cloud aktual | HTTP 400 · Provider menolak request: <html><title>Error 400 (Bad Request)!!1</title></html> | — | HTTP 400 · Provider menolak request: <html><title>Error 400 (Bad Request)!!1</title></html> |

Pemeriksaan fakta mencari pola kata pada ringkasan. Periksa manual jika jawaban memakai parafrasa.
Kedua jalur perlu host/endpoint, API key, model, pesan, timeout, dan pengaturan streaming yang sama.
HTTP menyusun payload dan membaca `data['message']['content']`. SDK menentukan path chat,
menyerialkan request, dan membentuk objek yang dibaca melalui `response.message.content`.

Lab 3 mengirim `invalid-model-hands-on-7` tanpa retry atau perubahan pada environment.
- HTTP Cloud aktual: provider mengembalikan penolakan. Periksa ID model dari trainer serta status dan detail error.
- SDK Cloud aktual: provider mengembalikan penolakan. Periksa ID model dari trainer serta status dan detail error.
- Jika gagal sebelum respons, periksa koneksi ke ollama.com dari lingkungan Python.

## Lab 4 — Uji lokal (semua baris simulasi)

| Jalur | Kasus | Hasil aktual | Hasil uji |
|---|---|---|---|
| HTTP | Ringkasan valid | HTTP 200 · Lampu ruang B-204 mati sejak pagi. · Token prompt/output = —/— | LULUS |
| SDK | Ringkasan valid | Panggilan SDK berhasil · Lampu ruang B-204 mati sejak pagi. · Token prompt/output = —/— | LULUS |
| HTTP | Body HTML | HTTP 200 · Gagal decoding JSON dari body HTTP. | LULUS |
| HTTP | Content tidak ada | HTTP 200 · Respons tidak berisi teks yang dapat ditampilkan. | LULUS |
| SDK | Content kosong | Tanpa status HTTP · Respons tidak berisi teks yang dapat ditampilkan. | LULUS |
| HTTP | Rate limit | HTTP 429 · Provider menolak request: too many requests. Periksa rate limit atau kuota. | LULUS |
| SDK | Rate limit | HTTP 429 · Provider menolak request: too many requests. Periksa rate limit atau kuota. | LULUS |
| HTTP | Timeout sebelum respons | Tanpa status HTTP · Timeout sebelum menerima respons HTTP. | LULUS |

8/8 kasus lulus.

## Cara menjalankan di PowerShell

Buka PowerShell di folder yang berisi skrip. Gunakan Python dari environment Hands-on 5.

```powershell
python -m pip install requests ollama
python client_handson_7.py
```

Perintah kedua menjalankan semua lab dengan simulasi. Untuk menjalankan satu lab,
tambahkan `--lab 1`, `--lab 2`, `--lab 3`, atau `--lab 4`.

Untuk Ollama Cloud, isi kedua variabel di PowerShell yang sama dan tambahkan `--live`.
Ganti nilai di bawah dengan API key pribadi dan ID model dari trainer.

```powershell
$env:OLLAMA_API_KEY = "API_KEY_KAMU"
$env:OLLAMA_MODEL = "MODEL_DARI_TRAINER"
python -u client_handson_7.py --live
```

Mode Cloud menjalankan empat panggilan, lalu menjalankan Lab 4 secara lokal. File
`.env` bersifat opsional dan tidak dimuat otomatis oleh skrip. Jika sudah memakai
`uv` dan memiliki file tersebut, perintah setaranya adalah
`uv run --with requests --with ollama --env-file .env python -u client_handson_7.py --live`.

Untuk menyimpan keluaran Cloud sebagai Markdown, jalankan
`python -u client_handson_7.py --live | Out-File -Encoding utf8 hasil_cloud.md`.
Hasil simulasi di laporan ini berasal dari fixture karena akses akun kelas
tidak tersedia di lingkungan pengujian. Angka token 32 dan 12 adalah nilai fixture.

Rujukan [Ollama Chat API](https://docs.ollama.com/api/chat) dan
[Ollama Python SDK](https://github.com/ollama/ollama-python#cloud-api-ollamacom).

## Pilihan untuk aplikasi tiket fasilitas

Saya memilih SDK Ollama karena SDK menangani serialisasi dan menyediakan objek
respons untuk membaca ringkasan. `ResponseError` menyediakan status penolakan
untuk diagnosis. Aplikasi tetap perlu memvalidasi teks dan menangani timeout.
