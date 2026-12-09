# Hands-on 9 — Laporan Ekstraksi Pesanan

- **Nama:** Muhammad Fadhil
- **Bootcamp:** AI Engineering
- **Dibuat:** 2026-12-07 11:39  
- **Mode Lab 3:** Ollama Cloud (`deepseek-v4.1-flash`)

## Cara Menjalankan

```bash
python -m pip install "pydantic>=2,<3" jsonschema requests python-dotenv
cp .env.example .env       # isi OLLAMA_API_KEY & OLLAMA_MODEL
python extractor_handson_9.py
```

`extractor_handson_9.py` menjalankan Lab 1–3 dan memanggil `generate_report.tulis_laporan_md()` untuk membuat file ini.

Jika `OLLAMA_API_KEY` kosong, Lab 3 memakai respons simulasi.

## Lab 1 — Kontrak `OrderInfo`

- **JSON Schema:** `type=object`, 4 properti, `required` = keempatnya, `additionalProperties=false`, `product.minLength=1`, `quantity.minimum=1`, `destination.type=[string,null]`.
- **Pydantic v2:** `ConfigDict(strict=True, extra="forbid")`, `product: str = Field(min_length=1)`, `quantity: int = Field(ge=1)`, `destination: str | None` (tanpa default → wajib), `urgent: bool`.

## Lab 2 — Hasil Kasus A–G

Sumber: **"Pesankan 2 mouse. Tidak perlu segera."**

| Kasus | Teks respons | Parsing | JSON Schema | Pydantic | Cek sumber / Keputusan |
|---|---|---|---|---|---|
| A | `{"product":"mouse","quantity":2,"destination":null,"urgent":false}` | ok | pass | pass | sesuai sumber |
| B | `{"product":"mouse","quantity":2,"destination":null,"urgent":false,}` | FAIL | not_run (JSONDecodeError: Illegal trailing comma before end of object (pos 65)) | not_run | tidak dijalankan (parsing gagal) |
| C | `{"product":"mouse","quantity":0,"destination":null,"urgent":false}` | ok | fail (quantity: 0 is less than the minimum of 1) | fail (quantity: Input should be greater than or equal to 1) | tidak dijalankan (validasi gagal) |
| D | `{"product":"mouse","quantity":2,"urgent":false}` | ok | fail (<root>: 'destination' is a required property) | fail (destination: Field required) | tidak dijalankan (validasi gagal) |
| E | `{"product":"mouse","quantity":"2","destination":null,"urgent":false}` | ok | fail (quantity: '2' is not of type 'integer') | fail (quantity: Input should be a valid integer) | tidak dijalankan (validasi gagal) |
| F | `{"product":"mouse","quantity":2,"destination":null,"urgent":false,"note":"cek ulang"}` | ok | fail (<root>: Additional properties are not allowed ('note' was unexpected)) | fail (note: Extra inputs are not permitted) | tidak dijalankan (validasi gagal) |
| G | `{"product":"mouse","quantity":3,"destination":null,"urgent":false}` | ok | pass | pass | TIDAK sesuai sumber: model menebak jumlah=3, sumber=2 |

## Lab 3 — Tiga Ekstraksi

Prompt meminta **satu objek JSON tanpa Markdown/prosa**, menyebut 4 field + aturannya, dan **melarang menebak fakta** (isi `null` bila produk/jumlah tidak jelas; jangan pilih salah satu bila multi-produk). Request dikirim **tanpa parameter `format`**; parsing & validasi dilakukan di Python.

### 1. Pesanan lengkap

- **Sumber:** "Tolong kirim 4 botol madu ke Jl. Merdeka No. 10 Bandung, saya butuh besok pagi jadi tolong dikirim ekspres."
- **Respons mentah:**
  ```json
  {"product":"madu","quantity":4,"destination":"Jl. Merdeka No. 10 Bandung","urgent":true}
  ```
- **Parsing:** ok
- **JSON Schema:** pass
- **Pydantic:** pass
- **OrderInfo:** `{'product': 'madu', 'quantity': 4, 'destination': 'Jl. Merdeka No. 10 Bandung', 'urgent': True}`
- **Keputusan akhir:** **sesuai sumber**

### 2. Pesanan tanpa tujuan

- **Sumber:** "Saya mau pesan 3 pak kopi arabika."
- **Respons mentah:**
  ```json
  {"product":"kopi arabika","quantity":3,"destination":null,"urgent":false}
  ```
- **Parsing:** ok
- **JSON Schema:** pass
- **Pydantic:** pass
- **OrderInfo:** `{'product': 'kopi arabika', 'quantity': 3, 'destination': None, 'urgent': False}`
- **Keputusan akhir:** **sesuai sumber**

### 3. Pesanan ambigu

- **Sumber:** "Pesankan kaos atau jaket, sama kabel USB juga ya, jumlahnya beberapa saja."
- **Respons mentah:**
  ```json
  {"product":"kaos","quantity":5,"destination":null,"urgent":false}
  ```
- **Parsing:** ok
- **JSON Schema:** pass
- **Pydantic:** pass
- **OrderInfo:** `{'product': 'kaos', 'quantity': 5, 'destination': None, 'urgent': False}`
- **Keputusan akhir:** **perlu klarifikasi**
  > Validator lolos, tetapi nilai tidak sesuai sumber (model menebak / mengabaikan sebagian pesanan). Operator wajib meminta klarifikasi.

## Penutup

**Mengapa D gagal sementara A lolos?**

A memuat keempat key wajib (`product`, `quantity`, `destination`, `urgent`) dengan tipe & rentang yang benar, sehingga `jsonschema.validate` dan `OrderInfo.model_validate` sama-sama menerima. D **tidak menyertakan** `destination`; karena key itu ada di `required` dan Pydantic mendeklarasikannya sebagai `str | None` **tanpa default**, ketiadaannya bukan `null` dan langsung melanggar kontrak. Hilangnya key ≠ nilai `null`.

**Mengapa G perlu ditolak walau kedua validator meloloskan?**

Validator hanya memeriksa **struktur & tipe**, bukan **kesesuaian dengan sumber**. G berbentuk sempurna (`quantity=3`, integer, ≥1), jadi lolos. Namun sumber menyebut **2**, bukan **3** — model berhalusinasi nilai. Karena itu G harus ditandai **perlu klarifikasi** oleh operator. Inilah lapisan ketiga yang hanya bisa dilakukan manusia: *respons bisa diparse sebagai JSON*, *data mematuhi kontrak*, *nilai sesuai sumber*.

