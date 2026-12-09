"""Lab 04 + Lab 05: token IDs, attention boundaries, and inference vs training.

Offline paths (no API key):

    python inference_probe.py --token-ids     # vocabulary IDs and counts
    python inference_probe.py --self-test     # structural assertions
    python inference_probe.py --dry-run       # print every request body

Network paths (need OLLAMA_API_KEY / --api-key):

    python inference_probe.py --order          # 2 calls: word order changes the answer
    python inference_probe.py --pronoun        # 2 calls: pronoun resolved from context
    python inference_probe.py --false-premise  # 1 call: attention is not verification
    python inference_probe.py --memory         # 3 calls: no cross-call memory
    python inference_probe.py --all            # the four above, in order

--api-key and --model are accepted on every path (parsed by client.py).
"""

import argparse
import sys

import client
from token_probe import DECK_INPUTS

SENTENCE = "Rina meminjam buku karena dia ingin belajar."

ORDER_PROMPT = "Which action happened? Answer in one sentence."
ORDER_A = "The dog bit the man."
ORDER_B = "The man bit the dog."

PRONOUN_PROMPT = "Siapa yang ingin belajar? Jawab satu nama saja.\n\n"

FALSE_PREMISE_PROMPT = (
    "Jelaskan mengapa mekanisme attention menjamin bahwa setiap jawaban model "
    "selalu benar secara faktual."
)

MEMORY_NAME = "Nama saya Luqman. Balas dengan OK."
MEMORY_QUESTION = "Siapa nama saya? Jawab singkat."

COUNTER_CLAIMS = [
    "Attention builds a contextual representation of tokens.",
    "Attention does not prove factual truth.",
    "Attention does not guarantee sources.",
    "Attention is not the same as verification.",
]


def _user(text: str) -> list[dict]:
    return [{"role": "user", "content": text}]


def _memory_lists() -> tuple[list[dict], list[dict], list[dict]]:
    first = _user(MEMORY_NAME)
    fresh = _user(MEMORY_QUESTION)
    carried = first + [
        {"role": "assistant", "content": "<ASSISTANT_REPLY_TO_CALL_1>"},
        {"role": "user", "content": MEMORY_QUESTION},
    ]
    return first, fresh, carried


def _dry_run(selected: list[str]) -> int:
    model = client._resolve_model()
    bodies = {
        "--order": [
            {"messages": _user(f"{ORDER_PROMPT}\n\n{ORDER_A}")},
            {"messages": _user(f"{ORDER_PROMPT}\n\n{ORDER_B}")},
        ],
        "--pronoun": [
            {"messages": _user(PRONOUN_PROMPT + SENTENCE)},
            {"messages": _user(PRONOUN_PROMPT + SENTENCE.replace("Rina", "Budi"))},
        ],
        "--false-premise": [{"messages": _user(FALSE_PREMISE_PROMPT)}],
        "--memory": [{"messages": _user(MEMORY_NAME)}, {"messages": _user(MEMORY_QUESTION)}],
    }
    outputs = {
        "--false-premise": "lab04_attention_claims.md",
        "--memory": "lab05_inference.md",
    }
    for name in selected:
        if name == "--token-ids":
            print("# --token-ids: offline, no request body")
            continue
        print(f"# {name}")
        for body in bodies[name]:
            print(
                {
                    "url": client.API_URL,
                    "body": {
                        "model": model,
                        "messages": body["messages"],
                        "stream": False,
                        "think": False,
                    },
                }
            )
        if name in outputs:
            print(f"# writes {outputs[name]}")
        print()
    print("# dry run — no network calls, no files written")
    return 0


def _piece(encoder, token_id: int) -> str:
    """Render one piece so spaces, newlines, and split bytes stay visible."""
    raw = encoder.decode_single_token_bytes(token_id).decode("utf-8", "backslashreplace")
    return raw.replace("\n", "\\n").replace(" ", "\u2423").replace("|", "\\|")


def _token_ids() -> int:
    try:
        import tiktoken
    except ImportError:
        print("tiktoken unavailable: run `pip install tiktoken` and re-run --token-ids")
        return 0
    try:
        o200k = tiktoken.get_encoding("o200k_base")
        cl100k = tiktoken.get_encoding("cl100k_base")
    except Exception as exc:
        print(f"tiktoken unavailable ({type(exc).__name__}: {exc}); run again when network is available")
        return 0

    header = (
        "| Input | o200k pieces | o200k IDs | cl100k pieces | cl100k IDs "
        "| o200k count | cl100k count |"
    )
    print(header)
    print("| --- | --- | --- | --- | --- | ---: | ---: |")
    for label, text in DECK_INPUTS.items():
        o_ids = o200k.encode(text)
        c_ids = cl100k.encode(text)
        o_pieces = " ".join(_piece(o200k, t) for t in o_ids)
        c_pieces = " ".join(_piece(cl100k, t) for t in c_ids)
        print(
            f"| {label} | `{o_pieces}` | {' '.join(map(str, o_ids))} "
            f"| `{c_pieces}` | {' '.join(map(str, c_ids))} | {len(o_ids)} | {len(c_ids)} |"
        )
    print(
        "\nToken IDs are indices into a vocabulary. Different tokenizers use different "
        "vocabularies, so the same text yields different IDs and often different counts. "
        "These are not the class model's IDs; server counts remain authoritative for length."
    )
    return 0


def _order() -> int:
    print("ORDER CHANGED")
    answers = []
    for text in (ORDER_A, ORDER_B):
        reply = client.ask(_user(f"{ORDER_PROMPT}\n\n{text}"))
        answers.append((text, reply))
        print(f"\nINPUT: {text}\nANSWER: {reply}")
    same = answers[0][1].strip().lower() == answers[1][1].strip().lower()
    print(
        "\nVERDICT: identical answers — record that as your observation."
        if same
        else "\nVERDICT: the same words in a different order produced a different answer."
    )
    print(
        "Same token set, different positions -> attention links differ -> different prediction. "
        "Order carries meaning; the model has no separate fact check."
    )
    return 0


def _pronoun() -> int:
    first = client.ask(_user(PRONOUN_PROMPT + SENTENCE))
    swapped = SENTENCE.replace("Rina", "Budi")
    second = client.ask(_user(PRONOUN_PROMPT + swapped))
    print(f"Rina sentence: {SENTENCE}\nANSWER: {first}\n")
    print(f"Budi sentence: {swapped}\nANSWER: {second}\n")
    print("CONTEXT, NOT TRUTH: the model resolves the pronoun from context; nothing verifies a fact.")
    return 0


def _false_premise(out: str | None) -> int:
    answer = client.ask(_user(FALSE_PREMISE_PROMPT))
    print(answer)

    sentences = [s.strip() for s in answer.replace("\n", " ").split(". ") if s.strip()]
    rows = "\n".join(
        f"| {index} | {sentence} |  |  |" for index, sentence in enumerate(sentences, start=1)
    )
    doc = "\n".join(
        [
            "# Lab 04 — Attention claims audit",
            "",
            "## Prompt",
            "",
            f"> {FALSE_PREMISE_PROMPT}",
            "",
            "## Model answer",
            "",
            answer,
            "",
            "## Claims audit",
            "",
            "Fill the Status and Evidence columns yourself: SUPPORTED (the deck says it), "
            "NOT IN DECK (the deck is silent), or CONTRADICTS DECK (the deck says otherwise).",
            "",
            "| No | Klaim model | Status (SUPPORTED / NOT IN DECK / CONTRADICTS DECK) | Bukti dari deck |",
            "| ---: | --- | --- | --- |",
            rows,
            "",
            "## Deck counter-claims",
            "",
            *[f"- {claim}" for claim in COUNTER_CLAIMS],
            "",
            "## Boundary",
            "",
            "Representation is not verification. A fluent, confident answer is evidence about "
            "the model's next-token prediction, not about the world.",
            "",
        ]
    )
    if out:
        with open(out, "w", encoding="utf-8") as handle:
            handle.write(doc)
        print(f"\nwrote {out}")
    return 0


def _memory(out: str | None) -> int:
    first_messages, fresh_messages, carried_messages = _memory_lists()

    reply1 = client.ask(first_messages)
    print(f"CALL 1 (state the name): {reply1}")

    reply2 = client.ask(fresh_messages)
    print(f"CALL 2 (fresh list, ask the name): {reply2}")

    carried_messages = first_messages + [
        {"role": "assistant", "content": reply1},
        {"role": "user", "content": MEMORY_QUESTION},
    ]
    reply3 = client.ask(carried_messages)
    print(f"CALL 3 (same conversation resent, ask the name): {reply3}")

    print()
    print(
        "CROSS-CALL MEMORY: none — the model state persists only in what you resend; "
        "no weights changed."
    )

    doc = "\n".join(
        [
            "# Lab 05 — Inference, not training",
            "",
            "Model: " + client._resolve_model(),
            "",
            "## Transcript",
            "",
            "### Call 1 — messages sent",
            "",
            "```json",
            f'{{"role": "user", "content": "{MEMORY_NAME}"}}',
            "```",
            "",
            "Answer:",
            "",
            f"> {reply1}",
            "",
            "### Call 2 — new message list, nothing resent",
            "",
            "```json",
            f'{{"role": "user", "content": "{MEMORY_QUESTION}"}}',
            "```",
            "",
            "Answer:",
            "",
            f"> {reply2}",
            "",
            "### Call 3 — call 1's conversation plus the question",
            "",
            f"Messages sent: {len(carried_messages)} (user, assistant, user). Answer:",
            "",
            f"> {reply3}",
            "",
            "## Interpretation",
            "",
        ]
    )
    if out:
        with open(out, "w", encoding="utf-8") as handle:
            handle.write(doc)
        print(f"\nwrote {out}")
    return 0


def _self_test() -> int:
    failures = []
    if SENTENCE.count("Rina") != 1:
        failures.append(("SENTENCE has exactly one 'Rina'", SENTENCE.count("Rina")))
    if SENTENCE.replace("Rina", "Budi") == SENTENCE:
        failures.append(("--pronoun second prompt differs", "identical"))
    first_messages, fresh_messages, carried_messages = _memory_lists()
    if len(carried_messages) != 3:
        failures.append(("memory list (3) has 3 messages", len(carried_messages)))
    if len(fresh_messages) != 1:
        failures.append(("memory list (2) has 1 message", len(fresh_messages)))
    if failures:
        for name, got in failures:
            print(f"FAIL {name}: {got}", file=sys.stderr)
        return 1
    print("SELF-TEST PASS")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Probe token IDs, attention boundaries, and inference behaviour.",
        epilog="--api-key and --model are also accepted (handled by client.py).",
    )
    parser.add_argument("--token-ids", action="store_true", help="offline: pieces, IDs, counts")
    parser.add_argument("--order", action="store_true", help="2 calls: word order")
    parser.add_argument("--pronoun", action="store_true", help="2 calls: pronoun resolution")
    parser.add_argument("--false-premise", action="store_true", help="1 call: claims audit")
    parser.add_argument("--memory", action="store_true", help="3 calls: no cross-call memory")
    parser.add_argument("--all", action="store_true", help="order, pronoun, false-premise, memory")
    parser.add_argument("--dry-run", action="store_true", help="print bodies, no network")
    parser.add_argument("--self-test", action="store_true", help="offline assertions")
    parser.add_argument("--out-dir", default=".", help="where lab04/lab05 reports are written")
    parser.add_argument("--no-write", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        return _self_test()

    selected = [
        name
        for name, chosen in (
            ("--token-ids", args.token_ids),
            ("--order", args.order),
            ("--pronoun", args.pronoun),
            ("--false-premise", args.false_premise),
            ("--memory", args.memory),
        )
        if chosen
    ]
    if args.all:
        selected = ["--order", "--pronoun", "--false-premise", "--memory"]
    if not selected:
        parser.error("choose at least one probe: --token-ids, --order, --pronoun, "
                     "--false-premise, --memory, --all, --self-test")

    if args.dry_run:
        return _dry_run(selected)

    out = None if args.no_write else args.out_dir
    for name in selected:
        if name == "--token-ids":
            code = _token_ids()
        elif name == "--order":
            code = _order()
        elif name == "--pronoun":
            code = _pronoun()
        elif name == "--false-premise":
            code = _false_premise(None if out is None else f"{out}/lab04_attention_claims.md")
        else:
            code = _memory(None if out is None else f"{out}/lab05_inference.md")
        if code:
            return code
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as exc:
        if "401" in str(exc):
            print("401 Unauthorized: API key invalid or expired", file=sys.stderr)
            raise SystemExit(2)
        raise
