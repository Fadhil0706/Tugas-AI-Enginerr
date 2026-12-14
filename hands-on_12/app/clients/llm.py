"""Adapter LLM: satu-satunya tempat yang tahu detail Ollama Cloud.

Kontrak ke service: terima daftar `messages`, kembalikan teks jawaban asisten.
Semua kegagalan dibungkus menjadi dua exception terkontrol sehingga service
tidak perlu tahu header, URL, atau bentuk envelope provider.

Konfigurasi (environment variable, tanpa nilai bawaan untuk kredensial):
    OLLAMA_API_KEY   kunci API Ollama Cloud
    OLLAMA_MODEL     nama model, mis. gpt-oss:120b
    OLLAMA_BASE_URL  opsional, bawaan https://ollama.com
    LLM_STUB_MODE    opsional, mensimulasikan provider (lihat _stub_reply)
"""
import logging
import os

import requests

logger = logging.getLogger("app.llm")

DEFAULT_BASE_URL = "https://ollama.com"
TIMEOUT = (5, 60)  # (connect, read) dalam detik

# Penghitung panggilan adapter; dipakai untuk membuktikan 422 tidak memanggil model.
call_count = 0


class LLMUnavailableError(Exception):
    """Provider tidak dapat dijangkau, timeout, belum dikonfigurasi, atau 429/5xx."""


class LLMBadResponseError(Exception):
    """Provider menjawab, tetapi respons tidak dapat digunakan."""


def chat(messages: list[dict]) -> str:
    """Kirim messages ke model dan kembalikan teks jawaban asisten."""
    global call_count
    call_count += 1

    stub_mode = os.getenv("LLM_STUB_MODE", "").strip().lower()
    logger.info("adapter dipanggil (call #%d, mode=%s)", call_count, stub_mode or "ollama")
    try:
        if stub_mode:
            return _stub_reply(stub_mode)
        return _call_ollama(messages)
    except requests.Timeout as exc:
        logger.warning("timeout dari provider: %s", type(exc).__name__)
        raise LLMUnavailableError("timeout") from None
    except requests.ConnectionError as exc:
        logger.warning("provider tidak dapat dijangkau: %s", type(exc).__name__)
        raise LLMUnavailableError("unreachable") from None
    except requests.RequestException as exc:
        logger.warning("kegagalan HTTP lain: %s", type(exc).__name__)
        raise LLMBadResponseError("request failed") from None


def _call_ollama(messages: list[dict]) -> str:
    api_key = os.getenv("OLLAMA_API_KEY")
    model = os.getenv("OLLAMA_MODEL")
    if not api_key or not model:
        logger.error("OLLAMA_API_KEY / OLLAMA_MODEL belum di-set")
        raise LLMUnavailableError("not configured")

    base_url = os.getenv("OLLAMA_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    response = requests.post(
        f"{base_url}/api/chat",
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": model, "messages": messages, "stream": False, "format": "json"},
        timeout=TIMEOUT,
    )

    # Jangan log header/body mentah; cukup status code.
    if response.status_code == 429 or response.status_code >= 500:
        logger.warning("provider membalas status %s", response.status_code)
        raise LLMUnavailableError(f"status {response.status_code}")
    if not response.ok:
        logger.warning("provider membalas status %s", response.status_code)
        raise LLMBadResponseError(f"status {response.status_code}")

    try:
        content = response.json()["message"]["content"]
    except (ValueError, KeyError, TypeError):
        raise LLMBadResponseError("envelope tidak dikenali") from None
    if not isinstance(content, str) or not content.strip():
        raise LLMBadResponseError("konten kosong")
    return content


def _stub_reply(mode: str) -> str:
    """Simulasi provider untuk demo/verifikasi. Data cocok dengan sampel P-42."""
    if mode == "ok":
        return '{"themes":[{"name":"Baterai cepat habis","supporting_review_ids":["r102","r103"]}]}'
    if mode == "bad_id":  # ID asing -> service harus menolak (502)
        return '{"themes":[{"name":"Baterai cepat habis","supporting_review_ids":["r102","r999"]}]}'
    if mode == "malformed":  # bukan JSON -> 502
        return "Tema utama: baterai cepat habis (r102, r103)"
    if mode == "timeout":  # lewat jalur penanganan yang sama dengan timeout asli
        raise requests.Timeout("simulated timeout")
    if mode == "unreachable":
        raise requests.ConnectionError("simulated connection failure")
    raise LLMUnavailableError(f"LLM_STUB_MODE tidak dikenal: {mode}")
