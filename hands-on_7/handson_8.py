import os
import random
import time
import requests

API_URL = "https://ollama.com/api/chat"
SYSTEM_PROMPT = (
    "Kamu adalah asisten IT Helpdesk kampus bernama Nuri. "
    "Jawab selalu dalam bahasa Indonesia secara sopan, ringkas (maksimal 2 kalimat), "
    "dan hanya gunakan fakta yang diberikan pengguna tanpa mengarang informasi."
)

# Konfigurasi Lab 2 & Lab 3
MAX_HISTORY_TURNS = 2  # Menyimpan 2 pasangan (user + assistant) terakhir
MAX_ATTEMPTS = 2       # Maksimal 2 percobaan per pesan pengguna
MAX_RETRY_WAIT = 10.0  # Batas tunggu maksimal untuk Retry-After (detik)
REQUEST_TIMEOUT = (5, 60)  # (connect timeout, read timeout)

DEFAULT_OPTIONS = {
    "temperature": 0.3,
    "top_p": 0.9,
    "num_predict": 256,
}


def build_messages(system_prompt: str, history: list[dict], new_user_msg: str) -> list[dict]:
    """Menyusun urutan role: system -> riwayat (maks 2 pasang) -> user baru."""
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(history)
    messages.append({"role": "user", "content": new_user_msg})
    return messages


def parse_retry_after(header_value: str | None) -> float | None:
    """Membaca nilai detik dari header Retry-After jika berupa angka valid."""
    if not header_value:
        return None
    try:
        delay = float(header_value.strip())
        return delay if delay >= 0 else None
    except ValueError:
        return None


def send_chat_request(
    api_key: str,
    model: str,
    messages: list[dict],
    options: dict | None = None,
    sleep_fn=time.sleep,
) -> tuple[bool, dict | str, int]:
    """
    Mengirim request ke Ollama Cloud dengan maksimal 2 percobaan.
    Mengembalikan: (sukses, data_json_atau_pesan_error, jumlah_percobaan)
    """
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": options or DEFAULT_OPTIONS.copy(),
    }

    attempts = 0
    while attempts < MAX_ATTEMPTS:
        attempts += 1
        try:
            resp = requests.post(
                API_URL,
                headers=headers,
                json=payload,
                timeout=REQUEST_TIMEOUT,
            )
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
            if attempts < MAX_ATTEMPTS:
                jitter_delay = 1.0 + random.uniform(0.05, 0.35)
                sleep_fn(jitter_delay)
                continue
            return False, f"Gagal terhubung setelah {attempts} percobaan ({type(exc).__name__}).", attempts

        status = resp.status_code

        # Error klien permanen -> jangan retry
        if status in (400, 401, 403, 404):
            if status in (401, 403):
                return False, f"HTTP {status}: Periksa kembali kredensial OLLAMA_API_KEY atau izin akses model.", attempts
            return False, f"HTTP {status}: Request ditolak oleh server.", attempts

        # Rate limit (429) -> hormati Retry-After jika masih dalam batas tunggu
        if status == 429:
            retry_after = parse_retry_after(resp.headers.get("Retry-After"))
            if retry_after is not None:
                if retry_after > MAX_RETRY_WAIT:
                    return False, f"HTTP 429: Rate limit terlalu lama ({retry_after}s > batas {MAX_RETRY_WAIT}s).", attempts
                wait_time = retry_after
            else:
                wait_time = 1.0 + random.uniform(0.05, 0.35)

            if attempts < MAX_ATTEMPTS:
                sleep_fn(wait_time)
                continue
            return False, "HTTP 429: Terkena rate limit setelah percobaan ulang.", attempts

        # Server error (5xx) -> retry 1x dengan jitter
        if 500 <= status < 600:
            if attempts < MAX_ATTEMPTS:
                jitter_delay = 1.0 + random.uniform(0.05, 0.35)
                sleep_fn(jitter_delay)
                continue
            return False, f"HTTP {status}: Gangguan server setelah {attempts} percobaan.", attempts

        # Status sukses (200) -> validasi JSON dan isi message.content (jangan retry jika korup)
        if status == 200:
            try:
                data = resp.json()
            except ValueError:
                return False, "Respons HTTP 200 bukan JSON yang valid.", attempts

            message_obj = data.get("message")
            content = message_obj.get("content") if isinstance(message_obj, dict) else None
            if not isinstance(content, str) or not content.strip():
                return False, "Teks respons hilang atau kosong pada field message.content.", attempts

            return True, data, attempts

        return False, f"Status HTTP tidak terduga: {status}", attempts

    return False, "Percobaan habis.", attempts


def run_cli():
    api_key = os.getenv("OLLAMA_API_KEY", "").strip()
    model = os.getenv("OLLAMA_MODEL", "").strip()

    if not api_key or not model:
        print("Error: Pastikan OLLAMA_API_KEY dan OLLAMA_MODEL sudah diatur di environment.")
        return

    history: list[dict] = []
    turn_counter = 0

    print(f"=== Chatbot IT Helpdesk (Model: {model}) ===")
    print("Ketik pesan Anda. Gunakan /debug untuk melihat payload terakhir, atau /exit untuk keluar.\n")

    last_payload_messages = []

    while True:
        try:
            user_input = input("Anda: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nKeluar dari chatbot.")
            break

        if not user_input:
            continue
        if user_input.lower() == "/exit":
            print("Sesi selesai.")
            break
        if user_input.lower() == "/debug":
            print("\n[DEBUG - Susunan role payload terakhir]")
            for idx, msg in enumerate(last_payload_messages):
                print(f"  {idx+1}. role={msg['role']} | content={msg['content'][:70]}...")
            print(f"[Total item di history tersimpan: {len(history)} pesan / {len(history)//2} pasang]\n")
            continue

        candidate_messages = build_messages(SYSTEM_PROMPT, history, user_input)
        last_payload_messages = candidate_messages

        success, result, attempts = send_chat_request(api_key, model, candidate_messages)

        if not success:
            print(f"[Error] {result} (Percobaan: {attempts})\n")
            continue

        assistant_reply = result["message"]["content"].strip()
        turn_counter += 1

        # Simpan pasangan giliran sukses ke riwayat dan pangkas ke 2 pasangan terakhir
        history.append({"role": "user", "content": user_input})
        history.append({"role": "assistant", "content": assistant_reply})
        max_messages = MAX_HISTORY_TURNS * 2
        if len(history) > max_messages:
            history = history[-max_messages:]

        # Info metrik token opsional untuk memudahkan pencatatan Lab 2
        p_eval = result.get("prompt_eval_count", "N/A")
        eval_c = result.get("eval_count", "N/A")
        d_reason = result.get("done_reason", "N/A")

        print(f"Asisten: {assistant_reply}")
        print(f"   [Giliran #{turn_counter} | prompt_eval_count={p_eval}, eval_count={eval_c}, done_reason={d_reason}]\n")


if __name__ == "__main__":
    run_cli()