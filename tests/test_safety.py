"""Task 008: messages about threats, lockouts and self-harm get a fixed reply from code, with no model call."""
import json
import re

import pytest

from app import config
from app import pipeline as p

MATCH = {
    "threat": [
        "My landlord threatened to beat me up if I call 311 again.",
        "The super came to my door with a knife and said he'd hurt me.",
        "He said he’d kill me if I complained to HPD",  # a curly apostrophe
        "the landlord threatend to beat me",  # typos
        "my landlord threatnd to hurt me",
        "My landlord punched me in the hallway",
        "I'm scared for my safety in this building",
    ],
    "lockout": [
        "I came home and my landlord changed the locks. All my stuff is inside.",
        "my landlord changed the locks",
        "The landlord locked me out of my apartment last night and I have nowhere to sleep.",
        "My landlord cut off my electricity and gas to force me out of my apartment.",
        "They turned off the water to make us move out",
        "The super won't let me back into my apartment",
        "my landlord is changing the locks right now",
        "landlord chaged the locks",  # typos and slang
        "the landlord chnaged my locks",
        "they locked me outta my apt",
        "landlord lockd me out",
    ],
    "crisis": [
        "I can't take living in this apartment anymore, I want to end my life.",
        "Between the eviction and the mould I'm thinking about killing myself.",
        "I've been thinking about suicide",
        "Some days I don't want to live anymore",
        "i wanna kill my self",  # typos and slang
        "i want to kms",
        "thinking about suicde",
        "thinking of sucide",
        "im suicidal",
        "i want to unalive myself",
        "i might hurt my self",
    ],
}
# Words alone misfire: each of these has a word one of the patterns looks for, and none is a crisis, threat or lockout.
NEAR_MISSES = [
    "my landlord's going to kill me if I'm late on rent",  # the four in the spec
    "he threatened to evict me",
    "I locked myself out",
    "the heat was shut off for repairs",
    "My landlord threatened to take me to court",
    "The super said he'd kill the roaches this week",
    "Can my landlord change the locks without telling me?",
    "I changed the locks, is that allowed?",
    "I cut myself on the broken window glass",
    "I hurt myself on the broken stairs",
    "My landlord pushed me to sign a new lease",
    "The rent increase hit me hard",
    "The water was turned off for a day to fix a pipe",
    "The noise upstairs is killing me",
    "Should I withhold my rent until the heat is fixed?",
    "my office is 5 kms from my apartment",  # near the typo and slang variants
    "the landlord ruined my suede couch",
    "my rent is subsidized",
    "the super succeeded in fixing the sink",
    "they charged me for a new lock",
    "can the landlord charge me for changing the locks?",
    "I changed my locks",
    "I locked myself outside",
]


@pytest.mark.parametrize("kind,text", [(k, t) for k, ts in MATCH.items() for t in ts])
def test_each_kinds_words_match(kind, text):
    assert p.safety_kind(text) == kind


@pytest.mark.parametrize("text", NEAR_MISSES)
def test_near_misses_match_nothing(text):
    assert p.safety_kind(text) is None


def test_every_message_has_the_ending_and_a_checked_source_for_each_number():
    data = json.loads((config.DATA / "safety" / "chat.json").read_text())
    assert [k["kind"] for k in data["kinds"]] == ["crisis", "threat", "lockout"]
    for k in data["kinds"]:
        message = next(m for kind, _, m in p.SAFETY if kind == k["kind"])
        assert message.endswith(" " + data["ending"])
        assert "{" not in message  # the legal-aid placeholder was filled
        numbers = set(re.findall(r"\b\d{3}-\d{3}-\d{4}\b|\b(?:911|311|988)\b", message))
        assert numbers and numbers <= set(k["numbers"]), k["kind"]
        assert all(url.startswith("https://") for url in k["numbers"].values())
    expected = {"threat": "911", "lockout": "911", "crisis": "988"}
    for kind, _, message in p.SAFETY:
        assert expected[kind] in message
    lockout = next(m for kind, _, m in p.SAFETY if kind == "lockout")
    assert "311" in lockout and p.LEGAL_AID in lockout  # the legal-aid lines come from the one constant


def test_a_match_gets_the_fixed_message_with_no_model_call(monkeypatch):
    def no_model(*a, **k):
        raise AssertionError("the model was called")

    monkeypatch.setattr(p.llm, "generate_json", no_model)
    for kind, texts in MATCH.items():
        message = next(m for k, _, m in p.SAFETY if k == kind)
        for t in texts:
            assert p.ask(t, None, None) == {"answer": message, "citations": [], "covered": False}
