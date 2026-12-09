# Laporan Hands-on 8 — Chatbot CLI Multi-Turn dengan Ollama Cloud

* **Nama:** Muhammad Fadhil
* **Mata Kuliah / Modul:** Applied AI Engineering — Meeting 14 (Hands-on 8)
* **Use Case:** Asisten IT Helpdesk Kampus (*Nuri*) untuk pencatatan, ralat, dan ringkasan tiket gangguan fasilitas/jaringan.

---

## 1. Perintah Eksekusi & Konfigurasi Environment

Program membaca kredensial dan nama model dari variabel *environment* tanpa menyimpannya di dalam kode sumber:

```bash
export OLLAMA_API_KEY="<API_KEY_ANDA>"
export OLLAMA_MODEL="gpt-oss:120b-cloud"   # Sesuaikan dengan model Ollama Cloud yang tersedia di kelas
python chatbot_handson_8.py