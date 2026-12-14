"""The pipeline's decision logic and citation check. No network calls."""
from app import db as dbm
from app import pipeline as p

MD = "multiple_dwelling"


def sources(db):
    return {k: v["source"] for k, v in dbm.fact_defs(db).items()}


def test_known_area_picks_the_rule(db):
    d = p.decide(db, "mold", {"mold_area_sqft": 15}, MD, fact_sources=sources(db))
    assert d["rule"]["id"] == "EO-008" and d["questions"] == []
    assert p._outcome(d["rule"]) == "violation"


def test_unknown_area_asks_for_it_and_not_for_city_records(db):
    d = p.decide(db, "mold", {}, MD, fact_sources=sources(db))
    assert d["rule"] is None
    assert "mold_area_sqft" in d["questions"]
    assert "prior_class" not in d["questions"]  # that comes from HPD's record, not the tenant


def test_leak_needs_no_question_because_no_answer_changes_the_outcome(db):
    d = p.decide(db, "leak", {}, MD, fact_sources=sources(db))
    assert d["rule"]["id"] == "EO-001" and d["questions"] == []
    assert p._outcome(d["rule"]) == "inspector_decides"


def test_paint_asks_about_a_child_under_six(db):
    d = p.decide(db, "peeling-paint", {"year_built": 1950}, MD, fact_sources=sources(db))
    assert d["rule"] is None and "child_under_6_resides" in d["questions"]
    answered = p.decide(db, "peeling-paint", {"year_built": 1950, "child_under_6_resides": True}, MD,
                        fact_sources=sources(db))
    assert answered["rule"]["id"] == "EO-018" and answered["rule"]["class"] == "C"


def test_surface_mould_on_grout_is_the_tenants_duty(db):
    facts = {"mold_area_sqft": 5, "mold_on_tile_grout_caulk_only": True}
    d = p.decide(db, "mold", facts, MD, fact_sources=sources(db))
    assert d["rule"]["id"] == "EO-015" and p._outcome(d["rule"]) == "not_landlord_responsibility"


def test_citation_check_keeps_real_quotes_and_drops_the_rest(db):
    s = dbm.get_section(db, "nyc-hmc-27-2017-3")
    real = s["text"][s["text"].index("The presence of visible mold"):][:120]
    kept, dropped = p.check_citations(
        [
            {"section_id": s["id"], "quote": real, "supports": "x"},
            {"section_id": s["id"], "quote": "The landlord must repaint every wall within seven days.", "supports": "x"},
            {"section_id": "nyc-hmc-99-9999", "quote": real, "supports": "x"},
            {"section_id": s["id"], "quote": "mold", "supports": "too short to count"},
        ],
        {s["id"]: s},
    )
    assert len(kept) == 1 and dropped == 3
    assert kept[0]["checked"] and kept[0]["citation"] == s["citation"]


def test_long_penalty_section_is_cut_to_the_relevant_parts(db):
    s = dbm.get_section(db, "nyc-hmc-27-2115")
    general = p.excerpt(s, "mold")
    heat = p.excerpt(s, "heat-hot-water")
    assert len(general) < 6000 and general.startswith("(c) ")
    assert "(k) (1)" in heat and len(heat) > len(general)


def test_checked_types_need_a_yes_and_the_rest_are_kept_as_proposed():
    # only wall-ceiling-damage and peeling-paint are checked; a missing answer counts as no
    check = {"wall-ceiling-damage": False, "peeling-paint": True}
    assert p.confirmed_types(["mold", "wall-ceiling-damage", "peeling-paint"], check) == ["mold", "peeling-paint"]
    assert p.confirmed_types(["wall-ceiling-damage", "leak"], {}) == ["leak"]
    assert p.confirmed_types([], check) == []


def test_photo_facts_map_into_todays_fields():
    facts = p.photo_facts("mold", {"f_mold_size": "10_to_under_30_sqft", "f_mold_tile_only": "no"})
    assert facts == {"mold_area_sqft": 15, "mold_on_tile_grout_caulk_only": False}
    unsure = p.photo_facts("mold", {"f_mold_size": "cannot_tell", "f_mold_tile_only": "cannot_tell"})
    assert unsure == {}  # the photo doesn't settle it: ask the tenant instead of guessing
    assert p.photo_facts("pests", {"f_pest": "roach"}) == {"pest": "roach"}
    assert p.photo_facts("pests", {"f_pest": "none"}) == {}
    assert p.photo_facts("leak", {"f_cascading": "yes"}) == {"cascading": True}
    assert p.photo_facts("window", {"f_fire_escape": "no"}) == {"window_fire_escape_access": False}


def test_quality_report_asks_for_scale_only_when_size_matters():
    scores = {"sharp_and_lit": True, "close_enough": True, "shows_location": True, "has_scale_reference": False}
    mould = p.quality_report(scores, ["mold"])
    assert mould["good_for_evidence"] is False and len(mould["retake_requests"]) == 1
    assert "scale" in mould["retake_requests"][0] and mould["scores"]["has_scale_reference"] is False
    pests = p.quality_report(scores, ["pests"])
    assert pests["good_for_evidence"] is True and "has_scale_reference" not in pests["scores"]
    dark = p.quality_report({**scores, "sharp_and_lit": False}, ["pests"])
    assert dark["good_for_evidence"] is False and "blurry or too dark" in dark["retake_requests"][0]
    assert p.quality_report(scores, []) is None  # nothing reported, nothing to document
    assert p.quality_report({}, ["mold"]) is None  # the second look failed: no report rather than a wrong one


def stub_model(monkeypatch, replies):
    """Replace the model: each call takes the next reply and is recorded as (prompt text, schema, thinking)."""
    sent = []

    def model(parts, schema, thinking):
        sent.append(("\n".join(x for x in parts if isinstance(x, str)), schema, thinking))
        return replies.pop(0)

    monkeypatch.setattr(p.llm, "generate_json", model)
    return sent


def test_nothing_proposed_is_one_call(monkeypatch):
    sent = stub_model(monkeypatch, [{"findings": []}])
    assert p.look(b"jpeg", "image/jpeg") == {"desc": {"findings": []}, "check": {}}
    assert len(sent) == 1


def test_the_second_look_checks_only_the_two_types_and_asks_their_facts(monkeypatch):
    proposed = {"findings": [{"problem_type": "mold", "description": "x", "where": "y"},
                             {"problem_type": "peeling-paint", "description": "x", "where": "y"}]}
    second = {"peeling-paint": True, "f_mold_size": "under_10_sqft", "f_mold_tile_only": "no",
              "sharp_and_lit": True, "close_enough": True, "shows_location": True, "has_scale_reference": True}
    sent = stub_model(monkeypatch, [proposed, second])
    seen = p.look(b"jpeg", "image/jpeg")
    assert seen["check"] == second and len(sent) == 2
    asked = sent[1][1]["properties"]
    assert "peeling-paint" in asked and "mold" not in asked and "wall-ceiling-damage" not in asked
    assert asked["f_mold_size"]["enum"][-1] == "cannot_tell" and "f_pest" not in asked
    assert set(p.QUALITY_QUESTIONS) <= set(asked) and sent[1][2] == p.config.PHOTO_THINKING


def test_a_failed_second_look_keeps_the_proposal(monkeypatch):
    def model(parts, schema, thinking):
        if "findings" in schema["properties"]:
            return {"findings": [{"problem_type": "leak", "description": "x", "where": "y"}]}
        raise TimeoutError("no answer")

    monkeypatch.setattr(p.llm, "generate_json", model)
    seen = p.look(b"jpeg", "image/jpeg")
    assert seen["check"] == {} and p.confirmed_types(["leak"], seen["check"]) == ["leak"]


def test_the_tie_break_answer_must_be_one_of_the_tied_rows(monkeypatch):
    rows = [{"id": "EO-001", "scenario": "a"}, {"id": "EO-002", "scenario": "b"}]
    sent = stub_model(monkeypatch, [{"row": "EO-002"}])
    assert p.pick_by_scenario(b"jpeg", "image/jpeg", rows)["id"] == "EO-002"
    assert sent[0][1]["properties"]["row"]["enum"] == ["EO-001", "EO-002"]


def test_check_support_is_one_text_call_with_a_yes_or_no_per_quote(monkeypatch):
    cites = [{"citation": "§ 1", "quote": "q one", "supports": "s one"}, {"citation": "§ 2", "quote": "q two", "supports": "s two"}]
    sent = stub_model(monkeypatch, [{"q1": True, "q2": False}])
    assert p.check_support(cites) == [True, False]
    assert sent[0][1]["required"] == ["q1", "q2"] and sent[0][2] == p.config.TEXT_THINKING
    assert "q two" in sent[0][0] and "s two" in sent[0][0]
    assert p.check_support([]) == []


def test_video_frames_are_spread_and_a_single_odd_frame_is_not_reported(monkeypatch):
    from app import video

    monkeypatch.setitem(p.THRESHOLDS, "video", {"seconds_per_frame": 3, "max_frames": 16, "min_frames": 4,
                                                 "min_confirming_frames": 2})
    assert len(video.frame_times(9)) == 4          # short clip: the minimum
    assert len(video.frame_times(30)) == 10        # one about every 3 seconds
    assert len(video.frame_times(385)) == 16       # long clip: capped
    assert video.frame_times(30)[0] == 1.5 and video.frame_times(30)[-1] == 28.5

    def frame(t, found, good=False):
        return t, {"findings": [{"problem_type": k} for k in found], "photo_quality": {"good_for_evidence": good}}

    per_frame = [frame(1.5, ["mold"]), frame(4.5, ["mold", "leak"]), frame(7.5, []), frame(10.5, ["mold"], good=True),
                 frame(13.5, [])]
    findings, seen = video.merge(per_frame)
    assert [f["problem_type"] for f in findings] == ["mold"]          # the leak was seen in one frame only
    assert findings[0]["time_s"] == 10.5                               # the frame good enough for evidence
    assert findings[0]["seen_at_s"] == [1.5, 4.5, 10.5]
    assert findings[0]["time_range_s"] == [1.5, 10.5] and seen == {"mold": 3, "leak": 1}
    short, _ = video.merge(per_frame[:4][1:2] + per_frame[2:4])        # a 3-frame clip: one frame is enough
    assert sorted(f["problem_type"] for f in short) == ["leak", "mold"]
    plain = [frame(1.5, ["mold"]), frame(4.5, ["mold"]), frame(7.5, ["mold"]), frame(10.5, ["leak"]), frame(13.5, ["leak"])]
    merged, _ = video.merge(plain)
    assert [f["problem_type"] for f in merged] == ["mold", "leak"]    # seen in more frames first
    assert merged[0]["time_s"] == 4.5                                  # no frame judged good: the middle one


def own_connection(db, monkeypatch):
    """analyze() and ask() open and close their own connection; point them at the test database."""
    from pathlib import Path

    path, connect = Path(db.execute("PRAGMA database_list").fetchone()[2]), dbm.connect
    monkeypatch.setattr(dbm, "connect", lambda: connect(path))


def looked(problem_type):
    """What look() returns for a photo that plainly shows one problem."""
    return {"desc": {"findings": [{"problem_type": problem_type, "description": "seen", "where": "wall"}]},
            "check": {problem_type: True} if problem_type in p.CHECKED_TYPES else {}}


def test_a_follow_up_reuses_what_was_read_from_the_photo(db, monkeypatch):
    own_connection(db, monkeypatch)
    calls = []
    monkeypatch.setattr(p, "look", lambda *a: calls.append(1) or looked("mold"))
    seen: dict = {}
    first = p.analyze(b"jpeg", seen=seen, with_explanation=False)
    assert first["findings"][0]["outcome"] == "needs_answer" and seen["desc"] and calls == [1]
    # the tenant answers the question: same picture, so the models are not asked again
    second = p.analyze(b"jpeg", seen=seen, answers={"mold_area_sqft": 15}, with_explanation=False)
    assert second["findings"][0]["rule_id"] == "EO-008" and calls == [1]


def test_without_a_building_record_the_year_built_is_asked(db, monkeypatch):
    own_connection(db, monkeypatch)
    told = {"child_under_6_resides": True, "lead_presumption_rebutted": False, "owner_occupied_unit": False}
    asked = p.analyze(b"jpeg", seen=looked("peeling-paint"), answers=told, with_explanation=False)["findings"][0]
    assert asked["outcome"] == "needs_answer" and asked["questions"][0]["fact"] == "year_built"
    settled = p.analyze(b"jpeg", seen=looked("peeling-paint"), answers={**told, "year_built": 1929},
                        with_explanation=False)["findings"][0]
    assert settled["rule_id"] == "EO-018" and settled["class"] == "C"


def test_a_building_lookup_that_fails_does_not_lose_the_photo(db, monkeypatch):
    own_connection(db, monkeypatch)

    def down(address):
        raise OSError("the city's site is down")

    monkeypatch.setattr(p.building_mod, "lookup", down)
    result = p.analyze(b"jpeg", seen=looked("leak"), address="122 West 167th Street, Bronx", with_explanation=False)
    assert result["findings"][0]["problem_type"] == "leak" and "could not be reached" in result["building_error"]


def test_heat_uses_the_outdoor_temperature(db, monkeypatch):
    own_connection(db, monkeypatch)
    monkeypatch.setattr(p, "_now_facts", lambda: {"hour": 15.0, "heat_season": True})
    monkeypatch.setattr(p.weather, "outside_temp_f", lambda: 40.0)
    cold = p.analyze(b"jpeg", seen=looked("heat-hot-water"), answers={"indoor_temp_f": 60}, with_explanation=False)
    f = cold["findings"][0]
    assert f["rule_id"] == "EO-059" and f["class"] == "C"
    assert {"name": "outside_temp_f", "value": 40.0} == {k: u[k] for u in f["facts_used"] if u["name"] == "outside_temp_f"
                                                        for k in ("name", "value")}


def test_a_question_gets_the_rules_and_law_for_what_it_is_about(db, monkeypatch):
    own_connection(db, monkeypatch)
    assert p.topics("There are roaches in my kitchen") == ["pests"]
    assert p.topics("Can my landlord raise my rent?") == []  # "landlord" is not "lead"
    sent = {}

    def model(parts, schema, thinking):
        sent["prompt"], sent["ids"] = parts[0], schema["properties"]["citations"]["items"]["properties"]["section_id"]["enum"]
        return {"covered": False, "answer": "x", "citations": []}

    monkeypatch.setattr(p.llm, "generate_json", model)
    p.ask("And what about bedbugs?", None, [{"q": "Is mould a violation?", "a": "It depends on the size."}])
    assert '<rules topic="Pests">' in sent["prompt"] and "bedbugs" in sent["prompt"]
    assert '<rules topic="Mould">' in sent["prompt"] and "Tenant: Is mould a violation?" in sent["prompt"]
    assert "nyc-hmc-27-2017-3" in sent["ids"]  # the mould section can now be quoted


def test_a_frame_that_fails_does_not_lose_the_video_and_the_note_is_read_once(monkeypatch, tmp_path):
    from app import video

    stills = [(1.5, b"a"), (4.5, b"b"), (7.5, b"c"), (10.5, b"d"), (13.5, b"e")]
    notes = []

    def analyze(data, mime_type, seen=None, answers=None, **kwargs):
        if data == b"c":
            raise TimeoutError("the model did not answer")
        seen.update({"desc": data.decode()})
        return {"findings": [{"problem_type": "leak", "probability": None, "said": answers}], "photo_quality": None}

    monkeypatch.setattr(video, "frames", lambda path: stills)
    monkeypatch.setattr(video, "duration", lambda path: 15.0)
    monkeypatch.setattr(p, "analyze", analyze)
    monkeypatch.setattr(p, "facts_from_note", lambda note: notes.append(note) or {"leak_source": "roof"})
    seen: dict = {}
    result = video.analyze_video(tmp_path / "clip.mp4", with_explanation=False, save_frames=False,
                                 note="it comes from the roof", seen=seen)
    assert result["video"]["frames_analysed"] == 4 and result["findings"][0]["frames_confirming"] == 4
    assert notes == ["it comes from the roof"] and result["facts_from_description"] == {"leak_source": "roof"}
    assert result["findings"][0]["said"] == {"leak_source": "roof"}
    assert sorted(seen) == ["1.50", "10.50", "13.50", "4.50"]  # kept for a follow-up; the failed frame is not


def test_video_frames_are_all_analysed_at_the_same_time(monkeypatch, tmp_path):
    import threading

    from app import video

    stills = [(float(t), b"jpeg") for t in range(16)]  # the most frames a video is cut into
    together = threading.Barrier(len(stills), timeout=5)  # breaks unless every frame is in flight at once

    def analyze(data, mime_type, **kwargs):
        together.wait()
        return {"findings": [], "photo_quality": None}

    monkeypatch.setattr(video, "frames", lambda path: stills)
    monkeypatch.setattr(video, "duration", lambda path: 48.0)
    monkeypatch.setattr(p, "analyze", analyze)
    result = video.analyze_video(tmp_path / "clip.mp4", with_explanation=False, save_frames=False)
    assert result["video"]["frames_analysed"] == 16 and result["nothing_found"] is True


def test_a_type_the_second_look_does_not_confirm_is_unclear(db, monkeypatch):
    own_connection(db, monkeypatch)
    seen = looked("wall-ceiling-damage")
    seen["check"] = {"wall-ceiling-damage": False}
    result = p.analyze(b"jpeg", seen=seen, with_explanation=False)
    assert result["findings"] == [] and result["probabilities"] == {}
    assert [u["problem_type"] for u in result["unclear"]] == ["wall-ceiling-damage"]
    assert result["unclear"][0]["probability"] is None


def test_a_finding_has_no_probability_and_a_quote_judged_unsupported_is_dropped(db, monkeypatch):
    own_connection(db, monkeypatch)
    result = p.analyze(b"jpeg", seen=looked("mold"), answers={"mold_area_sqft": 15}, with_explanation=False)
    f = result["findings"][0]
    assert f["rule_id"] == "EO-008" and f["probability"] is None and f["confidence"] is None
    s = dbm.sections_for(db, "EO-008")[0]
    quotes = [s["text"][:120], s["text"][200:320]]
    monkeypatch.setattr(p, "explain", lambda items: {"mold": {
        "summary": "x", "citations": [{"section_id": s["id"], "quote": q, "supports": "y"} for q in quotes]}})
    monkeypatch.setattr(p, "check_support", lambda kept: [True, False])
    p.add_explanations(result)
    assert [c["quote"] for c in f["citations"]] == quotes[:1] and f["citations"][0]["support"] is True
    assert f["citations_unsupported"] == 1
