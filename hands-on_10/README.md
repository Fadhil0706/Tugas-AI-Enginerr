# Mini Project 1 — Ekstraktor Tindak Lanjut Rapat

> README dibuat otomatis oleh `generate_readme.py` pada 2026-12-08 04:58 UTC.
> Jalankan ulang skrip ini untuk memperbarui seluruh angka dan bukti di bawah.

CLI Python yang membaca satu file catatan rapat UTF-8, meminta Ollama Cloud
mengekstrak tindak lanjut, memvalidasi dengan Pydantic v2, menampilkan ringkasan,
dan menyimpannya sebagai JSON lokal.

## Struktur

| File | Isi |
|---|---|
| `main.py` | CLI, panggilan model, parsing, validasi, penyimpanan |
| `generate_readme.py` | Skrip yang menghasilkan README ini |
| `test_extractor.py` | Tes deterministik dengan mock client |
| `sample_input.txt` | Catatan rapat fiktif |
| `sample_output.json` | Hasil CLI untuk file sampel |
| `requirements.txt` | Dependensi |
| `.env.example` | Contoh kredensial |

## Instalasi

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Konfigurasi kredensial

Kredensial dibaca dari environment; file `.env` di root proyek dimuat otomatis
lewat `python-dotenv`. **Jangan commit `.env`.**

```bash
cp .env.example .env
# edit .env: OLLAMA_API_KEY=... dan OLLAMA_MODEL=...
```

| Nama | Wajib | Keterangan |
|---|---|---|
| `OLLAMA_API_KEY` | ya | Kunci API Ollama Cloud |
| `OLLAMA_MODEL` | ya | Nama model di akun Anda |
| `OLLAMA_BASE_URL` | tidak | Default `https://ollama.com` |

## Menjalankan

```bash
python main.py sample_input.txt                    # -> sample_output.json
python main.py sample_input.txt hasil_lain.json    # keluaran kustom
```

Exit code: `0` sukses · `2` input tidak valid · `3` konfigurasi env/.env
· `4` API/jaringan/timeout · `5` JSON rusak · `6` melanggar kontrak
· `7` gagal menulis output.

Pada semua jalur gagal, file keluaran **tidak dibuat** dan file lama
**tidak ditimpa**.

## Hasil tes

Dijalankan dengan `python -m pytest -q`:

```
.......                                                                  [100%]
7 passed in 0.81s
```

Ringkasan: **semua lulus**

## Bukti demo

Mode ekstraksi: **REAL**

### Sukses — `python main.py sample_input.txt`

```
Berhasil mengekstrak 5 tindak lanjut.
1. menyiapkan draf undangan peluncuran
   penanggung jawab : Nia
   tenggat          : sebelum Jumat
2. menyusun siaran pers dan mengunggahnya ke situs kampus
   penanggung jawab : Sari
   tenggat          : paling lambat 27 Juni 2025
3. memperbarui aset banner aplikasi
   penanggung jawab : Tim desain
   tenggat          : -
4. menyiapkan daftar hadir tamu undangan
   penanggung jawab : -
   tenggat          : -
5. mengatur ulang jadwal uji coba terbuka bersama tim QA
   penanggung jawab : Budi
   tenggat          : sebelum rapat berikutnya
Hasil disimpan ke: C:\Users\USER\Documents\Boothcamp Japan\AI Engineer\Hands-on\hands-on_10\sample_output.json
```

Exit code: `0`

### Gagal — input kosong / hanya spasi

```
GAGAL: File input kosong atau hanya berisi spasi: C:\Users\USER\AppData\Local\Temp\tmp0iclcmvq\in.txt
```

Exit code: `2` · output dibuat: `False` · client dipanggil: `0` kali

### Gagal — respons model bukan JSON

```
GAGAL: Respons model bukan JSON yang valid (baris 1, kolom 1): Expecting value
```

Exit code: `5` · output dibuat: `False`

### Gagal — JSON valid tapi melanggar kontrak (`task` hilang)

```
GAGAL: Data tidak memenuhi kontrak ExtractedActions -> action_items.0.task: Field required
```

Exit code: `6` · output dibuat: `False`

### Gagal — timeout, file lama tidak ditimpa

```
GAGAL: Permintaan melebihi batas waktu.
```

Exit code: `4` · file lama utuh: `True`

## Review mandiri

**Temuan.** Versi pertama memakai `str(exc)` mentah dari `requests`; pesan
bisa memuat URL dan konteks request sehingga kredensial berisiko tercetak.

**Perbaikan.** `APIError` hanya menyertakan nama kelas exception dan status
HTTP; header `Authorization` tidak disentuh formatter. Env yang hilang
diangkat sebagai `ConfigError` (exit 3) sebelum request dibuat.

**Hasil tes setelah perbaikan.** Lihat bagian *Hasil tes* — status akhir: **semua lulus**.

## Batasan

1. `deadline_text` menyalin frasa relatif apa adanya (`"sebelum Jumat"`),
   tanggal absolutnya tetap harus ditafsirkan manusia.
2. Bukti timeout hanya membuktikan file lama tidak tertimpa, bukan bahwa
   timeout benar-benar terjadi di jaringan nyata.
3. Normalisasi `""` → `null` bisa menyembunyikan jawaban model yang tidak lengkap.
4. Pemilik berupa peran (`"Tim desain"`) tidak dipetakan ke orang tertentu.
5. Item gabungan dalam satu kalimat bisa terlewat; hasil selalu perlu diperiksa.
