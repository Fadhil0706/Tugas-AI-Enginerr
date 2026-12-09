# Lab 01 — Tokenization of the deck's 4 inputs

Server count method: `generate`. Calibration offset removed: 1 token(s).

## Measurements

| Input | Text (escaped) | Tokens (server, corrected) | Tokens (server, raw) | Tokens (tiktoken o200k) | Words | Chars | Tokens/word |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | `Selamat pagi, apa kabar?` | 9 | 10 | n/a | 4 | 24 | 2.25 |
| B | `Good morning, how are you?` | 7 | 8 | n/a | 5 | 26 | 1.40 |
| C | `def total(a,b): return a+b` | 8 | 9 | n/a | 4 | 26 | 2.00 |
| D | `Harga: Rp125.000   ✅` | 9 | 10 | n/a | 3 | 20 | 3.00 |
| ID_TECH | `Sistem tidak dapat terhubung ke basis data karena konfigurasi jaringan berubah pada pukul 09.00 WIB.` | 29 | 30 | n/a | 15 | 100 | 1.93 |
| EN_TECH | `The system cannot connect to the database because the network configuration changed at 09:00 WIB.` | 20 | 21 | n/a | 15 | 97 | 1.33 |
| CODE | `def total_price(items):\n    total = sum(x["price"] * x["qty"] for x in items)\n    return round(total, 2)\n` | 32 | 33 | n/a | 14 | 105 | 2.29 |
| WS | `Harga: Rp125.000               ✅` | 9 | 10 | n/a | 3 | 32 | 3.00 |

### Segmentation (first 20 pieces)

tiktoken pieces — not the class model's tokenizer; server counts are authoritative for length.

- **A**: unavailable (tiktoken not installed)
- **B**: unavailable (tiktoken not installed)
- **C**: unavailable (tiktoken not installed)
- **D**: unavailable (tiktoken not installed)
- **ID_TECH**: unavailable (tiktoken not installed)
- **EN_TECH**: unavailable (tiktoken not installed)
- **CODE**: unavailable (tiktoken not installed)
- **WS**: unavailable (tiktoken not installed)

## Analysis
## Analysis

1. Input [label] memiliki rasio token per kata tertinggi, yaitu [jumlah token] ÷ [jumlah kata] = [rasio]. Rasio ini tinggi karena [jelaskan bagian teks seperti tanda baca, angka, simbol, atau kata yang bisa dipecah menjadi beberapa token].
2. [ID_TECH atau EN_TECH] lebih hemat karena menggunakan [jumlah] token, sedangkan [input lainnya] menggunakan [jumlah] token.
3. Jumlah token `tiktoken` bisa berbeda dari hasil server karena tokenizer lokal dan tokenizer model Ollama dapat memecah teks yang sama dengan cara berbeda.