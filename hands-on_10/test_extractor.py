"""Tes deterministik CLI ekstraktor tindak lanjut — mock client, tanpa jaringan."""

from __future__ import annotations

import json
from pathlib import Path

import main as cli


class FakeClient:
    """Client palsu: merekam prompt, mengembalikan respons atau melempar error."""

    def __init__(self, response: str | None = None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error
        self.calls: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.calls.append(prompt)
        if self.error is not None:
            raise self.error
        assert self.response is not None, "FakeClient butuh response atau error"
        return self.response


def write_note(tmp_path: Path, text: str = "Nia menyiapkan draf undangan sebelum Jumat.") -> Path:
    path = tmp_path / "sample_input.txt"
    path.write_text(text, encoding="utf-8")
    return path


# ---------------------------------------------------------------- T1

def test_t1_ekstraksi_normal(tmp_path, capsys):
    note = write_note(tmp_path)
    out = tmp_path / "sample_output.json"
    payload = {
        "action_items": [
            {"task": "Menyiapkan draf undangan", "owner": "Nia", "deadline_text": "sebelum Jumat"},
            {"task": "Memeriksa kapasitas ruangan", "owner": "Budi", "deadline_text": "2025-06-20"},
        ]
    }
    client = FakeClient(response=json.dumps(payload))

    code = cli.main([str(note), str(out)], client=client)

    assert code == cli.EXIT_OK
    assert len(client.calls) == 1                      # client dipanggil tepat sekali
    assert "Catatan rapat" in client.calls[0]          # prompt benar-benar dibangun
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved == payload
    assert len(saved["action_items"]) == 2
    assert "2 tindak lanjut" in capsys.readouterr().out


# ---------------------------------------------------------------- T2

def test_t2_informasi_tidak_lengkap(tmp_path):
    note = write_note(tmp_path, "Perlu disiapkan daftar hadir tamu undangan.")
    out = tmp_path / "sample_output.json"
    payload = {
        "action_items": [
            {"task": "Menyiapkan daftar hadir tamu undangan", "owner": None, "deadline_text": None}
        ]
    }

    code = cli.main([str(note), str(out)], client=FakeClient(response=json.dumps(payload)))

    assert code == cli.EXIT_OK
    item = json.loads(out.read_text(encoding="utf-8"))["action_items"][0]
    assert set(item.keys()) == {"task", "owner", "deadline_text"}   # ketiga key hadir
    assert item["owner"] is None
    assert item["deadline_text"] is None


# ---------------------------------------------------------------- T3

def test_t3_input_kosong_tidak_memanggil_client(tmp_path, capsys):
    note = write_note(tmp_path, "   \n\n\t \n   ")
    out = tmp_path / "sample_output.json"
    client = FakeClient(response=json.dumps({"action_items": []}))

    code = cli.main([str(note), str(out)], client=client)

    assert code == cli.EXIT_INPUT
    assert client.calls == []          # mock membuktikan client tidak dipanggil
    assert not out.exists()
    assert "kosong" in capsys.readouterr().err.lower()


# ---------------------------------------------------------------- T4

def test_t4a_respons_bukan_json(tmp_path, capsys):
    note = write_note(tmp_path)
    out = tmp_path / "sample_output.json"
    client = FakeClient(response="Tentu! Berikut hasilnya: {action_items: ...}")

    code = cli.main([str(note), str(out)], client=client)

    assert code == cli.EXIT_PARSE
    assert not out.exists()
    err = capsys.readouterr().err
    assert "JSON" in err
    assert "kontrak" not in err.lower()      # pesan parsing, bukan validasi


def test_t4b_json_valid_tetapi_task_hilang(tmp_path, capsys):
    note = write_note(tmp_path)
    out = tmp_path / "sample_output.json"
    payload = {"action_items": [{"owner": "Nia", "deadline_text": "sebelum Jumat"}]}

    code = cli.main([str(note), str(out)], client=FakeClient(response=json.dumps(payload)))

    assert code == cli.EXIT_VALIDATION
    assert not out.exists()
    err = capsys.readouterr().err
    assert "kontrak" in err.lower()          # pesan validasi
    assert "task" in err


# ---------------------------------------------------------------- T5

def test_t5_timeout_tidak_menimpa_file_lama(tmp_path, capsys):
    note = write_note(tmp_path)
    out = tmp_path / "sample_output.json"
    old = {
        "action_items": [
            {"task": "Tugas lama", "owner": "Nia", "deadline_text": "2025-01-01"}
        ]
    }
    out.write_text(json.dumps(old, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    before = out.read_text(encoding="utf-8")

    client = FakeClient(error=cli.LLMTimeout("Permintaan melebihi batas waktu."))
    code = cli.main([str(note), str(out)], client=client)

    assert code == cli.EXIT_API
    assert out.read_text(encoding="utf-8") == before      # file lama utuh
    assert "waktu" in capsys.readouterr().err.lower()

# ---------------------------------------------------------------- T6 (baru)

def test_t6_konfigurasi_hilang(tmp_path, monkeypatch, capsys):
    """Mock membuktikan client default tidak pernah dipanggil bila env kosong.

    load_dotenv di-no-op supaya nilai .env sungguhan (kalau ada) tidak bocor
    ke tes ini.
    """
    monkeypatch.setattr(cli, "load_dotenv", lambda *a, **k: False)
    monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)

    note = write_note(tmp_path)
    out = tmp_path / "sample_output.json"

    code = cli.main([str(note), str(out)])  # client default = call_ollama_cloud

    assert code == cli.EXIT_CONFIG
    assert not out.exists()
    err = capsys.readouterr().err.lower()
    assert "ollama_api_key" in err or "ollama_model" in err
    assert ".env" in err