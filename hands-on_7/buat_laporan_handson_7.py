"""Jalankan client Hands-on 7 dan simpan keluaran terminal ke Markdown."""

import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile


def main():
    folder = Path(__file__).resolve().parent
    client = folder / "client_handson_7.py"
    report = folder / "hands-on_7_report_cloud.md"
    if not client.is_file():
        print(f"File tidak ditemukan: {client}", file=sys.stderr)
        return 1
    if any(not os.environ.get(name, "").strip() for name in ("OLLAMA_API_KEY", "OLLAMA_MODEL")):
        print("Isi OLLAMA_API_KEY dan OLLAMA_MODEL, lalu jalankan dengan --env-file .env.", file=sys.stderr)
        return 1

    environment = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    # stderr tetap tampil di terminal. Hanya stdout yang masuk ke laporan.
    with subprocess.Popen(
        [sys.executable, "-u", str(client), "--live"],
        cwd=folder,
        env=environment,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    ) as process:
        lines = []
        for line in process.stdout:
            print(line, end="", flush=True)
            lines.append(line)
        exit_code = process.wait()

    markdown = "".join(lines)
    summary = re.search(r"^(\d+)/(\d+) kasus lulus\.$", markdown, re.MULTILINE)
    complete = (
        markdown.startswith("# ")
        and "## Lab 4" in markdown
        and summary is not None
    )
    test_failure = summary is not None and int(summary[1]) < int(summary[2])
    if not complete or (exit_code != 0 and not (exit_code == 1 and test_failure)):
        print("Laporan belum lengkap. Periksa pesan di terminal.", file=sys.stderr)
        return exit_code or 1

    markdown = markdown.replace(os.environ["OLLAMA_API_KEY"].strip(), "[DISAMARKAN]")
    # Ganti laporan lama hanya setelah hasil lengkap ditulis.
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as temp:
        pending = Path(temp.name)
        temp.write(markdown)
    try:
        pending.replace(report)
    finally:
        pending.unlink(missing_ok=True)
    print(f"\nLaporan tersimpan di {report}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
