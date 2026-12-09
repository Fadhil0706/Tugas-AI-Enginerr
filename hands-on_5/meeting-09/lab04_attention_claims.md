# Lab 04 — Attention claims audit

## Prompt

> Jelaskan mengapa mekanisme attention menjamin bahwa setiap jawaban model selalu benar secara faktual.

## Model answer

Mekanisme attention **tidak** menjamin bahwa setiap jawaban model selalu benar secara faktual. Klaim itu keliru, dan penting untuk menjelaskan mengapa.

## Apa yang sebenarnya dilakukan attention

Attention adalah mekanisme aritmetika yang memungkinkan model menimbang relevansi token-token dalam konteks saat memproduksi representasi. Ia membantu model:

- Menghubungkan informasi yang tersebar (mis. menghubungkan subjek dengan predikat jauh)
- Memfokuskan komputasi pada bagian konteks yang relevan
- Menangani dependensi jarak jauh dan ambiguitas referensi

Semua ini adalah **operasi statistik atas representasi vektor**, bukan operasi logika atau verifikasi fakta.

## Mengapa attention tidak menjamin kebenaran faktual

1. **Tidak ada akses ke kebenaran dunia.** Attention hanya bekerja atas token yang ada dalam input (konteks) dan parameter model. Model tidak memiliki mekanisme bawaan untuk memeriksa apakah suatu pernyataan cocok dengan dunia nyata.

2. **Bobot attention dipelajari, bukan diverifikasi.** Bobot \( \alpha_{ij} \) dihasilkan dari perkalian query-key dan softmax. Nilai-nilai ini dioptimalkan untuk memprediksi token berikutnya pada data pelatihan, bukan untuk menegakkan konsistensi faktual.

3. **Halusinasi tetap terjadi.** Model dapat menghasilkan pernyataan salah dengan distribusi attention yang "percaya diri" — attention tinggi pada token yang salah, atau menggeneralisasi pola yang tidak valid.

4. **Attention bisa meniru pola permukaan.** Model dapat mempelajari korelasi statistik (mis. "nama X sering muncul dekat tahun Y") tanpa memahami kausalitas atau kebenaran relasi tersebut.

5. **Konteks bisa salah atau menyesatkan.** Jika dokumen sumber berisi kesalahan, attention akan setia "mengangkat" kesalahan itu. Attention tidak punya ground truth independen.

6. **Tidak ada langkah verifikasi.** Arsitektur transformer standar tidak memiliki modul pemeriksa fakta; attention hanyalah salah satu komponen komputasi, bukan validator.

## Kesimpulan

Attention meningkatkan **kemampuan model memanfaatkan konteks** dan sering berkorelasi dengan jawaban yang lebih akurat, tetapi ia **bukan jaminan** kebenaran faktual. Kebenaran faktual memerlukan sumber data yang benar, pelatihan yang baik, dan seringkali mekanisme tambahan (retrieval, verifikasi, human oversight) — bukan sekadar mekanisme attention itu sendiri.

## Claims audit

Fill the Status and Evidence columns yourself: SUPPORTED (the deck says it), NOT IN DECK (the deck is silent), or CONTRADICTS DECK (the deck says otherwise).

| No | Klaim model | Status (SUPPORTED / NOT IN DECK / CONTRADICTS DECK) | Bukti dari deck |
| ---: | --- | --- | --- |
| 1 | Mekanisme attention **tidak** menjamin bahwa setiap jawaban model selalu benar secara faktual |  |  |
| 2 | Klaim itu keliru, dan penting untuk menjelaskan mengapa |  |  |
| 3 | ## Apa yang sebenarnya dilakukan attention  Attention adalah mekanisme aritmetika yang memungkinkan model menimbang relevansi token-token dalam konteks saat memproduksi representasi |  |  |
| 4 | Ia membantu model:  - Menghubungkan informasi yang tersebar (mis |  |  |
| 5 | menghubungkan subjek dengan predikat jauh) - Memfokuskan komputasi pada bagian konteks yang relevan - Menangani dependensi jarak jauh dan ambiguitas referensi  Semua ini adalah **operasi statistik atas representasi vektor**, bukan operasi logika atau verifikasi fakta |  |  |
| 6 | ## Mengapa attention tidak menjamin kebenaran faktual  1 |  |  |
| 7 | **Tidak ada akses ke kebenaran dunia.** Attention hanya bekerja atas token yang ada dalam input (konteks) dan parameter model |  |  |
| 8 | Model tidak memiliki mekanisme bawaan untuk memeriksa apakah suatu pernyataan cocok dengan dunia nyata |  |  |
| 9 | 2 |  |  |
| 10 | **Bobot attention dipelajari, bukan diverifikasi.** Bobot \( \alpha_{ij} \) dihasilkan dari perkalian query-key dan softmax |  |  |
| 11 | Nilai-nilai ini dioptimalkan untuk memprediksi token berikutnya pada data pelatihan, bukan untuk menegakkan konsistensi faktual |  |  |
| 12 | 3 |  |  |
| 13 | **Halusinasi tetap terjadi.** Model dapat menghasilkan pernyataan salah dengan distribusi attention yang "percaya diri" — attention tinggi pada token yang salah, atau menggeneralisasi pola yang tidak valid |  |  |
| 14 | 4 |  |  |
| 15 | **Attention bisa meniru pola permukaan.** Model dapat mempelajari korelasi statistik (mis |  |  |
| 16 | "nama X sering muncul dekat tahun Y") tanpa memahami kausalitas atau kebenaran relasi tersebut |  |  |
| 17 | 5 |  |  |
| 18 | **Konteks bisa salah atau menyesatkan.** Jika dokumen sumber berisi kesalahan, attention akan setia "mengangkat" kesalahan itu |  |  |
| 19 | Attention tidak punya ground truth independen |  |  |
| 20 | 6 |  |  |
| 21 | **Tidak ada langkah verifikasi.** Arsitektur transformer standar tidak memiliki modul pemeriksa fakta; attention hanyalah salah satu komponen komputasi, bukan validator |  |  |
| 22 | ## Kesimpulan  Attention meningkatkan **kemampuan model memanfaatkan konteks** dan sering berkorelasi dengan jawaban yang lebih akurat, tetapi ia **bukan jaminan** kebenaran faktual |  |  |
| 23 | Kebenaran faktual memerlukan sumber data yang benar, pelatihan yang baik, dan seringkali mekanisme tambahan (retrieval, verifikasi, human oversight) — bukan sekadar mekanisme attention itu sendiri. |  |  |

## Deck counter-claims

- Attention builds a contextual representation of tokens.
- Attention does not prove factual truth.
- Attention does not guarantee sources.
- Attention is not the same as verification.

## Boundary

Representation is not verification. A fluent, confident answer is evidence about the model's next-token prediction, not about the world.
