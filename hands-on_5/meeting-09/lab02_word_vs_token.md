# Lab 02 — Why word-based estimates fail

Prediction A: `tokens ≈ words / 1.33` (1.33 words per token).
Prediction B: `tokens ≈ chars / 4`.
Error % = `(predicted - measured) / measured * 100`; positive means the estimate over-counted.

| Input | Words | Predicted (words x 1.33) | Predicted (chars / 4) | Measured (server, corrected) | Error % (words) | Error % (chars) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 4 | 3.01 | 6.00 | 9 | -66.6 | -33.3 |
| B | 5 | 3.76 | 6.50 | 7 | -46.3 | -7.1 |
| C | 4 | 3.01 | 6.50 | 8 | -62.4 | -18.8 |
| D | 3 | 2.26 | 5.00 | 9 | -74.9 | -44.4 |
| ID_TECH | 15 | 11.28 | 25.00 | 29 | -61.1 | -13.8 |
| EN_TECH | 15 | 11.28 | 24.25 | 20 | -43.6 | 21.2 |
| CODE | 14 | 10.53 | 26.25 | 32 | -67.1 | -18.0 |
| WS | 3 | 2.26 | 8.00 | 9 | -74.9 | -11.1 |

## Analysis
1. Estimasi mana yang paling meleset? Bandingkan kedua estimasi (kata ÷ 1,33 dan karakter ÷ 4) dengan jumlah token server di setiap baris. Cari selisih terbesar, lalu tulis:
   Estimasi yang paling meleset adalah [rumus] pada input [label]. Estimasinya [X] token, sedangkan hasil server [Y] token, sehingga estimasinya terlalu tinggi/rendah sebesar [selisih] token.
   
   Misalnya, jika estimasinya 5 dan hasil server 8, berarti estimasinya terlalu rendah 3 token. Input dan angka pastinya mengikuti tabel hasil labmu.
2. Kenapa jumlah kata saja tidak cukup?
   Jumlah kata saja kurang akurat karena tokenizer bisa memecah satu kata menjadi beberapa token, dan tanda baca, spasi, serta simbol juga bisa memengaruhi jumlah token.