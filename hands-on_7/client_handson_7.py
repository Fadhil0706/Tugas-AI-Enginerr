"""Meeting 13 — Hands-on 7 | Muhammad Fadhil

Instalasi (PowerShell): python -m pip install requests ollama
Simulasi lengkap: python client_handson_7.py
Cloud (4 panggilan, berikut uji lokal): python client_handson_7.py --live
Untuk mode Cloud, isi $env:OLLAMA_API_KEY dan $env:OLLAMA_MODEL
dengan nilai kelas sebelum menjalankan. Output terminal adalah laporan Markdown.
"""

import argparse
import json
import os
import re
from dataclasses import dataclass
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import requests
from ollama import Client, ResponseError
from pydantic import ValidationError

HOST = "https://ollama.com"
ENDPOINT = HOST + "/api/chat"
TIMEOUT = 180
INVALID_MODEL = "invalid-model-hands-on-7"
MESSAGES = [{
    "role": "user",
    "content": "Ringkas tiket ini dalam satu kalimat: Lampu di ruang B-204 mati sejak pagi.",
}]
SUMMARY = "Lampu ruang B-204 mati sejak pagi."


@dataclass
class Result:
    status: int | None = None
    content: str | None = None
    error: str | None = None
    prompt_tokens: int | None = None
    output_tokens: int | None = None


def provider_error(status, detail, key):
    detail = " ".join(str(detail).replace(key, "[DISAMARKAN]").split())[:240]
    message = f"Provider menolak request: {detail or 'tanpa detail'}"
    if status == 429:
        message += ". Periksa rate limit atau kuota."
    return Result(status=status, error=message)


def validate(content, status=None, prompt_tokens=None, output_tokens=None):
    if not isinstance(content, str) or not content.strip():
        return Result(status=status, error="Respons tidak berisi teks yang dapat ditampilkan.")
    return Result(status, content.strip(), None, prompt_tokens, output_tokens)


def chat_via_http(model, messages, key):
    try:
        response = requests.post(
            ENDPOINT,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={"model": model, "messages": messages, "stream": False},
            timeout=TIMEOUT,
        )
    except requests.Timeout:
        return Result(error="Timeout sebelum menerima respons HTTP.")
    except requests.RequestException:
        return Result(error="Masalah jaringan sebelum menerima respons HTTP.")

    status = response.status_code
    if not 200 <= status < 300:
        try:
            data = response.json()
        except ValueError:
            data = None
        detail = data.get("error", response.reason) if isinstance(data, dict) else response.reason
        return provider_error(status, detail, key)

    try:
        data = response.json()
    except ValueError:
        return Result(status=status, error="Gagal decoding JSON dari body HTTP.")
    if not isinstance(data, dict):
        return validate(None, status)
    message = data.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    return validate(content, status, data.get("prompt_eval_count"), data.get("eval_count"))


def chat_via_sdk(model, messages, key):
    client = Client(host=HOST, headers={"Authorization": f"Bearer {key}"}, timeout=TIMEOUT)
    try:
        response = client.chat(model=model, messages=messages, stream=False)
    except ResponseError as error:
        return provider_error(error.status_code, error.error, key)
    except httpx.TimeoutException:
        return Result(error="Timeout sebelum menerima respons HTTP.")
    except (ConnectionError, httpx.RequestError):
        return Result(error="Masalah jaringan sebelum menerima respons HTTP.")
    except ValidationError:
        return Result(error="Respons SDK tidak sesuai skema chat.")
    except ValueError:
        return Result(error="Gagal decoding JSON dari respons SDK.")
    finally:
        client.close()

    return validate(
        getattr(response.message, "content", None),
        prompt_tokens=getattr(response, "prompt_eval_count", None),
        output_tokens=getattr(response, "eval_count", None),
    )


def http_fixture(status, data, reason="OK"):
    response = requests.Response()
    response.status_code = status
    response.reason = reason
    response.encoding = "utf-8"
    response._content = (data if isinstance(data, str) else json.dumps(data)).encode()
    return response


def simulate(chat, model, fixture):
    target = "requests.post" if chat is chat_via_http else "ollama.Client.chat"
    behavior = {"side_effect": fixture} if isinstance(fixture, Exception) else {"return_value": fixture}
    with patch(target, **behavior) as mocked:
        result = chat(model, MESSAGES, "kunci-fiktif")
    mocked.assert_called_once()
    return result


def facts(content):
    if content is None:
        return "—"
    content = content.lower()
    patterns = {
        "lokasi": r"\bb[- ]?204\b",
        "masalah": r"\blampu\b.*\b(mati|padam|tidak menyala|tidak berfungsi)\b",
        "waktu": r"\b(sejak|dari|mulai)\s+(tadi\s+)?pagi\b",
    }
    return ", ".join(
        f"{label} {'✓' if re.search(pattern, content) else 'perlu diperiksa'}"
        for label, pattern in patterns.items()
    )


def describe(result):
    parts = []
    if result.status is not None:
        parts.append(f"HTTP {result.status}")
    elif result.content:
        parts.append("Panggilan SDK berhasil")
    else:
        parts.append("Tanpa status HTTP")
    parts.append(result.error or result.content)
    if result.content:
        prompt = result.prompt_tokens if result.prompt_tokens is not None else "—"
        output = result.output_tokens if result.output_tokens is not None else "—"
        parts.append(f"Token prompt/output = {prompt}/{output}")
    return " · ".join(parts).replace("|", "&#124;").replace("\n", " ")


def local_tests():
    http_ok = http_fixture(200, {"message": {"content": SUMMARY}})
    sdk_ok = SimpleNamespace(message=SimpleNamespace(content=SUMMARY))
    cases = [
        ("HTTP", "Ringkasan valid", http_ok, 200, SUMMARY, None),
        ("SDK", "Ringkasan valid", sdk_ok, None, SUMMARY, None),
        ("HTTP", "Body HTML", http_fixture(200, "<html>OK</html>"), 200, None, "decoding JSON"),
        ("HTTP", "Content tidak ada", http_fixture(200, {"message": {}}), 200, None, "tidak berisi teks"),
        ("SDK", "Content kosong", SimpleNamespace(message=SimpleNamespace(content="")), None, None, "tidak berisi teks"),
        ("HTTP", "Rate limit", http_fixture(429, {"error": "too many requests"}), 429, None, "rate limit atau kuota"),
        ("SDK", "Rate limit", ResponseError("too many requests", 429), 429, None, "rate limit atau kuota"),
        ("HTTP", "Timeout sebelum respons", requests.Timeout(), None, None, "Timeout"),
    ]
    print("\n## Lab 4 — Uji lokal (semua baris simulasi)\n")
    print("| Jalur | Kasus | Hasil aktual | Hasil uji |\n|---|---|---|---|")
    passed = 0
    for route, name, fixture, status, content, error in cases:
        chat = chat_via_http if route == "HTTP" else chat_via_sdk
        result = simulate(chat, "model-fiktif", fixture)
        error_matches = result.error is None if error is None else error in (result.error or "")
        ok = result.status == status and result.content == content and error_matches
        passed += ok
        print(f"| {route} | {name} | {describe(result)} | {'LULUS' if ok else 'GAGAL'} |")
    print(f"\n{passed}/{len(cases)} kasus lulus.")
    return passed == len(cases)


def main():
    parser = argparse.ArgumentParser(description="Jalankan semua lab dan cetak laporan Markdown.")
    parser.add_argument("--live", action="store_true", help="Pakai Ollama Cloud untuk Lab 1–3.")
    parser.add_argument("--lab", choices=("1", "2", "3", "4"), help="Jalankan satu lab saja.")
    args = parser.parse_args()
    if args.lab == "4":
        return 0 if local_tests() else 1
    mode = "Cloud aktual" if args.live else "SIMULASI"
    model = os.getenv("OLLAMA_MODEL", "").strip() if args.live else "model-fiktif"
    key = os.getenv("OLLAMA_API_KEY", "").strip() if args.live else ""
    if args.live and (not key or not model or model == INVALID_MODEL):
        parser.error("Isi OLLAMA_API_KEY dan OLLAMA_MODEL dengan nilai kelas yang valid.")

    print("# Hands-on 7 — Muhammad Fadhil\n")
    print(f"Lab 1–3: **{mode}**. Lab 4: **SIMULASI**.\n")
    print(f"- Provider Ollama Cloud, model `{model}`.", flush=True)
    print(f"- HTTP `POST {ENDPOINT}`, timeout {TIMEOUT} detik.")
    print("- Header `Authorization: Bearer [DISAMARKAN]` dan `Content-Type: application/json`.")
    print("- Body memuat `model`, `messages` (satu pesan user), dan `stream: false`.")
    print("- Kedua jalur memakai opsi bawaan model. Field `think` tidak dikirim.")
    print(f"- Pesan user: {MESSAGES[0]['content']}")

    print("\n## Lab 1–3 — Perbandingan jalur\n")
    print("| Jalur | Mode | Hasil tiket | Pemeriksaan fakta | Uji model salah |")
    print("|---|---|---|---|---|")
    invalid_results = []
    for lab, route, chat in (
        ("1", "HTTP", chat_via_http),
        ("2", "SDK", chat_via_sdk),
    ):
        good = bad = None
        if args.lab in (None, lab):
            if args.live:
                good = chat(model, MESSAGES, key)
            else:
                fixture = (
                    http_fixture(200, {
                        "message": {"content": SUMMARY},
                        "prompt_eval_count": 32,
                        "eval_count": 12,
                    })
                    if route == "HTTP"
                    else SimpleNamespace(
                        message=SimpleNamespace(content=SUMMARY),
                        prompt_eval_count=32,
                        eval_count=12,
                    )
                )
                good = simulate(chat, model, fixture)
        if args.lab in (None, "3"):
            if args.live:
                bad = chat(INVALID_MODEL, MESSAGES, key)
            else:
                fixture = (
                    http_fixture(404, {"error": "model not found"})
                    if route == "HTTP"
                    else ResponseError("model not found", 404)
                )
                bad = simulate(chat, INVALID_MODEL, fixture)
            invalid_results.append((route, bad))
        if good is not None or bad is not None:
            print(
                f"| {route} (Lab {lab}) | {mode} | {describe(good) if good else '—'} "
                f"| {facts(good.content) if good else '—'} | {describe(bad) if bad else '—'} |",
                flush=True,
            )
    print("\nPemeriksaan fakta mencari pola kata pada ringkasan. Periksa manual jika jawaban memakai parafrasa.")
    print("Kedua jalur perlu host/endpoint, API key, model, pesan, timeout, dan pengaturan streaming yang sama.")
    print("HTTP menyusun payload dan membaca `data['message']['content']`. SDK menentukan path chat,")
    print("menyerialkan request, dan membentuk objek yang dibaca melalui `response.message.content`.")
    if not invalid_results:
        return 0
    print(f"\nLab 3 mengirim `{INVALID_MODEL}` tanpa retry atau perubahan pada environment.")
    for route, bad in invalid_results:
        if bad.content:
            stage = "panggilan menghasilkan teks sehingga penolakan model belum terkonfirmasi."
        elif bad.status is None:
            stage = f"tidak ada status HTTP yang tersedia. Detail: {bad.error}"
        elif bad.error.startswith("Provider menolak"):
            stage = "provider mengembalikan penolakan. Periksa ID model dari trainer serta status dan detail error."
        else:
            stage = f"respons telah diterima, lalu terjadi masalah saat memprosesnya. Detail: {bad.error}"
        print(f"- {route} {mode}: {stage}")
    print("- Jika gagal sebelum respons, periksa koneksi ke ollama.com dari lingkungan Python.")

    if args.lab == "3":
        return 0

    tests_pass = local_tests()
    print()
    print("""
## Cara menjalankan di PowerShell

Buka PowerShell di folder yang berisi skrip. Gunakan Python dari environment Hands-on 5.

```powershell
python -m pip install requests ollama
python client_handson_7.py
```

Perintah kedua menjalankan semua lab dengan simulasi. Untuk menjalankan satu lab,
tambahkan `--lab 1`, `--lab 2`, `--lab 3`, atau `--lab 4`.

Untuk Ollama Cloud, isi kedua variabel di PowerShell yang sama dan tambahkan `--live`.
Ganti nilai di bawah dengan API key pribadi dan ID model dari trainer.

```powershell
$env:OLLAMA_API_KEY = "API_KEY_KAMU"
$env:OLLAMA_MODEL = "MODEL_DARI_TRAINER"
python -u client_handson_7.py --live
```

Mode Cloud menjalankan empat panggilan, lalu menjalankan Lab 4 secara lokal. File
`.env` bersifat opsional dan tidak dimuat otomatis oleh skrip. Jika sudah memakai
`uv` dan memiliki file tersebut, perintah setaranya adalah
`uv run --with requests --with ollama --env-file .env python -u client_handson_7.py --live`.

Untuk menyimpan keluaran Cloud sebagai Markdown, jalankan
`python -u client_handson_7.py --live | Out-File -Encoding utf8 hasil_cloud.md`.
Hasil simulasi di laporan ini berasal dari fixture karena akses akun kelas
tidak tersedia di lingkungan pengujian. Angka token 32 dan 12 adalah nilai fixture.

Rujukan [Ollama Chat API](https://docs.ollama.com/api/chat) dan
[Ollama Python SDK](https://github.com/ollama/ollama-python#cloud-api-ollamacom).

## Pilihan untuk aplikasi tiket fasilitas

Saya memilih SDK Ollama karena SDK menangani serialisasi dan menyediakan objek
respons untuk membaca ringkasan. `ResponseError` menyediakan status penolakan
untuk diagnosis. Aplikasi tetap perlu memvalidasi teks dan menangani timeout.
""".strip())
    return 0 if tests_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())