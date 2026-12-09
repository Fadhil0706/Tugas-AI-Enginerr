# Applied AI Engineering | Meeting 16

## Hands-on 10 — Mini Project 1: Ekstraktor tindak lanjut rapat

**Format:** Tugas individu. Setiap peserta menulis catatan rapat fiktif, mengembangkan CLI, menjalankan tes, dan melakukan review kodenya sendiri.  
**Durasi:** 120 menit  
**Rujukan:** [Bootcamp 16 Applied AI Engineering](Bootcamp%2016%20Applied%20AI%20Engineering.pdf), slide 4–20 dan 22.

Buat CLI Python yang membaca satu file catatan rapat UTF-8, meminta Ollama Cloud mengekstrak tindak lanjut, lalu memvalidasi, menampilkan, dan menyimpan hasilnya sebagai JSON lokal. Gunakan kembali client Ollama Cloud dari Hands-on 7–9 dan pola validasi Pydantic v2 dari Hands-on 9. Fokus proyek adalah memastikan seluruh alur bekerja dan kegagalan bisa diuji.

## Lab 1 — Siapkan catatan dan kontrak keluaran (25 menit)

Pilih konteks rapat sendiri, misalnya persiapan acara kampus, evaluasi stok, atau koordinasi rilis aplikasi. Tulis `sample_input.txt` yang memuat sedikitnya tiga tindak lanjut dan satu pembahasan tanpa keputusan. Sertakan satu tenggat absolut, satu tenggat relatif seperti “sebelum Jumat”, dan satu tindak lanjut tanpa penanggung jawab atau tenggat.

Gunakan satu objek JSON dengan key `action_items` dan array berisi item berikut.

| Field | Tipe | Aturan ekstraksi |
|---|---|---|
| `task` | string | Pekerjaan yang disebut sebagai tindak lanjut. Teks wajib berisi karakter selain spasi. |
| `owner` | string atau `null` | Nama atau peran yang dinyatakan bertanggung jawab dalam catatan. Gunakan `null` jika tidak disebutkan. |
| `deadline_text` | string atau `null` | Salin tenggat sebagaimana tertulis, termasuk frasa relatif. Gunakan `null` jika tidak disebutkan. |

Ketiga key wajib hadir pada setiap item. Tolak field tambahan. Catatan yang hanya berisi pembahasan tanpa tindak lanjut menghasilkan `{"action_items":[]}`. Tulis prompt yang meminta satu objek JSON tanpa Markdown dan melarang model menambah nama, tugas, atau tanggal. Tindakan yang jelas tetap masuk daftar jika belum ada penanggung jawab.

Contoh keluaran untuk catatan “Nia menyiapkan draf undangan sebelum Jumat. Periksa kembali kapasitas ruangan.”

```json
{
  "action_items": [
    {
      "task": "Menyiapkan draf undangan",
      "owner": "Nia",
      "deadline_text": "sebelum Jumat"
    },
    {
      "task": "Memeriksa kembali kapasitas ruangan",
      "owner": null,
      "deadline_text": null
    }
  ]
}
```

## Lab 2 — Jalankan CLI dari file input sampai JSON tersimpan (40 menit)

1. Buat `main.py` dengan perintah `python main.py sample_input.txt`. Baca file sebagai UTF-8 dan tolak file yang kosong, hanya berisi spasi, hilang, atau tidak dapat dibaca sebelum memanggil API.
2. Pakai satu jalur Ollama Cloud yang sudah kamu uji, lewat HTTP atau SDK. Baca `OLLAMA_API_KEY` dan `OLLAMA_MODEL` dari environment. Pertahankan timeout, tangani kegagalan jaringan dan status API, lalu ambil teks jawaban dari `message.content` sesuai cara akses client. Jangan tampilkan kredensial dalam pesan error.
3. Parse JSON kandidat dan validasi dengan model Pydantic `ExtractedActions` yang memuat daftar `ActionItem`. Bedakan pesan error untuk JSON yang rusak dan data yang melanggar kontrak.
4. Setelah validasi berhasil, tampilkan ringkasan dan simpan hasil ke `sample_output.json`. Untuk kegagalan input, API, parsing, atau validasi, kembalikan exit code nonnol. Jangan buat file keluaran baru atau timpa file sebelumnya pada jalur gagal tersebut.
5. Jalankan satu ekstraksi penuh menggunakan catatan buatanmu. Setelah file dihasilkan, bandingkan setiap tugas, penanggung jawab, dan tenggat dengan sumber. Catat satu hasil yang perlu diperiksa atau satu keterbatasan yang masih mungkin terjadi meski struktur JSON valid.

Jika akses Ollama Cloud sedang tidak tersedia, jalankan alur penuh dengan mock client dan tandai keluaran serta bukti demo sebagai **simulasi**.

## Lab 3 — Buktikan jalur sukses dan gagal dengan pytest (35 menit)

Gunakan `test_extractor.py`, mock client LLM, dan gunakan direktori sementara seperti `tmp_path` untuk file uji. Jalankan `python -m pytest -q`. Lima kasus berikut menguji alur tanpa koneksi jaringan.

| Kasus | Setup uji | Bukti yang diharapkan |
|---|---|---|
| T1 — Ekstraksi normal | Mock mengembalikan dua item valid. | CLI sukses dan file JSON berisi dua item yang diharapkan. |
| T2 — Informasi tidak lengkap | Mock mengembalikan tugas valid dengan `owner: null` dan `deadline_text: null`. | Kedua key tetap hadir dengan nilai `null` pada file. |
| T3 — Input kosong | File input berisi spasi atau baris kosong. | CLI gagal dengan pesan yang jelas. Mock membuktikan client tidak dipanggil. |
| T4 — Respons model rusak | Uji JSON yang tidak dapat diparse dan JSON yang valid dengan `task` hilang. | Pesan membedakan error parsing dan validasi. Kedua kondisi gagal tanpa membuat file keluaran. |
| T5 — Timeout | Siapkan file keluaran valid, lalu buat mock client gagal dengan timeout. | CLI melaporkan kegagalan dan isi file lama tetap sama. |

## Lab 4 — Review mandiri, demo, dan pengumpulan (20 menit)

Periksa konfigurasi kredensial, pembacaan input, batas timeout, urutan validasi sebelum penulisan file, dan keterbacaan jalur error. Catat **satu temuan**, **satu perbaikan konkret**, dan **hasil tes setelah perbaikan** di README.

Siapkan demo individu sekitar 90 detik. Tunjukkan satu eksekusi sukses beserta file hasil, satu kegagalan terkontrol, dan satu hasil tes. Jelaskan satu batasan ekstraksi yang masih membutuhkan pemeriksaan manusia.

Kumpulkan satu folder `mini-project-1-NamaPeserta/` yang memuat:

| File | Isi |
|---|---|
| `main.py` | CLI, panggilan model, parsing, validasi, dan penyimpanan. |
| `requirements.txt` | Dependensi yang dipakai, termasuk Pydantic v2 dan pytest. |
| `README.md` | Cara instalasi, nama environment variable, perintah jalan dan tes, bukti sukses dan gagal, hasil review, serta batasan. |
| `sample_input.txt` | Catatan rapat fiktif buatan sendiri. |
| `sample_output.json` | Hasil yang dihasilkan CLI dari file sampel. |
| `test_extractor.py` | Tes deterministik dengan mock. |

**Bobot acuan dari Bootcamp 16:** fungsionalitas 40%, validasi 25%, penanganan error 15%, tes 10%, dan dokumentasi serta review 10%.
