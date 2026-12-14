"""The model client (app/llm.py). No network: httpx.post is stubbed."""
import base64
import json

import httpx
import pytest

from app import config, llm

SCHEMA = {"type": "object", "properties": {
    "problems": {"type": "array", "items": {"type": "object", "properties": {
        "problem_type": {"type": "string", "enum": ["mold", "leak"]}}, "required": ["problem_type"]}},
    "size": {"type": "number", "nullable": True}}, "required": ["problems"]}


class Reply:
    def __init__(self, content, usage=None, status=200):
        self.content, self.usage, self.status_code = content, usage or {}, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("bad", request=httpx.Request("POST", "https://x"), response=None)

    def json(self):
        return {"choices": [{"message": {"content": self.content}}], "usage": self.usage}


@pytest.fixture
def sent(monkeypatch):
    """Queue replies; record each request body."""
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    state = {"replies": [], "bodies": []}

    def post(url, json, headers, timeout):
        assert url == f"{config.LLM_BASE_URL}/chat/completions" and headers["Authorization"] == "Bearer test-key"
        state["bodies"].append(json)
        return state["replies"].pop(0)
    monkeypatch.setattr(llm.httpx, "post", post)
    llm.reset()
    return state


def test_photo_request_carries_the_image_the_schema_and_thinking_off():
    body = llm.request_body([llm.Image(b"\xff\xd8jpeg", "image/jpeg"), "What is here?"], SCHEMA, "off")
    blocks = body["messages"][0]["content"]
    assert blocks[0] == {"type": "image_url", "image_url": {
        "url": "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8jpeg").decode()}}
    assert blocks[1] == {"type": "text", "text": "What is here?"}
    assert "json" in blocks[2]["text"] and json.dumps(SCHEMA) in blocks[2]["text"]
    assert body["model"] == "deepseek-flash" and body["response_format"] == {"type": "json_object"}
    assert body["thinking"] == {"type": "disabled"} and "reasoning_effort" not in body
    low = llm.request_body(["x"], SCHEMA, "low")
    assert low["thinking"] == {"type": "enabled"} and low["reasoning_effort"] == "low"


@pytest.mark.parametrize("bad", [
    {"problems": [{"problem_type": "fire"}]},   # not in the enum
    {"size": 3},                                # required key missing
    {"problems": "mold"},                       # wrong type
    {"problems": [], "size": "big"},            # not a number
])
def test_check_rejects_off_schema_replies(bad):
    with pytest.raises(llm.BadReply):
        llm.check(bad, SCHEMA)


def test_check_accepts_nullable_and_extra_keys():
    llm.check({"problems": [{"problem_type": "mold", "note": "x"}], "size": None, "extra": 1}, SCHEMA)


def test_blank_and_malformed_replies_are_retried_and_tokens_summed(sent):
    use = {"prompt_tokens": 1000, "completion_tokens": 100, "prompt_cache_hit_tokens": 0,
           "prompt_cache_miss_tokens": 1000, "completion_tokens_details": {"reasoning_tokens": 40}}
    sent["replies"] = [Reply("   ", use), Reply("{not json", use), Reply('{"problems": [{"problem_type": "mold"}]}', use)]
    out = llm.generate_json(["x"], SCHEMA, "off")
    assert out == {"problems": [{"problem_type": "mold"}]}
    [call] = llm.calls()
    assert call["attempts"] == 3 and not call["failed"]
    assert call["usage"]["prompt_tokens"] == 3000 and call["usage"]["reasoning_tokens"] == 120
    s = llm.summarise(llm.calls())
    assert s["usd_peak"] == pytest.approx((3000 * 0.30 + 300 * 1.20) / 1e6)
    assert s["usd_off_peak"] == pytest.approx(s["usd_peak"] / 2)


def test_a_reply_that_never_fits_is_a_failed_call(sent):
    sent["replies"] = [Reply('{"problems": [{"problem_type": "fire"}]}')] * 3
    with pytest.raises(llm.BadReply):
        llm.generate_json(["x"], SCHEMA, "off")
    assert llm.calls()[0]["failed"] is True


def test_http_errors_are_retried(sent):
    sent["replies"] = [Reply("", status=503), Reply('{"problems": []}')]
    assert llm.generate_json(["x"], SCHEMA, "low") == {"problems": []}
    assert len(sent["bodies"]) == 2


def test_cache_hits_are_priced_lower():
    usage = {"prompt_tokens": 1000, "prompt_cache_hit_tokens": 1000, "completion_tokens": 0}
    assert llm.cost(usage, llm.PRICES["peak"]) == pytest.approx(1000 * 0.006 / 1e6)


def test_text_request_has_no_image_and_uses_the_configured_model():
    body = llm.request_body(["Explain this rule."], SCHEMA, config.TEXT_THINKING)
    blocks = body["messages"][0]["content"]
    assert [b["type"] for b in blocks] == ["text", "text"] and blocks[0]["text"] == "Explain this rule."
    assert body["model"] == config.MODEL and body["thinking"] == {"type": "disabled"}


def test_calls_are_recorded_only_after_reset(sent):
    import threading

    sent["replies"] = [Reply('{"problems": []}')]
    out = []
    worker = threading.Thread(target=lambda: out.append((llm.generate_json(["x"], SCHEMA, "off"), llm.calls())))
    worker.start()
    worker.join()
    assert out == [({"problems": []}, [])]  # a server thread that never called reset() keeps no record


# ---------------------------------------------------------------- the daily spend cap (Task 006)

USE = {"prompt_tokens": 1000, "completion_tokens": 100, "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 1000}
PEAK = (1000 * 0.30 + 100 * 1.20) / 1e6


def test_a_call_after_the_cap_raises_and_sends_nothing(sent, monkeypatch):
    monkeypatch.setattr(llm, "LIMIT_USD_PER_DAY", PEAK)
    sent["replies"] = [Reply('{"problems": []}', USE), Reply('{"problems": []}', USE)]
    llm.generate_json(["x"], SCHEMA, "off")  # under the cap when it starts; counted when it returns
    with pytest.raises(llm.BudgetReached):
        llm.generate_json(["x"], SCHEMA, "off")
    assert len(sent["bodies"]) == 1


def test_the_total_adds_each_call_at_peak_prices_including_failed_attempts(sent):
    sent["replies"] = [Reply("{not json", USE), Reply('{"problems": []}', USE)]
    llm.generate_json(["x"], SCHEMA, "off")
    assert llm.spent_today() == pytest.approx(2 * PEAK)  # off-peak or not, always the peak price
    sent["replies"] = [Reply('{"problems": [{"problem_type": "fire"}]}', USE)] * 3
    with pytest.raises(llm.BadReply):
        llm.generate_json(["x"], SCHEMA, "off")
    assert llm.spent_today() == pytest.approx(5 * PEAK)


def test_a_new_new_york_day_starts_from_zero(sent, monkeypatch):
    from datetime import date

    monkeypatch.setattr(llm, "_day", lambda: date(2026, 12, 14))
    monkeypatch.setattr(llm, "LIMIT_USD_PER_DAY", PEAK)
    sent["replies"] = [Reply('{"problems": []}', USE)] * 2
    llm.generate_json(["x"], SCHEMA, "off")
    with pytest.raises(llm.BudgetReached):
        llm.generate_json(["x"], SCHEMA, "off")
    monkeypatch.setattr(llm, "_day", lambda: date(2026, 12, 15))
    assert llm.spent_today() == 0
    llm.generate_json(["x"], SCHEMA, "off")


def test_the_day_is_new_york_time():
    from datetime import datetime

    assert llm._day() == datetime.now(llm.NEW_YORK).date()
    assert 0 < llm.retry_after_seconds() <= 25 * 3600  # 25 on the night the clocks go back


def test_the_total_survives_a_restart(sent, monkeypatch):
    import sqlite3

    monkeypatch.setattr(llm, "LIMIT_USD_PER_DAY", 1.0)
    llm._spend_db().close()  # the table, as an earlier run of the server left it
    with sqlite3.connect(llm.RUNTIME_DB) as db:
        db.execute("INSERT INTO spend (day, usd) VALUES (?, ?)", (llm._day().isoformat(), 1.0))
    with pytest.raises(llm.BudgetReached):
        llm.generate_json(["x"], SCHEMA, "off")
    assert sent["bodies"] == []
