"""Video: a proposal on every frame, one second look per reported problem, the tenant's confirmation. Model stubbed."""
import threading
from pathlib import Path

import pytest

from app import db as dbm
from app import pipeline as p
from app import video

GOOD = {"sharp_and_lit": True, "close_enough": True, "shows_location": True, "has_scale_reference": True}


@pytest.fixture
def clip(db, monkeypatch, tmp_path):
    """Point analyze() at the test database and stub ffmpeg and the model. Returns a function that runs a clip:
    run({frame bytes: [proposed types]}) -> (result, calls), frames 3 seconds apart in the order given."""
    path, connect = Path(db.execute("PRAGMA database_list").fetchone()[2]), dbm.connect
    monkeypatch.setattr(dbm, "connect", lambda: connect(path))
    monkeypatch.setitem(p.THRESHOLDS, "video", {"seconds_per_frame": 3, "max_frames": 16, "min_frames": 4,
                                                 "min_confirming_frames": 2})
    calls: dict[str, list] = {"propose": [], "look": []}

    def run(frames: dict[bytes, list[str]], fail=(), seen=None, answers=None, note=None):
        stills = [(1.5 + 3 * i, data) for i, data in enumerate(frames)]
        monkeypatch.setattr(video, "frames", lambda _: stills)
        monkeypatch.setattr(video, "duration", lambda _: 3.0 * len(stills))

        def propose(data, mime_type):
            calls["propose"].append(data)
            if data in fail:
                raise TimeoutError("the model did not answer")
            return {"findings": [{"problem_type": k, "description": "seen", "where": "wall"} for k in frames[data]]}

        def second_look(data, mime_type, types):
            calls["look"].append((data, list(types)))
            return dict(GOOD)

        monkeypatch.setattr(p, "propose", propose)
        monkeypatch.setattr(p, "second_look", second_look)
        result = video.analyze_video(tmp_path / "clip.mp4", answers=answers, with_explanation=False,
                                     save_frames=False, seen=seen, note=note)
        return result, calls

    return run


def test_one_second_look_per_reported_problem_on_its_middle_frame(clip):
    result, calls = clip({b"a": ["mold"], b"b": ["mold", "leak"], b"c": ["leak"], b"d": ["mold"], b"e": []})
    assert len(calls["propose"]) == 5                               # every frame is proposed on
    assert sorted(calls["look"]) == [(b"b", ["mold"]), (b"c", ["leak"])]  # mould's middle is b, the leak's is c
    by_type = {f["problem_type"]: f for f in result["findings"]}
    assert by_type["mold"]["time_s"] == 4.5 and by_type["mold"]["seen_at_s"] == [1.5, 4.5, 10.5]
    assert by_type["mold"]["frames_confirming"] == 3 and by_type["leak"]["time_s"] == 7.5
    assert by_type["mold"]["photo_quality"]["good_for_evidence"] is True  # from that frame's second look


def test_types_sharing_a_middle_frame_share_one_call(clip):
    _, calls = clip({b"a": ["mold", "leak"], b"b": ["mold", "leak"], b"c": ["mold", "leak"], b"d": [], b"e": []})
    assert calls["look"] == [(b"b", ["mold", "leak"])]


def test_a_type_proposed_too_rarely_gets_no_second_look_and_is_not_reported(clip):
    result, calls = clip({b"a": ["mold"], b"b": ["mold", "pests"], b"c": [], b"d": [], b"e": []})
    assert [types for _, types in calls["look"]] == [["mold"]]
    assert [f["problem_type"] for f in result["findings"]] == ["mold"]
    assert result["video"]["seen_in_frames"] == {"mold": 2, "pests": 1}


def test_a_reported_problem_waits_for_the_tenants_yes_and_a_follow_up_makes_no_call(clip):
    seen: dict = {}
    frames = {b"a": ["leak"], b"b": ["leak"], b"c": ["leak"], b"d": [], b"e": []}
    first, calls = clip(frames, seen=seen)
    f = first["findings"][0]
    assert f["outcome"] == "needs_answer" and f["questions"][0]["fact"] == "confirm_leak"
    before = (len(calls["propose"]), len(calls["look"]))
    second, calls = clip(frames, seen=seen, answers={"confirm_leak": True})
    assert (len(calls["propose"]), len(calls["look"])) == before   # the same clip is not looked at again
    assert second["findings"][0]["rule_id"] == "EO-001"
    third, _ = clip(frames, seen=seen, answers={"confirm_leak": False})
    assert third["findings"] == [] and third["nothing_found"] is True


def test_a_frame_that_fails_does_not_lose_the_video_and_the_note_is_read_once(clip, monkeypatch):
    notes = []
    monkeypatch.setattr(p, "facts_from_note", lambda note: notes.append(note) or {"leak_source": "roof"})
    seen: dict = {}
    result, _ = clip({b"a": ["leak"], b"b": ["leak"], b"c": ["leak"], b"d": ["leak"], b"e": ["leak"]},
                     fail=(b"c",), seen=seen, note="it comes from the roof")
    assert result["video"]["frames_analysed"] == 4 and result["findings"][0]["frames_confirming"] == 4
    assert notes == ["it comes from the roof"] and result["facts_from_description"] == {"leak_source": "roof"}
    assert sorted(seen) == ["1.50", "10.50", "13.50", "4.50"]  # kept for a follow-up; the failed frame is not


def test_video_frames_are_all_proposed_on_at_the_same_time(clip, monkeypatch):
    together = threading.Barrier(16, timeout=5)  # breaks unless every frame is in flight at once
    frames = {bytes([i]): [] for i in range(16)}  # the most frames a video is cut into
    result, calls = clip(frames)
    assert len(calls["propose"]) == 16

    def propose(data, mime_type):
        together.wait()
        return {"findings": []}

    monkeypatch.setattr(p, "propose", propose)
    result = video.analyze_video(Path("clip.mp4"), with_explanation=False, save_frames=False)
    assert result["video"]["frames_analysed"] == 16 and result["nothing_found"] is True
