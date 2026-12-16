"""Task 012's topic routers (eval/routing). Offline: a stub embedder and a stubbed model call, no downloads."""
import json

import numpy as np
import pytest

from app import llm, pipeline
from eval.routing import routers, run, score

# A stub embedder: each text becomes a vector of keyword hits, so similarity is predictable.
AXES = ["roach", "mould", "leak", "deposit", "heat"]


def embed(texts):
    return np.array([[1.0 if a in t.lower() else 0.0 for a in AXES] + [0.1] for t in texts], dtype=np.float32)


EXAMPLES = [{"topic": "pests", "text": "roach"}, {"topic": "mold", "text": "mould"},
            {"topic": "leak", "text": "leak"}, {"topic": "heat-hot-water", "text": "heat"},
            {"topic": "none", "text": "deposit"}]


def local(**kw):
    return routers.LocalRouter(embed, EXAMPLES, kw.pop("threshold", 0.5), **kw)


# ---------------------------------------------------------------- scoring

def test_scoring_one():
    assert score.one(["mold"], ["mold"])["exact"]
    r = score.one(["mold", "leak"], ["mold", "pests"])
    assert not r["exact"] and r["missed"] == ["leak"] and r["added"] == ["pests"] and (r["found"], r["of"]) == (1, 2)
    assert score.one([], [])["exact"]


def test_scoring_summary_counts_none_and_multi():
    items = [{"id": "a", "group": "plain", "topics": ["mold"]},
             {"id": "b", "group": "outside", "topics": []},
             {"id": "c", "group": "multi", "topics": ["mold", "leak"]}]
    s = score.summary(items, {"a": ["mold"], "b": ["pests"], "c": ["leak"]})
    o = s["overall"]
    assert (o["exact"], o["none_right"], o["none_of"], o["multi_found"], o["multi_of"]) == (1, 0, 1, 1, 2)
    assert (o["all_found"], o["all_found_of"]) == (1, 2)
    assert s["groups"]["plain"]["exact"] == 1 and s["groups"]["outside"]["added"] == 1


def test_changed_ignores_order():
    assert score.changed([{"a": ["mold", "leak"], "b": []}, {"a": ["leak", "mold"], "b": ["pests"]}]) == ["b"]


# ---------------------------------------------------------------- splitting

@pytest.mark.parametrize("text,pieces", [
    ("The ceiling leaks and there's mould in the bathroom", ["The ceiling leaks", "there's mould in the bathroom"]),
    ("No heat. Also roaches!", ["No heat", "roaches"]),
    ("rats and mice", ["rats and mice"]),
    ("tengo moho y no hay agua caliente", ["tengo moho", "no hay agua caliente"]),
    ("mould, mildew, everywhere", ["mould, mildew, everywhere"]),
    ("leak; mould", ["leak mould"]),
    ("the paint is peeling and flaking off", ["the paint is peeling", "flaking off"]),
])
def test_split_message(text, pieces):
    assert routers.split_message(text) == pieces


# ---------------------------------------------------------------- local search

def test_local_picks_above_threshold_and_none_wins():
    assert local()("roaches in the kitchen") == ["pests"]
    assert local()("my deposit") == []  # "none" is the top match
    assert local(threshold=1.01)("roaches in the kitchen") == []


def test_local_margin_and_max_topics():
    both = "roach mould leak heat"
    assert local(margin=0.0)(both) == ["pests", "mold", "leak"][:pipeline.MAX_TOPICS]
    r = local(margin=0.05)
    s = [{"pests": 0.9, "mold": 0.8, "none": 0.1}]
    assert r.pick(s) == ["pests"]
    assert r.pick(s, margin=0.2) == ["pests", "mold"]


def test_local_split_combines_without_duplicates():
    q = "There are roaches everywhere and the mould is back. Also more roaches"
    assert local(split=True)(q) == ["pests", "mold"]


def test_local_reads_earlier_questions():
    assert local()("how long do they have?", ["there's mould on the ceiling"]) == ["mold"]
    assert local(split=True)("how long do they have?", ["there's mould on the ceiling"]) == ["mold"]


def test_top_of_ignores_pieces_won_by_none():
    assert routers.top_of([{"pests": 0.4, "none": 0.9}, {"mold": 0.7, "none": 0.2}]) == 0.7
    assert routers.top_of([{"pests": 0.4, "none": 0.9}]) == 0.0


# ---------------------------------------------------------------- the model router

TYPES = [{"id": "mold", "title": "Mould"}, {"id": "leak", "title": "Leaks"}]


def test_the_model_router_uses_the_apps_prompt_and_schema():
    """Task 013: the measured prompt is the live one."""
    assert routers.model_prompt is pipeline.route_prompt and routers.model_schema is pipeline.route_schema


def test_model_schema_allows_only_the_ids_and_an_empty_list():
    schema = routers.model_schema(["mold", "leak"])
    llm.check({"topics": []}, schema)
    llm.check({"topics": ["mold", "leak"]}, schema)
    with pytest.raises(llm.BadReply):
        llm.check({"topics": ["pests"]}, schema)


def test_model_router_prompt_order_and_dedupe(monkeypatch):
    sent = []

    def fake(parts, schema, thinking):
        sent.append((parts, schema, thinking))
        return {"topics": ["mold", "mold", "leak"]}
    monkeypatch.setattr(llm, "generate_json", fake)
    out = routers.model_router(TYPES)("how long?", ["mould on the ceiling"])
    prompt = sent[0][0][0]
    assert out == ["mold", "leak"] and sent[0][2] == "off"
    assert prompt.index("mold: Mould") < prompt.index("Earlier message: mould") < prompt.index("Message: how long?")
    assert prompt.endswith("Message: how long?")


# ---------------------------------------------------------------- combined

def test_combined_asks_the_model_only_in_between():
    asked = []

    def model(q, e):
        asked.append(q)
        return ["leak"]
    r = local(threshold=0.5)
    route = routers.combined(r, model, upper=0.9, lower=0.3)
    assert route("roach") == (["pests"], "local") and not asked          # similarity ~1.0
    assert route("deposit") == ([], "local_none") and not asked          # "none" wins: top real score 0
    route_mid = routers.combined(r, model, upper=1.01, lower=0.3)
    assert route_mid("roach") == (["leak"], "model") and asked == ["roach"]


# ---------------------------------------------------------------- the freeze

def test_freeze_detects_a_changed_file(tmp_path):
    q = tmp_path / "questions.jsonl"
    f = tmp_path / "freeze.json"
    q.write_text(json.dumps({"id": "x", "group": "plain", "split": "dev", "question": "mould", "history": [],
                             "topics": ["mold"]}) + "\n")
    rec = run.freeze("test", q, f)
    assert rec["counts"] == {"plain": {"dev": 1, "test": 0}}
    run.check_freeze(q, f)
    q.write_text(q.read_text().replace("mould", "mold"))
    with pytest.raises(SystemExit):
        run.check_freeze(q, f)


def test_frontier_keeps_only_unbeaten_settings():
    grid = [{"exact": 10, "to_model": 5}, {"exact": 9, "to_model": 5}, {"exact": 12, "to_model": 9},
            {"exact": 12, "to_model": 9}]
    assert run.frontier(grid) == [{"exact": 10, "to_model": 5}, {"exact": 12, "to_model": 9}]
