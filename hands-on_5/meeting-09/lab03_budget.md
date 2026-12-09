# Lab 03 — Context budget

Deck scenario: instruction 300 + history 1200 + question 500 = 2000 input tokens against a 3000-token context window.

## Component table

| Scenario | System | History | Question | Input total | Overhead | Context limit | Available | Reserve output | Slack | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| deck | 300 | 1200 | 500 | 2000 | 0 | 3000 | 1000 | 500 | 500 | OK |
| over | 300 | 1200 | 500 | 2000 | 0 | 1800 | -200 | 500 | -700 | OVER |
| tight | 300 | 1200 | 500 | 2000 | 0 | 3000 | 1000 | 1100 | -100 | TIGHT |
| overhead | 300 | 1200 | 500 | 2000 | 150 | 3000 | 850 | 500 | 350 | OK |

> Total nyata perlu memperhitungkan formatting, overhead, dan batas model/API; sisa teoritis bukan berarti semua ruang tersedia untuk output.

## Drop order — fit_history

```python
fit_history([("INV-204", 400), ("INV-205", 450), ("INV-206", 300)], budget=900)
```

- kept: INV-205, INV-206 (750 tokens)
- dropped: INV-204 (400 tokens)

Oldest entries go first; the newest messages are the ones most likely to be needed for the current question. A single message larger than the budget is kept, and kept_tokens > budget reports the overflow instead of truncating it.

## Conversation growth — measured

| Turn | Messages sent | prompt_eval_count | prompt_eval_cached_count | eval_count |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 21 | 0 | 64 |
| 2 | 3 | 95 | 0 | 59 |
| 3 | 5 | 164 | 0 | 75 |

GROWTH: 21 -> 164. Every turn resends the whole conversation, so the input grows while the weights stay fixed. Caching the shared prefix does not reduce the conversation's logical size and is not learning.

## Ladder — measured server counts

| Target | Chars | prompt_eval_count | prompt_eval_cached_count | done_reason |
| ---: | ---: | ---: | ---: | --- |
| 1000 | 3784 | 1216 | 1086 | length |
| 2000 | 7574 | 2430 | 2300 | length |
| 4000 | 15147 | 4859 | 4730 | length |

## Analysis

1. Jumlah token input bertambah setiap giliran karena pesan sebelumnya
   dikirim ulang bersama pertanyaan baru. Riwayat itu ikut memakai ruang
   dalam context window.

2. `prompt_eval_cached_count` menunjukkan jumlah token prompt yang hasil
   pemrosesannya bisa dipakai kembali dari cache. Cache menghemat komputasi,
   sementara bobot model tetap sama, sehingga model tidak belajar dari chat itu.

3. Untuk contoh asisten gudang dengan window 3.000 token, verdict-nya `OK`.
   Total input 2.000 token dan cadangan jawaban 500 token, sehingga
   masih tersisa 500 token.
