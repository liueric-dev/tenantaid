"""The caps on calls that cost money: each kind has an hourly and a daily cap (Task 005)."""
from collections import deque

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import main


@pytest.fixture
def clock(monkeypatch):
    """A clock the test moves by hand; every cap starts empty."""
    now = [1_000_000.0]
    monkeypatch.setattr(main.time, "time", lambda: now[0])
    for k in main.LIMITS:
        monkeypatch.setitem(main._calls, k, deque())
    return now


def test_the_defaults_are_the_task_005_caps():
    assert {k: tuple(d for _, d in v) for k, v in main.CAPS.items()} == {
        "analyze": (60, 300), "video": (10, 40), "case": (10, 40), "chat": (60, 300)}
    assert main.CAPS["analyze"][0][0] == "LIMIT_ANALYZE_PER_HOUR"  # today's variable keeps its name


@pytest.mark.parametrize("kind", ["analyze", "video", "case", "chat"])
def test_each_cap_stops_at_its_hourly_limit_and_frees_up_an_hour_later(clock, monkeypatch, kind):
    monkeypatch.setitem(main.LIMITS, kind, (3, 100))
    for _ in range(3):
        main.spend(kind)
    with pytest.raises(HTTPException) as e:
        main.spend(kind)
    assert e.value.status_code == 429 and "hourly" in e.value.detail
    clock[0] += 3601
    main.spend(kind)


@pytest.mark.parametrize("kind", ["analyze", "video", "case", "chat"])
def test_each_cap_stops_at_its_daily_limit_even_when_the_hour_is_free(clock, monkeypatch, kind):
    monkeypatch.setitem(main.LIMITS, kind, (3, 5))
    for _ in range(5):
        main.spend(kind)
        clock[0] += 3601  # each call in its own hour
    with pytest.raises(HTTPException) as e:
        main.spend(kind)
    assert e.value.status_code == 429 and "daily" in e.value.detail
    clock[0] += 24 * 3600
    main.spend(kind)


def test_kinds_are_counted_apart(clock, monkeypatch):
    monkeypatch.setitem(main.LIMITS, "analyze", (1, 1))
    main.spend("analyze")
    main.spend("chat")  # a full photo cap doesn't stop the chat


def test_a_video_follow_up_counts_as_a_video_and_a_question_as_chat(clock, monkeypatch):
    monkeypatch.setitem(main.LIMITS, "video", (0, 0))
    monkeypatch.setitem(main.LIMITS, "chat", (0, 0))
    monkeypatch.setattr(main.pipeline, "ask", lambda *a: {"answer": "x", "citations": [], "covered": True})
    client = TestClient(main.app)
    assert client.post("/api/analyze", data={"photo_id": "video-abc"}).status_code == 429
    assert client.post("/api/ask", json={"question": "Is mould a violation?"}).status_code == 429
    # the photo cap is untouched: a photo request gets past it (and fails only because the photo doesn't exist)
    assert client.post("/api/analyze", data={"photo_id": "nope"}).status_code == 404
