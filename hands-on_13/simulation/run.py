"""Jalankan semua skenario dan tulis bukti ke evidence/. Perintah: python -m simulation.run"""
from __future__ import annotations

import json
import pathlib

from .scenarios import ALL

OUT = pathlib.Path(__file__).resolve().parent.parent / "evidence"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    results = [fn() for fn in ALL]
    (OUT / "scenario_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    wanted = {"429 (Retry-After: 3) -> 200", "503 x3", "401"}
    with (OUT / "telemetry_samples.jsonl").open("w", encoding="utf-8") as f:
        for r in results:
            if r["scenario"] in wanted:
                for e in r["attempt_events"] + [r["operation_event"]]:
                    f.write(json.dumps({"scenario": r["scenario"], **e}, ensure_ascii=False) + "\n")

    print("| Skenario | HTTP | Panggilan provider | Jeda terencana (s) | Tema? | usage_status | latency_ms |")
    print("|---|---|---|---|---|---|---|")
    for r in results:
        op = r["operation_event"]
        print(f"| {r['scenario']} | {r['http_status']} | {r['provider_calls']} | "
              f"{r['planned_delays_s'] or '-'} | {'ya' if r['themes_returned'] else 'tidak'} | "
              f"{op['usage_status']} | {op['latency_ms']} |")


if __name__ == "__main__":
    main()
