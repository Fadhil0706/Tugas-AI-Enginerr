# Lab 05 — Inference, not training

Model: deepseek-v4.1-flash

## Transcript

### Call 1 — messages sent

```json
{"role": "user", "content": "Nama saya Luqman. Balas dengan OK."}
```

Answer:

> OK

### Call 2 — new message list, nothing resent

```json
{"role": "user", "content": "Siapa nama saya? Jawab singkat."}
```

Answer:

> Maaf, saya tidak tahu nama Anda karena kita belum pernah berkenalan. 😊

### Call 3 — call 1's conversation plus the question

Messages sent: 3 (user, assistant, user). Answer:

> Luqman.

## Interpretation
## Interpretation

1. Bobot model tetap sama pada ketiga panggilan. Setiap panggilan menjalankan inference, sehingga model memakai bobot yang sudah ada untuk menghasilkan jawaban.
2. Yang berubah adalah daftar pesan yang dikirim. Panggilan pertama memberi tahu nama saya, panggilan kedua menanyakan nama dengan daftar pesan baru, dan panggilan ketiga menyertakan kembali percakapan pertama.
3. Pada panggilan kedua, nama saya tidak ada di konteks yang diterima model. Pada panggilan ketiga, model bisa menyebut nama saya karena informasi itu ada di riwayat yang dikirim ulang.