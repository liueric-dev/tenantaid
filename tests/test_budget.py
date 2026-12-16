"""The daily spend cap reaching the rest of the app (Task 006): a request that needs the model fails with 503 instead
of quietly returning a weaker answer, and a request that makes no model call still works. No network."""
import hashlib
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db as dbm
from app import letter, llm, main, video
from app import pipeline as p


@pytest.fixture
def capped(monkeypatch):
    """The day's total has reached the cap, through the real check in llm.generate_json; nothing may be sent."""
    monkeypatch.setattr(llm, "LIMIT_USD_PER_DAY", 0.0)

    def refuse(*a, **k):
        raise AssertionError("a request was sent to the model after the cap")
    monkeypatch.setattr(llm.httpx, "post", refuse)


@pytest.fixture
def own_db(db, monkeypatch):
    path, connect = Path(db.execute("PRAGMA database_list").fetchone()[2]), dbm.connect
    monkeypatch.setattr(dbm, "connect", lambda path_=None: connect(path_ or path))
    return db


def looked(problem_type):
    return {"desc": {"findings": [{"problem_type": problem_type, "description": "seen", "where": "wall"}]}, "check": {}}


def test_the_second_look_lets_it_through(capped, monkeypatch):
    monkeypatch.setattr(p, "propose", lambda *a: looked("leak")["desc"])
    with pytest.raises(llm.BudgetReached):
        p.look(b"jpeg", "image/jpeg")


def test_the_note_reader_lets_it_through(capped, own_db):
    with pytest.raises(llm.BudgetReached):
        p.analyze(b"jpeg", seen=looked("leak"), note="it comes from the roof", with_explanation=False)


def test_the_support_check_lets_it_through_in_the_chat(capped, own_db, monkeypatch):
    def model(parts, schema, thinking):  # the answer itself was written before the cap
        return {"on_topic": True, "covered": True, "answer": "x", "citations": []}

    def support(kept):
        raise llm.BudgetReached("limit")
    from tests.test_pipeline import chat_model
    monkeypatch.setattr(p.llm, "generate_json", chat_model(model))
    monkeypatch.setattr(p, "check_support", support)
    with pytest.raises(llm.BudgetReached):
        p.ask("Is mould a violation?", None, None)


def test_the_support_check_lets_it_through_in_a_live_explanation(own_db, monkeypatch):
    def support(kept):
        raise llm.BudgetReached("limit")
    monkeypatch.setattr(p, "_written", {})
    monkeypatch.setattr(p, "explain", lambda items: {"mold": {"summary": "live", "citations": []}})
    monkeypatch.setattr(p, "check_support", support)
    with pytest.raises(llm.BudgetReached):
        p.add_explanations({"findings": [{"problem_type": "mold", "rule_id": "EO-008", "description": "a patch",
                                          "explanation": None, "citations": []}]})


@pytest.fixture
def five_frames(monkeypatch):
    stills = [(1.5 + 3 * i, bytes([i])) for i in range(5)]
    monkeypatch.setattr(video, "frames", lambda _: stills)
    monkeypatch.setattr(video, "duration", lambda _: 15.0)
    monkeypatch.setitem(p.THRESHOLDS, "video", {"seconds_per_frame": 3, "max_frames": 16, "min_frames": 4,
                                                 "min_confirming_frames": 2})


def test_a_video_frame_lets_it_through_instead_of_being_skipped(capped, five_frames):
    with pytest.raises(llm.BudgetReached):
        video.analyze_video(Path("clip.mp4"), with_explanation=False, save_frames=False)


def test_a_video_second_look_lets_it_through(capped, five_frames, monkeypatch):
    monkeypatch.setattr(p, "propose", lambda *a: looked("leak")["desc"])  # proposed before the cap
    with pytest.raises(llm.BudgetReached):
        video.analyze_video(Path("clip.mp4"), with_explanation=False, save_frames=False)


def test_a_follow_up_on_a_saved_reading_still_answers(capped, own_db):
    yes = {p.confirm_fact("mold"): True, "mold_area_sqft": 15}
    result = p.analyze(b"jpeg", seen=looked("mold"), answers=yes)  # explained from explanations.json
    f = result["findings"][0]
    assert f["rule_id"] == "EO-008" and f["explanation"]["summary"]


def test_a_letter_still_drafts(capped, own_db):
    analysis = {"building": {"address": "39-06 114 STREET", "owner": "OWNER LLC"},
                "findings": [{"problem_type": "mold", "title": "Mould", "outcome": "violation", "rule_id": "EO-008",
                              "class": "B", "deadline": {"text": "30 days"}, "description": "Mould.", "citations": []}]}
    assert letter.draft(analysis, None, None)


# ---------------------------------------------------------------- the API

@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "_calls", {})
    monkeypatch.setattr(main.config, "VAR", tmp_path)  # saved answers and readings go to a throwaway folder

    def capped(*a, **k):
        raise llm.BudgetReached("limit")
    monkeypatch.setattr(main.pipeline, "analyze", capped)
    monkeypatch.setattr(main.pipeline, "ask", capped)
    monkeypatch.setattr(main.media, "load", lambda photo_id: (b"jpeg", "image/jpeg"))
    return TestClient(main.app)


def is_the_days_limit(r):
    assert r.status_code == 503
    assert r.json()["detail"] == "TenantAid has reached its limit for today. Try again tomorrow."
    assert 0 < int(r.headers["Retry-After"]) <= 25 * 3600


def test_the_api_answers_503_with_retry_after(api):
    is_the_days_limit(api.post("/api/ask", json={"question": "Is mould a violation?"}))
    is_the_days_limit(api.post("/api/analyze", data={"photo_id": "upload-abc"}))


def test_the_days_limit_is_not_hidden_behind_a_saved_answer(api, tmp_path):
    key = hashlib.sha256(json.dumps(["upload-abc", "", {}, True, ""], sort_keys=True).encode()).hexdigest()[:16]
    saved = tmp_path / "cache" / "analyze" / f"{key}.json"
    saved.parent.mkdir(parents=True)
    saved.write_text(json.dumps({"findings": []}))
    is_the_days_limit(api.post("/api/analyze", data={"photo_id": "upload-abc"}))
