# Applied AI Engineering | Meeting 19

## Hands-on 13 — Reliability dan kontrol biaya untuk Review Insights

**Format:** Tugas individu. Gunakan proyek dan data ulasan fiktif milikmu sendiri.  
**Durasi:** 120 menit  
**Rujukan:** [Bootcamp 19 Applied AI Engineering](Bootcamp%2019%20Applied%20AI%20Engineering.pdf), slide 4–15 dan 17–23.

Lanjutkan endpoint **`POST /api/v1/review-insights`** dari [Hands-on 12](hands-on_12.md). Pertahankan skema respons sukses dan validasi ID bukti. Tambahkan kebijakan timeout, retry, fallback, dan pencatatan penggunaan pada alur yang sudah ada. Bukti lab dihasilkan dengan simulasi lokal sehingga setiap skenario dapat diulang.

## 1. Tetapkan kebijakan reliability (20 menit)

Tulis rancangan singkat yang mencakup lima keputusan berikut. Gunakan sebagai acuan saat mengubah proyek.

| Aspek | Keputusan yang harus dicatat |
|---|---|
| Timeout | Pakai batas koneksi 3 detik dan baca 20 detik per percobaan, atau beri alasan untuk nilai lain. Pilih anggaran waktu tunggu yang menghentikan penjadwalan percobaan berikutnya. Batas koneksi dan baca berlaku per percobaan. Jelaskan apakah kebijakanmu juga membatasi total waktu secara ketat atau hanya menghentikan retry. |
| Retry | Maksimal tiga percobaan provider, termasuk panggilan pertama. Sebutkan error yang bisa dicoba ulang dan kondisi berhenti. |
| Fallback | Jika provider tetap tidak tersedia, kembalikan pesan bahwa analisis belum tersedia dan sertakan `request_id`. Jelaskan bagaimana pengguna tetap bisa membaca ulasan asli dari sumber yang sudah tersedia. |
| Fair usage | Rancang batas per pengguna, misalnya token bucket dengan kapasitas 5 dan isi ulang 1 token per 10 detik. Jelaskan kunci bucket, respons 429 saat jatah lokal habis, dan perbedaannya dengan batas request bersamaan serta kuota provider. |
| Penggunaan dan biaya | Tentukan field log, cara menangani penggunaan token yang tidak diketahui, dan satu tindakan ketika anggaran biaya mendekati batas. |

## 2. Terapkan retry dan verifikasi jalur gagal (40 menit)

Tambahkan kontrol di adapter Ollama Cloud dari Hands-on 12. Jalankan ulang panggilan hanya untuk 429 provider, 5xx sementara, timeout, atau gangguan koneksi sementara. Gunakan backoff sekitar 1 detik lalu 2 detik dengan jitter kecil. Jika provider mengirim `Retry-After` yang valid, hormati jedanya. Jika jeda melebihi sisa anggaran, hentikan sebelum menunggu atau memulai percobaan berikutnya. Untuk latihan lokal, uji nilai `Retry-After` dalam detik. Timeout dapat terjadi setelah provider mulai memproses permintaan, jadi catat ketidakpastian pemakaian pada percobaan itu.

Gunakan stub atau mock pada panggilan ke provider dan pada fungsi tunggu. Pertahankan route dan validasi service yang sama dengan jalur normal. Catat jumlah panggilan, jeda yang direncanakan, status HTTP lokal, dan apakah ada tema yang dikembalikan.

| Skenario simulasi | Hasil yang diharapkan |
|---|---|
| Provider 429 dengan `Retry-After: 3`, lalu 200 valid | Dua panggilan dan jeda yang menghormati tiga detik jika anggaran mencukupi. Endpoint mengembalikan 200 setelah tema dan ID bukti divalidasi. |
| Provider 503 tiga kali | Tiga panggilan lalu endpoint mengembalikan 503 dengan pesan fallback. Body tidak memuat tema buatan. |
| Provider 401 | Satu panggilan. Endpoint mengembalikan error integrasi 502 dengan pesan aman. |
| Provider 200 dengan kandidat tema yang mengutip ID asing | Satu panggilan. Service menolak kandidat dan endpoint mengembalikan 502. |
| Request lokal invalid | Endpoint mengembalikan 422 dengan nol panggilan provider. |
| Jatah lokal habis | Simulasikan keputusan limiter di pintu masuk. Endpoint mengembalikan 429 dengan nol panggilan provider. Gunakan 503 bila retry untuk 429 provider habis. |

Tambahkan satu percobaan untuk membuktikan bahwa `Retry-After` yang melebihi anggaran tidak memicu panggilan kedua. Untuk fair usage, cukup buktikan jalur penolakan lokal melalui stub. Kebijakan satu halaman tetap harus menjelaskan cara bucket per pengguna bekerja.

## 3. Verifikasi telemetry (25 menit)

Gunakan satu `request_id` yang sama pada route, service, dan adapter. Buat satu event JSON ringkas per operasi, ditambah log per percobaan provider. Event operasi memuat `request_id`, `operation`, `model_id`, `status`, `latency_ms`, `attempts`, `retry_count`, `input_tokens`, `output_tokens`, dan `estimated_cost_usd`. Jelaskan bahwa `status` pada event operasi adalah hasil akhir endpoint, sedangkan status pada log percobaan berasal dari provider jika tersedia.

Ambil angka token dari metadata respons adapter. Untuk Ollama Cloud, gunakan `prompt_eval_count` dan `eval_count` bila tersedia. Gunakan `null` untuk total yang tidak diketahui. Jika hanya percobaan terakhir yang melaporkan token, tampilkan angka yang diketahui sebagai penggunaan parsial dan beri label yang jelas. Simpan cuplikan event untuk skenario 429 → 200, 503 tiga kali, dan 401. Jelaskan apakah latency mencakup jeda yang nyata atau yang disimulasikan. Keluarkan API key, header autentikasi, prompt lengkap, dan teks ulasan dari log.

## 4. Hitung dampak retry terhadap biaya (20 menit)

Gunakan tarif **fiktif** dari slide latihan, yaitu USD 0,50 per satu juta token input dan USD 2,00 per satu juta token output. Untuk satu panggilan dengan 1.500 token input dan 500 token output, hitung biaya input, biaya output, dan totalnya.

Bandingkan dua skenario bulanan, **10.000 panggilan** dan **10.000 panggilan ditambah 20% panggilan retry**. Untuk perbandingan ini, asumsikan semua panggilan menghabiskan token yang sama. Jelaskan mengapa biaya pada log aktual bisa berbeda ketika metadata percobaan gagal tidak tersedia. Pilih satu indikator yang akan kamu pantau, misalnya retry rate atau p95 latency, serta tindakan jika indikator melewati ambang usulanmu.

## 5. Pengumpulan individu (15 menit)

Kumpulkan folder **`hands-on_13_NamaPeserta/`** yang berisi:

- **Source code proyek** dengan adapter yang diperbarui, simulasi kasus, dan perintah untuk menjalankan ulang di README.
- **`reliability_policy.md`** satu halaman berisi lima keputusan pada langkah pertama, pemetaan status, dan batas waktu serta retry.
- **`hands-on_13_report.md`** berisi hasil simulasi dan status HTTP lokal, cuplikan telemetry yang sudah disamarkan, dan perhitungan biaya dengan asumsi yang dinyatakan.

Sebelum dikumpulkan, pastikan bukti menunjukkan bahwa retry berhenti pada batasnya, penolakan input invalid dan limit lokal terjadi sebelum panggilan provider, serta fallback memiliki status yang jelas.
