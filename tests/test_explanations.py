"""Explanations written once per row (Task 005): used with no model call while current, else explained live."""
import importlib.util
import json
import logging
from pathlib import Path

import pytest

from app import db as dbm
from app import pipeline as p

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def own_db(db, monkeypatch):
    path, connect = Path(db.execute("PRAGMA database_list").fetchone()[2]), dbm.connect
    monkeypatch.setattr(dbm, "connect", lambda path_=None: connect(path_ or path))
    return db


def a_finding(db, rule_id="EO-008", problem_type="mold"):
    return {"findings": [{"problem_type": problem_type, "rule_id": rule_id, "description": "a patch on the wall",
                          "explanation": None, "citations": []}]}


def entry_for(db, rule_id="EO-008", **changes):
    rule, sections = dbm.get_rule(db, rule_id), dbm.sections_for(db, rule_id)
    quote = sections[0]["text"][:120]
    return {"hash": p.explanation_hash(rule, sections), "model": "deepseek-flash", "date": "2026-12-14",
            "explanation": {"summary": "written", "landlord_duties": "d", "tenant_rights": "r",
                            "tenant_responsibilities": "t"},
            "citations": [{"section_id": sections[0]["id"], "quote": quote, "supports": "s", "support": True}],
            **changes}


def no_model(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("the model was called")

    monkeypatch.setattr(p.llm, "generate_json", refuse)


def test_a_current_written_explanation_is_used_with_no_model_call(own_db, monkeypatch):
    monkeypatch.setattr(p, "_written", {"EO-008": entry_for(own_db)})
    no_model(monkeypatch)
    result = p.add_explanations(a_finding(own_db))
    f = result["findings"][0]
    assert f["explanation"]["summary"] == "written" and f["citations"][0]["support"] is True
    assert f["citations_dropped"] == 0 and f["citations_unsupported"] == 0  # the same keys as a live explanation


@pytest.mark.parametrize("written", [{}, {"EO-008": "stale"}])
def test_a_missing_or_stale_entry_is_explained_live_with_a_warning(own_db, monkeypatch, caplog, written):
    if written:
        written = {"EO-008": entry_for(own_db, hash="0000000000000000")}  # the row or its law changed since
    monkeypatch.setattr(p, "_written", written)
    asked = []
    monkeypatch.setattr(p, "explain", lambda items: asked.append(items) or {"mold": {"summary": "live", "citations": []}})
    monkeypatch.setattr(p, "check_support", lambda kept: [True] * len(kept))
    with caplog.at_level(logging.WARNING, logger="tenant"):
        f = p.add_explanations(a_finding(own_db))["findings"][0]
    assert f["explanation"]["summary"] == "live" and len(asked) == 1
    assert asked[0][0]["description"] == "a patch on the wall"  # the live call still has the photo line
    assert "EO-008" in caplog.text


def test_the_explanation_is_written_from_the_row_alone_when_there_is_no_photo(own_db, monkeypatch):
    sent = []
    monkeypatch.setattr(p.llm, "generate_json", lambda parts, schema, thinking: sent.append(parts[0]) or {"findings": []})
    item = {"problem_type": "mold", "description": None, "rule": dbm.get_rule(own_db, "EO-008"),
            "sections": dbm.sections_for(own_db, "EO-008")}
    p.explain([item])
    p.explain([{**item, "description": "a patch on the wall"}])
    assert "What the photo shows" not in sent[0] and "What the photo shows: a patch on the wall" in sent[1]


def test_the_hash_changes_when_the_row_or_its_law_changes(own_db):
    rule, sections = dbm.get_rule(own_db, "EO-008"), dbm.sections_for(own_db, "EO-008")
    h = p.explanation_hash(rule, sections)
    assert h == p.explanation_hash(dict(rule), list(reversed(sections)))  # order of sections doesn't matter
    assert h != p.explanation_hash({**rule, "deadline_text": "60 days"}, sections)
    assert h != p.explanation_hash(rule, [{**sections[0], "text": sections[0]["text"] + " amended"}, *sections[1:]])


def load_build():
    spec = importlib.util.spec_from_file_location("build_explanations", ROOT / "scripts/build_explanations.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_build_keeps_only_quotes_that_pass_both_checks(own_db, monkeypatch):
    build = load_build()
    s = dbm.sections_for(own_db, "EO-008")[0]
    real = [s["text"][:120], s["text"][200:320], s["text"][400:520]]
    quotes = [{"section_id": s["id"], "quote": q, "supports": "x"} for q in real]
    quotes.append({"section_id": s["id"], "quote": "The landlord must repaint every wall within seven days.",
                   "supports": "made up"})
    monkeypatch.setattr(build.pipeline, "explain", lambda items: {items[0]["problem_type"]: {
        "summary": "s", "landlord_duties": "d", "tenant_rights": "r", "tenant_responsibilities": "t",
        "citations": quotes}})
    judged = []
    # the made-up quote never reaches the support check; of the three real ones, only a clear yes is kept
    monkeypatch.setattr(build.pipeline, "check_support", lambda kept: judged.append(len(kept)) or [True, False, None])
    rows = [it for it in build.rows(own_db) if it["rule"]["id"] == "EO-008"]
    monkeypatch.setattr(build, "rows", lambda conn: rows)
    entries, summary = build.build(own_db, {}, workers=1)
    e = entries["EO-008"]
    assert judged == [3] and [c["quote"] for c in e["citations"]] == real[:1] and e["citations"][0]["support"] is True
    assert e["hash"] == p.explanation_hash(dbm.get_rule(own_db, "EO-008"), dbm.sections_for(own_db, "EO-008"))
    assert summary["removed_not_word_for_word"] == 1 and summary["removed_unsupported"] == 2
    again, summary = build.build(own_db, entries, workers=1)  # up to date: nothing is written again
    assert summary["written_now"] == 0 and summary["already_up_to_date"] == 1 and again == entries


def test_the_build_covers_every_row_with_law_sections(own_db):
    build = load_build()
    ids = {it["rule"]["id"] for it in build.rows(own_db)}
    assert len(ids) == 94 and "EO-027" not in ids  # EO-027 has no law sections
    assert all(it["description"] is None for it in build.rows(own_db))


def test_every_committed_explanation_is_current_and_its_quotes_are_word_for_word(own_db):
    # A stale entry is explained live: a model call per report, and nothing at all on the demo server (Task 014).
    rows = json.loads(p.EXPLANATIONS.read_text())["rows"]
    build = load_build()
    assert {it["rule"]["id"] for it in build.rows(own_db)} == set(rows)
    for rule_id, entry in rows.items():
        sections = dbm.sections_for(own_db, rule_id)
        assert entry["hash"] == p.explanation_hash(dbm.get_rule(own_db, rule_id), sections), rule_id
        _, dropped = p.check_citations(entry["citations"], {s["id"]: s for s in sections})
        assert dropped == 0, rule_id


def test_no_hot_water_at_night_is_explained_by_the_all_hours_rule():
    # EO-066 is a violation at night because MDL § 75(3) requires hot water at all hours. The 6 a.m.-to-midnight rule
    # of § 27-2031 alone would say the opposite, so the card's quote (the first) must be the state law.
    entry = json.loads(p.EXPLANATIONS.read_text())["rows"]["EO-066"]
    assert entry["citations"][0]["section_id"] == "st-mdl-75"
    assert "during all hours" in entry["citations"][0]["quote"]
