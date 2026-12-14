"""DeepSeek (deepseek-flash) as a stand-in for pipeline._generate_json, for the evaluation only (Task 003).

    from eval import deepseek
    gen = deepseek.generator("off")              # thinking: "off" or "low"
    pipeline._generate_json = gen                # the pipeline's prompts now go to DeepSeek
    deepseek.reset(); ...; deepseek.calls()      # tokens, cost and seconds of the calls made on this thread

DeepSeek's JSON mode guarantees JSON but not a schema, so every reply is checked against the schema here. A blank,
malformed or off-schema reply is retried, then raised: it counts as a failed call and is never fixed up.
Facts from DeepSeek's API docs, checked 2026-12-13: OpenAI-style /chat/completions; images as base64 image_url
blocks; response_format json_object needs the word "json" in the prompt; thinking is on unless disabled.
"""
import base64
import json
import threading
import time

import httpx

from app import config

URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-flash"
# USD per 1M tokens: (input cache miss, input cache hit, output). Peak is 01:00-04:00 and 06:00-10:00 UTC on weekdays.
PRICES = {"peak": (0.30, 0.006, 1.20), "off_peak": (0.15, 0.003, 0.60)}
THINKING = {"off": {"thinking": {"type": "disabled"}},
            "low": {"thinking": {"type": "enabled"}, "reasoning_effort": "low"},
            "high": {"thinking": {"type": "enabled"}, "reasoning_effort": "high"}}
ATTEMPTS = 3
TIMEOUT_S = 120

_local = threading.local()


class BadReply(ValueError):
    """The reply was blank, not JSON, or didn't match the schema."""


# ---------------------------------------------------------------- the per-call record

def reset() -> None:
    _local.calls = []


def calls() -> list[dict]:
    return list(getattr(_local, "calls", []))


def cost(usage: dict, prices: tuple[float, float, float]) -> float:
    miss_price, hit_price, out_price = prices
    prompt = usage.get("prompt_tokens", 0)
    hit = usage.get("prompt_cache_hit_tokens", 0)
    miss = usage.get("prompt_cache_miss_tokens", prompt - hit)
    return (miss * miss_price + hit * hit_price + usage.get("completion_tokens", 0) * out_price) / 1e6


def summarise(records: list[dict]) -> dict:
    """Totals over a list of call records: tokens, attempts, and cost at peak and off-peak prices."""
    keys = ("prompt_tokens", "completion_tokens", "reasoning_tokens", "prompt_cache_hit_tokens")
    out = {k: sum(r["usage"].get(k, 0) for r in records) for k in keys}
    out["attempts"] = sum(r["attempts"] for r in records)
    out["usd_peak"] = sum(cost(r["usage"], PRICES["peak"]) for r in records)
    out["usd_off_peak"] = sum(cost(r["usage"], PRICES["off_peak"]) for r in records)
    return out


# ---------------------------------------------------------------- schema check

_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool}


def check(value, schema: dict, path: str = "$") -> None:
    """Raise BadReply unless value matches the schema. Covers what the pipeline's schemas use: type, properties,
    required, items, enum and nullable. Extra keys are allowed."""
    if value is None:
        if schema.get("nullable"):
            return
        raise BadReply(f"{path} is null")
    t = schema.get("type")
    if t == "number":
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise BadReply(f"{path} is not a number")
    elif t in _TYPES and not isinstance(value, _TYPES[t]):
        raise BadReply(f"{path} is not a {t}")
    if "enum" in schema and value not in schema["enum"]:
        raise BadReply(f"{path} = {value!r} is not one of {schema['enum']}")
    if t == "object":
        for k in schema.get("required", []):
            if k not in value:
                raise BadReply(f"{path}.{k} is missing")
        for k, sub in schema.get("properties", {}).items():
            if k in value:
                check(value[k], sub, f"{path}.{k}")
    if t == "array" and "items" in schema:
        for i, v in enumerate(value):
            check(v, schema["items"], f"{path}[{i}]")


# ---------------------------------------------------------------- the request

def _blocks(contents: list) -> list[dict]:
    """The pipeline's contents (strings and google.genai Parts holding image bytes) as DeepSeek content blocks."""
    out = []
    for c in contents:
        if isinstance(c, str):
            out.append({"type": "text", "text": c})
        else:
            blob = c.inline_data
            data = base64.b64encode(blob.data).decode()
            out.append({"type": "image_url", "image_url": {"url": f"data:{blob.mime_type};base64,{data}"}})
    return out


def request_body(contents: list, schema: dict, thinking: str) -> dict:
    ask = ("Reply in json: one JSON object that matches this JSON schema exactly, using only the enum values it "
           "lists, with no other text.\n" + json.dumps(schema))
    return {
        "model": MODEL,
        "messages": [{"role": "user", "content": [*_blocks(contents), {"type": "text", "text": ask}]}],
        "response_format": {"type": "json_object"},
        "max_tokens": 8000,
        "stream": False,
        **THINKING[thinking],
    }


def generator(thinking: str = "off"):
    """A function with pipeline._generate_json's signature that sends the call to DeepSeek."""
    if thinking not in THINKING:
        raise ValueError(f"thinking must be one of {sorted(THINKING)}")

    def generate_json(model: str, contents: list, schema: dict, level: str) -> dict:  # model and level are ignored: DeepSeek has one model here
        body = request_body(contents, schema, thinking)
        headers = {"Authorization": f"Bearer {config.key('DEEPSEEK_API_KEY')}", "Content-Type": "application/json"}
        usage: dict = {}
        t0 = time.perf_counter()
        last: Exception | None = None
        for attempt in range(1, ATTEMPTS + 1):
            try:
                r = httpx.post(URL, json=body, headers=headers, timeout=TIMEOUT_S)
                r.raise_for_status()
                data = r.json()
                u = data.get("usage") or {}
                for k in ("prompt_tokens", "completion_tokens", "prompt_cache_hit_tokens", "prompt_cache_miss_tokens"):
                    usage[k] = usage.get(k, 0) + (u.get(k) or 0)
                usage["reasoning_tokens"] = usage.get("reasoning_tokens", 0) + (
                    (u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
                text = (data["choices"][0]["message"].get("content") or "").strip()
                if not text:
                    raise BadReply("blank reply")
                try:
                    out = json.loads(text)
                except json.JSONDecodeError as e:
                    raise BadReply(f"not JSON: {e}") from None
                check(out, schema)
                _record(usage, attempt, t0)
                return out
            except (BadReply, httpx.HTTPError, KeyError, IndexError) as e:
                last = e
                if attempt < ATTEMPTS:
                    time.sleep(0.5 * 2 ** (attempt - 1))
        _record(usage, ATTEMPTS, t0, failed=True)
        raise BadReply(f"no usable reply after {ATTEMPTS} attempts: {last}")

    return generate_json


def _record(usage: dict, attempts: int, t0: float, failed: bool = False) -> None:
    if not hasattr(_local, "calls"):
        _local.calls = []
    _local.calls.append({"usage": dict(usage), "attempts": attempts, "failed": failed,
                         "seconds": round(time.perf_counter() - t0, 2)})
