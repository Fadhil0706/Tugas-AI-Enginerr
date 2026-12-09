#!/usr/bin/env python3
"""
Chatbot CLI multi-turn untuk Ollama Cloud.
Hands-on 8 - Applied AI Engineering Meeting 14.

Konfigurasi environment:
    export OLLAMA_API_KEY="..."
    export OLLAMA_MODEL="gpt-oss:120b"   # model yang mendukung options

Jalankan:
    python handson_8.py
"""
#!/usr/bin/env python3
"""
Chatbot CLI multi-turn untuk Ollama Cloud.
...
"""

import os
from dotenv import load_dotenv

load_dotenv()

import os
import sys
import json
import time
import random
import requests
from typing import Optional, Dict, Any, List, Tuple

# ---------------------------------------------------------------------------
# Konfigurasi
# ---------------------------------------------------------------------------
API_URL = "https://ollama.com/api/chat"
TIMEOUT = (5, 60)                 # (connect, read) detik
MAX_ATTEMPTS = 2                  # total percobaan per pesan user
MAX_RETRY_WAIT = 30               # batas tunggu saat menghormati Retry-After
MAX_TURN_PAIRS = 2                # simpan 2 pasangan turn sukses terakhir

SYSTEM_PROMPT = (
    "Anda adalah asisten helpdesk IT fiktif bernama 'TiketBot'. "
    "Gunakan bahasa Indonesia yang ringkas (maksimal 3 kalimat). "
    "Hanya jawab berdasarkan data tiket yang diberikan pengguna. "
    "Jika informasi tidak ada, katakan dengan jujur bahwa data tidak tersedia."
)

INFERENCE_OPTIONS = {
    "temperature": 0.3,
    "top_p": 0.9,
    "num_predict": 256,
}


# ---------------------------------------------------------------------------
# Util
# ---------------------------------------------------------------------------
def sleep_with_jitter(base: float = 1.0) -> None:
    """Jeda sekitar 1 detik dengan jitter kecil."""
    time.sleep(base + random.uniform(0, 0.25))


def build_payload(messages: List[Dict[str, str]], options: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "model": os.environ.get("OLLAMA_MODEL"),
        "messages": messages,
        "stream": False,
        "options": options,
    }


def send_chat(
    messages: List[Dict[str, str]],
    options: Dict[str, Any],
    *,
    session: Optional[requests.Session] = None,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Kirim request ke Ollama Cloud dengan retry terbatas.

    Return: (parsed_json, error_message)
      - parsed_json tidak None => sukses
      - error_message tidak None => gagal total (setelah retry)
    """
    api_key = os.environ.get("OLLAMA_API_KEY")
    if not api_key:
        return None, "OLLAMA_API_KEY tidak diset. Periksa environment."

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = build_payload(messages, options)

    http = session or requests
    last_err: Optional[str] = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = http.post(API_URL, headers=headers, json=payload, timeout=TIMEOUT)
        except requests.exceptions.Timeout:
            last_err = f"Timeout pada percobaan {attempt}."
            if attempt < MAX_ATTEMPTS:
                sleep_with_jitter()
                continue
            return None, last_err
        except requests.exceptions.RequestException as e:
            last_err = f"Gangguan koneksi: {type(e).__name__}."
            if attempt < MAX_ATTEMPTS:
                sleep_with_jitter()
                continue
            return None, last_err

        status = resp.status_code

        # --- Retry-able status ---
        if status == 429 or 500 <= status < 600:
            last_err = f"HTTP {status} pada percobaan {attempt}."
            if attempt < MAX_ATTEMPTS:
                wait = 1.0
                retry_after = resp.headers.get("Retry-After")
                if retry_after:
                    try:
                        wait = float(retry_after)
                    except ValueError:
                        wait = 1.0
                if wait > MAX_RETRY_WAIT:
                    return None, (
                        f"Rate limit (HTTP {status}) meminta tunggu {wait:.0f}s, "
                        f"melebihi batas {MAX_RETRY_WAIT}s. Coba lagi nanti."
                    )
                time.sleep(wait + random.uniform(0, 0.2))
                continue
            return None, last_err

        # --- Non-retry-able status ---
        if status == 401:
            return None, (
                "HTTP 401 Unauthorized. Periksa OLLAMA_API_KEY dan izin akun. "
                "Key tidak ditampilkan demi keamanan."
            )
        if status in (400, 403, 404):
            return None, f"HTTP {status}. Permintaan ditolak; periksa model/payload."
        if status >= 400:
            return None, f"HTTP {status} tidak terduga."

        # --- Sukses status, validasi JSON & konten ---
        try:
            data = resp.json()
        except ValueError:
            return None, "Respons sukses tetapi JSON tidak valid."

        content = (data.get("message") or {}).get("content")
        if not isinstance(content, str) or not content.strip():
            return None, "Respons sukses tetapi message.content kosong/tidak ada."

        return data, None

    return None, last_err or "Gagal tanpa keterangan."


# ---------------------------------------------------------------------------
# Riwayat
# ---------------------------------------------------------------------------
def trim_history(history: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """Simpan hanya MAX_TURN_PAIRS pasangan (user, assistant) terakhir."""
    if len(history) <= MAX_TURN_PAIRS * 2:
        return history
    return history[-(MAX_TURN_PAIRS * 2):]


def build_messages(history: List[Dict[str, str]], user_text: str) -> List[Dict[str, str]]:
    return [{"role": "system", "content": SYSTEM_PROMPT}] + history + [
        {"role": "user", "content": user_text}
    ]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main() -> int:
    missing = [k for k in ("OLLAMA_API_KEY", "OLLAMA_MODEL") if not os.environ.get(k)]
    if missing:
        print(f"[config] Environment belum diset: {', '.join(missing)}", file=sys.stderr)
        return 1

    print("TiketBot (helpdesk fiktif). Ketik /exit untuk keluar.\n")
    history: List[Dict[str, str]] = []

    while True:
        try:
            user_text = input("Anda > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nSelesai.")
            break

        if not user_text:
            continue
        if user_text.lower() == "/exit":
            print("Selesai.")
            break
        messages = build_messages(history, user_text)
        print("[DEBUG payload]", json.dumps(messages, ensure_ascii=False, indent=2))
        data, err = send_chat(messages, INFERENCE_OPTIONS)

        if err:
            print(f"[error] {err}")
            # Riwayat TIDAK diubah -> input berikutnya diterima
            continue

        reply = data["message"]["content"].strip()
        print(f"Bot  > {reply}\n")

        # simpan sebagai pasangan sukses, lalu pangkas
        history.append({"role": "user", "content": user_text})
        history.append({"role": "assistant", "content": reply})
        history = trim_history(history)

    return 0


if __name__ == "__main__":
    sys.exit(main())