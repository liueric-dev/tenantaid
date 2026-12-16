"""The letter draft, built from a saved analysis shape. No network calls."""
from pathlib import Path

import pytest

from app import db as dbm
from app import letter

ANALYSIS = {
    "building": {"address": "39-06 114 STREET, North Corona, NY, USA", "owner": "39-06 114 ST REALTY LLC"},
    "findings": [
        {"problem_type": "mold", "title": "Mould", "outcome": "violation", "rule_id": "EO-008", "class": "B",
         "class_meaning": "Hazardous", "deadline": {"value": 30, "unit": "days", "text": "30 days from mailing of notice"},
         "description": "Dark mould across the lower wall.", "where": "Lower half of the wall",
         "citations": [{"section_id": "nyc-hmc-27-2017-3", "citation": "NYC Admin Code § 27-2017.3",
                        "quote": "shall constitute a hazardous violation"}]},
        {"problem_type": "leak", "title": "Leaks", "outcome": "inspector_decides", "rule_id": "EO-001", "class": None,
         "class_options": ["A", "B", "C"], "deadline": {"value": None, "unit": None, "text": "by assigned class"},
         "description": "Water staining at the baseboard.", "where": "", "citations": []},
        {"problem_type": "mold", "title": "Mould", "outcome": "not_landlord_responsibility", "rule_id": "EO-015",
         "description": "Surface mould on grout.", "citations": []},
    ],
}


@pytest.fixture(autouse=True)
def use_test_db(db, monkeypatch):
    """Point the letter code at the throwaway test database instead of var/tenant.db."""
    test_file = Path(db.execute("PRAGMA database_list").fetchone()[2])
    real_connect = dbm.connect
    monkeypatch.setattr(dbm, "connect", lambda path=None: real_connect(test_file))


def test_letter_states_only_what_the_analysis_found():
    out = letter.draft(ANALYSIS, tenant_name="A. Tenant", apartment="4B")
    text = out["letter"]
    assert "39-06 114 ST REALTY LLC" in text and "Apartment 4B" in text and "A. Tenant" in text
    assert "Class B (hazardous) violation" in text and "the owner has 30 days to correct it" in text
    assert '"shall constitute a hazardous violation"' in text
    assert "inspector assigns the class (A, B or C)" in text
    assert "grout" not in text  # the tenant's own duty is not put to the landlord
    assert "Real Property Law § 223-b" in text
    assert out["findings_included"] == ["mold", "leak"]
    assert "apartment 4B" in out["complaint_311"]


def test_letter_leaves_blanks_for_what_it_does_not_know():
    out = letter.draft({"findings": ANALYSIS["findings"][:1]})
    assert "[apartment number]" in out["letter"] and "[Your name]" in out["letter"] and "[building address]" in out["letter"]


def test_no_letter_when_nothing_is_the_landlords_to_fix():
    with pytest.raises(ValueError):
        letter.draft({"findings": ANALYSIS["findings"][2:]})


# ---------------------------------------------------------------- the tenant's inputs (Task 017)

AGENT = {"name": "ACME MANAGEMENT CORP", "address": "200 BROADWAY, NEW YORK NY 10007"}


def test_availability_replaces_the_placeholder():
    text = letter.draft(ANALYSIS, availability="Weekdays after 6 p.m., weekends.")["letter"]
    assert "I am available weekdays after 6 p.m., weekends." in text and "[days and times]" not in text
    assert "I am available MWF mornings." in letter.draft(ANALYSIS, availability="MWF mornings")["letter"]


def test_the_mailing_address_is_the_tenants_then_the_agents_then_a_blank():
    with_agent = {**ANALYSIS, "building": {**ANALYSIS["building"], "managing_agent": AGENT}}
    typed = letter.draft(with_agent, mailing_address="PO Box 12\nBronx NY 10452")["letter"]
    assert "To: 39-06 114 ST REALTY LLC\nPO Box 12, Bronx NY 10452\nRe:" in typed and "ACME" not in typed
    agent = letter.draft(with_agent)["letter"]
    assert "To: 39-06 114 ST REALTY LLC\nACME MANAGEMENT CORP, 200 BROADWAY, NEW YORK NY 10007\nRe:" in agent
    assert "To: 39-06 114 ST REALTY LLC\n[mailing address]\nRe:" in letter.draft(ANALYSIS)["letter"]


def test_the_route_takes_the_inputs_and_refuses_long_ones():
    from fastapi.testclient import TestClient

    from app.main import app
    client = TestClient(app)
    r = client.post("/api/letter", json={"analysis": ANALYSIS, "availability": "Evenings", "mailing_address": "1 Main St"})
    assert r.status_code == 200 and "I am available evenings." in r.json()["letter"] and "\n1 Main St\n" in r.json()["letter"]
    r = client.post("/api/letter", json={"analysis": ANALYSIS, "availability": "x" * 121})
    assert r.status_code == 400 and r.json()["detail"] == "Keep the availability under 120 characters."
    r = client.post("/api/letter", json={"analysis": ANALYSIS, "mailing_address": "x" * 201})
    assert r.status_code == 400 and r.json()["detail"] == "Keep the mailing address under 200 characters."
