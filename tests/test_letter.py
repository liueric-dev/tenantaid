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


# ---------------------------------------------------------------- the quotes and the readings (Task 018)

def cite(section_id, quote):
    return {"section_id": section_id, "citation": section_id, "quote": quote}


HOT_WATER = {"problem_type": "heat-hot-water", "title": "Heat and hot water", "outcome": "not_settled",
             "rule_id": "EO-067", "description": "", "where": "",
             "citations": [cite("nyc-hmc-27-2031", "hot water at a constant minimum temperature of one hundred twenty "
                                                   "degrees Fahrenheit"),
                           cite("st-mdl-302-a", "The provisions of this section shall apply to all cities with a "
                                                "population of four hundred thousand or more.")],
             "facts_used": [{"name": "hhw_problem", "value": "hot_water", "source": "answer"},
                            {"name": "hour", "value": 23, "source": "derived"},
                            {"name": "water_temp_f", "value": 104.0, "source": "answer"},
                            {"name": "building_kind", "value": "multiple_dwelling", "source": "building"}]}


def test_the_letter_quotes_the_law_the_violation_rests_on():
    text = letter.draft({"findings": [HOT_WATER]})["letter"]
    assert "nyc-hmc-27-2031 says:" in text and "st-mdl-302-a" not in text and "four hundred thousand" not in text


def test_the_class_and_deadline_law_is_named_not_quoted():
    f = {**HOT_WATER, "rule_id": "EO-064", "outcome": "violation", "class": "C", "class_meaning": "Immediately hazardous",
         "deadline": {"unit": "none"},
         "citations": [cite("nyc-hmc-27-2115", "twenty-four hours in the case of immediately hazardous violations"),
                       cite("st-rpl-223-b", "No landlord shall serve a notice"),
                       cite("nyc-hmc-27-2031", "one hundred twenty degrees Fahrenheit")]}
    text = letter.draft({"findings": [f]})["letter"]
    assert "nyc-hmc-27-2031 says:" in text and "nyc-hmc-27-2115 says:" not in text and "twenty-four hours" not in text
    assert "The law gives no grace period to correct it (NYC Admin Code § 27-2115)." in text
    assert "st-rpl-223-b says:" not in text


def test_a_class_and_deadline_quote_stands_when_it_is_the_only_one():
    f = {**HOT_WATER, "rule_id": "EO-064", "outcome": "violation", "class": "C", "class_meaning": "Immediately hazardous",
         "deadline": {"unit": "none"}, "citations": [cite("nyc-hmc-27-2115", "twenty-four hours")]}
    text = letter.draft({"findings": [f]})["letter"]
    assert 'nyc-hmc-27-2115 says: "twenty-four hours"' in text
    assert "to correct it." in text and "(NYC Admin Code § 27-2115)" not in text  # quoted already, not named twice


def test_with_no_key_section_quoted_the_first_citation_stands():
    f = {**HOT_WATER, "citations": [cite("st-mdl-302-a", "all cities"), cite("st-rpapl-770", "a second one")]}
    text = letter.draft({"findings": [f]})["letter"]
    assert "st-mdl-302-a says:" in text and "st-rpapl-770" not in text


def test_the_tenants_readings_go_in_the_letter_and_the_311_text():
    out = letter.draft({"findings": [HOT_WATER]}, apartment="4B")
    assert "1. Heat and hot water. The hot water at the tap was 104°F." in out["letter"]
    assert "The hot water at the tap was 104°F." in out["complaint_311"]
    assert "23" not in out["complaint_311"] and "multiple" not in out["letter"]  # worked out by code, not the tenant's


def test_only_the_condition_and_only_what_the_tenant_said():
    used = [{"name": "child_under_6_resides", "value": True, "source": "answer"},
            {"name": "no_heat", "value": False, "source": "answer"},
            {"name": "indoor_temp_f", "value": 61, "source": "weather"},
            {"name": "pest", "value": "rat", "source": "photo"},
            {"name": "mold_area_sqft", "value": 12.5, "source": "your description"}]
    out = letter.draft({"findings": [{**HOT_WATER, "facts_used": used}]})
    item = out["letter"].split("1. Heat and hot water.")[1].split("\n")[0]
    assert item == " I have seen rats. The mold covers about 12.5 square feet."


# ---------------------------------------------------------------- the 311 article (Task 019)

def finding(problem_type, rule_id=None, **facts):
    return {"problem_type": problem_type, "rule_id": rule_id,
            "facts_used": [{"name": k, "value": v, "source": "answer"} for k, v in facts.items()]}


def kanumber(f):
    return letter.article(f)["url"].rsplit("=", 1)[1]


def test_every_problem_type_has_an_article_in_the_manifest(db):
    for (t,) in db.execute("SELECT id FROM problem_types"):
        a = letter.article(finding(t))
        assert a["url"].startswith("https://portal.311.nyc.gov/article/?kanumber=KA-") and "NYC311" not in a["title"], t
    for aid in [*letter.ARTICLES_BY_RULE.values(), *letter.ARTICLES_BY_PEST.values(), letter.LEAD_ARTICLE,
                letter.NYCHA_ARTICLE]:
        assert aid in letter._manifest(), aid


def test_the_article_follows_the_problem_the_pest_the_child_and_the_building():
    assert kanumber(finding("heat-hot-water")) == "KA-01036"
    assert kanumber(finding("pests", pest="rat")) == "KA-01107"
    assert kanumber(finding("pests", pest="bedbug")) == "KA-01236"
    assert kanumber(finding("pests", pest="roach")) == "KA-02278"
    assert kanumber(finding("peeling-paint", child_under_6_resides=True)) == "KA-02134"
    assert kanumber(finding("peeling-paint", child_under_6_resides=False)) == "KA-01074"
    assert kanumber(finding("wall-ceiling-damage")) == "KA-01074"  # 311's Wall Complaint is for stand-alone walls
    assert kanumber(finding("no-water-sewage", "EO-092")) == "KA-01068"
    assert kanumber(finding("mold", building_kind="nycha")) == "KA-01076"
    assert kanumber(finding("peeling-paint", "EO-027", building_kind="nycha", child_under_6_resides=True)) == "KA-02134"
    assert letter.article(finding("mold"))["title"] == "Mold Complaint"


def test_the_letter_returns_the_articles():
    out = letter.draft(ANALYSIS)
    assert [a["problem_type"] for a in out["articles_311"]] == ["mold", "leak"]
    assert out["articles_311"][0]["url"].endswith("KA-02262")


# ---------------------------------------------------------------- the fix-by date (Task 020)

def test_fix_by_asks_for_the_repair_by_that_date(monkeypatch):
    from datetime import date
    monkeypatch.setattr(letter, "_today", lambda: date(2026, 12, 16))
    one = letter.draft({"findings": [HOT_WATER]}, fix_by="2026-12-31")["letter"]
    assert "Please make the repair by December 31, 2026.\n\nPlease contact me" in one
    assert "Please make the repairs by December 18, 2026." in letter.draft(ANALYSIS, fix_by="2026-12-18")["letter"]
    assert "Please make the" not in letter.draft(ANALYSIS)["letter"]
    assert "Please make the repair by December 16, 2026." in letter.draft({"findings": [HOT_WATER]}, fix_by="2026-12-16")["letter"]


def test_the_route_refuses_a_bad_or_past_fix_by_date(monkeypatch):
    from datetime import date

    from fastapi.testclient import TestClient

    from app.main import app
    monkeypatch.setattr(letter, "_today", lambda: date(2026, 12, 16))
    client = TestClient(app)
    r = client.post("/api/letter", json={"analysis": ANALYSIS, "fix_by": "Dec 31"})
    assert r.status_code == 400 and r.json()["detail"] == "Use a date like 2026-12-31."
    r = client.post("/api/letter", json={"analysis": ANALYSIS, "fix_by": "2026-12-15"})
    assert r.status_code == 400 and r.json()["detail"] == "The fix-by date has passed."
    assert client.post("/api/letter", json={"analysis": ANALYSIS, "fix_by": "2026-12-31"}).status_code == 200
