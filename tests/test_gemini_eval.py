"""The evaluation's Gemini adapter (Task 011), with the API stubbed. No network calls."""
from types import SimpleNamespace

import pytest

from app import llm
from eval import gemini

SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}


def reply(text, prompt=1000, out=50, thoughts=400, cached=None):
    usage = SimpleNamespace(prompt_token_count=prompt, candidates_token_count=out, thoughts_token_count=thoughts,
                            cached_content_token_count=cached)
    return SimpleNamespace(text=text, usage_metadata=usage)


@pytest.fixture
def api(monkeypatch):
    """Stub the client: each call takes the next reply and records its arguments."""
    sent, replies = [], []

    def generate_content(model, contents, config):
        sent.append({"model": model, "contents": contents, "config": config})
        return replies.pop(0)

    monkeypatch.setattr(gemini, "_client", SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)))
    monkeypatch.setattr(gemini, "_spent", {})
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)
    return sent, replies


def test_cost_counts_thinking_as_output_and_cached_input_at_its_own_price():
    usage = {"prompt_tokens": 1000, "cached_tokens": 200, "output_tokens": 50, "thinking_tokens": 450}
    assert gemini.cost(usage, gemini.PRICES["gemini-4-argon"]["intro"]) == pytest.approx((800 * 2 + 200 * 0.10 + 500 * 10) / 1e6)
    assert gemini.cost(usage, gemini.PRICES["gemini-4-hydrogen"]["standard"]) == pytest.approx(
        (800 * 1.50 + 200 * 0.075 + 500 * 7.50) / 1e6)
    assert gemini.usage_of(reply("{}", cached=None))["cached_tokens"] == 0  # a count left out is 0


def test_a_photo_call_sends_the_image_and_schema_and_records_its_tokens(api):
    sent, replies = api
    replies.append(reply('{"ok": true}'))
    gemini.reset()
    out = gemini.generate_json([llm.Image(b"jpeg", "image/jpeg"), "What does this show?"], SCHEMA, "low")
    assert out == {"ok": True} and sent[0]["model"] == gemini.MODEL
    assert sent[0]["config"].response_json_schema == SCHEMA
    assert sent[0]["config"].thinking_config.thinking_level.lower() == "low"
    assert sent[0]["contents"][0].inline_data.mime_type == "image/jpeg" and sent[0]["contents"][1] == "What does this show?"
    [call] = gemini.calls()
    assert call["usage"] == {"prompt_tokens": 1000, "cached_tokens": 0, "output_tokens": 50, "thinking_tokens": 400}
    assert gemini.spent()["standard"] == pytest.approx(gemini.cost(call["usage"], gemini.prices()["standard"]))


def test_an_off_schema_reply_is_retried_and_both_attempts_are_billed(api):
    _, replies = api
    replies += [reply('{"ok": "yes"}'), reply('{"ok": false}')]
    gemini.reset()
    assert gemini.generate_json(["q"], SCHEMA, "low") == {"ok": False}
    assert gemini.calls()[0]["attempts"] == 2 and gemini.calls()[0]["usage"]["prompt_tokens"] == 2000


def test_nothing_is_sent_once_the_limit_is_reached(api, monkeypatch):
    sent, _ = api
    monkeypatch.setattr(gemini, "limit_usd", 0.5)
    monkeypatch.setattr(gemini, "_spent", {"intro": 0.25, "standard": 0.5})
    with pytest.raises(gemini.LimitReached):
        gemini.generate_json(["q"], SCHEMA, "low")
    assert sent == []


def test_threads_starting_together_share_one_client(monkeypatch):
    import threading

    from google import genai

    made = []
    monkeypatch.setattr(gemini, "_client", None)
    monkeypatch.setattr(genai, "Client", lambda **kw: made.append(1) or object())
    monkeypatch.setattr(gemini.config, "key", lambda name: "test-key")
    threads = [threading.Thread(target=gemini._client_once) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(made) == 1
