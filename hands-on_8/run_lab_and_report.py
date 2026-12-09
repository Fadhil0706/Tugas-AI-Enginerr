#!/usr/bin/env python3
"""
Menjalankan Lab 1, 2, 3 lalu otomatis menulis hands-on_8_report.md.

Jalankan:
    python run_lab_and_report.py

Prasyarat:
    - .env berisi OLLAMA_API_KEY dan OLLAMA_MODEL
    - handson_8.py ada di folder yang sama
    - pip install requests python-dotenv
"""

import os
import json
import time
import random
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch, MagicMock

from dotenv import load_dotenv

load_dotenv()

import requests
import handson_8 as bot

HERE = Path(__file__).parent
REPORT = HERE / "hands-on_8_report.md"
NAME = os.environ.get("STUDENT_NAME", "<isi nama Anda>")


# ---------------------------------------------------------------------------
# Util
# ---------------------------------------------------------------------------
def fence(text, lang=""):
    return f"```{lang}\n{text.rstrip()}\n```"


def safe_key(k):
    if not k:
        return "<tidak diset>"
    return k[:4] + "..." + k[-4:] if len(k) > 8 else "<diset>"


# ---------------------------------------------------------------------------
# Lab 1 — Percakapan tiga giliran
# ---------------------------------------------------------------------------
TURNS = [
    "Catat laporan: ruang B-204, lampu mati sejak Senin pagi, tiket F-014.",
    "Ralat, kejadiannya Selasa pagi.",
    "Ringkas tiket tadi dalam satu kalimat.",
]


def run_lab1():
    print("[Lab 1] Menjalankan percakapan 3 giliran...")
    history = []
    transcript = []
    payloads = []

    for i, user_text in enumerate(TURNS, 1):
        messages = bot.build_messages(history, user_text)
        payloads.append(messages)
        data, err = bot.send_chat(messages, bot.INFERENCE_OPTIONS)
        if err:
            transcript.append(f"Anda > {user_text}\nBot  > [ERROR] {err}")
            print(f"  giliran {i}: ERROR {err}")
            continue
        reply = data["message"]["content"].strip()
        transcript.append(f"Anda > {user_text}\nBot  > {reply}")
        print(f"  giliran {i}: OK")
        history.append({"role": "user", "content": user_text})
        history.append({"role": "assistant", "content": reply})
        history = bot.trim_history(history)

    # payload keempat (simulasi): bangun dari history + pesan keempat
    fourth_user = "Tiket tadi prioritasnya tinggi."
    payload4 = bot.build_messages(history, fourth_user)

    roles3 = [m["role"] for m in payloads[2]] if len(payloads) >= 3 else []
    roles4 = [m["role"] for m in payload4]

    return {
        "transcript": "\n\n".join(transcript),
        "roles_turn3": " → ".join(roles3),
        "payload4": payload4,
        "roles_turn4": " → ".join(roles4),
    }


# ---------------------------------------------------------------------------
# Lab 2 — Parameter & token
# ---------------------------------------------------------------------------
def run_lab2():
    print("[Lab 2] Membandingkan num_predict 256 vs 64...")
    messages = bot.build_messages(
        [
            {"role": "user", "content": "Catat laporan: ruang B-204, lampu mati sejak Senin pagi, tiket F-014."},
            {"role": "assistant", "content": "Laporan dicatat: lampu ruang B-204 mati sejak Senin pagi, tiket F-014."},
        ],
        "Ringkas tiket tadi dalam satu kalimat, lalu jelaskan langkah penanganannya secara rinci.",
    )
    results = {}
    for npred in (256, 64):
        opts = dict(bot.INFERENCE_OPTIONS)
        opts["num_predict"] = npred
        data, err = bot.send_chat(messages, opts)
        if err:
            results[npred] = {"error": err}
            print(f"  num_predict={npred}: ERROR {err}")
            continue
        results[npred] = {
            "content": data["message"]["content"],
            "prompt_eval_count": data.get("prompt_eval_count", "tidak tersedia"),
            "eval_count": data.get("eval_count", "tidak tersedia"),
            "done_reason": data.get("done_reason", "tidak tersedia"),
        }
        print(f"  num_predict={npred}: OK")
    return results


# ---------------------------------------------------------------------------
# Lab 3 — Mock 5 kasus
# ---------------------------------------------------------------------------
def _ok(content="jawaban"):
    r = MagicMock()
    r.status_code = 200
    r.headers = {}
    r.json.return_value = {"message": {"content": content}}
    return r


def _status(code, headers=None, json_body=None):
    r = MagicMock()
    r.status_code = code
    r.headers = headers or {}
    r.json.return_value = json_body if json_body is not None else {}
    return r


MSGS = [{"role": "user", "content": "halo"}]


class Lab3Tests(unittest.TestCase):
    @patch("handson_8.time.sleep", return_value=None)
    @patch("handson_8.requests.post")
    def test_1_timeout_then_ok(self, mp, _):
        mp.side_effect = [requests.exceptions.ReadTimeout(), _ok()]
        data, err = bot.send_chat(MSGS, bot.INFERENCE_OPTIONS)
        self.assertIsNone(err)
        self.assertEqual(mp.call_count, 2)
        p1 = mp.call_args_list[0].kwargs["json"]["messages"]
        p2 = mp.call_args_list[1].kwargs["json"]["messages"]
        self.assertEqual(p1, p2)

    @patch("handson_8.time.sleep", return_value=None)
    @patch("handson_8.requests.post")
    def test_2_429_retry_after(self, mp, _):
        mp.side_effect = [_status(429, {"Retry-After": "2"}), _ok()]
        data, err = bot.send_chat(MSGS, bot.INFERENCE_OPTIONS)
        self.assertIsNone(err)
        self.assertEqual(mp.call_count, 2)
        waits = [c.args[0] for c in bot.time.sleep.call_args_list]
        self.assertTrue(any(w >= 2 for w in waits))

    @patch("handson_8.time.sleep", return_value=None)
    @patch("handson_8.requests.post")
    def test_3_500_twice(self, mp, _):
        mp.side_effect = [_status(500), _status(500)]
        data, err = bot.send_chat(MSGS, bot.INFERENCE_OPTIONS)
        self.assertIsNone(data)
        self.assertIsNotNone(err)
        self.assertEqual(mp.call_count, 2)

    @patch("handson_8.time.sleep", return_value=None)
    @patch("handson_8.requests.post")
    def test_4_401(self, mp, _):
        mp.side_effect = [_status(401)]
        data, err = bot.send_chat(MSGS, bot.INFERENCE_OPTIONS)
        self.assertIsNone(data)
        self.assertIn("401", err)
        self.assertEqual(mp.call_count, 1)

    @patch("handson_8.time.sleep", return_value=None)
    @patch("handson_8.requests.post")
    def test_5_200_empty(self, mp, _):
        mp.side_effect = [_status(200, json_body={"message": {}})]
        data, err = bot.send_chat(MSGS, bot.INFERENCE_OPTIONS)
        self.assertIsNone(data)
        self.assertIsNotNone(err)
        self.assertEqual(mp.call_count, 1)


def run_lab3():
    print("[Lab 3] Menjalankan 5 kasus mock...")
    suite = unittest.TestLoader().loadTestsFromTestCase(Lab3Tests)
    import io
    buf = io.StringIO()
    result = unittest.TextTestRunner(stream=buf, verbosity=2).run(suite)
    return {
        "output": buf.getvalue(),
        "passed": result.wasSuccessful(),
        "total": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
    }


# ---------------------------------------------------------------------------
# Tulis laporan
# ---------------------------------------------------------------------------
def render(lab1, lab2, lab3):
    model = os.environ.get("OLLAMA_MODEL", "<tidak diset>")
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Tabel parameter
    def cell(v):
        return str(v).replace("\n", " ")

    rows = []
    for npred in (256, 64):
        r = lab2.get(npred, {})
        if "error" in r:
            rows.append(f"| {npred} | ERROR: {cell(r['error'])} | - | - | - |")
        else:
            rows.append(
                f"| {npred} | {cell(r['content'])[:80]}... | "
                f"{r['prompt_eval_count']} | {r['eval_count']} | {r['done_reason']} |"
            )
    param_table = "\n".join(rows)

    # Ringkasan kasus Lab 3
    cases = [
        ("Read timeout lalu valid", "timeout → 200", "2", "+1 pasangan"),
        ("429 Retry-After: 2 lalu valid", "429 → 200", "2", "+1 pasangan, jeda ≥2s"),
        ("500 dua kali", "500, 500", "2", "tidak berubah"),
        ("401", "401", "1", "tidak berubah"),
        ("200 `{message:{}}`", "200 konten kosong", "1", "tidak berubah"),
    ]
    lab3_table = "\n".join(
        f"| {i+1} | {c[0]} | {c[1]} | {c[2]} | {c[3]} |"
        for i, c in enumerate(cases)
    )

    status = "SEMUA LULUS ✅" if lab3["passed"] else "ADA YANG GAGAL ❌"

    md = f"""# Hands-on 8 — Laporan Individu

**Nama:** {NAME}
**Tanggal run:** {now}
**Use case:** Helpdesk IT fiktif ("TiketBot") — mencatat & merujuk tiket perbaikan.

> Laporan ini di-generate otomatis oleh `run_lab_and_report.py`.
> Key disensor: `{safe_key(os.environ.get('OLLAMA_API_KEY'))}`

---

## Konfigurasi
```bash
# .env (tidak dikumpulkan)
OLLAMA_API_KEY=sk-****
OLLAMA_MODEL={model}
"""