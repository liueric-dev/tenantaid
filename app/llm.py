"""The model client: every model call in the app goes through generate_json, to DeepSeek's deepseek-flash.

    llm.generate_json([llm.Image(jpeg_bytes, "image/jpeg"), "What does this show?"], schema, "low")

DeepSeek's JSON mode guarantees JSON but not a schema, so every reply is checked against the schema here. A blank,
malformed or off-schema reply is retried, then raised; it is never fixed up. Facts from DeepSeek's API docs, checked
2026-12-13: OpenAI-style /chat/completions; images as base64 image_url blocks, each scaled to at most 1,024 tokens;
response_format json_object needs the word "json" in the prompt; thinking is on unless disabled.

For the evaluation, reset() starts a per-thread record of each call's tokens, cost and seconds, and calls() reads it.
Threads that never call reset() keep no record.

The daily spend cap (Task 006): every call's cost is added to the day's total (New York days, peak prices, kept in
var/runtime.db), and once the total reaches LIMIT_USD_PER_DAY, generate_json raises BudgetReached without sending.
"""
import base64
import json
import os
import sqlite3
import threading
import time
from datetime import date, datetime, timedelta
from typing import NamedTuple
from zoneinfo import ZoneInfo

import httpx

from app import config

# USD per 1M tokens: (input cache miss, input cache hit, output). Peak is 01:00-04:00 and 06:00-10:00 UTC on weekdays.
PRICES = {"peak": (0.30, 0.006, 1.20), "off_peak": (0.15, 0.003, 0.60)}
THINKING = {"off": {"thinking": {"type": "disabled"}},
            "low": {"thinking": {"type": "enabled"}, "reasoning_effort": "low"},
            "high": {"thinking": {"type": "enabled"}, "reasoning_effort": "high"}}
ATTEMPTS = 3
LIMIT_USD_PER_DAY = float(os.environ.get("LIMIT_USD_PER_DAY", "10"))
RUNTIME_DB = config.VAR / "runtime.db"
NEW_YORK = ZoneInfo("America/New_York")

_local = threading.local()


class Image(NamedTuple):
    data: bytes
    mime_type: str


class BadReply(ValueError):
    """The reply was blank, not JSON, or didn't match the schema."""


class BudgetReached(RuntimeError):
    """The day's model spend has reached LIMIT_USD_PER_DAY; nothing was sent. Code that carries on after a failed
    model call must let this through, so a request fails instead of quietly returning a weaker answer."""


# ---------------------------------------------------------------- the day's spend

def _day() -> date:
    return datetime.now(NEW_YORK).date()


def _spend_db() -> sqlite3.Connection:
    RUNTIME_DB.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(RUNTIME_DB, timeout=10)
    db.execute("CREATE TABLE IF NOT EXISTS spend (day TEXT PRIMARY KEY, usd REAL)")
    return db


def spent_today() -> float:
    db = _spend_db()
    try:
        row = db.execute("SELECT usd FROM spend WHERE day = ?", (_day().isoformat(),)).fetchone()
    finally:
        db.close()
    return row[0] if row else 0.0


def _add_spend(usd: float) -> None:
    if usd <= 0:
        return
    db = _spend_db()
    try:
        with db:
            db.execute("INSERT INTO spend (day, usd) VALUES (?, ?) ON CONFLICT(day) DO UPDATE SET usd = usd + excluded.usd",
                       (_day().isoformat(), usd))
    finally:
        db.close()


def retry_after_seconds() -> int:
    """Seconds until the next midnight in New York, when the day's total starts again from zero."""
    now = datetime.now(NEW_YORK)
    midnight = datetime.combine(now.date() + timedelta(days=1), datetime.min.time(), NEW_YORK)
    return max(1, int((midnight - now).total_seconds()) + 1)


# ---------------------------------------------------------------- the per-call record (evaluation only)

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


def _record(usage: dict, attempts: int, t0: float, failed: bool = False) -> None:
    if hasattr(_local, "calls"):
        _local.calls.append({"usage": dict(usage), "attempts": attempts, "failed": failed,
                             "seconds": round(time.perf_counter() - t0, 2)})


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


# ---------------------------------------------------------------- the call

def _blocks(parts: list) -> list[dict]:
    out = []
    for p in parts:
        if isinstance(p, Image):
            data = base64.b64encode(p.data).decode()
            out.append({"type": "image_url", "image_url": {"url": f"data:{p.mime_type};base64,{data}"}})
        else:
            out.append({"type": "text", "text": str(p)})
    return out


def request_body(parts: list, schema: dict, thinking: str) -> dict:
    ask = ("Reply in json: one JSON object that matches this JSON schema exactly, using only the enum values it "
           "lists, with no other text.\n" + json.dumps(schema))
    return {
        "model": config.MODEL,
        "messages": [{"role": "user", "content": [*_blocks(parts), {"type": "text", "text": ask}]}],
        "response_format": {"type": "json_object"},
        "max_tokens": 8000,
        "stream": False,
        **THINKING[thinking],
    }


def generate_json(parts: list, schema: dict, thinking: str) -> dict:
    """One model call. parts: strings and Images, in order. thinking: "off", "low" or "high".
    Raises BudgetReached, sending nothing, once the day's spend has reached the cap."""
    if spent_today() >= LIMIT_USD_PER_DAY:
        raise BudgetReached(f"the day's model spend has reached ${LIMIT_USD_PER_DAY:g}")
    body = request_body(parts, schema, thinking)
    headers = {"Authorization": f"Bearer {config.key('DEEPSEEK_API_KEY')}", "Content-Type": "application/json"}
    usage: dict = {}
    t0 = time.perf_counter()
    last: Exception | None = None
    for attempt in range(1, ATTEMPTS + 1):
        try:
            r = httpx.post(f"{config.LLM_BASE_URL}/chat/completions", json=body, headers=headers,
                           timeout=config.MODEL_TIMEOUT_S)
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
            _add_spend(cost(usage, PRICES["peak"]))  # always at peak, so the total never undercounts
            return out
        except (BadReply, httpx.HTTPError, KeyError, IndexError) as e:
            last = e
            if attempt < ATTEMPTS:
                time.sleep(0.5 * 2 ** (attempt - 1))
    _record(usage, ATTEMPTS, t0, failed=True)
    _add_spend(cost(usage, PRICES["peak"]))  # failed attempts are billed too
    raise BadReply(f"no usable reply after {ATTEMPTS} attempts: {last}")
