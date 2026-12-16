import os

import pytest

from app import building, hpd_record


def test_building_kind_from_pluto_facts():
    assert building.building_kind(4, "122W 167 LLC", "C3") == "multiple_dwelling"
    assert building.building_kind(2, "XU, LEE", "B2") == "one_two_family"
    assert building.building_kind(1, "SMITH", "A1") == "one_two_family"
    assert building.building_kind(120, "NYC HOUSING AUTHORITY", "D3") == "nycha"
    assert building.building_kind(40, "SOME CONDO", "R4") == "condo"
    assert building.building_kind(None, None, None) is None
    assert building.building_kind(0, "A STORE LLC", "K1") is None


@pytest.mark.skipif(not os.environ.get("RUN_LIVE"), reason="live network test; run with RUN_LIVE=1")
def test_live_lookup_of_a_demo_building(tmp_path, monkeypatch):
    monkeypatch.setattr(building, "RUNTIME_DB", tmp_path / "runtime.db")  # throwaway cache file
    b = building.lookup("122 West 167th Street, Bronx")
    assert b["bbl"] == "2025140062"
    assert b["year_built"] == 1929 and b["building_kind"] == "multiple_dwelling"
    assert b["open_violations"]["total"] >= 0 and b["cached"] is False
    assert building.lookup("122 West 167th Street, Bronx")["cached"] is True


class Reply:
    def __init__(self, properties, point=None):
        self._p, self._point = properties, point

    def raise_for_status(self):
        pass

    def json(self):
        geometry = {"geometry": {"type": "Point", "coordinates": self._point}} if self._point else {}
        return {"features": [{"properties": self._p, **geometry}] if self._p else []}


def geocoder_says(monkeypatch, label, housenumber, bbl="2025140062", point=None):
    p = {"label": label, "housenumber": housenumber, "addendum": {"pad": {"bbl": bbl}}}
    monkeypatch.setattr(building.httpx, "get", lambda *a, **k: Reply(p, point))


def test_the_address_comes_with_its_point_for_matching_evidence_photos(monkeypatch):
    geocoder_says(monkeypatch, "122 WEST 167 STREET, Bronx, NY, USA", "122", point=[-73.9254, 40.8375])  # lon, lat
    geo = building.geocode("122 West 167th Street, Bronx")
    assert (geo["lat"], geo["lon"]) == (40.8375, -73.9254)
    geocoder_says(monkeypatch, "122 WEST 167 STREET, Bronx, NY, USA", "122")  # no geometry: no point, no error
    assert building.geocode("122 West 167th Street, Bronx")["lat"] is None


def test_a_match_is_kept_only_if_it_is_the_house_number_that_was_typed(monkeypatch):
    geocoder_says(monkeypatch, "122 WEST 167 STREET, Bronx, NY, USA", "122")
    assert building.geocode("122 West 167th Street, Bronx")["bbl"] == "2025140062"
    geocoder_says(monkeypatch, "39-06 114 STREET, North Corona, NY, USA", "39-06")
    assert building.geocode("3906 114th Street Queens")["address"].startswith("39-06")  # with or without the hyphen
    # the geocoder always returns its nearest guess; these are what it gave for text that isn't that address
    geocoder_says(monkeypatch, "218 PENNSYLVANIA AVENUE, Brooklyn, NY, USA", "218")
    with pytest.raises(building.AddressNotFound):
        building.geocode("1600 Pennsylvania Avenue, Washington DC")
    geocoder_says(monkeypatch, "PS/IS 217 ROOSEVELT ISLAND, New York, NY, USA", None)
    with pytest.raises(building.AddressNotFound):
        building.geocode("is my landlord allowed to do this")


# ---------------------------------------------------------------- the managing agent (Task 017)

AGENT_ROWS = [
    {"type": "CorporateOwner", "corporationname": "39-06 114 ST REALTY LLC", "businesshousenumber": "1",
     "businessstreetname": "MAIN ST", "businesscity": "NEW YORK", "businessstate": "NY", "businesszip": "10001"},
    {"type": "Agent", "firstname": "PAT", "lastname": "LEE"},  # no address: can't be mailed
    {"type": "Agent", "corporationname": "ACME MANAGEMENT CORP", "businesshousenumber": "200",
     "businessstreetname": "BROADWAY", "businesscity": "NEW YORK", "businessstate": "NY", "businesszip": "10007"},
]


def contacts_are(monkeypatch, rows):
    asked = []

    def soda(dataset, params):
        asked.append((dataset, params))
        if isinstance(rows, Exception):
            raise rows
        return rows
    monkeypatch.setattr(building, "_soda", soda)
    return asked


def test_the_managing_agent_comes_from_the_registration_contacts(monkeypatch):
    asked = contacts_are(monkeypatch, AGENT_ROWS)
    agent = building.managing_agent([{"registrationid": "123456"}])
    assert agent == {"name": "ACME MANAGEMENT CORP", "address": "200 BROADWAY, NEW YORK NY 10007"}
    # the case file's query: the same dataset and fields
    assert asked == [(hpd_record.CONTACTS, {"registrationid": "123456", "$select": hpd_record.CONTACT_FIELDS})]


def test_no_agent_without_a_registration_or_when_the_contacts_fail(monkeypatch):
    asked = contacts_are(monkeypatch, AGENT_ROWS)
    assert building.managing_agent([]) is None
    assert asked == []  # no registration, no query
    contacts_are(monkeypatch, AGENT_ROWS[:2])
    assert building.managing_agent([{"registrationid": "1"}]) is None  # the only agent has no address
    contacts_are(monkeypatch, RuntimeError("503 from Socrata"))
    assert building.managing_agent([{"registrationid": "1"}]) is None


def test_the_building_carries_its_managing_agent(monkeypatch):
    def soda(dataset, params):
        return {building.PLUTO: [{"unitsres": "30", "yearbuilt": "1931", "ownername": "39-06 114 ST REALTY LLC"}],
                building.VIOLATIONS: [], building.REGISTRATIONS: [{"registrationid": "9", "registrationenddate": "2027-09-01T00:00:00"}],
                hpd_record.CONTACTS: AGENT_ROWS}[dataset]
    monkeypatch.setattr(building, "_soda", soda)
    b = building._fetch("4017720015")
    assert b["managing_agent"]["name"] == "ACME MANAGEMENT CORP" and b["hpd_registered"] is True
