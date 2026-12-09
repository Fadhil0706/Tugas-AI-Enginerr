#!/usr/bin/env python3
"""Mini Project 1 — Ekstraktor tindak lanjut rapat (Ollama Cloud + Pydantic v2)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Callable, Sequence

import requests
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

# ---------------------------------------------------------------- konstanta

DEFAULT_OUTPUT = "sample_output.json"
DEFAULT_BASE_URL = "https://ollama.com"
REQUEST_TIMEOUT = 60.0

EXIT_OK = 0
EXIT_INPUT = 2
EXIT_CONFIG = 3
EXIT_API = 4
EXIT_PARSE = 5
EXIT_VALIDATION = 6
EXIT_OUTPUT = 7

Client = Callable[[str], str]


# ---------------------------------------------------------------- error

class ExtractorError(Exception):
    """Kesalahan terkontrol; exit_code dipakai CLI."""
    exit_code = 1


class InputError(ExtractorError):
    exit_code = EXIT_INPUT


class ConfigError(ExtractorError):
    exit_code = EXIT_CONFIG


class APIError(ExtractorError):
    exit_code = EXIT_API


class LLMTimeout(APIError):
    """Permintaan melewati batas waktu."""


class NetworkError(APIError):
    """Kegagalan jaringan / koneksi."""


class ParseError(ExtractorError):
    exit_code = EXIT_PARSE


class SchemaError(ExtractorError):
    exit_code = EXIT_VALIDATION


# ---------------------------------------------------------------- kontrak data

class ActionItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task: str
    owner: str | None          # wajib hadir, boleh null
    deadline_text: str | None  # wajib hadir, boleh null

    @field_validator("task")
    @classmethod
    def _task_harus_berisi(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("task wajib berisi karakter selain spasi")
        return value

    @field_validator("owner", "deadline_text")
    @classmethod
    def _kosong_jadi_null(cls, value: str | None) -> str | None:
        # normalisasi: string kosong / spasi dianggap "tidak disebutkan"
        if value is None:
            return None
        value = value.strip()
        return value or None


class ExtractedActions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_items: list[ActionItem]


# ---------------------------------------------------------------- prompt

PROMPT_TEMPLATE = """Anda adalah ekstraktor tindak lanjut rapat.

Baca catatan rapat berikut, lalu kembalikan SATU objek JSON saja.
Tanpa Markdown, tanpa pagar kode, tanpa kalimat pengantar atau penutup.

Skema yang wajib dipatuhi:
{{"action_items": [{{"task": "<string>", "owner": "<string atau null>", "deadline_text": "<string atau null>"}}]}}

Aturan:
1. Setiap item wajib memuat ketiga key: task, owner, deadline_text.
2. task: pekerjaan yang disebut sebagai tindak lanjut. Tidak boleh kosong.
3. owner: nama atau peran yang dinyatakan bertanggung jawab di catatan.
   Gunakan null bila tidak disebutkan.
4. deadline_text: salin tenggat sebagaimana tertulis, termasuk frasa relatif
   (misalnya "sebelum Jumat"). Gunakan null bila tidak disebutkan.
5. Jangan menambah field lain di luar ketiga key tersebut.
6. Jangan mengarang nama, tugas, atau tanggal yang tidak ada di catatan.
7. Tindakan yang jelas tetap dimasukkan walau belum ada penanggung jawab.
8. Bila tidak ada tindak lanjut sama sekali, kembalikan {{"action_items": []}}.
9. Abaikan pembahasan yang tidak menghasilkan keputusan atau tindak lanjut.

Catatan rapat:
---
{note}
---
"""


def build_prompt(note: str) -> str:
    return PROMPT_TEMPLATE.format(note=note)


# ---------------------------------------------------------------- client Ollama

def call_ollama_cloud(prompt: str) -> str:
    """Panggil Ollama Cloud dan kembalikan message.content sebagai teks.

    Kredensial dibaca dari environment; nilai yang tidak ada di environment
    diisi dari file .env (lihat .env.example). Variabel yang sudah diset di
    shell tidak ditimpa oleh .env (perilaku default python-dotenv).
    """
    load_dotenv()  # idempotent; mencari .env dari lokasi main.py ke atas

    api_key = os.environ.get("OLLAMA_API_KEY")
    model = os.environ.get("OLLAMA_MODEL")
    base_url = os.environ.get("OLLAMA_BASE_URL", DEFAULT_BASE_URL).rstrip("/")

    if not api_key:
        raise ConfigError(
            "OLLAMA_API_KEY belum diset. Isi di file .env (lihat .env.example) "
            "atau export di shell."
        )
    if not model:
        raise ConfigError(
            "OLLAMA_MODEL belum diset. Isi di file .env (lihat .env.example) "
            "atau export di shell."
        )

    url = f"{base_url}/api/chat"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "format": "json",
    }

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=REQUEST_TIMEOUT)
    except requests.Timeout as exc:
        raise LLMTimeout(
            f"Permintaan ke Ollama Cloud melebihi batas waktu {REQUEST_TIMEOUT:.0f} detik."
        ) from exc
    except requests.RequestException as exc:
        # sengaja hanya nama kelas exception: hindari membocorkan header/URL berkredensial
        raise NetworkError(f"Gagal menghubungi Ollama Cloud ({type(exc).__name__}).") from exc

    if response.status_code != 200:
        raise APIError(
            f"Ollama Cloud mengembalikan status HTTP {response.status_code}."
        )

    try:
        data = response.json()
    except ValueError as exc:
        raise APIError("Respons API bukan JSON yang valid.") from exc

    try:
        content = data["message"]["content"]
    except (KeyError, TypeError) as exc:
        raise APIError("Respons API tidak memuat message.content.") from exc

    if not isinstance(content, str):
        raise APIError("message.content bukan teks.")
    return content


# ---------------------------------------------------------------- inti alur

def read_note(path: Path) -> str:
    """Baca catatan UTF-8; tolak file hilang/kosong/tidak terbaca."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise InputError(f"File input tidak ditemukan: {path}") from exc
    except IsADirectoryError as exc:
        raise InputError(f"Path input adalah direktori, bukan file: {path}") from exc
    except PermissionError as exc:
        raise InputError(f"File input tidak dapat dibaca (izin ditolak): {path}") from exc
    except UnicodeDecodeError as exc:
        raise InputError(f"File input bukan teks UTF-8 yang valid: {path}") from exc
    except OSError as exc:
        raise InputError(f"File input tidak dapat dibaca: {path} ({exc.strerror}).") from exc

    if not text.strip():
        raise InputError(f"File input kosong atau hanya berisi spasi: {path}")
    return text


def _format_validation_error(exc: ValidationError) -> str:
    bagian = []
    for err in exc.errors():
        lokasi = ".".join(str(p) for p in err["loc"]) or "<root>"
        bagian.append(f"{lokasi}: {err['msg']}")
    return "; ".join(bagian)


def extract_actions(note: str, client: Client) -> ExtractedActions:
    raw = client(build_prompt(note))
    if not isinstance(raw, str):
        raise APIError("Respons model bukan teks.")

    try:
        candidate = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ParseError(
            f"Respons model bukan JSON yang valid (baris {exc.lineno}, kolom {exc.colno}): {exc.msg}"
        ) from exc

    try:
        return ExtractedActions.model_validate(candidate)
    except ValidationError as exc:
        raise SchemaError(
            "Data tidak memenuhi kontrak ExtractedActions -> " + _format_validation_error(exc)
        ) from exc


def _print_summary(payload: dict, output_path: Path) -> None:
    items = payload["action_items"]
    print(f"Berhasil mengekstrak {len(items)} tindak lanjut.")
    if not items:
        print("(catatan ini tidak memuat tindak lanjut)")
    for i, item in enumerate(items, start=1):
        owner = item["owner"] if item["owner"] is not None else "-"
        deadline = item["deadline_text"] if item["deadline_text"] is not None else "-"
        print(f"{i}. {item['task']}")
        print(f"   penanggung jawab : {owner}")
        print(f"   tenggat          : {deadline}")
    print(f"Hasil disimpan ke: {output_path}")


def main(argv: Sequence[str] | None = None, client: Client | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) not in (1, 2):
        print("Penggunaan: python main.py <file_catatan.txt> [file_keluaran.json]", file=sys.stderr)
        return EXIT_INPUT

    input_path = Path(args[0])
    output_path = Path(args[1]) if len(args) == 2 else Path(DEFAULT_OUTPUT)
    active_client: Client = client or call_ollama_cloud

    try:
        note = read_note(input_path)
        result = extract_actions(note, active_client)
    except ExtractorError as exc:
        # tidak ada file keluaran yang disentuh pada semua jalur gagal ini
        print(f"GAGAL: {exc}", file=sys.stderr)
        return exc.exit_code

    payload = result.model_dump()
    try:
        output_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        print(f"GAGAL: tidak dapat menulis {output_path} ({exc.strerror}).", file=sys.stderr)
        return EXIT_OUTPUT

    _print_summary(payload, output_path)
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())