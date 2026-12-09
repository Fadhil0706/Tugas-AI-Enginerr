# Applied AI Engineering | Meeting 09
## Hands-on Lab: Tokens, Model Internals, and the Context Budget

**Duration:** 120 minutes  
**Prerequisite:** A working Meeting 06–07 client that returns usage numbers.  
**Model:** Your existing Ollama Cloud model (`deepseek-v4.1-flash`, or set `OLLAMA_MODEL`).

> **What this lab is:** you will **measure** how text becomes tokens, compute a simple **context budget**, and see that a chat call **does not train** the model. The scripts are already written. Your job is to run them, read the numbers, and explain them in your own words.

---

## Words you will meet

| Word | Plain meaning |
|---|---|
| **Token** | A chunk of text the model reads. Not a word. `pagi` might be 2 tokens. |
| **Tokenizer** | The tool that cuts text into tokens. Fixed inside the model. |
| **Context window** | The maximum number of tokens the model can hold at once. |
| **Inference** | Using a trained model. Weights do not change. |
| **Training** | Changing the weights. Slow, expensive, not done by a chat request. |

## What you should be able to do

1. **Measure** the token count of the deck's four inputs.
2. Show why **counting words** is a bad way to estimate tokens.
3. **Compute a context budget** and say what fits.
4. Explain why a chat API call is **inference**, not training.

## Ground rules

- **Reuse** `meeting-09/client.py`. Do not rebuild the API call.
- **Never put your API key in the submission.**
- **Report measured numbers.** If you estimated, say "estimate."
- The server's `prompt_eval_count` is the truth. `tiktoken` is a local helper — **not** your model's tokenizer.
- Do not invent model output. Paste what you got, even if it looks wrong.

---

## The three ideas in this lab

| Idea | One-line version |
|---|---|
| Tokens ≠ words | `Rp125.000` is 1 word but 4 tokens. |
| Context window = a budget | System + history + question + answer must all fit. |
| Inference ≠ training | The model forgets nothing and learns nothing between calls. |

## Setup

```bash
cd meeting-09
export OLLAMA_API_KEY=ollama_xxx
python -c "from client import ask; print(ask([{'role':'user','content':'Reply with exactly: OK'}]))"
```

Optional, for Lab 04's offline step:

```bash
pip install tiktoken
```

If `tiktoken` cannot install, that is fine — the scripts say so and continue. Server counts still work.

> **Tip:** `--api-key` and `--model` work on all four scripts without being listed in `--help`.

---

## Scenario — warehouse assistant

Same warehouse project as Meeting 07. The assistant answers stock questions and must fit a fixed context window:

- **System prompt** — the assistant's rules.
- **History** — `INV-204` (3 monitors → Bandung), `INV-205` (2 keyboards → Jakarta), `INV-206` (1 mouse, date undecided).
- **Question** — what the user asks now.
- **Answer space** — room left for the reply.

---

## Lab 01 — Measure 4 inputs (25 min)

**Required.**

```bash
python token_probe.py
```

That one command measures 8 inputs and writes two reports. Inputs A–D are from the deck:

| Label | Text |
|---|---|
| A | `Selamat pagi, apa kabar?` |
| B | `Good morning, how are you?` |
| C | `def total(a,b): return a+b` |
| D | `Harga: Rp125.000   ✅` |

The other four (`ID_TECH`, `EN_TECH`, `CODE`, `WS`) are extra comparisons.

**Look at the table, then answer in `lab01_tokenization.md` under `## Analysis`:**

1. Which input needs the **most tokens per word**? Why?
2. Compare `ID_TECH` and `EN_TECH`. They say the same thing — which is cheaper in tokens?
3. Why is the `tiktoken` number sometimes different from the server number? (One sentence.)

**Which column to use:** `Tokens (server, corrected)`. That is the real count. The `raw` column only shows the correction; the `tiktoken` column is for illustrating splits.

---

## Lab 02 — Why counting words fails (10 min)

**Required.**

`token_probe.py` already wrote `lab02_word_vs_token.md`. It compares two popular guesses against the real count:

```
guess 1:  tokens ≈ words / 1.33
guess 2:  tokens ≈ chars / 4
```

**Answer two questions** under `## Analysis`:

1. Which input has the **biggest error**, and was the guess too high or too low?
2. In one sentence: why can't we just count words?

**Key point:** both guesses ignore punctuation, spaces, and split words — and all three cost tokens.

---

## Lab 03 — Context budget (20 min)

**Required.**

**Step 1 — the arithmetic by hand.** The deck example:

```
system 300 + history 1200 + question 500 = 2000 input tokens
window 3000 - 2000 = 1000 left
1000 left - 500 reserved for the answer = 500 spare   → OK
```

**Step 2 — check your math with code** (no network, no key):

```bash
python context_budget.py --self-test
python context_budget.py --demo
```

Three verdicts you will see:

| Verdict | Meaning |
|---|---|
| `OK` | Input fits and there is room for the answer. |
| `TIGHT` | Input fits, but the answer has little room. |
| `OVER` | Input alone is too big. Something must be dropped. |

**Step 3 — watch a chat grow** (3 calls):

```bash
python context_budget.py --history-demo
```

**Step 4 — measure fixed sizes** (3 calls):

```bash
python context_budget.py --ladder --yes
```

**Answer in `lab03_budget.md`:**

1. What is the `GROWTH:` line? Why does the input grow each turn?
2. What does `prompt_eval_cached_count` mean — and is caching the same as learning?
3. Which verdict (`OK` / `TIGHT` / `OVER`) would your warehouse assistant get with a 3000-token window?

**Reminder:** caching saves work. It does not teach the model anything.

---

## Lab 04 — Token IDs and attention (20 min)

**Step 1 — offline, no key needed:**

```bash
python inference_probe.py --token-ids
```

You will see the same text as pieces and numbers, in two different vocabularies. **A token ID is a row number in the tokenizer's table** — nothing more.

**Step 2 — one or two model probes:**

```bash
python inference_probe.py --pronoun        # 2 calls: "dia" points to a name in context
python inference_probe.py --false-premise  # 1 call: writes lab04_attention_claims.md
```

`--false-premise` asks the model to justify something false (that attention guarantees truth). Then fill the audit table: for each sentence the model produced, mark it `SUPPORTED`, `NOT IN DECK`, or `CONTRADICTS DECK`.

**Answer:** in one sentence — does attention check facts? What does it actually do?

---

## Lab 05 — Inference, not training (15 min)

**Required.** 3 calls:

```bash
python inference_probe.py --memory
```

Three calls: (1) tell the model your name, (2) ask in a **fresh** message list, (3) ask again with the first conversation resent.

**Answer in `lab05_inference.md` under `## Interpretation`:**

1. What stays the same across the three calls? (Weights.)
2. What changes? (The text you resend.)
3. Why does call 3 know your name but call 2 does not?

---

## Guided lab — Draw the journey (10 min)

Make `meeting-09/diagram.md` with a Mermaid `flowchart LR`:

```
Text → Tokens → Token IDs → Embeddings (+ position) → Transformer (attention + feed-forward) → Logits → Output token → repeat
```

Mark two things on it: where the **context window** limits the space, and where **attention** connects tokens.

Then write **120–200 words** titled `## EXPLAIN`: why a chat call is inference, what stays fixed, what changes.

```mermaid
flowchart LR
    T[Text] --> TK[Tokens] --> ID[Token IDs] --> E[Embeddings + position]
    E --> B[Transformer<br/>attention + feed-forward]
    B --> L[Logits] --> O[Output token] --> A[Append and repeat]
    A -.->|context window bounds this| B
```

*Skeleton only — your version needs the annotations and the `EXPLAIN` text.*

---

## Final challenge — Budget planner (20 min)

Write `meeting-09/context_budget_results.md`. Use `plan_budget` for three cases:

| Case | System | History | Question | Window | Reserve | Expected |
|---|---:|---:|---:|---:|---:|---|
| Deck example | 300 | 1200 | 500 | 3000 | 500 | `OK` |
| Warehouse, bigger window | 300 | 1200 | 500 | 8000 | 1000 | `OK` |
| Too small | 300 | 1200 | 500 | 1500 | 500 | `OVER` |

Then run `fit_history` on `[("INV-204", 400), ("INV-205", 450), ("INV-206", 300)]` with budget `900`, and record what is kept and what is dropped.

Finish with **5 sentences** advising the warehouse assistant: what you keep, what you drop, and why. Keeping the system prompt and the newest messages, dropping the finished `INV-204`, is a reasonable answer — but use your own numbers.

---

## Knowledge check

1–2 sentences each.

1. Mengapa jumlah kata tidak sama dengan jumlah token?
2. Apa bedanya token ID dengan embedding?
3. Mengapa attention bukan bukti kebenaran jawaban?
4. Saat chat API dipanggil, training atau inference?

---

## Schedule (120 minutes)

| Time | Activity |
|---:|---|
| 0–10 min | Setup, confirm the client works |
| 10–35 min | Lab 01: measure 4 inputs |
| 35–45 min | Lab 02: why word counting fails |
| 45–65 min | Lab 03: context budget |
| 65–80 min | Lab 04: token IDs and attention |
| 80–90 min | Lab 05: inference, not training |
| 90–100 min | Draw the diagram |
| 100–120 min | Final challenge |

## Deliverables

```text
meeting-09/
├── client.py                (provided)
├── token_probe.py           (provided)
├── context_budget.py        (provided)
├── inference_probe.py       (provided)
├── lab01_tokenization.md
├── lab02_word_vs_token.md
├── lab03_budget.md
├── lab04_attention_claims.md
├── lab05_inference.md
├── diagram.md
└── context_budget_results.md
```

## How many API calls

| Lab | Calls |
|---|---:|
| Lab 01 | 9 (1 calibration + 8 inputs) |
| Lab 03 | 6 (3 history + 3 ladder) |
| Lab 04 | 1 (`--false-premise`) |
| Lab 05 | 3 (`--memory`) |
| **Total** | **19** |

`--token-ids`, `--demo`, and `--self-test` are free — no network. If a call returns `401`, fix your key; do not invent a result.

## Checklist

- [ ] `lab01_tokenization.md` has real counts for A–D and answers the 3 questions.
- [ ] `lab02_word_vs_token.md` names the worst estimate and the direction of the error.
- [ ] `lab03_budget.md` shows the budget table, the `GROWTH` line, and the caching answer.
- [ ] `lab04_attention_claims.md` has every row filled with a status.
- [ ] `lab05_inference.md` explains why call 3 remembers and call 2 does not.
- [ ] `diagram.md` has annotations and 120–200 words of `## EXPLAIN`.
- [ ] `context_budget_results.md` has 3 cases, the drop order, and 5 sentences of advice.
- [ ] No API key anywhere in the submission.
- [ ] Measured numbers are labelled measured.

## References

- Meeting 09 deck: `Bootcamp 09 Applied AI Engineering.pdf`
- https://docs.ollama.com/api/generate
- https://docs.ollama.com/api/chat
- https://docs.ollama.com/context-length

**Instructor note:** keep the scope here. No temperature, top-p, or model comparison (that is Meeting 10). No embeddings API, no RAG. This lab answers one question: *how much room does my prompt take, and what happens when it does not fit?*
