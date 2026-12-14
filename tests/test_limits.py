"""The count caps on calls that cost money: each client has an hourly and a daily cap per kind (Tasks 005, 006)."""
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import main


@pytest.fixture
def clock(monkeypatch):
    """A clock the test moves by hand; no client has used anything yet."""
    now = [1_000_000.0]
    monkeypatch.setattr(main.time, "time", lambda: now[0])
    monkeypatch.setattr(main, "_calls", {})
    return now


def test_the_defaults_are_per_client_with_a_smaller_chat_cap():
    assert {k: tuple(d for _, d in v) for k, v in main.CAPS.items()} == {
        "analyze": (5, 25), "video": (2, 4), "case": (2, 4), "chat": (20, 100)}
    assert main.CAPS["analyze"][0][0] == "LIMIT_ANALYZE_PER_HOUR"  # the variables keep their names


@pytest.mark.parametrize("kind", ["analyze", "video", "case", "chat"])
def test_each_hourly_cap_is_per_client_and_frees_up_an_hour_later(clock, monkeypatch, kind):
    monkeypatch.setitem(main.LIMITS, kind, (3, 100))
    for _ in range(3):
        main.spend(kind, "1.1.1.1")
    with pytest.raises(HTTPException) as e:
        main.spend(kind, "1.1.1.1")
    assert e.value.status_code == 429 and e.value.detail == "You've reached your hourly limit. Try again later."
    main.spend(kind, "2.2.2.2")  # another client is served
    clock[0] += 3601
    main.spend(kind, "1.1.1.1")


@pytest.mark.parametrize("kind", ["analyze", "video", "case", "chat"])
def test_each_daily_cap_is_per_client_even_when_the_hour_is_free(clock, monkeypatch, kind):
    monkeypatch.setitem(main.LIMITS, kind, (3, 5))
    for _ in range(5):
        main.spend(kind, "1.1.1.1")
        clock[0] += 3601  # each call in its own hour
    with pytest.raises(HTTPException) as e:
        main.spend(kind, "1.1.1.1")
    assert e.value.status_code == 429 and e.value.detail == "You've reached your daily limit. Try again tomorrow."
    main.spend(kind, "2.2.2.2")
    clock[0] += 24 * 3600
    main.spend(kind, "1.1.1.1")


def test_kinds_are_counted_apart(clock, monkeypatch):
    monkeypatch.setitem(main.LIMITS, "analyze", (1, 1))
    main.spend("analyze", "1.1.1.1")
    main.spend("chat", "1.1.1.1")  # a full photo cap doesn't stop the chat


def test_idle_clients_are_pruned(clock):
    main.spend("chat", "1.1.1.1")
    clock[0] += 3600
    main.spend("analyze", "2.2.2.2")
    clock[0] += 23 * 3600 + 1  # 1.1.1.1 has had nothing for a day; 2.2.2.2 had a request 23 hours ago
    main.spend("chat", "3.3.3.3")
    assert set(main._calls) == {"2.2.2.2", "3.3.3.3"}


def ask(client, ip=None):
    headers = {"X-Forwarded-For": f"{ip}, 10.0.0.1"} if ip else {}
    return client.post("/api/ask", json={"question": "Is mould a violation?"}, headers=headers).status_code


@pytest.fixture
def chat_of_one(clock, monkeypatch):
    monkeypatch.setitem(main.LIMITS, "chat", (1, 1))
    monkeypatch.setattr(main.pipeline, "ask", lambda *a: {"answer": "x", "citations": [], "covered": True})
    return TestClient(main.app)


def test_forwarded_for_is_ignored_without_trust_proxy(chat_of_one, monkeypatch):
    monkeypatch.setattr(main, "TRUST_PROXY", False)
    assert ask(chat_of_one, "5.5.5.5") == 200
    assert ask(chat_of_one, "6.6.6.6") == 429  # a fake header doesn't buy fresh caps: both are the connection's address


def test_forwarded_for_names_the_client_with_trust_proxy(chat_of_one, monkeypatch):
    monkeypatch.setattr(main, "TRUST_PROXY", True)
    assert ask(chat_of_one, "5.5.5.5") == 200
    assert ask(chat_of_one, "5.5.5.5") == 429
    assert ask(chat_of_one, "6.6.6.6") == 200  # the left-most address, not the proxy's
    assert ask(chat_of_one) == 200  # no header: the connection's address


def test_a_video_follow_up_counts_as_a_video_and_a_question_as_chat(clock, monkeypatch):
    monkeypatch.setitem(main.LIMITS, "video", (0, 0))
    monkeypatch.setitem(main.LIMITS, "chat", (0, 0))
    monkeypatch.setattr(main.pipeline, "ask", lambda *a: {"answer": "x", "citations": [], "covered": True})
    client = TestClient(main.app)
    assert client.post("/api/analyze", data={"photo_id": "video-abc"}).status_code == 429
    assert client.post("/api/ask", json={"question": "Is mould a violation?"}).status_code == 429
    # the photo cap is untouched: a photo request gets past it (and fails only because the photo doesn't exist)
    assert client.post("/api/analyze", data={"photo_id": "nope"}).status_code == 404


def test_an_oversized_chat_request_is_refused_without_using_a_turn(chat_of_one):
    """Task 007: a question over 500 characters, or a body over 256 KB, is refused before the chat cap."""
    long_q = chat_of_one.post("/api/ask", json={"question": "Is mould a violation? " + "x" * 500})
    assert long_q.status_code == 400 and "500 characters" in long_q.json()["detail"]
    stuffed = {"question": "Is mould a violation?", "analysis": {"findings": [{"description": "x" * 300_000}]}}
    assert chat_of_one.post("/api/ask", json=stuffed).status_code == 413
    assert ask(chat_of_one) == 200  # the cap of one is still unused


def test_a_crisis_threat_or_lockout_message_gets_its_reply_before_the_cap(chat_of_one, monkeypatch):
    """Task 008: someone locked out or in crisis never reads "You've reached your hourly limit", and the reply
    uses no chat turn and no model call."""
    monkeypatch.setattr(main.pipeline, "ask", lambda *a: pytest.fail("the chat ran"))
    for _ in range(3):
        r = chat_of_one.post("/api/ask", json={"question": "my landlord changed the locks"})
        assert r.status_code == 200
        assert r.json()["answer"].startswith("Locking you out") and r.json()["covered"] is False
    monkeypatch.setattr(main.pipeline, "ask", lambda *a: {"answer": "x", "citations": [], "covered": True})
    assert ask(chat_of_one) == 200  # the cap of one is still unused
    main.LIMITS["chat"] = (0, 0)  # restored by monkeypatch.setitem in chat_of_one
    r = chat_of_one.post("/api/ask", json={"question": "I want to end my life"})
    assert r.status_code == 200 and "988" in r.json()["answer"]  # even with the cap used up


def test_a_large_real_analysis_is_not_refused(chat_of_one):
    """8 explained findings (about 10 KB each) and a building record come to under 100 KB, well inside the limit."""
    big = {"question": "Is mould a violation?",
           "analysis": {"findings": [{"description": "x" * 10_500} for _ in range(8)], "building": {"a": "x" * 6_500}}}
    assert chat_of_one.post("/api/ask", json=big).status_code == 200


def test_every_endpoint_that_takes_an_analysis_back_refuses_an_oversized_one(monkeypatch):
    called = []
    monkeypatch.setattr(main.pipeline, "add_explanations", lambda a: called.append("explain") or a)
    monkeypatch.setattr(main.case_file, "build_case", lambda a, apt: called.append("case") or {})
    monkeypatch.setattr(main.letter, "draft", lambda *a: called.append("letter") or {})
    client = TestClient(main.app)
    stuffed = {"analysis": {"findings": [{"description": "x" * 300_000}]}}
    for path in ("/api/explain", "/api/case-file", "/api/letter"):
        assert client.post(path, json=stuffed).status_code == 413
    assert called == []


def test_the_size_check_runs_before_the_body_is_read_and_a_browser_can_read_it():
    """Checked from Content-Length in middleware: an oversized body is refused even when it isn't valid, and the
    413 carries the CORS header so the chat frontend on another origin sees the message."""
    r = TestClient(main.app).post("/api/ask", content=b"{" + b"x" * 300_000,
                                  headers={"content-type": "application/json", "origin": "https://hey-niia.github.io"})
    assert r.status_code == 413 and r.headers.get("access-control-allow-origin") == "https://hey-niia.github.io"
