"""The case file, built from a fixture HPD record. No network calls: the record fetch and the model are stubbed."""
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import case_file as cf
from app import db as dbm
from app import hpd_record, llm
from app.main import app

TODAY = date(2026, 12, 13)

CASE = {
    "prepared_on": "2026-12-13",
    "building": {"address": "39-06 114 STREET", "bbl": "4017720015", "year_built": 1965, "units_res": 30,
                 "building_kind": "multiple_dwelling", "rent_stabilized": True},
    "apartment": "4B",
    "findings": [
        {"problem_type": "mold", "problem": "Mould", "what_the_photo_shows": "Dark mould on the wall.", "where": "Lower wall",
         "outcome": "violation", "class": "B", "class_options": None, "landlord_deadline": "30 days from mailing of notice",
         "hpd_orders": "550", "how_settled": "settled",
         "citations": [{"citation": "NYC Admin Code § 27-2017.3", "quote": "shall constitute a hazardous violation"}]},
        {"problem_type": "pests", "problem": "Pests", "what_the_photo_shows": "Roaches.", "where": "",
         "outcome": "violation", "class": "B", "class_options": None, "landlord_deadline": "30 days",
         "hpd_orders": "none expected (550 excluded); in practice 508", "how_settled": "settled", "citations": []},
    ],
    "next_steps": [
        {"code": "A1", "path": "Get it fixed", "step": "Tell the landlord in writing", "detail": "Keep a copy."},
        {"code": "A2", "path": "Get it fixed", "step": "File a 311 complaint", "detail": "311 sends it to HPD."},
    ],
    "court_evidence": "Written records of notice, copies of letters.",
}


def viol(id_, order, cls, inspected, apt, open_=True, desc=""):
    return {"id": id_, "class": cls, "order": order, "inspected": inspected, "status": "NOV SENT OUT",
            "status_date": inspected, "open": open_, "apartment": apt, "description": desc}


RECORD = {
    "bbl": "4017720015",
    "retrieved": "2026-12-13",
    "building": {"unitsres": "30"},
    "registration": {"registered": True, "ends": "2027-09-01", "contacts": [
        {"type": "CorporateOwner", "corporationname": "39-06 114 ST REALTY LLC", "businesshousenumber": "1",
         "businessstreetname": "MAIN ST", "businesscity": "NEW YORK", "businessstate": "NY", "businesszip": "10001"},
        {"type": "Agent", "firstname": "PAT", "lastname": "LEE"},
        {"type": "SiteManager", "firstname": "SAM", "lastname": "ROE"},
    ]},
    "violations": {"open_total": 3, "rows": [
        viol("1", "550", "B", "2026-10-01", "7C"),                 # elsewhere, 73 days since: 43 overdue
        viol("2", "550", "B", "2026-11-20", "4B"),                 # the tenant's, not yet overdue
        viol("3", "550", "B", "2026-01-05", "4B", open_=False),    # closed
        viol("4", "508", "C", "2026-11-01", "2A"),                 # pests, Class C: 21 days, 21 overdue
        viol("5", "583", "B", "2026-01-01", "4B"),                 # a leak: no finding asks for it
    ]},
    "complaints_last_two_years": {"total": 40, "by_category": {
        "UNSANITARY CONDITION/MOLD": {"complaints": 12, "apartments": 10, "latest": "2026-11-30"},
        "UNSANITARY CONDITION/PESTS": {"complaints": 6, "apartments": 4, "latest": "2026-12-01"},
        "UNSANITARY CONDITION/GARBAGE/RECYCLING STORAGE": {"complaints": 20, "apartments": 15, "latest": "2026-12-02"},
        "PAINT/PLASTER/WALL": {"complaints": 2, "apartments": 2, "latest": "2026-05-01"},
    }},
    "one_third_of_units": 10,
    "errors": [],
}


@pytest.fixture(autouse=True)
def isolated(db, monkeypatch, tmp_path):
    """The throwaway test database, a throwaway runtime.db, and no model unless a test provides one."""
    test_file = Path(db.execute("PRAGMA database_list").fetchone()[2])
    real_connect = dbm.connect
    monkeypatch.setattr(dbm, "connect", lambda path=None: real_connect(test_file))
    monkeypatch.setattr(cf, "RUNTIME_DB", tmp_path / "runtime.db")

    def no_model(*a, **k):
        raise RuntimeError("no model in tests")
    monkeypatch.setattr(llm, "generate_json", no_model)


def model_says(monkeypatch, out):
    monkeypatch.setattr(llm, "generate_json", lambda *a, **k: out)


# ---------------------------------------------------------------- pieces

def test_order_numbers_from_free_text():
    assert cf.order_numbers("550") == ["550"]
    assert cf.order_numbers("616, 617 or 624; else 556") == ["616", "617", "624", "556"]
    assert cf.order_numbers("none expected (550 excluded); in practice HPD has issued 553 Class A "
                            "orders (~1,900 since 2019)") == ["553"]
    assert cf.order_numbers(None) == []


@pytest.mark.parametrize(("cls", "ptype", "desc", "days"), [
    ("A", "leak", "", 90), ("B", "leak", "", 30), ("C", "leak", "", 1),
    ("C", "mold", "", 21), ("C", "pests", "", 21), ("C", "peeling-paint", "", 21),
    ("C", "window", "INSTALL WINDOW GUARDS", 21), ("C", "window", "REPAIR BROKEN PANE", 1),
    ("B", "heat-hot-water", "", 0), ("C", "heat-hot-water", "", 0), (None, "leak", "", None),
])
def test_grace_days(cls, ptype, desc, days):
    assert cf.grace_days(cls, ptype, desc) == days


def test_overdue_counts_from_inspection_and_only_when_open():
    assert cf.overdue_days(viol("1", "550", "B", "2026-10-01", "7C"), "mold", TODAY) == 43
    assert cf.overdue_days(viol("2", "550", "B", "2026-11-20", "4B"), "mold", TODAY) is None
    assert cf.overdue_days(viol("3", "550", "B", "2026-01-05", "4B", open_=False), "mold", TODAY) is None
    assert cf.overdue_days(viol("6", "999", "C", "2026-12-12", "1A"), "heat-hot-water", TODAY) == 1


def test_match_puts_the_tenants_apartment_first():
    mold, pests = cf.match(CASE, RECORD, TODAY)
    assert [v["id"] for v in mold["violations"]] == ["2", "3", "1"]
    assert [v["in_apartment"] for v in mold["violations"]] == [True, True, False]
    assert mold["violations"][2]["overdue_days"] == 43
    assert pests["orders"] == ["508"] and pests["violations"][0]["overdue_days"] == 21


def test_pattern_uses_the_category_table():
    pat = cf.pattern(CASE, RECORD)
    assert [p["category"] for p in pat] == ["UNSANITARY CONDITION/MOLD", "UNSANITARY CONDITION/PESTS"]
    assert [p["third_or_more"] for p in pat] == [True, False]
    paint = cf.pattern({**CASE, "findings": [{**CASE["findings"][0], "problem_type": "peeling-paint"}]}, RECORD)
    assert [p["category"] for p in paint] == ["PAINT/PLASTER/WALL"]


def test_responsible_lists_owner_and_agent_only():
    who = hpd_record.responsible(RECORD)
    assert [(p["role"], p["name"]) for p in who["people"]] == [
        ("Corporate owner", "39-06 114 ST REALTY LLC"), ("Managing agent", "PAT LEE")]
    assert who["people"][0]["address"] == "1 MAIN ST, NEW YORK NY 10001"


# ---------------------------------------------------------------- the whole file

def test_file_has_the_nine_sections_and_states_the_facts():
    md = cf.write(CASE, RECORD, TODAY)
    heads = [line for line in md.splitlines() if line.startswith("## ")]
    assert [h.split(". ", 1)[1] for h in heads] == [
        "Summary", "What the tenant documented", "What HPD's record shows for these problems",
        "The pattern in the building", "Who is responsible for the building", "Timeline",
        "What to bring to Housing Court", "Suggested next step", "Sources and limits"]
    assert '"shall constitute a hazardous violation"' in md
    assert "| 2026-11-20 | B | 550 | 4B (yours) | yes |" in md
    assert "appears overdue by 43 days" in md
    assert "583" not in md.split("## 3.")[1].split("## 4.")[0]  # no finding asked for the leak order
    assert "is 10, at least one third" in md
    assert "Managing agent: PAT LEE" in md
    assert "retrieved 2026-12-13" in md and "not legal advice" in md
    assert "written by a template" in md  # the model is unavailable in this test
    assert "- **Tell the landlord in writing**" in md and "- **File a 311 complaint**" in md


def test_no_apartment_means_building_wide():
    md = cf.write({**CASE, "apartment": None}, RECORD, TODAY)
    assert "No apartment was given, so these are building-wide." in md
    assert "(yours)" not in md


def test_unregistered_building_and_failed_lookups_are_stated():
    record = {**RECORD, "registration": {"registered": False, "contacts": []},
              "violations": {"rows": []}, "errors": ["URLError: timed out"]}
    md = cf.write(CASE, record, TODAY)
    assert "no current HPD registration" in md
    assert "The violation records could not be retrieved" in md
    assert "- A lookup failed: URLError: timed out" in md


def test_model_prose_is_used_when_its_numbers_are_in_the_facts(monkeypatch):
    model_says(monkeypatch, {"summary": "Mould was documented. HPD recorded it in 4B on 2026-11-20, and 10 apartments "
                                        "complained about mould.", "next_step": "A2", "why": "HPD has records already."})
    md = cf.write(CASE, RECORD, TODAY)
    assert "10 apartments complained about mould" in md
    assert "**File a 311 complaint** (Get it fixed). HPD has records already." in md
    assert "written by a model" in md


def test_a_summary_with_an_invented_number_is_replaced(monkeypatch):
    model_says(monkeypatch, {"summary": "There were 57 complaints about mould.", "next_step": "A1", "why": "Start here."})
    md = cf.write(CASE, RECORD, TODAY)
    assert "57" not in md
    assert "The tenant documented mould, pests at 39-06 114 STREET." in md
    assert "**Tell the landlord in writing** (Get it fixed). Start here." in md  # the step pick has no numbers to check


def test_a_next_step_outside_the_case_is_ignored(monkeypatch):
    model_says(monkeypatch, {"summary": "Mould was documented.", "next_step": "Z9", "why": "Because."})
    md = cf.write(CASE, RECORD, TODAY)
    assert "Because." not in md and "The steps that apply:" in md


# ---------------------------------------------------------------- the API

ANALYSIS = {
    "building": CASE["building"],
    "findings": [{"problem_type": "mold", "title": "Mould", "outcome": "violation", "class": "B",
                  "deadline": {"text": "30 days from mailing of notice"}, "hpd_order": "550", "certainty": "settled",
                  "description": "Dark mould.", "citations": [],
                  "next_steps": [{"code": "A1", "path": "Get it fixed", "title": "Tell the landlord in writing",
                                  "detail": "Keep a copy."}]}],
}


def test_post_then_get_returns_the_case_file(monkeypatch):
    monkeypatch.setattr(hpd_record, "main", lambda bbl: RECORD)
    client = TestClient(app)
    r = client.post("/api/case-file", json={"analysis": ANALYSIS, "apartment": "4B"})
    assert r.status_code == 200 and r.json()["status"] == "in_progress"
    got = client.get(f"/api/case-file/{r.json()['case_id']}").json()  # the background task has run by now
    assert got["status"] == "completed"
    assert got["markdown"].startswith("# Case file: 39-06 114 STREET, apartment 4B")
    assert got["case"]["findings"][0]["problem_type"] == "mold"
    assert set(got) == {"case_id", "status", "markdown", "case", "seconds"}


def test_a_failed_record_fetch_is_saved_as_failed(monkeypatch):
    def boom(bbl):
        raise OSError("down")
    monkeypatch.setattr(hpd_record, "main", boom)
    client = TestClient(app)
    case_id = client.post("/api/case-file", json={"analysis": ANALYSIS}).json()["case_id"]
    assert client.get(f"/api/case-file/{case_id}").json()["status"] == "failed"


def test_case_file_needs_a_building():
    r = TestClient(app).post("/api/case-file", json={"analysis": {"findings": []}})
    assert r.status_code == 400


def test_a_step_detail_given_as_headings_is_written_as_one_line():
    assert cf._detail_text({"Who": "Landlord", "Timeline": "Before going further."}) == \
        "Who: Landlord. Timeline: Before going further."
    assert cf._detail_text("Keep a copy.") == "Keep a copy." and cf._detail_text(None) == ""


def test_the_summary_falls_back_to_the_template_when_the_days_limit_is_reached(monkeypatch):
    def capped(*a, **k):
        raise llm.BudgetReached("limit")
    monkeypatch.setattr(llm, "generate_json", capped)
    md = cf.write(CASE, RECORD, TODAY)
    assert "written by a template" in md and "The tenant documented mould, pests at 39-06 114 STREET." in md


def test_a_finding_unsettled_on_whether_it_is_a_violation_has_no_inspector_line(db, monkeypatch):
    """A NYCHA leak (EO-006) carries the classes HPD's data shows; the case file says the class isn't settled."""
    from tests.test_pipeline import own_connection

    own_connection(db, monkeypatch)
    finding = {"problem_type": "leak", "title": "Leaks", "description": "Water through the ceiling.", "where": "",
               "outcome": "not_settled", "rule_id": "EO-006", "class": None, "class_options": ["A", "B", "C"],
               "deadline": None, "citations": [], "next_steps": []}
    analysis = {"building": CASE["building"], "findings": [finding, {**finding, "outcome": "inspector_decides",
                                                                       "rule_id": "EO-001"}]}
    case = cf.build_case(analysis, "4B")
    assert [f["class_options"] for f in case["findings"]] == [None, ["A", "B", "C"]]
    md = cf.write({**CASE, "findings": case["findings"]}, RECORD, TODAY)
    documented = md.split("## 2.")[1].split("## 3.")[0]
    assert documented.count("Class not settled") == 1
    assert documented.count("Class A, B, C: the HPD inspector decides") == 1
