"""Run the API with no keys, for frontend work: `make demo-api`.

The model and the city's records are replaced with fixed answers; everything else is the real app (the decision
matrix, the written explanations and their checked quotes, the letter, the case file, the caps). A photo from
web/public/samples gets the reading written for it below; any other upload is read as mold of unknown size. A typed
description is matched to problem types by keywords (propose_text below), and heat or hot water, and the window
problem, are read from it the same way (facts_from_note).
The building facts are made up for the demo addresses and must never be shown as real records.
"""
import hashlib
import os
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DEEPSEEK_API_KEY", "demo")  # so /api/health says ready; no call ever reaches the model
os.environ.setdefault("NYC_OPENDATA_APP_TOKEN", "demo")  # the city calls are stubbed too

from app import building, case_file, hpd_record, llm, media, pipeline, weather

GOOD = {"sharp_and_lit": True, "close_enough": True, "shows_location": True, "has_scale_reference": True}

# What the model would have read from each sample photo: {"findings": [...]} and the second look.
READINGS = {
    "med-0126": ([("mold", "Dark mold spread across most of the ceiling, heaviest around the light fixture.",
                   "Ceiling, centre of the room"),
                  ("leak", "Brown water stains on the ceiling around the mold.", "Ceiling, around the light")],
                 {"f_mold_size": "30_sqft_or_more", "f_mold_tile_only": "no", "f_cascading": "no", **GOOD}),
    "med-0639": ([("leak", "Water is pouring through the bathroom ceiling light fixture.",
                   "Bathroom ceiling, at the light")],
                 {"f_cascading": "yes", **GOOD, "shows_location": False}),
    "med-0655": ([("peeling-paint", "Paint is flaking off the wall in large curled chips, with older layers showing.",
                   "Lower wall")],
                 {**GOOD}),
    "med-0046": ([("pests", "A food bag with gnaw holes and torn edges, a sign of mice.", "Kitchen shelf")],
                 {"f_pest": "mouse", **GOOD}),
    "med-0555": ([("smoke-co-detector", "A ceiling mount with exposed wires and no detector attached.",
                   "Hallway ceiling")],
                 {"f_device": "smoke", **GOOD}),
    "med-0254": ([("wall-ceiling-damage", "A long crack through the plaster with paint lifting along it.",
                   "Wall beside the door")],
                 {"f_wall": "other", **GOOD}),
}
UNKNOWN = ([("mold", "Dark spots on the wall that look like mold.", "Wall")],
           {"f_mold_size": "cannot_tell", "f_mold_tile_only": "no", **GOOD, "has_scale_reference": False})


def _key(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# An upload is re-saved before the model sees it, so the samples are matched on their re-saved bytes.
SAMPLES = {}
for p in (ROOT / "web/public/samples").glob("med-*.jpg"):
    SAMPLES[_key(media.prepare_image(p.read_bytes())[0])] = p.stem


def look(image: bytes, mime_type: str, timings: dict | None = None) -> dict:
    found, check = READINGS.get(SAMPLES.get(_key(image), ""), UNKNOWN)
    if timings is not None:
        timings["detect_s"], timings["describe_s"] = 1.1, 3.2
    return {"desc": {"findings": [{"problem_type": t, "description": d, "where": w} for t, d, w in found]},
            "check": dict(check)}


def _violation(cls, order, days_ago, apt, text):
    return {"class": cls, "order": order, "date": (date.today() - timedelta(days=days_ago)).isoformat(),
            "apartment": apt, "status": "NOV SENT OUT", "description": text}


BUILDINGS = {  # made-up facts for the demo addresses in docs/api.md
    "122 west 167": ("2025230045", "122 WEST 167 STREET, Bronx, NY, USA", 1929, 4, "multiple_dwelling", None),
    "39-06 114": ("4017720015", "39-06 114 STREET, North Corona, NY, USA", 1965, 70, "multiple_dwelling", True),
    "466 columbia": ("3005170001", "466 COLUMBIA STREET, Brooklyn, NY, USA", 1955, 124, "nycha", None),
    "1180 mace": ("2045300031", "1180 MACE AVENUE, Bronx, NY, USA", 1931, 2, "one_two_family", None),
    "1048 washington": ("2023850017", "1048 WASHINGTON AVENUE, Bronx, NY, USA", 1899, 6, "multiple_dwelling", None),
}


# Made-up points for the demo addresses, so an evidence photo's location can be matched without GeoSearch (Task 016).
# A photo with GPS within 150 m of one of these reads as taken at that address.
POINTS = {"122 west 167": (40.8380, -73.9250), "39-06 114": (40.7500, -73.8560), "466 columbia": (40.6760, -74.0120),
          "1180 mace": (40.8650, -73.8560), "1048 washington": (40.8290, -73.9090)}


def _key_of(address: str) -> str | None:
    a = " ".join(address.lower().replace("street", "").replace("st.", "").replace("avenue", "").split())
    return next((k for k in BUILDINGS if k in a), None)


def geocode(address: str) -> dict:
    k = _key_of(address)
    if not k:
        raise building.AddressNotFound(address)
    bbl, addr = BUILDINGS[k][:2]
    return {"bbl": bbl, "address": addr, "lat": POINTS[k][0], "lon": POINTS[k][1]}


def lookup(address: str, use_cache: bool = True) -> dict:
    a = " ".join(address.lower().replace("street", "").replace("st.", "").replace("avenue", "").split())
    for k, (bbl, addr, year, units, kind, rs) in BUILDINGS.items():
        if k in a:
            recent = [_violation("C", "550", 70, "3F", "§ 27-2017.3 ADM CODE TRACE AND REMEDIATE VISIBLE MOLD CONDITION"),
                      _violation("B", "508", 120, "5A", "§ 27-2005 ADM CODE REPAIR THE BROKEN OR DEFECTIVE PLASTERED SURFACES"),
                      _violation("B", "616", 200, None, "§ 27-2018 ADM CODE ABATE THE NUISANCE CONSISTING OF MICE")]
            return {"address": addr, "bbl": bbl, "year_built": year, "units_res": units, "building_kind": kind,
                    "rent_stabilized": rs, "hpd_registered": kind != "one_two_family",
                    "owner": "DEMO REALTY LLC (made-up)",
                    "managing_agent": None if kind == "one_two_family" else
                    {"name": "DEMO MANAGEMENT CO (made-up)", "address": "100 DEMO STREET, NEW YORK NY 10000 (made-up)"},
                    "open_violations": {"total": 17, "by_class": {"A": 3, "B": 7, "C": 7}, "recent": recent},
                    "cached": True, "seconds": 0.4}
    raise building.AddressNotFound(address)


def record(bbl: str) -> dict:
    today = date.today()
    rows = [{"id": f"1600{i}", "class": c, "order": o, "inspected": (today - timedelta(days=d)).isoformat(),
             "status": "NOV SENT OUT", "status_date": (today - timedelta(days=d - 3)).isoformat(), "open": True,
             "apartment": apt, "description": text}
            for i, (c, o, d, apt, text) in enumerate([
                ("C", "550", 70, "3F", "§ 27-2017.3 ADM CODE TRACE AND REMEDIATE VISIBLE MOLD CONDITION"),
                ("B", "530", 95, "6C", "§ 27-2026 ADM CODE REPAIR THE LEAKY CEILING"),
                ("B", "616", 200, None, "§ 27-2018 ADM CODE ABATE THE NUISANCE CONSISTING OF MICE")])]
    return {"bbl": bbl, "retrieved": today.isoformat(),
            "building": {"address": "DEMO ADDRESS", "yearbuilt": "1965", "unitsres": "70", "ownername": "DEMO REALTY LLC"},
            "registration": {"registered": True, "ends": (today + timedelta(days=200)).isoformat(),
                             "contacts": [{"type": "HeadOfficer", "firstname": "PAT", "lastname": "DEMO",
                                           "corporationname": "DEMO REALTY LLC"}]},
            "violations": {"window": "demo", "open_total": 3, "open_by_class": {"B": 2, "C": 1},
                           "open_by_order": {"550": 1, "530": 1, "616": 1}, "rent_impairing_open": 1, "rows": rows},
            "complaints_last_two_years": {"by_category": {
                "UNSANITARY CONDITION/MOLD": {"complaints": 9, "apartments": 6, "latest": (today - timedelta(days=12)).isoformat()},
                "WATER LEAK/HEAVY FLOW": {"complaints": 4, "apartments": 3, "latest": (today - timedelta(days=40)).isoformat()}}},
            "one_third_of_units": 24, "errors": []}


# A typed report: the problem types its words point at (the chat's topic words), and a few safety phrases. This is a
# stand-in for the model, for the demo only; the real app has no word list (pipeline.propose_text).
DEMO_SAFETY = {"crisis": ("kill myself", "end my life", "hurt myself"), "threat": ("threatened to hurt", "hit me"),
               "lockout": ("locked me out", "changed the locks", "shut off my")}


def propose_text(note: str) -> dict:
    t = note.lower()
    for kind, words in DEMO_SAFETY.items():
        if any(w in t for w in words):
            return {"safety": kind, "problem_types": []}
    if "?" in t and not any(w in t for w in ("my ", "i have", "there's", "there is")):
        return {"safety": None, "problem_types": []}  # a question about the law, not a report
    return {"safety": None, "problem_types": [x for x in pipeline.topics(t) if x in pipeline.DEFINITIONS][:2]}


def generate_json(parts, schema, thinking=None):
    """Only the chat's answer reaches here. Everything else that would call the model is replaced below."""
    text = parts[-1] if isinstance(parts[-1], str) else ""
    q = text.split("<question>")[-1].split("</question>")[0].lower() if "<question>" in text else ""
    off = any(w in q for w in ("poem", "homework", "recipe", "ignore"))
    strategy = any(w in q for w in ("withhold", "sue", "strike", "break the lease", "strategy"))
    return {"safety": "none", "on_topic": not off, "covered": True, "strategy": strategy, "citations": [],
            "answer": ("Under the Housing Maintenance Code your landlord has to keep the apartment in good repair and "
                       "fix the conditions in your case within the deadline once HPD issues a violation notice. Put the "
                       "request in writing and keep a copy; a 311 complaint asks HPD to inspect. (Demo answer: the model "
                       "isn't connected in this server.)")}


WINDOW_WORDS = {"guard": r"\bguards?\b", "bars": r"\bbars?\b|\bgates?\b",
                "glass_or_lock": r"\bglass\b|\bpanes?\b|\bsash\b|\bcracked\b|won['’]?t (close|lock)|\block\b"}


def facts_from_note(note: str) -> dict:
    """Which of heat or hot water, and which window problem, the tenant named, by keyword; nothing when they name
    more than one or none."""
    t = note.lower()
    water = bool(re.search(r"\bhot water\b|\bshower\b|\btap\b", t))
    heat = bool(re.search(r"\bheat\b|\bheating\b|\bradiators?\b|\bfreezing\b|\btoo cold\b", t))
    said = {}
    if water != heat:
        said["hhw_problem"] = "hot_water" if water else "heat"
    if "no heat" in t:
        said["no_heat"] = True
    window = [k for k, words in WINDOW_WORDS.items() if re.search(words, t)]
    if len(window) == 1:
        said["window_problem"] = window[0]
    return said


pipeline.look = look
pipeline.propose_text = propose_text
pipeline.facts_from_note = facts_from_note
# The chat's topics: the keywords that are the real app's fallback, in place of the model call (Task 013).
pipeline.route_topics = lambda question, earlier=(): pipeline.topics(question)[:pipeline.MAX_TOPICS]
pipeline.check_support = lambda citations: [True] * len(citations)
building.lookup = lookup
building.geocode = geocode
hpd_record.main = record
weather.outside_temp_f = lambda: 38.0
llm.generate_json = generate_json
case_file.llm = llm

if __name__ == "__main__":
    import uvicorn

    print(f"demo API (no model, made-up building facts): {len(SAMPLES)} sample photos matched")
    uvicorn.run("app.main:app", host="127.0.0.1", port=int(os.environ.get("PORT", "8000")))
