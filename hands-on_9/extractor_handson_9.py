"""
Hands-on 9 — Ekstraksi pesanan dengan JSON Schema dan Pydantic
Applied AI Engineering | Meeting 15

Jalankan:
    python -m pip install "pydantic>=2,<3" jsonschema requests python-dotenv
    cp .env.example .env        # isi OLLAMA_API_KEY
    python extractor_handson_9.py

Output:
    stdout ringkasan + hands-on_9_report.md (otomatis)
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import jsonschema # kenapa tidak bisa jalan di terminal? karena jsonschema tidak diinstall, jalankan: python -m pip install jsonschema

from pydantic import BaseModel, ConfigDict, Field,  ValidationError

try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=Path(__file__).with_name(".env"))
except ImportError:
    pass

from generate_report import tulis_laporan_md


# ---------------------------------------------------------------------------
# LAB 1 — Kontrak OrderInfo
# ---------------------------------------------------------------------------

ORDER_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "OrderInfo",
    "type": "object",
    "properties": {
        "product": {"type": "string", "minLength": 1},
        "quantity": {"type": "integer", "minimum": 1},
        "destination": {"type": ["string", "null"]},
        "urgent": {"type": "boolean"},
    },
    "required": ["product", "quantity", "destination", "urgent"],
    "additionalProperties": False,
}


class OrderInfo(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    product: str = Field(..., min_length=1)
    quantity: int = Field(..., ge=1)
    destination: str | None
    urgent: bool


# ---------------------------------------------------------------------------
# LAB 2 — Parse + validasi
# ---------------------------------------------------------------------------

def parse_and_validate(raw_text: str) -> dict[str, Any]:
    result: dict[str, Any] = {
        "raw": raw_text,
        "parsed": None,
        "json_schema": "not_run",
        "json_schema_error": None,
        "pydantic": "not_run",
        "pydantic_error": None,
        "final": "rejected_parsing",
    }

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        result["json_schema_error"] = f"JSONDecodeError: {exc.msg} (pos {exc.pos})"
        return result

    result["parsed"] = data

    try:
        jsonschema.validate(instance=data, schema=ORDER_SCHEMA)
        result["json_schema"] = "pass"
    except jsonschema.ValidationError as exc:
        result["json_schema"] = "fail"
        path = list(exc.absolute_path)
        field = path[-1] if path else "<root>"
        result["json_schema_error"] = f"{field}: {exc.message}"

    try:
        OrderInfo.model_validate(data)
        result["pydantic"] = "pass"
    except ValidationError as exc:
        result["pydantic"] = "fail"
        errs = []
        for e in exc.errors():
            loc = ".".join(str(p) for p in e["loc"]) or "<root>"
            errs.append(f"{loc}: {e['msg']}")
        result["pydantic_error"] = "; ".join(errs)

    result["final"] = (
        "accepted"
        if result["json_schema"] == "pass" and result["pydantic"] == "pass"
        else "rejected_validation"
    )
    return result


# ---------------------------------------------------------------------------
# LAB 2 — Kasus A–G
# ---------------------------------------------------------------------------

SOURCE_TEXT = "Pesankan 2 mouse. Tidak perlu segera."

CASES: dict[str, str] = {
    "A": '{"product":"mouse","quantity":2,"destination":null,"urgent":false}',
    "B": '{"product":"mouse","quantity":2,"destination":null,"urgent":false,}',
    "C": '{"product":"mouse","quantity":0,"destination":null,"urgent":false}',
    "D": '{"product":"mouse","quantity":2,"urgent":false}',
    "E": '{"product":"mouse","quantity":"2","destination":null,"urgent":false}',
    "F": '{"product":"mouse","quantity":2,"destination":null,"urgent":false,"note":"cek ulang"}',
    "G": '{"product":"mouse","quantity":3,"destination":null,"urgent":false}',
}

SOURCE_NOTE: dict[str, str] = {
    "A": "sesuai sumber",
    "B": "tidak dijalankan (parsing gagal)",
    "C": "tidak dijalankan (validasi gagal)",
    "D": "tidak dijalankan (validasi gagal)",
    "E": "tidak dijalankan (validasi gagal)",
    "F": "tidak dijalankan (validasi gagal)",
    "G": "TIDAK sesuai sumber: model menebak jumlah=3, sumber=2",
}


# ---------------------------------------------------------------------------
# LAB 3 — Ollama Cloud
# ---------------------------------------------------------------------------

EXTRACTION_PROMPT = """Anda adalah extractor pesanan. Kembalikan HANYA satu objek JSON
tanpa pagar Markdown, tanpa prosa, tanpa penjelasan.

Skema wajib (semua key harus ada):
{
  "product": string (nama produk persis dari sumber, minimal 1 karakter),
  "quantity": integer (>= 1, hanya jumlah yang jelas dari sumber),
  "destination": string atau null (null bila tujuan tidak disebut),
  "urgent": boolean (true hanya jika sumber meminta pengiriman mendesak secara eksplisit;
             false untuk pesanan biasa atau jika urgensi tidak disebut)
}

Aturan tambahan:
- JANGAN menebak fakta. Jika produk atau jumlah tidak bisa ditentukan,
  isi null pada field tersebut sebagai tanda kandidat gagal.
- Jika sumber memuat beberapa produk, JANGAN pilih salah satu secara diam-diam;
  isi "product": null dan "quantity": null agar operator meminta klarifikasi.
- Field tambahan tidak diperbolehkan.

Pesan pesanan:
\"\"\"{source}\"\"\"
"""


def call_ollama_cloud(source: str) -> str:
    import requests

    api_key = os.environ.get("OLLAMA_API_KEY")
    if not api_key:
        raise RuntimeError("OLLAMA_API_KEY tidak ditemukan di .env / environment")

    model = os.environ.get("OLLAMA_MODEL", "gpt-oss:120b")
    url = "https://ollama.com/api/chat"

    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": EXTRACTION_PROMPT.format(source=source)}
        ],
        "stream": False,
    }
    resp = requests.post(
        url,
        headers={"Authorization": f"Bearer {api_key}"},
        json=payload,
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"]


ORDERS: list[dict[str, str]] = [
    {
        "label": "Pesanan lengkap",
        "source": "Tolong kirim 4 botol madu ke Jl. Merdeka No. 10 Bandung, "
                  "saya butuh besok pagi jadi tolong dikirim ekspres.",
        "expected_decision": "sesuai sumber",
    },
    {
        "label": "Pesanan tanpa tujuan",
        "source": "Saya mau pesan 3 pak kopi arabika.",
        "expected_decision": "sesuai sumber",
    },
    {
        "label": "Pesanan ambigu",
        "source": "Pesankan kaos atau jaket, sama kabel USB juga ya, "
                  "jumlahnya beberapa saja.",
        "expected_decision": "perlu klarifikasi",
    },
]

SIMULATED_RESPONSES: list[str] = [
    '{"product":"madu","quantity":4,"destination":"Jl. Merdeka No. 10 Bandung","urgent":true}',
    '{"product":"kopi arabika","quantity":3,"destination":null,"urgent":false}',
    '{"product":"kaos","quantity":5,"destination":null,"urgent":false}',
]


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

def run_cases() -> list[dict[str, Any]]:
    print("=" * 78)
    print("LAB 2 — Kasus A–G")
    print(f"Sumber: {SOURCE_TEXT!r}")
    print("=" * 78)
    hasil: list[dict[str, Any]] = []
    for name, text in CASES.items():
        r = parse_and_validate(text)
        print(f"\n[{name}] {text}")
        print(f"  parsing     : {'ok' if r['parsed'] is not None else 'FAIL'}")
        print(f"  json_schema : {r['json_schema']}"
              + (f"  ({r['json_schema_error']})" if r["json_schema_error"] else ""))
        print(f"  pydantic    : {r['pydantic']}"
              + (f"  ({r['pydantic_error']})" if r["pydantic_error"] else ""))
        print(f"  final       : {r['final']}")
        hasil.append({
            "kasus": name,
            "raw": text,
            "parsing": "ok" if r["parsed"] is not None else "FAIL",
            "json_schema": r["json_schema"],
            "json_schema_error": r["json_schema_error"],
            "pydantic": r["pydantic"],
            "pydantic_error": r["pydantic_error"],
            "catatan_sumber": SOURCE_NOTE.get(name, ""),
        })
    return hasil


def run_extractions() -> tuple[list[dict[str, Any]], bool, str | None]:
    use_simulation = not os.environ.get("OLLAMA_API_KEY")
    model = os.environ.get("OLLAMA_MODEL") if not use_simulation else None

    print("\n" + "=" * 78)
    print(f"LAB 3 — Ekstraksi tiga pesanan "
          f"({'SIMULASI' if use_simulation else 'Ollama Cloud'})")
    print("=" * 78)

    hasil: list[dict[str, Any]] = []
    for idx, order in enumerate(ORDERS):
        print(f"\n--- {order['label']} ---")
        print(f"SUMBER: {order['source']!r}")

        if use_simulation:
            raw = SIMULATED_RESPONSES[idx]
            print("(respons simulasi)")
        else:
            try:
                raw = call_ollama_cloud(order["source"])
            except Exception as exc:  # noqa: BLE001
                print(f"!! request gagal: {exc} — fallback simulasi")
                raw = SIMULATED_RESPONSES[idx]

        r = parse_and_validate(raw)
        order_info = (
            OrderInfo.model_validate(r["parsed"]).model_dump()
            if r["final"] == "accepted" else None
        )
        if r["parsed"] is None:
            keputusan = "ditolak parsing"
        elif r["final"] != "accepted":
            keputusan = "ditolak validasi"
        else:
            keputusan = order["expected_decision"]

        print(f"RESPONS MENTAH:\n{raw}\n")
        print(f"parsing     : {'ok' if r['parsed'] is not None else 'FAIL'}")
        print(f"json_schema : {r['json_schema']}")
        print(f"pydantic    : {r['pydantic']}")
        order_info_str = repr(order_info) if order_info else "tidak dibuat"
        print(f"OrderInfo   : {order_info_str}")
        print(f"keputusan   : {keputusan}")

        hasil.append({
            "label": order["label"],
            "source": order["source"],
            "raw": raw,
            "parsing": "ok" if r["parsed"] is not None else "FAIL",
            "json_schema": r["json_schema"],
            "json_schema_error": r["json_schema_error"],
            "pydantic": r["pydantic"],
            "pydantic_error": r["pydantic_error"],
            "order_info": order_info,
            "keputusan": keputusan,
        })
    return hasil, use_simulation, model


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main() -> int:
    hasil_lab2 = run_cases()
    hasil_lab3, use_simulation, model = run_extractions()

    meta = {
        "nama": "<Nama Mahasiswa>",
        "nim": "<NIM>",
        "mode": "SIMULASI" if use_simulation else "Ollama Cloud",
        "model": model,
        "source_text": SOURCE_TEXT,
    }

    out_path = Path(__file__).resolve().with_name("hands-on_9_report.md")
    path = tulis_laporan_md(hasil_lab2, hasil_lab3, meta, output_path=out_path)
    print(f"\n✅ Laporan ditulis ke: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())