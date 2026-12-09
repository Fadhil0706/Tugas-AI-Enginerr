"""Lab 01 + Lab 02: measure tokenization of the deck's four inputs.

    python token_probe.py                    # measure 8 inputs, write both reports
    python token_probe.py --dry-run          # print payloads, no network
    python token_probe.py --limit 2          # first two inputs only
    python token_probe.py --no-write         # print tables, write no files

Key and model come from client.py: OLLAMA_API_KEY / --api-key, and
OLLAMA_MODEL / --model. Both flags are accepted by this script without being
declared here, because client.py parses them out of sys.argv.
"""

import argparse
import sys

import client

DECK_INPUTS = {
    "A": "Selamat pagi, apa kabar?",
    "B": "Good morning, how are you?",
    "C": "def total(a,b): return a+b",
    "D": "Harga: Rp125.000   ✅",
}

CONTRAST_INPUTS = {
    "ID_TECH": "Sistem tidak dapat terhubung ke basis data karena konfigurasi jaringan berubah pada pukul 09.00 WIB.",
    "EN_TECH": "The system cannot connect to the database because the network configuration changed at 09:00 WIB.",
    "CODE": 'def total_price(items):\n    total = sum(x["price"] * x["qty"] for x in items)\n    return round(total, 2)\n',
    "WS": "Harga: Rp125.000" + " " * 15 + "✅",
}

LABELS = list(DECK_INPUTS) + list(CONTRAST_INPUTS)

WORDS_PER_TOKEN = 1.33
CHARS_PER_TOKEN = 4

HINT = "tiktoken unavailable: run `pip install tiktoken`; continuing with server counts only"

_cache: dict[str, dict] = {}


def _piece(encoder, token_id: int) -> str:
    """Render one tiktoken piece with spaces visible, split bytes escaped."""
    raw = encoder.decode_single_token_bytes(token_id).decode("utf-8", "backslashreplace")
    return raw.replace("\n", "\\n").replace(" ", "\u2423")


def load_encoder(name: str = "o200k_base"):
    """Return a tiktoken encoder, or None when tiktoken/fetch is unavailable."""
    try:
        import tiktoken
    except ImportError:
        print(HINT)
        return None
    try:
        return tiktoken.get_encoding(name)
    except Exception as exc:  # network fetch of BPE ranks can fail
        print(f"tiktoken unavailable ({type(exc).__name__}: {exc}); continuing with server counts only")
        return None


def measure(text: str, offset: int, enc, label: str | None = None) -> dict:
    """Measure one text. Server count is authoritative; tiktoken is a second opinion."""
    if label is None:
        label = text[:20]
    if label not in _cache:
        _cache[label] = client.count_text(text)
    counted = _cache[label]

    raw = counted["prompt_eval_count"]
    corrected = max(0, raw - offset)
    pieces = None
    tiktoken_count = None
    if enc is not None:
        ids = enc.encode(text)
        tiktoken_count = len(ids)
        pieces = [_piece(enc, t) for t in ids][:20]

    words = len(text.split())
    return {
        "label": label,
        "text": text,
        "method": counted["method"],
        "server_raw": raw,
        "server_corrected": corrected,
        "tiktoken": tiktoken_count,
        "words": words,
        "chars": len(text),
        "tokens_per_word": round(corrected / words, 2) if words else None,
        "segments": pieces,
    }


def _cell(text: str) -> str:
    """Escape text for one markdown table cell."""
    escaped = (
        text.replace("\\", "\\\\")
        .replace("\r", "\\r")
        .replace("\n", "\\n")
        .replace("\t", "\\t")
        .replace("|", "\\|")
    )
    return f"`{escaped}`" if escaped.strip() else f'"{escaped}"'


def _num(value, digits: int = 0) -> str:
    if value is None:
        return "n/a"
    if digits:
        return f"{value:.{digits}f}"
    return str(value)


def _error_row(label: str, text: str, message: str) -> dict:
    return {
        "label": label,
        "text": text,
        "method": "ERROR",
        "server_raw": None,
        "server_corrected": None,
        "tiktoken": None,
        "words": len(text.split()),
        "chars": len(text),
        "tokens_per_word": None,
        "segments": None,
        "error": message,
    }


def render_table(rows: list[dict], encoder_name: str = "o200k") -> str:
    header = (
        "| Input | Text (escaped) | Tokens (server, corrected) | Tokens (server, raw) "
        f"| Tokens (tiktoken {encoder_name}) | Words | Chars | Tokens/word |"
    )
    lines = [header, "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in rows:
        if row.get("error"):
            lines.append(
                f"| {row['label']} | {_cell(row['text'])} | ERROR: {_cell(row['error'])} "
                "| - | - | - | - | - |"
            )
            continue
        lines.append(
            "| {label} | {text} | {corrected} | {raw} | {tik} | {words} | {chars} | {tpw} |".format(
                label=row["label"],
                text=_cell(row["text"]),
                corrected=_num(row["server_corrected"]),
                raw=_num(row["server_raw"]),
                tik=_num(row["tiktoken"]),
                words=_num(row["words"]),
                chars=_num(row["chars"]),
                tpw=_num(row["tokens_per_word"], 2),
            )
        )
    return "\n".join(lines)


def _error_pct(predicted: float | None, measured: int | None) -> str:
    if predicted is None or not measured:
        return "n/a"
    return f"{(predicted - measured) / measured * 100:.1f}"


def render_estimates(rows: list[dict]) -> str:
    header = (
        "| Input | Words | Predicted (words x 1.33) | Predicted (chars / 4) "
        "| Measured (server, corrected) | Error % (words) | Error % (chars) |"
    )
    lines = [header, "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in rows:
        if row.get("error"):
            lines.append(
                f"| {row['label']} | {row['words']} | - | - | ERROR: {_cell(row['error'])} | - | - |"
            )
            continue
        words = row["words"]
        chars = row["chars"]
        measured = row["server_corrected"]
        pred_words = words / WORDS_PER_TOKEN if words else None
        pred_chars = chars / CHARS_PER_TOKEN if chars else None
        lines.append(
            "| {label} | {words} | {pw} | {pc} | {m} | {ew} | {ec} |".format(
                label=row["label"],
                words=words,
                pw=_num(pred_words, 2),
                pc=_num(pred_chars, 2),
                m=_num(measured),
                ew=_error_pct(pred_words, measured),
                ec=_error_pct(pred_chars, measured),
            )
        )
    return "\n".join(lines)


def _lab01_doc(rows: list[dict], encoder_name: str, offset: int, method_seen: str) -> str:
    parts = [
        "# Lab 01 — Tokenization of the deck's 4 inputs",
        "",
        f"Server count method: `{method_seen}`. Calibration offset removed: {offset} token(s).",
        "",
        "## Measurements",
        "",
        render_table(rows, encoder_name),
        "",
        "### Segmentation (first 20 pieces)",
        "",
        "tiktoken pieces — not the class model's tokenizer; server counts are authoritative for length.",
        "",
    ]
    for row in rows:
        if row.get("segments"):
            parts.append(f"- **{row['label']}**: " + " ".join(f"`{p}`" for p in row["segments"]))
        elif row.get("error"):
            parts.append(f"- **{row['label']}**: unavailable (measurement failed: {row['error']})")
        else:
            parts.append(f"- **{row['label']}**: unavailable (tiktoken not installed)")
    parts += ["", "## Analysis", ""]
    return "\n".join(parts)


def _lab02_doc(rows: list[dict]) -> str:
    return "\n".join(
        [
            "# Lab 02 — Why word-based estimates fail",
            "",
            f"Prediction A: `tokens ≈ words / {WORDS_PER_TOKEN}` (1.33 words per token).",
            f"Prediction B: `tokens ≈ chars / {CHARS_PER_TOKEN}`.",
            "Error % = `(predicted - measured) / measured * 100`; positive means the estimate over-counted.",
            "",
            render_estimates(rows),
            "",
            "## Analysis",
            "",
        ]
    )


def _dry_run(labels: list[str]) -> int:
    model = client._resolve_model()
    print(f"# dry run — model {model}, {len(labels)} labels, no network calls")
    print("\n## calibration request")
    print(
        {
            "url": client.GENERATE_URL,
            "body": {
                "model": model,
                "prompt": "a",
                "raw": True,
                "stream": False,
                "think": False,
                "options": {"num_predict": 1},
            },
        }
    )
    for label in labels:
        text = {**DECK_INPUTS, **CONTRAST_INPUTS}[label]
        print(f"\n## label {label}")
        print(
            {
                "url": client.GENERATE_URL,
                "body": {
                    "model": model,
                    "prompt": text,
                    "raw": True,
                    "stream": False,
                    "think": False,
                    "options": {"num_predict": 1},
                },
            }
        )
    print(f"\nlabels: {', '.join(labels)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Measure token counts for the Meeting 09 deck inputs.",
        epilog="--api-key and --model are also accepted (handled by client.py).",
    )
    parser.add_argument("--dry-run", action="store_true", help="print payloads, no network")
    parser.add_argument("--limit", type=int, default=None, help="measure the first N labels only")
    parser.add_argument("--out", default="lab01_tokenization.md")
    parser.add_argument("--out2", default="lab02_word_vs_token.md")
    parser.add_argument("--no-write", action="store_true", help="print only, write no files")
    parser.add_argument("--encoder", default="o200k_base", choices=["o200k_base", "cl100k_base"])
    args = parser.parse_args()

    labels = LABELS[: args.limit] if args.limit else LABELS
    if args.dry_run:
        return _dry_run(labels)

    enc = load_encoder(args.encoder)
    offset = client.calibrate()
    inputs = {**DECK_INPUTS, **CONTRAST_INPUTS}

    rows = []
    failures = 0
    for label in labels:
        text = inputs[label]
        try:
            rows.append(measure(text, offset, enc, label=label))
        except RuntimeError as exc:
            if "401" in str(exc):
                raise
            failures += 1
            rows.append(_error_row(label, text, str(exc)))

    encoder_name = args.encoder.replace("_base", "")
    table1 = render_table(rows, encoder_name)
    table2 = render_estimates(rows)
    print(table1)
    print()
    print(table2)

    if not args.no_write:
        method_seen = next((r["method"] for r in rows if not r.get("error")), "unknown")
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(_lab01_doc(rows, encoder_name, offset, method_seen))
        with open(args.out2, "w", encoding="utf-8") as handle:
            handle.write(_lab02_doc(rows))
        print(f"\nwrote {args.out} and {args.out2}")

    return 1 if failures else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as exc:
        if "401" in str(exc):
            print("401 Unauthorized: API key invalid or expired", file=sys.stderr)
            raise SystemExit(2)
        raise
