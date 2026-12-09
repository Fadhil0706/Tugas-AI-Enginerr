"""Lab 03 + final challenge: context window as a budget.

Pure arithmetic by default, no network:

    python context_budget.py --self-test      # assertions, no network, no writes
    python context_budget.py                  # deck scenario + 3 variations, writes lab03_budget.md
    python context_budget.py --demo --no-write

Network paths (need OLLAMA_API_KEY / --api-key):

    python context_budget.py --history-demo   # 3 chat turns, records prompt_eval_count growth
    python context_budget.py --ladder --yes   # filler prompts at 1000/2000/4000 tokens

--api-key and --model are accepted on every path (parsed by client.py).
"""

import argparse
import sys
import time

import client

CAVEAT = (
    "Total nyata perlu memperhitungkan formatting, overhead, dan batas model/API; "
    "sisa teoritis bukan berarti semua ruang tersedia untuk output."
)

FILLER_SENTENCE = "Stok gudang diperiksa setiap pagi oleh petugas jaga."


def plan_budget(
    *,
    system: int,
    history: list[int],
    question: int,
    context_limit: int,
    reserve_output: int = 500,
    overhead: int = 0,
) -> dict:
    """Split a context window into components and judge whether output fits."""
    history_total = sum(history)
    input_total = system + history_total + question
    available = context_limit - input_total - overhead
    slack = available - reserve_output
    if available < 0:
        verdict = "OVER"
    elif available < reserve_output:
        verdict = "TIGHT"
    else:
        verdict = "OK"
    return {
        "system": system,
        "history": history_total,
        "question": question,
        "input_total": input_total,
        "overhead": overhead,
        "context_limit": context_limit,
        "available": available,
        "reserve_output": reserve_output,
        "slack": slack,
        "verdict": verdict,
    }


def fit_history(history: list[tuple[str, int]], *, budget: int) -> dict:
    """Drop oldest messages until the kept history fits `budget` tokens.

    A single message larger than the budget is kept, not truncated, and
    kept_tokens > budget reports the overflow honestly.
    """
    kept = list(history)
    dropped: list[tuple[str, int]] = []
    kept_tokens = sum(tokens for _, tokens in kept)
    while kept and kept_tokens > budget:
        if len(kept) == 1:
            break  # never empty the history, never truncate a single message
        name, tokens = kept.pop(0)
        dropped.append((name, tokens))
        kept_tokens -= tokens
    return {
        "kept": [name for name, _ in kept],
        "dropped": [name for name, _ in dropped],
        "kept_tokens": kept_tokens,
        "dropped_tokens": sum(tokens for _, tokens in dropped),
    }


DECK = dict(system=300, history=[450, 450, 300], question=500, context_limit=3000, reserve_output=500)
def _scenarios() -> list[tuple[str, dict]]:
    return [
        ("deck", DECK),
        ("over", {**DECK, "context_limit": 1800}),
        ("tight", {**DECK, "reserve_output": 1100}),
        ("overhead", {**DECK, "overhead": 150}),
    ]


def _row(name: str, result: dict) -> str:
    return (
        f"| {name} | {result['system']} | {result['history']} | {result['question']} "
        f"| {result['input_total']} | {result['overhead']} | {result['context_limit']} "
        f"| {result['available']} | {result['reserve_output']} | {result['slack']} "
        f"| {result['verdict']} |"
    )


BUDGET_HEADER = (
    "| Scenario | System | History | Question | Input total | Overhead | Context limit "
    "| Available | Reserve output | Slack | Verdict |\n"
    "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |"
)


def _self_test() -> int:
    expected = {
        "deck": (2000, 1000, 500, "OK"),
        "over": (2000, -200, -700, "OVER"),
        "tight": (2000, 1000, -100, "TIGHT"),
        "overhead": (2000, 850, 350, "OK"),
    }
    failures = []
    for name, kwargs in _scenarios():
        result = plan_budget(**kwargs)
        print(
            f"case={name} input_total={result['input_total']} available={result['available']} "
            f"slack={result['slack']} verdict={result['verdict']}"
        )
        got = (result["input_total"], result["available"], result["slack"], result["verdict"])
        if got != expected[name]:
            failures.append((name, result, expected[name]))

    fitted = fit_history([("m1", 400), ("m2", 400), ("m3", 400)], budget=900)
    print(
        f"fit_history kept={fitted['kept']} kept_tokens={fitted['kept_tokens']} "
        f"dropped={fitted['dropped']} dropped_tokens={fitted['dropped_tokens']}"
    )
    if fitted["kept"] != ["m2", "m3"] or fitted["kept_tokens"] != 800 or fitted["dropped"] != ["m1"]:
        failures.append(("fit_history", fitted, {"kept": ["m2", "m3"], "kept_tokens": 800}))

    oversized = fit_history([("big", 1200)], budget=500)
    if oversized["kept_tokens"] != 1200 or oversized["kept"] != ["big"]:
        failures.append(("fit_history single oversized", oversized, "kept as-is"))

    if failures:
        for name, got, want in failures:
            print(f"FAIL case={name}\n  got  {got}\n  want {want}", file=sys.stderr)
        return 1
    print("SELF-TEST PASS")
    return 0


def _demo(out: str | None) -> int:
    rows = []
    payload = []
    for name, kwargs in _scenarios():
        result = plan_budget(**kwargs)
        rows.append(_row(name, result))
        payload.append((name, result))
        for key in ("input_total", "available", "slack", "verdict"):
            print(f"{name}.{key} = {result[key]}")
        print()

    table = "\n".join([BUDGET_HEADER, *rows])
    print(table)
    print()
    print(CAVEAT)

    fitted = fit_history(
        [("INV-204", 400), ("INV-205", 450), ("INV-206", 300)],
        budget=900,
    )
    print(
        f"\nfit_history(budget=900): kept={fitted['kept']} "
        f"({fitted['kept_tokens']} tokens), dropped={fitted['dropped']} "
        f"({fitted['dropped_tokens']} tokens)"
    )

    if out:
        doc = "\n".join(
            [
                "# Lab 03 — Context budget",
                "",
                "Deck scenario: instruction 300 + history 1200 + question 500 = 2000 input "
                "tokens against a 3000-token context window.",
                "",
                "## Component table",
                "",
                table,
                "",
                f"> {CAVEAT}",
                "",
                "## Drop order — fit_history",
                "",
                "```python",
                'fit_history([("INV-204", 400), ("INV-205", 450), ("INV-206", 300)], budget=900)',
                "```",
                "",
                f"- kept: {', '.join(fitted['kept'])} ({fitted['kept_tokens']} tokens)",
                f"- dropped: {', '.join(fitted['dropped'])} ({fitted['dropped_tokens']} tokens)",
                "",
                "Oldest entries go first; the newest messages are the ones most likely to be "
                "needed for the current question. A single message larger than the budget is "
                "kept, and kept_tokens > budget reports the overflow instead of truncating it.",
                "",
            ]
        )
        with open(out, "w", encoding="utf-8") as handle:
            handle.write(doc)
        print(f"wrote {out}")
    return 0


def _history_demo(out: str | None) -> int:
    messages = [{"role": "user", "content": "Sebutkan satu langkah memeriksa stok gudang."}]
    rows = []
    first = last = None
    for turn in (1, 2, 3):
        response = client.chat(messages)
        prompt_eval = int(response.get("prompt_eval_count", 0))
        cached = int(response.get("prompt_eval_cached_count", 0))
        evals = int(response.get("eval_count", 0))
        if first is None:
            first = prompt_eval
        last = prompt_eval
        rows.append((turn, prompt_eval, cached, evals, len(messages)))
        print(f"turn={turn} prompt_eval_count={prompt_eval} prompt_eval_cached_count={cached} eval_count={evals}")

        messages.append({"role": "assistant", "content": response["message"]["content"]})
        messages.append({"role": "user", "content": "Tambahkan satu langkah lain."})

    print(f"\nGROWTH: {first} -> {last}")

    table = "\n".join(
        [
            "| Turn | Messages sent | prompt_eval_count | prompt_eval_cached_count | eval_count |",
            "| ---: | ---: | ---: | ---: | ---: |",
            *[f"| {t} | {n} | {p} | {c} | {e} |" for t, p, c, e, n in rows],
        ]
    )
    print()
    print(table)

    if out:
        section = "\n".join(
            [
                "",
                "## Conversation growth — measured",
                "",
                table,
                "",
                f"GROWTH: {first} -> {last}. Every turn resends the whole conversation, so the "
                "input grows while the weights stay fixed. Caching the shared prefix does not "
                "reduce the conversation's logical size and is not learning.",
                "",
            ]
        )
        try:
            with open(out, encoding="utf-8") as handle:
                existing = handle.read()
        except FileNotFoundError:
            existing = "# Lab 03 — Context budget\n"
        if "## Conversation growth — measured" in existing:
            existing = existing.split("## Conversation growth — measured")[0].rstrip() + "\n"
        with open(out, "w", encoding="utf-8") as handle:
            handle.write(existing.rstrip() + "\n" + section)
        print(f"appended to {out}")
    return 0


def build_filler(target_tokens: int) -> str:
    """Repeat FILLER_SENTENCE until the text is at least target_tokens long."""
    try:
        import tiktoken

        enc = tiktoken.get_encoding("o200k_base")
        text = ""
        while len(enc.encode(text)) < target_tokens:
            text += FILLER_SENTENCE + " "
        ids = enc.encode(text)[:target_tokens]
        return enc.decode(ids)
    except Exception:
        text = (FILLER_SENTENCE + " ") * (target_tokens // 4 // 3 + 1)
        return text[: target_tokens * 4]


def _ladder(sizes: list[int], confirmed: bool, out: str | None) -> int:
    if not confirmed:
        print("Planned sizes (tokens): " + ", ".join(str(s) for s in sizes))
        print(f"Total calls: {len(sizes)}. Re-run with --yes to spend them.")
        return 0

    rows = []
    for target in sizes:
        text = build_filler(target)
        started = time.monotonic()
        try:
            counted = client.count_text(text)
        except RuntimeError as exc:
            print(f"target={target} ERROR: {exc}", file=sys.stderr)
            break
        elapsed = int((time.monotonic() - started) * 1000)
        rows.append((target, len(text), counted))
        print(
            f"{target} | {len(text)} | {counted['prompt_eval_count']} "
            f"| {counted['prompt_eval_cached_count']} | {counted['done_reason']} | {elapsed}"
        )

    if out and rows:
        table = "\n".join(
            [
                "",
                "## Ladder — measured server counts",
                "",
                "| Target | Chars | prompt_eval_count | prompt_eval_cached_count | done_reason |",
                "| ---: | ---: | ---: | ---: | --- |",
                *[
                    f"| {t} | {c} | {r['prompt_eval_count']} | {r['prompt_eval_cached_count']} | {r['done_reason']} |"
                    for t, c, r in rows
                ],
                "",
                "",
            ]
        )
        try:
            with open(out, encoding="utf-8") as handle:
                existing = handle.read()
        except FileNotFoundError:
            existing = "# Lab 03 — Context budget\n"
        marker = "## Ladder — measured server counts"
        if marker in existing:
            existing = existing.split(marker)[0].rstrip() + "\n"
        with open(out, "w", encoding="utf-8") as handle:
            handle.write(existing.rstrip() + "\n" + table)
        print(f"appended to {out}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compute context budgets for the Meeting 09 lab.",
        epilog="--api-key and --model are also accepted (handled by client.py).",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--demo", action="store_true", help="deck scenario + variations (default)")
    group.add_argument("--self-test", action="store_true", help="assert the arithmetic, no network")
    group.add_argument("--history-demo", action="store_true", help="3 chat turns, measured growth")
    group.add_argument("--ladder", action="store_true", help="measure fixed prompt sizes")
    parser.add_argument("--sizes", default="1000,2000,4000")
    parser.add_argument("--yes", action="store_true", help="confirm spending the ladder calls")
    parser.add_argument("--out", default="lab03_budget.md")
    parser.add_argument("--no-write", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        return _self_test()
    if args.history_demo:
        return _history_demo(None if args.no_write else args.out)
    if args.ladder:
        sizes = [int(part) for part in args.sizes.split(",") if part.strip()]
        return _ladder(sizes, args.yes, None if args.no_write else args.out)
    return _demo(None if args.no_write else args.out)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as exc:
        if "401" in str(exc):
            print("401 Unauthorized: API key invalid or expired", file=sys.stderr)
            raise SystemExit(2)
        raise
