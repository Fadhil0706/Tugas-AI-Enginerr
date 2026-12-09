"""Measurement client for Meeting 09 (tokens, model internals, context budget).

Reuses the class pattern: OLLAMA_API_KEY from the environment, with a
--api-key fallback parsed out of sys.argv. Every probe script in this folder
imports this module, so --api-key and --model work on any of them without
redeclaring the flags:

    python token_probe.py --api-key ollama_xxx
    OLLAMA_MODEL=some-model python context_budget.py --history-demo

Only `requests` is required. `tiktoken` is optional and never imported here.
"""

import argparse
import os
import sys

import requests

API_URL = "https://ollama.com/api/chat"
GENERATE_URL = "https://ollama.com/api/generate"
MODEL = os.environ.get("OLLAMA_MODEL", "deepseek-v4.1-flash")

TIMEOUT = 180

_MISSING_KEY = (
    "Set OLLAMA_API_KEY or pass --api-key "
    "(the Meeting 04 class key has expired)"
)


def _parse_known() -> argparse.Namespace:
    """Parse only --api-key/--model, ignoring every other script's flags."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--model", default=None)
    args, _unknown = parser.parse_known_args()
    return args


def _resolve_model() -> str:
    """OLLAMA_MODEL env wins, then --model, then the module default."""
    env_model = os.environ.get("OLLAMA_MODEL")
    if env_model:
        return env_model
    cli_model = _parse_known().model
    return cli_model or MODEL


def _get_api_key() -> str:
    """OLLAMA_API_KEY env, else --api-key; exit 2 with a clear message."""
    key = os.environ.get("OLLAMA_API_KEY")
    if key:
        return key
    key = _parse_known().api_key
    if not key:
        print(_MISSING_KEY, file=sys.stderr)
        raise SystemExit(2)
    return key


def _post(url: str, payload: dict) -> dict:
    """POST JSON, return decoded body. Translates transport errors to RuntimeError."""
    api_key = _get_api_key()
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    def send(body: dict):
        return requests.post(url, headers=headers, json=body, timeout=TIMEOUT)

    try:
        response = send(payload)
        if response.status_code == 400 and "think" in payload:
            # Cloud models may reject think:false; retry once without it.
            body = response.text or ""
            if "think" in body:
                fallback = {k: v for k, v in payload.items() if k != "think"}
                response = send(fallback)
        if response.status_code == 401:
            raise RuntimeError("401 Unauthorized: API key invalid or expired")
        response.raise_for_status()
        return response.json()
    except RuntimeError:
        raise
    except requests.HTTPError as exc:
        detail = ""
        try:
            detail = exc.response.text[:300]
        except Exception:  # pragma: no cover - body already consumed
            pass
        raise RuntimeError(f"HTTP {exc.response.status_code}: {detail}") from exc
    except requests.Timeout as exc:
        raise RuntimeError(f"timeout after {TIMEOUT}s at {url}") from exc
    except requests.RequestException as exc:
        raise RuntimeError(f"connection error at {url}: {exc}") from exc


def chat(messages: list[dict], **options) -> dict:
    """One non-streaming /api/chat call. Returns the full response JSON."""
    payload = {
        "model": _resolve_model(),
        "messages": messages,
        "stream": False,
        "think": False,
        **options,
    }
    return _post(API_URL, payload)


def ask(messages: list[dict], **options) -> str:
    """Convenience wrapper: the assistant text only."""
    return chat(messages, **options)["message"]["content"]


def count_text(text: str) -> dict:
    """Measure the token length of `text` on the server.

    Uses /api/generate with raw:True so no chat template is applied: the count
    is the text (plus at most one BOS/prefix token). Falls back to /api/chat
    with a single user message when the generate endpoint refuses `raw`.
    """
    payload = {
        "model": _resolve_model(),
        "prompt": text,
        "raw": True,
        "stream": False,
        "think": False,
        "options": {"num_predict": 1},
    }
    try:
        data = _post(GENERATE_URL, payload)
        method = "generate"
    except RuntimeError as exc:
        message = str(exc)
        refused = message.startswith(("HTTP 400", "HTTP 404")) and (
            "raw" in message or "generate" in message
        )
        if not refused:
            raise
        data = _post(
            API_URL,
            {
                "model": _resolve_model(),
                "messages": [{"role": "user", "content": text}],
                "stream": False,
                "think": False,
                "options": {"num_predict": 1},
            },
        )
        method = "chat-fallback"

    if "prompt_eval_count" not in data:
        raise RuntimeError(
            "response has no prompt_eval_count field; cannot measure length "
            f"(keys: {sorted(data)})"
        )
    return {
        "method": method,
        "prompt_eval_count": int(data["prompt_eval_count"]),
        "prompt_eval_cached_count": int(data.get("prompt_eval_cached_count", 0)),
        "eval_count": int(data.get("eval_count", 0)),
        "done_reason": str(data.get("done_reason", "")),
    }


def calibrate() -> int:
    """Constant prefix offset to subtract from server counts.

    count_text("a") includes whatever BOS/prefix token the model always adds.
    Subtracting 1 leaves the offset; on models that add nothing it is 0.
    """
    return max(0, count_text("a")["prompt_eval_count"] - 1)


if __name__ == "__main__":
    print(ask([{"role": "user", "content": "Reply with exactly: OK"}]))
