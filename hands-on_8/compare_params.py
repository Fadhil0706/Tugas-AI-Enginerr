import os, json
from dotenv import load_dotenv
load_dotenv()

import handson_8 as bot

messages = bot.build_messages(
    [
        {"role": "user", "content": "Catat laporan: ruang B-204, lampu mati sejak Senin pagi, tiket F-014."},
        {"role": "assistant", "content": "Laporan dicatat: lampu ruang B-204 mati sejak Senin pagi, tiket F-014."},
    ],
    "Ringkas tiket tadi dalam satu kalimat, lalu jelaskan langkah penanganannya secara rinci.",
)

for npred in (256, 64):
    opts = dict(bot.INFERENCE_OPTIONS)
    opts["num_predict"] = npred
    data, err = bot.send_chat(messages, opts)
    print(f"\n=== num_predict={npred} ===")
    if err:
        print("ERROR:", err)
        continue
    print("JAWABAN:", data["message"]["content"])
    print("prompt_eval_count:", data.get("prompt_eval_count", "tidak tersedia"))
    print("eval_count:", data.get("eval_count", "tidak tersedia"))
    print("done_reason:", data.get("done_reason", "tidak tersedia"))