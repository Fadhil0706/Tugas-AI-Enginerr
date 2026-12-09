# Applied AI Engineering | Meeting 15

## Hands-on 9 — Ekstraksi pesanan dengan JSON Schema dan Pydantic

**Format:** Tugas individu. Setiap peserta menulis prompt dan program sendiri, lalu membuat pesan pesanan fiktif untuk diuji.  
**Durasi:** 120 menit  
**Rujukan:** [Bootcamp 15 Applied AI Engineering](Bootcamp%2015%20Applied%20AI%20Engineering.pdf), terutama slide 7–15 dan 18–24.

Buat extractor Python yang mengubah pesan pesanan menjadi objek `OrderInfo` untuk diperiksa operator. Kamu akan membuktikan tiga hal secara terpisah: respons bisa dibaca sebagai JSON, datanya mematuhi kontrak, dan nilai di dalamnya sesuai dengan pesan sumber.

Gunakan Python 3.10 atau lebih baru. Tambahkan dependensi dengan `python -m pip install "pydantic>=2,<3" jsonschema`. Untuk ekstraksi, gunakan kembali salah satu jalur Ollama Cloud dari Hands-on 7 atau 8, lewat `requests` atau SDK. Client yang sudah ada tetap menangani request dan mengembalikan teks `message.content`. Parsing dan validasi pada lab ini dilakukan terhadap teks tersebut. Untuk Ollama Cloud, minta JSON lewat prompt dan lakukan validasi di Python. Jalankan request tanpa parameter `format`. [Dokumentasi structured outputs Ollama](https://docs.ollama.com/capabilities/structured-outputs)

## Lab 1 — Definisikan kontrak `OrderInfo` (25 menit)

Satu objek mewakili satu produk. Keempat key wajib hadir.

| Field | Tipe | Aturan bisnis |
|---|---|---|
| `product` | string | Nama produk dari sumber, minimal satu karakter. |
| `quantity` | integer | Minimal 1. Ambil hanya jumlah yang jelas dari sumber. |
| `destination` | string atau `null` | Gunakan `null` bila tujuan tidak disebutkan. |
| `urgent` | boolean | `true` bila sumber meminta pengiriman mendesak secara eksplisit, `false` untuk pesanan biasa atau jika urgensi tidak disebutkan. |

1. Tulis JSON Schema untuk objek ini dengan `properties`, `required`, dan `additionalProperties: false`. Gunakan constraint `minLength` untuk `product` dan `minimum` untuk `quantity`.
2. Tulis Pydantic v2 `BaseModel` bernama `OrderInfo` dengan aturan yang sama. Gunakan `ConfigDict(strict=True, extra="forbid")` agar angka dalam string dan field tambahan ditolak. Deklarasikan `destination: str | None` tanpa nilai default agar key tetap wajib. [Dokumentasi Pydantic](https://docs.pydantic.dev/latest/concepts/strict_mode/)

## Lab 2 — Parse dan validasi respons simulasi (35 menit)

1. Parse teks dengan `json.loads()` dan tangani `json.JSONDecodeError`. Jika parsing gagal, hentikan alur untuk respons tersebut. Pertahankan teks asli sebagai bukti, termasuk jika model menambahkan pagar Markdown.
2. Jalankan pemeriksaan JSON Schema dengan `jsonschema.validate()` atau `Draft202012Validator`. Pada data yang berhasil diparse, catat juga hasil Pydantic `OrderInfo.model_validate()` secara terpisah agar kedua validator bisa dibandingkan. Hanya teruskan objek jika kedua pemeriksaan berhasil. Untuk error validasi, laporkan nama field dan alasannya. [Dokumentasi jsonschema](https://python-jsonschema.readthedocs.io/en/stable/validate/)
3. Gunakan pesan sumber **“Pesankan 2 mouse. Tidak perlu segera.”** untuk kasus A–G. Catat status parsing, status JSON Schema, status Pydantic, dan alasan atau hasil pemeriksaan sumber. Tulis **tidak dijalankan** pada tahap yang dilewati.

| Kasus | Teks respons simulasi | Pemeriksaan yang diharapkan |
|---|---|---|
| A | `{"product":"mouse","quantity":2,"destination":null,"urgent":false}` | Lolos parsing dan kedua validator. Semua nilai sesuai sumber. |
| B | `{"product":"mouse","quantity":2,"destination":null,"urgent":false,}` | Parsing gagal karena koma terakhir. |
| C | `{"product":"mouse","quantity":0,"destination":null,"urgent":false}` | Parsing berhasil. Kedua validator menolak jumlah di bawah 1. |
| D | `{"product":"mouse","quantity":2,"urgent":false}` | Parsing berhasil. Kedua validator menolak key `destination` yang hilang. |
| E | `{"product":"mouse","quantity":"2","destination":null,"urgent":false}` | Parsing berhasil. Kedua validator menolak string pada field jumlah. |
| F | `{"product":"mouse","quantity":2,"destination":null,"urgent":false,"note":"cek ulang"}` | Parsing berhasil. Kedua validator menolak field tambahan. |
| G | `{"product":"mouse","quantity":3,"destination":null,"urgent":false}` | Parsing dan kedua validator lolos. Operator menolak hasil karena jumlah pada sumber adalah 2. |

## Lab 3 — Ekstrak tiga pesanan buatanmu (45 menit)

1. Tulis prompt yang meminta satu objek JSON tanpa Markdown atau prosa, menyebut empat field dan aturannya, dan melarang menebak fakta. Bila produk atau jumlah tidak bisa ditentukan untuk satu pesanan, minta model mengisi `null` pada field tersebut sebagai tanda kandidat gagal. Validator akan menolaknya dan operator meminta klarifikasi. Jika sumber memuat beberapa produk, jangan pilih salah satu secara diam-diam.
2. Buat dan kirim tiga pesan pesanan fiktif. Gunakan satu request per pesan agar setiap ekstraksi berdiri sendiri.

   - **Pesanan lengkap** dengan satu produk, jumlah, tujuan, dan urgensi yang jelas.
   - **Pesanan tanpa tujuan** dengan jumlah yang jelas. Harapkan key `destination` dengan nilai `null`.
   - **Pesanan ambigu** dengan jumlah samar atau beberapa produk. Hasil akhir harus ditandai untuk klarifikasi, termasuk jika model mengeluarkan objek yang lolos validator tetapi menebak jumlah atau mengabaikan produk.

3. Untuk setiap pesan, simpan teks sumber, respons model mentah, hasil parsing bila berhasil, serta objek `OrderInfo` bila kedua validator meloloskan data. Bandingkan keempat nilai dengan sumber secara manual. Catat keputusan akhir sebagai **sesuai sumber**, **ditolak validasi**, atau **perlu klarifikasi**. Untuk JSON yang gagal diparse, catat **ditolak parsing**. Tampilkan hasil untuk tinjauan operator tanpa menulis ke database atau meneruskan pesanan.

Jika akses Ollama Cloud sedang tidak tersedia, gunakan respons buatan sendiri untuk ketiga pesan tersebut dan tandai sebagai **simulasi**.

## Pengumpulan individu (15 menit)

- **`extractor_handson_9.py`** berisi prompt, parsing, JSON Schema, model Pydantic, dan cara menjalankan pemeriksaan kasus lokal serta ekstraksi. Gunakan `OLLAMA_API_KEY` dan `OLLAMA_MODEL` dari environment untuk request Cloud.
- **`hands-on_9_report.md`** berisi nama, cara menjalankan program, hasil kasus A–G, dan bukti tiga ekstraksi. Tutup dengan penjelasan singkat mengapa D gagal sementara A lolos, dan mengapa G perlu ditolak walaupun kedua validator meloloskannya.

Gunakan data fiktif dan samarkan kredensial sebelum mengumpulkan file.
