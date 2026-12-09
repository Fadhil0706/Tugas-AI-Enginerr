#!/usr/bin/env python3
"""generate_readme.py — hasilkan README.md dari run nyata.

Pemakaian:
    python generate_readme.py

Jaminan:
    - README.md SELALU ditulis, bahkan bila pytest/demo gagal.
    - Tidak bergantung pada kelas di test_extractor.py (client tiruan lokal).
    - Bila OLLAMA_API_KEY & OLLAMA_MODEL kosong -> mode SIMULASI otomatis.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import traceback
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
README_PATH = ROOT / "README.md"
SAMPLE_INPUT = ROOT / "sample_input.txt"
SAMPLE_OUTPUT = ROOT / "sample_output.json"

MOCK_RESPONSE = json.dumps(
    {
        "action_items": [
            {"task": "Menyiapkan draf undangan peluncuran",
             "owner": "Nia", "deadline_text": "sebelum Jumat"},
            {"task": "Menyusun siaran pers dan mengunggahnya ke situs kampus",
             "owner": "Sari", "deadline_text": "paling lambat 27 Juni 2025"},
            {"task": "Memperbarui aset banner aplikasi",
             "owner": "Tim desain", "deadline_text": None},
            {"task": "Menyiapkan daftar hadir tamu undangan",
             "owner": None, "deadline_text": None},
            {"task": "Mengatur ulang jadwal uji coba terbuka bersama tim QA",
             "owner": "Budi", "deadline_text": "sebelum rapat berikutnya"},
        ]
    }
)


# --------------------------------------------------------------- client tiruan lokal

class _FakeClient:
    """Callable yang meniru client LLM. Tidak bergantung pada modul tes."""

    def __init__(self, response: str | None = None, error: Exception | None = None):
        self.response = response
        self.error = error
        self.calls: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.calls.append(prompt)
        if self.error is not None:
            raise self.error
        assert self.response is not None
        return self.response


# --------------------------------------------------------------- util

def _capture(fn, *args, **kwargs) -> tuple[int, str, str]:
    """Jalankan fn, tangkap stdout/stderr dan nilai kembalian int-nya."""
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = fn(*args, **kwargs)
        except SystemExit as exc:
            code = int(exc.code) if exc.code is not None else 0
        except BaseException as exc:  # noqa: BLE001 — jangan sampai menghentikan skrip
            traceback.print_exc(file=err)
            code = -1
            if not isinstance(exc, Exception):
                raise
    return code, out.getvalue().strip(), err.getvalue().strip()


def _run_pytest() -> tuple[int, str]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--tb=short", "--no-header"],
        cwd=ROOT, capture_output=True, text=True,
    )
    return proc.returncode, (proc.stdout + proc.stderr).strip()


# --------------------------------------------------------------- demo

def _demo_success(cli_mod, use_real: bool) -> dict:
    mode = "REAL" if use_real else "SIMULASI"
    client = None if use_real else _FakeClient(response=MOCK_RESPONSE)
    code, out, err = _capture(
        cli_mod.main, [str(SAMPLE_INPUT), str(SAMPLE_OUTPUT)], client=client
    )
    return {"mode": mode, "code": code, "stdout": out, "stderr": err}


def _demo_failure(cli_mod, label: str, client_factory) -> dict:
    with tempfile.TemporaryDirectory() as td:
        inp = Path(td) / "in.txt"
        out = Path(td) / "out.json"
        inp.write_text("Perlu disiapkan daftar hadir tamu undangan.", encoding="utf-8")
        client = client_factory(cli_mod)
        code, stdout, stderr = _capture(cli_mod.main, [str(inp), str(out)], client=client)
        return {
            "label": label,
            "code": code,
            "stderr": stderr,
            "output_created": out.exists(),
            "client_calls": len(getattr(client, "calls", [])),
        }


def _demo_timeout(cli_mod) -> dict:
    with tempfile.TemporaryDirectory() as td:
        inp = Path(td) / "in.txt"
        out = Path(td) / "out.json"
        inp.write_text("Perlu disiapkan daftar hadir tamu undangan.", encoding="utf-8")
        old = json.dumps(
            {"action_items": [{"task": "Tugas lama", "owner": "Nia",
                               "deadline_text": "2025-01-01"}]},
            ensure_ascii=False, indent=2,
        ) + "\n"
        out.write_text(old, encoding="utf-8")
        client = _FakeClient(error=cli_mod.LLMTimeout("Permintaan melebihi batas waktu."))
        code, stdout, stderr = _capture(cli_mod.main, [str(inp), str(out)], client=client)
        return {
            "code": code,
            "stderr": stderr,
            "output_preserved": out.read_text(encoding="utf-8") == old,
        }


# --------------------------------------------------------------- render

def _render(ctx: dict) -> str:
    e, p, s, t = ctx["empty"], ctx["parse"], ctx["schema"], ctx["timeout"]
    succ = ctx["success"]
    lines = [
        "# Mini Project 1 — Ekstraktor Tindak Lanjut Rapat",
        "",
        f"> README dibuat otomatis oleh `generate_readme.py` pada {ctx['timestamp']}.",
        "> Jalankan ulang skrip ini untuk memperbarui seluruh angka dan bukti di bawah.",
        "",
        "CLI Python yang membaca satu file catatan rapat UTF-8, meminta Ollama Cloud",
        "mengekstrak tindak lanjut, memvalidasi dengan Pydantic v2, menampilkan ringkasan,",
        "dan menyimpannya sebagai JSON lokal.",
        "",
        "## Struktur",
        "",
        "| File | Isi |",
        "|---|---|",
        "| `main.py` | CLI, panggilan model, parsing, validasi, penyimpanan |",
        "| `generate_readme.py` | Skrip yang menghasilkan README ini |",
        "| `test_extractor.py` | Tes deterministik dengan mock client |",
        "| `sample_input.txt` | Catatan rapat fiktif |",
        "| `sample_output.json` | Hasil CLI untuk file sampel |",
        "| `requirements.txt` | Dependensi |",
        "| `.env.example` | Contoh kredensial |",
        "",
        "## Instalasi",
        "",
        "```bash",
        "python -m venv .venv",
        "source .venv/bin/activate      # Windows: .venv\\Scripts\\activate",
        "pip install -r requirements.txt",
        "```",
        "",
        "## Konfigurasi kredensial",
        "",
        "Kredensial dibaca dari environment; file `.env` di root proyek dimuat otomatis",
        "lewat `python-dotenv`. **Jangan commit `.env`.**",
        "",
        "```bash",
        "cp .env.example .env",
        "# edit .env: OLLAMA_API_KEY=... dan OLLAMA_MODEL=...",
        "```",
        "",
        "| Nama | Wajib | Keterangan |",
        "|---|---|---|",
        "| `OLLAMA_API_KEY` | ya | Kunci API Ollama Cloud |",
        "| `OLLAMA_MODEL` | ya | Nama model di akun Anda |",
        "| `OLLAMA_BASE_URL` | tidak | Default `https://ollama.com` |",
        "",
        "## Menjalankan",
        "",
        "```bash",
        "python main.py sample_input.txt                    # -> sample_output.json",
        "python main.py sample_input.txt hasil_lain.json    # keluaran kustom",
        "```",
        "",
        "Exit code: `0` sukses · `2` input tidak valid · `3` konfigurasi env/.env",
        "· `4` API/jaringan/timeout · `5` JSON rusak · `6` melanggar kontrak",
        "· `7` gagal menulis output.",
        "",
        "Pada semua jalur gagal, file keluaran **tidak dibuat** dan file lama",
        "**tidak ditimpa**.",
        "",
        "## Hasil tes",
        "",
        "Dijalankan dengan `python -m pytest -q`:",
        "",
        "```",
        ctx["pytest_output"] or "(tidak ada output)",
        "```",
        "",
        f"Ringkasan: **{ctx['pytest_summary']}**",
        "",
        "## Bukti demo",
        "",
        f"Mode ekstraksi: **{succ['mode']}**",
        "",
        "### Sukses — `python main.py sample_input.txt`",
        "",
        "```",
        succ["stdout"] or "(kosong)",
        "```",
        "",
        f"Exit code: `{succ['code']}`",
    ]
    if succ["stderr"]:
        lines += ["", "stderr:", "```", succ["stderr"], "```"]

    lines += [
        "",
        "### Gagal — input kosong / hanya spasi",
        "",
        "```",
        e["stderr"] or "(kosong)",
        "```",
        "",
        f"Exit code: `{e['code']}` · output dibuat: `{e['output_created']}` · client dipanggil: `{e['client_calls']}` kali",
        "",
        "### Gagal — respons model bukan JSON",
        "",
        "```",
        p["stderr"] or "(kosong)",
        "```",
        "",
        f"Exit code: `{p['code']}` · output dibuat: `{p['output_created']}`",
        "",
        "### Gagal — JSON valid tapi melanggar kontrak (`task` hilang)",
        "",
        "```",
        s["stderr"] or "(kosong)",
        "```",
        "",
        f"Exit code: `{s['code']}` · output dibuat: `{s['output_created']}`",
        "",
        "### Gagal — timeout, file lama tidak ditimpa",
        "",
        "```",
        t["stderr"] or "(kosong)",
        "```",
        "",
        f"Exit code: `{t['code']}` · file lama utuh: `{t['output_preserved']}`",
        "",
        "## Review mandiri",
        "",
        "**Temuan.** Versi pertama memakai `str(exc)` mentah dari `requests`; pesan",
        "bisa memuat URL dan konteks request sehingga kredensial berisiko tercetak.",
        "",
        "**Perbaikan.** `APIError` hanya menyertakan nama kelas exception dan status",
        "HTTP; header `Authorization` tidak disentuh formatter. Env yang hilang",
        "diangkat sebagai `ConfigError` (exit 3) sebelum request dibuat.",
        "",
        "**Hasil tes setelah perbaikan.** Lihat bagian *Hasil tes* — "
        f"status akhir: **{ctx['pytest_summary']}**.",
        "",
        "## Batasan",
        "",
        "1. `deadline_text` menyalin frasa relatif apa adanya (`\"sebelum Jumat\"`),",
        "   tanggal absolutnya tetap harus ditafsirkan manusia.",
        "2. Bukti timeout hanya membuktikan file lama tidak tertimpa, bukan bahwa",
        "   timeout benar-benar terjadi di jaringan nyata.",
        "3. Normalisasi `\"\"` → `null` bisa menyembunyikan jawaban model yang tidak lengkap.",
        "4. Pemilik berupa peran (`\"Tim desain\"`) tidak dipetakan ke orang tertentu.",
        "5. Item gabungan dalam satu kalimat bisa terlewat; hasil selalu perlu diperiksa.",
        "",
    ]
    return "\n".join(lines)


# --------------------------------------------------------------- main

def main() -> int:
    load_dotenv()
    use_real = bool(os.getenv("OLLAMA_API_KEY") and os.getenv("OLLAMA_MODEL"))
    print(f"[i] cwd        : {Path.cwd()}")
    print(f"[i] skrip      : {Path(__file__).resolve()}")
    print(f"[i] README out : {README_PATH}")
    print(f"[i] mode       : {'REAL' if use_real else 'SIMULASI'}")

    ctx: dict = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "pytest_output": "",
        "pytest_summary": "tidak dijalankan",
        "success": {"mode": "SIMULASI", "code": -1, "stdout": "", "stderr": ""},
        "empty": {"code": -1, "stderr": "", "output_created": False, "client_calls": 0},
        "parse": {"code": -1, "stderr": "", "output_created": False},
        "schema": {"code": -1, "stderr": "", "output_created": False},
        "timeout": {"code": -1, "stderr": "", "output_preserved": False},
    }

    try:
        print("[1/6] pytest ...", flush=True)
        code, out = _run_pytest()
        ctx["pytest_output"] = out
        ctx["pytest_summary"] = "semua lulus" if code == 0 else "ADA YANG GAGAL"
        print(f"      exit={code}", flush=True)
    except Exception:
        ctx["pytest_output"] = traceback.format_exc()
        ctx["pytest_summary"] = "gagal dijalankan"

    cli_mod = None
    try:
        import main as cli_mod  # noqa: F401
    except Exception:
        ctx["pytest_output"] += "\n\nIMPORT main GAGAL:\n" + traceback.format_exc()
        ctx["pytest_summary"] = "gagal import main"

    if cli_mod is not None:
        try:
            if not SAMPLE_INPUT.exists():
                raise FileNotFoundError(f"{SAMPLE_INPUT} tidak ada")
            print("[2/6] demo sukses ...", flush=True)
            ctx["success"] = _demo_success(cli_mod, use_real)
        except Exception:
            ctx["success"]["stderr"] = traceback.format_exc()

        try:
            print("[3/6] demo input kosong ...", flush=True)
            ctx["empty"] = _demo_failure(
                cli_mod, "input kosong",
                lambda m: _FakeClient(response="{}"),
            )
            # untuk input kosong, pastikan file memang kosong
            with tempfile.TemporaryDirectory() as td:
                inp = Path(td) / "in.txt"
                inp.write_text("   \n\n\t\n", encoding="utf-8")
                out = Path(td) / "out.json"
                fc = _FakeClient(response="{}")
                code, _, err = _capture(cli_mod.main, [str(inp), str(out)], client=fc)
                ctx["empty"] = {"code": code, "stderr": err,
                                "output_created": out.exists(),
                                "client_calls": len(fc.calls)}
        except Exception:
            ctx["empty"]["stderr"] = traceback.format_exc()

        try:
            print("[4/6] demo JSON rusak ...", flush=True)
            ctx["parse"] = _demo_failure(
                cli_mod, "json rusak",
                lambda m: _FakeClient(response="Tentu! {action_items: []}"),
            )
        except Exception:
            ctx["parse"]["stderr"] = traceback.format_exc()

        try:
            print("[5/6] demo schema error ...", flush=True)
            ctx["schema"] = _demo_failure(
                cli_mod, "schema",
                lambda m: _FakeClient(response=json.dumps(
                    {"action_items": [{"owner": "Nia", "deadline_text": "x"}]})),
            )
        except Exception:
            ctx["schema"]["stderr"] = traceback.format_exc()

        try:
            print("[6/6] demo timeout ...", flush=True)
            ctx["timeout"] = _demo_timeout(cli_mod)
        except Exception:
            ctx["timeout"]["stderr"] = traceback.format_exc()

    # ---------------- SELALU tulis README ----------------
    try:
        content = _render(ctx)
    except Exception:
        content = "# Mini Project 1\n\nRender gagal:\n\n```\n" + traceback.format_exc() + "\n```\n"

    try:
        README_PATH.parent.mkdir(parents=True, exist_ok=True)
        README_PATH.write_text(content, encoding="utf-8")
        print(f"\n✓ README ditulis: {README_PATH} ({len(content)} byte)")
    except Exception:
        print("\n✗ GAGAL menulis README:", file=sys.stderr)
        traceback.print_exc()
        return 2

    return 0 if ctx["pytest_summary"] == "semua lulus" else 1


if __name__ == "__main__":
    raise SystemExit(main())