import json
from unittest.mock import MagicMock, patch
import requests
from chatbot_handson_8 import (
    SYSTEM_PROMPT,
    MAX_HISTORY_TURNS,
    build_messages,
    send_chat_request,
)


def make_mock_response(status_code: int, json_body: dict | None = None, headers: dict | None = None):
    resp = MagicMock()
    resp.status_code = status_code
    resp.headers = headers or {}
    if json_body is not None:
        resp.json.return_value = json_body
    else:
        resp.json.side_effect = ValueError("Invalid JSON")
    return resp


def test_history_truncation_turn_4():
    print("=== UJI LAB 2.3: PEMANGKASAN RIWAYAT PADA GILIRAN KE-4 ===")
    history = []
    turns = [
        ("Catat keluhan jaringan: Lab Komputer 3, Wi-Fi putus sejak pukul 08.00, kode tiket NET-102.",
         "Baik, keluhan Wi-Fi putus di Lab Komputer 3 sejak pukul 08.00 dicatat dengan tiket NET-102."),
        ("Ralat waktunya, gangguan dimulai pukul 09.15.",
         "Baik, waktu gangguan untuk tiket NET-102 di Lab Komputer 3 diperbarui menjadi pukul 09.15."),
        ("Siapa PIC yang biasa menangani gedung tersebut?",
         "Untuk kendala jaringan di Lab Komputer 3 (tiket NET-102), laporan diteruskan ke tim infrastruktur gedung."),
    ]

    for u_msg, a_msg in turns:
        history.append({"role": "user", "content": u_msg})
        history.append({"role": "assistant", "content": a_msg})
        if len(history) > MAX_HISTORY_TURNS * 2:
            history = history[-(MAX_HISTORY_TURNS * 2):]

    payload_turn_4 = build_messages(SYSTEM_PROMPT, history, "Ringkas status akhir tiket NET-102.")
    roles = [m["role"] for m in payload_turn_4]
    print("Urutan role pada payload giliran ke-4:", " -> ".join(roles))
    print("Isi payload giliran ke-4:")
    print(json.dumps(payload_turn_4, indent=2, ensure_ascii=False))
    assert roles == ["system", "user", "assistant", "user", "assistant", "user"]
    assert "08.00" not in json.dumps(payload_turn_4)  # Giliran 1 sudah terbuang
    print("Status: LULUS (Hanya memuat system + pasangan 2 & 3 + pesan ke-4)\n")


def run_lab_3_simulations():
    print("=== UJI LAB 3: 5 KASUS SIMULASI TIMEOUT, RETRY & STATE ===")
    initial_history = [
        {"role": "user", "content": "Catat tiket NET-102 di Lab Komputer 3."},
        {"role": "assistant", "content": "Tiket NET-102 di Lab Komputer 3 telah dicatat."},
        {"role": "user", "content": "Gangguan terjadi pukul 09.15."},
        {"role": "assistant", "content": "Waktu gangguan tiket NET-102 diperbarui ke pukul 09.15."},
    ]

    valid_resp = make_mock_response(
        200,
        {
            "message": {"role": "assistant", "content": "Tiket NET-102 terjadi di Lab Komputer 3 pada pukul 09.15."},
            "done_reason": "stop",
            "prompt_eval_count": 88,
            "eval_count": 19,
        },
    )

    # Kasus 1: Read timeout, lalu respons valid
    history_1 = list(initial_history)
    sleep_mock = MagicMock()
    with patch("requests.post", side_effect=[requests.exceptions.ReadTimeout("Read timed out"), valid_resp]) as post_mock:
        candidate = build_messages(SYSTEM_PROMPT, history_1, "Ringkas tiketnya.")
        ok, res, attempts = send_chat_request("fake-key", "llama3.2", candidate, sleep_fn=sleep_mock)
        if ok:
            history_1.extend([{"role": "user", "content": "Ringkas tiketnya."}, {"role": "assistant", "content": res["message"]["content"]}])
            history_1 = history_1[-4:]
    print(f"1. ReadTimeout -> Valid | Sukses={ok} | Percobaan={attempts} | Jeda={sleep_mock.call_args[0][0]:.2f}s | Payload identik={post_mock.call_args_list[0] == post_mock.call_args_list[1]} | Jumlah pesan history={len(history_1)}")

    # Kasus 2: HTTP 429 dengan Retry-After: 2, lalu respons valid
    history_2 = list(initial_history)
    sleep_mock = MagicMock()
    resp_429 = make_mock_response(429, {"error": "rate limit"}, headers={"Retry-After": "2"})
    with patch("requests.post", side_effect=[resp_429, valid_resp]):
        candidate = build_messages(SYSTEM_PROMPT, history_2, "Ringkas tiketnya.")
        ok, res, attempts = send_chat_request("fake-key", "llama3.2", candidate, sleep_fn=sleep_mock)
        if ok:
            history_2.extend([{"role": "user", "content": "Ringkas tiketnya."}, {"role": "assistant", "content": res["message"]["content"]}])
            history_2 = history_2[-4:]
    print(f"2. HTTP 429 (Retry-After: 2) -> Valid | Sukses={ok} | Percobaan={attempts} | Nilai sleep={sleep_mock.call_args[0][0]}s | Jumlah pesan history={len(history_2)}")

    # Kasus 3: HTTP 500 pada kedua percobaan
    history_3 = list(initial_history)
    sleep_mock = MagicMock()
    resp_500 = make_mock_response(500, {"error": "internal server error"})
    with patch("requests.post", side_effect=[resp_500, resp_500]):
        candidate = build_messages(SYSTEM_PROMPT, history_3, "Ringkas tiketnya.")
        ok, res, attempts = send_chat_request("fake-key", "llama3.2", candidate, sleep_fn=sleep_mock)
    print(f"3. HTTP 500 (2x) | Sukses={ok} | Percobaan={attempts} | Error='{res}' | History berubah={history_3 != initial_history}")

    # Kasus 4: HTTP 401
    history_4 = list(initial_history)
    sleep_mock = MagicMock()
    resp_401 = make_mock_response(401, {"error": "unauthorized"})
    with patch("requests.post", side_effect=[resp_401]):
        candidate = build_messages(SYSTEM_PROMPT, history_4, "Ringkas tiketnya.")
        ok, res, attempts = send_chat_request("fake-key", "llama3.2", candidate, sleep_fn=sleep_mock)
    print(f"4. HTTP 401 | Sukses={ok} | Percobaan={attempts} | Pesan='{res}' | Key bocor={'fake-key' in str(res)} | History berubah={history_4 != initial_history}")

    # Kasus 5: HTTP 200 dengan {"message": {}}
    history_5 = list(initial_history)
    sleep_mock = MagicMock()
    resp_empty_msg = make_mock_response(200, {"message": {}})
    with patch("requests.post", side_effect=[resp_empty_msg]):
        candidate = build_messages(SYSTEM_PROMPT, history_5, "Ringkas tiketnya.")
        ok, res, attempts = send_chat_request("fake-key", "llama3.2", candidate, sleep_fn=sleep_mock)
    print(f"5. HTTP 200 {{'message': {{}}}} | Sukses={ok} | Percobaan={attempts} | Pesan='{res}' | History berubah={history_5 != initial_history}")


if __name__ == "__main__":
    test_history_truncation_turn_4()
    run_lab_3_simulations()