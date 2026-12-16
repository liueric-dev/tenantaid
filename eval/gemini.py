"""Gemini, for the evaluation only (Task 011): called like app/llm.py's generate_json, so the photo steps can be run
on it with the same prompts and schemas. The app itself only talks to DeepSeek.

    gemini.generate_json([llm.Image(jpeg, "image/jpeg"), "What does this show?"], schema, "low")

Each reply is checked against the schema with llm.check and retried like llm.generate_json. Each call's token counts
are kept per thread (reset() / calls()), and its cost at the model's published rate(s) is added to a running total;
once that total at the highest rate reaches the limit, nothing more is sent.
"""
import json
import threading
import time

from app import config, llm

# Argon, the hackathon's photo model, is "no longer available to new users" (404 on Dec 16); Hydrogen scored the same
# on the 165 dev photos (128 against 129 exactly right, with the Decisions API).
MODEL = "gemini-4-hydrogen"
# USD per 1M tokens: (input, cached input, output incl. thinking), from third-party listings checked Dec 15-16
# (docs/tasks/011-gemini-photo-comparison.md). Sources disagree whether Argon's intro rate still applies, so both are kept.
PRICES = {"gemini-4-hydrogen": {"standard": (1.50, 0.075, 7.50)},
          "gemini-4-argon": {"intro": (2.00, 0.10, 10.00), "standard": (4.00, 0.20, 20.00)}}
LEVELS = {"off": "LOW", "low": "LOW", "high": "HIGH"}  # Gemini 4 has no "off"; the photo steps only use low
ATTEMPTS = 3


class LimitReached(RuntimeError):
    """The run's Gemini spend has reached its limit; nothing was sent."""


_local = threading.local()
_lock = threading.Lock()
_spent: dict[str, float] = {}
limit_usd = 1.0
min_interval_s = 0.0  # at least this long between request starts, across threads (the free tier allows 5 a minute)
_last_start = [0.0]
_pace = threading.Lock()
_client = None


def reset() -> None:
    _local.calls = []


def calls() -> list[dict]:
    return list(getattr(_local, "calls", []))


def spent() -> dict[str, float]:
    with _lock:
        return dict(_spent)


def prices() -> dict[str, tuple[float, float, float]]:
    """The current MODEL's rate(s)."""
    return PRICES[MODEL]


def cost(usage: dict, prices: tuple[float, float, float]) -> float:
    inp, cached_price, out = prices
    cached = usage.get("cached_tokens", 0)
    return ((usage.get("prompt_tokens", 0) - cached) * inp + cached * cached_price
            + (usage.get("output_tokens", 0) + usage.get("thinking_tokens", 0)) * out) / 1e6


def usage_of(response) -> dict:
    """Token counts from a reply's usage_metadata; a count the reply leaves out is 0."""
    u = getattr(response, "usage_metadata", None)

    def n(name):
        return int(getattr(u, name, 0) or 0) if u else 0

    return {"prompt_tokens": n("prompt_token_count"), "cached_tokens": n("cached_content_token_count"),
            "output_tokens": n("candidates_token_count"), "thinking_tokens": n("thoughts_token_count")}


def _client_once():
    """One client for every thread. Without the lock, threads starting together each built one, and the ones dropped
    were closed while their requests were still being sent ("the client has been closed")."""
    global _client
    with _lock:
        if _client is None:
            from google import genai
            from google.genai import types

            _client = genai.Client(api_key=config.key("GEMINI_API_KEY"),
                                   http_options=types.HttpOptions(timeout=config.MODEL_TIMEOUT_S * 1000))
        return _client


def _contents(parts: list) -> list:
    from google.genai import types

    return [types.Part.from_bytes(data=p.data, mime_type=p.mime_type) if isinstance(p, llm.Image) else str(p)
            for p in parts]


def _wait_turn() -> None:
    with _pace:
        wait = _last_start[0] + min_interval_s - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_start[0] = time.monotonic()


def _add(usage: dict) -> None:
    with _lock:
        for rate, p in prices().items():
            _spent[rate] = _spent.get(rate, 0.0) + cost(usage, p)


def generate_json(parts: list, schema: dict, thinking: str) -> dict:
    from google.genai import types

    with _lock:
        if max(_spent.values(), default=0.0) >= limit_usd:
            raise LimitReached(f"Gemini spend has reached ${limit_usd:g}")
    usage = {"prompt_tokens": 0, "cached_tokens": 0, "output_tokens": 0, "thinking_tokens": 0}
    t0, last = time.perf_counter(), None
    for attempt in range(1, ATTEMPTS + 1):
        try:
            _wait_turn()
            r = _client_once().models.generate_content(
                model=MODEL, contents=_contents(parts),
                config=types.GenerateContentConfig(response_mime_type="application/json", response_json_schema=schema,
                                                   thinking_config=types.ThinkingConfig(thinking_level=LEVELS[thinking])))
            for k, v in usage_of(r).items():
                usage[k] += v
            text = (r.text or "").strip()
            if not text:
                raise llm.BadReply("blank reply")
            try:
                out = json.loads(text)
            except json.JSONDecodeError as e:
                raise llm.BadReply(f"not JSON: {e}") from None
            llm.check(out, schema)
            _record(usage, attempt, t0)
            return out
        except LimitReached:
            raise
        except Exception as e:  # noqa: BLE001 - network, API and schema errors are all retried, then raised
            last = e
            if attempt < ATTEMPTS:
                time.sleep(0.5 * 2 ** (attempt - 1))
    _record(usage, ATTEMPTS, t0, failed=True)
    raise llm.BadReply(f"no usable reply after {ATTEMPTS} attempts: {last}")


def _record(usage: dict, attempts: int, t0: float, failed: bool = False) -> None:
    _add(usage)  # failed attempts are billed too
    if hasattr(_local, "calls"):
        _local.calls.append({"usage": dict(usage), "attempts": attempts, "failed": failed,
                             "seconds": round(time.perf_counter() - t0, 2)})
