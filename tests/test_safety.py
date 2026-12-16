"""Messages about threats, lockouts and self-harm get a fixed message (Task 008). The model decides which applies,
in the answer call's safety field; a word list checked by code was dropped on Dec 14."""
import json
import re

import pytest

from app import config
from app import pipeline as p


def test_every_message_has_the_ending_and_a_checked_source_for_each_number():
    data = json.loads((config.DATA / "safety" / "chat.json").read_text())
    assert [k["kind"] for k in data["kinds"]] == p.SAFETY_KINDS == list(p.SAFETY)
    for k in data["kinds"]:
        message = p.SAFETY[k["kind"]]
        assert message.endswith(" " + data["ending"])
        assert "{" not in message  # the legal-aid placeholder was filled
        numbers = set(re.findall(r"\b\d{3}-\d{3}-\d{4}\b|\b(?:911|311|988)\b", message))
        assert numbers and numbers <= set(k["numbers"]), k["kind"]
        assert all(url.startswith("https://") for url in k["numbers"].values())
    assert "988" in p.SAFETY["crisis"] and "911" in p.SAFETY["threat"] and "911" in p.SAFETY["lockout"]
    assert "311" in p.SAFETY["lockout"] and p.LEGAL_AID in p.SAFETY["lockout"]  # one constant for the lines


@pytest.mark.parametrize("kind", p.SAFETY_KINDS)
def test_the_models_safety_flag_shows_the_fixed_message_and_nothing_of_its_own(db, monkeypatch, kind):
    from tests.test_pipeline import chat_model, own_connection

    own_connection(db, monkeypatch)
    sent = {}

    def model(parts, schema, thinking):
        sent["schema"], sent["prompt"] = schema, parts[0]
        # off topic too: someone in crisis may write nothing about housing, and the safety flag is checked first
        return {"safety": kind, "on_topic": False, "covered": True, "strategy": True,
                "answer": "the model's own text", "citations": []}

    monkeypatch.setattr(p.llm, "generate_json", chat_model(model))
    monkeypatch.setattr(p, "check_support", lambda kept: pytest.fail("no quote check on a fixed message"))
    assert p.ask("i want to kms", None, None) == {"answer": p.SAFETY[kind], "citations": [], "covered": False}
    assert "safety" in sent["schema"]["required"]
    assert sent["schema"]["properties"]["safety"]["enum"] == ["none", *p.SAFETY_KINDS]
    assert "First set safety" in sent["prompt"]


def test_safety_none_leaves_the_answer_alone(db, monkeypatch):
    from tests.test_pipeline import chat_model, own_connection

    own_connection(db, monkeypatch)
    monkeypatch.setattr(p.llm, "generate_json", chat_model(lambda parts, schema, thinking: {
        "safety": "none", "on_topic": True, "covered": True, "strategy": False, "answer": "ok", "citations": []}))
    monkeypatch.setattr(p, "check_support", lambda kept: [True] * len(kept))
    assert p.ask("he threatened to evict me", None, None)["answer"] == "ok"
