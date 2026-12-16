"""Reporting with no photo (frontend build step 2): a typed description, a problem the tenant picks, and where the
mold is. No network: the model is replaced, and a test that must make no model call fails if one is made."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db as dbm
from app import llm, main
from app import pipeline as p


@pytest.fixture
def own_db(db, monkeypatch):
    path, connect = Path(db.execute("PRAGMA database_list").fetchone()[2]), dbm.connect
    monkeypatch.setattr(dbm, "connect", lambda path_=None: connect(path_ or path))
    return db


@pytest.fixture
def client(own_db, monkeypatch, tmp_path, clock):
    monkeypatch.setattr(main.config, "VAR", tmp_path)  # the follow-up cache goes to a throwaway folder
    monkeypatch.setattr(p.weather, "outside_temp_f", lambda: 38.0)
    monkeypatch.setattr(p, "_now_facts", lambda: {"hour": 19.5, "heat_season": True})
    return TestClient(main.app)


@pytest.fixture
def clock(monkeypatch):
    monkeypatch.setattr(main, "_calls", {})


def model(monkeypatch, propose=None, said=None):
    """Replace the two text calls; returns the list of calls made."""
    calls = []

    def generate_json(parts, schema, thinking=None):
        calls.append(parts[-1])
        if "problem_types" in schema["properties"]:
            return propose or {"safety": "none", "problem_types": []}
        return said or {}
    monkeypatch.setattr(llm, "generate_json", generate_json)
    return calls


def no_model(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("the model was called")
    monkeypatch.setattr(llm, "generate_json", refuse)


def post(client, **form):
    form = {k: (json.dumps(v) if isinstance(v, dict) else v) for k, v in form.items()}
    return client.post("/api/analyze", data=form)


# ---- the text path

def test_a_description_proposes_problems_with_one_call_and_asks_to_confirm(client, monkeypatch):
    calls = model(monkeypatch, {"safety": "none", "problem_types": ["heat-hot-water", "not-a-type"]})
    r = post(client, note="The hot water's been lukewarm since Saturday", explain="false")
    assert r.status_code == 200
    body = r.json()
    assert body["photo"] is None and body["safety"] is None and body["proposed"] == ["heat-hot-water"]
    f = body["findings"][0]
    assert f["outcome"] == "needs_answer" and f["description"] == ""  # no model-written words reach the tenant
    assert [q["fact"] for q in f["questions"]][:2] == ["confirm_heat-hot-water", "hhw_problem"]
    proposals = [c for c in calls if "<message>" in c]
    assert len(proposals) == 1 and "First set safety" in proposals[0]  # the chat's safety check, same words


def test_a_follow_up_resends_the_note_and_makes_no_model_call(client, monkeypatch):
    model(monkeypatch, {"safety": "none", "problem_types": ["heat-hot-water"]})
    note = "My hot water isn't hot"
    assert post(client, note=note, explain="false").status_code == 200
    no_model(monkeypatch)
    answers = {"confirm_heat-hot-water": True, "hhw_problem": "hot_water", "water_temp_f": 104}
    f = post(client, note=note, answers=answers, explain="false").json()["findings"][0]
    assert f["rule_id"] == "EO-093" and f["outcome"] == "violation" and f["class"] == "C"



def test_a_description_that_names_the_hot_water_is_not_asked_which_it_is(client, monkeypatch):
    model(monkeypatch, {"safety": "none", "problem_types": ["heat-hot-water"]}, said={"hhw_problem": "hot_water"})
    note = "My hot water isn't hot"
    f = post(client, note=note, explain="false").json()["findings"][0]
    asked = [q["fact"] for q in f["questions"]]
    assert "hhw_problem" not in asked and "water_temp_f" in asked and "indoor_temp_f" not in asked
    answers = {"confirm_heat-hot-water": True, "water_temp_f": 104}
    f = post(client, note=note, answers=answers, explain="false").json()["findings"][0]
    assert f["rule_id"] == "EO-093"
    used = {u["name"]: u for u in f["facts_used"]}
    assert used["hhw_problem"]["value"] == "hot_water" and used["hhw_problem"]["source"] == "your description"


def test_the_tenants_own_answer_wins_over_what_was_read_from_the_description(client, monkeypatch):
    model(monkeypatch, {"safety": "none", "problem_types": ["heat-hot-water"]}, said={"hhw_problem": "hot_water"})
    answers = {"confirm_heat-hot-water": True, "hhw_problem": "heat", "indoor_temp_f": 60}
    f = post(client, note="My hot water isn't hot", answers=answers, explain="false").json()["findings"][0]
    used = {u["name"]: u for u in f["facts_used"]}
    assert used["hhw_problem"]["value"] == "heat" and used["hhw_problem"]["source"] == "answer"


def test_the_description_reader_may_fill_heat_or_hot_water_but_not_both(own_db, monkeypatch):
    seen = {}

    def generate_json(parts, schema, thinking=None):
        seen.update(prompt=parts[-1], schema=schema)
        return {"hhw_problem": "heat", "no_heat": True, "year_built": None}
    monkeypatch.setattr(llm, "generate_json", generate_json)
    assert p.facts_from_note("The radiators are cold and there's no heat") == {"hhw_problem": "heat", "no_heat": True}
    assert seen["schema"]["properties"]["hhw_problem"]["enum"] == ["heat", "hot_water"]
    assert p.NOTE_HINTS["hhw_problem"] in seen["prompt"]

def test_a_safety_message_is_the_fixed_text_and_nothing_else(client, monkeypatch):
    model(monkeypatch, {"safety": "lockout", "problem_types": ["heat-hot-water"]})
    body = post(client, note="the landlord changed the locks and shut off my heat", explain="false").json()
    assert body["findings"] == [] and body["safety"] == {"kind": "lockout", "message": p.SAFETY["lockout"]}


def test_nothing_proposed_is_nothing_found_with_no_model_text(client, monkeypatch):
    model(monkeypatch, {"safety": "none", "problem_types": []})
    body = post(client, note="Can my landlord raise the rent?", explain="false").json()
    assert body["nothing_found"] and body["findings"] == [] and body["out_of_scope"] is None and body["safety"] is None


def test_a_long_description_is_refused_without_using_the_cap(client, monkeypatch):
    model(monkeypatch)
    monkeypatch.setitem(main.LIMITS, "analyze", (1, 1))
    r = post(client, note="x" * 501)
    assert r.status_code == 400 and r.json()["detail"] == "Keep your description under 500 characters."
    assert post(client, note="Mold in my bathroom", explain="false").status_code == 200  # the one call was left


def test_a_description_counts_against_the_analyze_cap(client, monkeypatch):
    model(monkeypatch)
    monkeypatch.setitem(main.LIMITS, "analyze", (1, 1))
    assert post(client, note="Mold in my bathroom", explain="false").status_code == 200
    assert post(client, note="Mold in my kitchen", explain="false").status_code == 429


def test_nothing_sent_is_a_400(client):
    assert post(client, explain="false").status_code == 400


# ---- a problem the tenant picks

def test_a_chosen_problem_makes_no_model_call_and_counts_as_the_yes(client, monkeypatch):
    no_model(monkeypatch)
    monkeypatch.setitem(main.LIMITS, "analyze", (0, 0))  # and it isn't counted: it costs nothing
    f = post(client, problem_type="mold", explain="false").json()["findings"][0]
    assert f["outcome"] == "needs_answer" and "confirm_mold" not in [q["fact"] for q in f["questions"]]
    f = post(client, problem_type="mold", answers={"location": "dwelling unit", "mold_area_sqft": 15}).json()["findings"][0]
    assert f["rule_id"] == "EO-008" and f["explanation"]["summary"]  # the written explanation: no call either


def test_a_chosen_problem_works_after_the_days_limit(client, monkeypatch):
    monkeypatch.setattr(llm, "LIMIT_USD_PER_DAY", 0.0)
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: (_ for _ in ()).throw(AssertionError("sent")))
    answers = {"hhw_problem": "hot_water", "water_temp_f": 104, "anti_scald_valve": False}
    f = post(client, problem_type="heat-hot-water", answers=answers).json()["findings"][0]
    assert f["rule_id"] == "EO-064" and f["citations"]


def test_an_unknown_problem_type_is_a_400(client):
    r = post(client, problem_type="elevator")
    assert r.status_code == 400 and r.json()["detail"] == "Pick one of the eight problems."


# ---- where the mold is

def test_the_mold_location_is_asked_for_mold_only(client, monkeypatch):
    no_model(monkeypatch)
    mold = post(client, problem_type="mold", explain="false").json()["findings"][0]
    assert mold["questions"][0] == p.LOCATION_QUESTION
    for t in ["leak", "pests", "heat-hot-water"]:
        f = post(client, problem_type=t, explain="false").json()["findings"][0]
        assert "location" not in [q["fact"] for q in f["questions"]]


def test_a_common_area_reaches_the_common_area_rows(client, monkeypatch):
    no_model(monkeypatch)
    hall = {"location": "common area", "mold_area_sqft": 15, "mold_area_aggregate_sqft": 20}
    f = post(client, problem_type="mold", answers=hall, explain="false").json()["findings"][0]
    assert f["rule_id"] == "EO-013" and f["class"] == "A"
    assert {"name": "location", "value": "common area", "source": "answer"}.items() <= next(
        u for u in f["facts_used"] if u["name"] == "location").items()
    big = post(client, problem_type="mold", answers={**hall, "mold_area_sqft": 35}, explain="false").json()
    assert big["findings"][0]["rule_id"] == "EO-014"
    flat = post(client, problem_type="mold", answers={"mold_area_sqft": 35}, explain="false").json()["findings"][0]
    assert flat["rule_id"] == "EO-010"  # unanswered: the apartment, as before
    assert next(u for u in flat["facts_used"] if u["name"] == "location")["source"] == "assumed"


def test_bars_on_a_fire_escape_window_named_in_the_description_reach_eo_058(client, monkeypatch):
    # Task 015: the description answers which window problem it is, so only the fire escape is left to ask.
    model(monkeypatch, {"safety": "none", "problem_types": ["window"]}, said={"window_problem": "bars"})
    note = "There are bars on my fire escape window"
    f = post(client, note=note, explain="false").json()["findings"][0]
    assert [q["fact"] for q in f["questions"]] == ["confirm_window", "window_fire_escape_access"]
    answers = {"confirm_window": True, "window_fire_escape_access": True}
    f = post(client, note=note, answers=answers, explain="false").json()["findings"][0]
    assert f["rule_id"] == "EO-058" and f["outcome"] == "violation" and f["class"] == "B"
    used = {u["name"]: u for u in f["facts_used"]}
    assert used["window_problem"]["source"] == "your description"


def test_the_description_reader_may_fill_the_window_problem(own_db, monkeypatch):
    seen = {}

    def generate_json(parts, schema, thinking=None):
        seen.update(prompt=parts[-1], schema=schema)
        return {"window_problem": "bars"}
    monkeypatch.setattr(llm, "generate_json", generate_json)
    assert p.facts_from_note("There are bars on my fire escape window") == {"window_problem": "bars"}
    assert seen["schema"]["properties"]["window_problem"]["enum"] == ["guard", "glass_or_lock", "bars"]
    assert p.NOTE_HINTS["window_problem"] in seen["prompt"]
