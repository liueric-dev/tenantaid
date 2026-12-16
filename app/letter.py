"""Drafts for the tenant: a letter to the landlord and the text of a 311 complaint.

Both are filled in by code from an /api/analyze response. No model writes them, so every legal statement
is one the pipeline already produced: the class and deadline from the decision matrix, and quotes that
were checked against the cited section. The tenant reviews and sends them; the app never sends anything.
"""
import json
from datetime import date, datetime
from functools import cache

from app import config, llm
from app import db as dbm

REPORTABLE = ("violation", "inspector_decides", "not_settled")
RETALIATION = "st-rpl-223-b"


def _class_sentence(f: dict) -> str:
    d = (f.get("deadline") or {}).get("text")
    if f["outcome"] == "violation" and f.get("class"):
        s = f"HPD classifies this as a Class {f['class']} ({(f.get('class_meaning') or '').lower()}) violation."
        if (f.get("deadline") or {}).get("unit") == "none":
            return s + " The law gives no grace period to correct it."
        return s + (f" Once HPD issues a notice of violation, the owner has {d.split(' from ')[0].split(' after ')[0]} to correct it." if d else "")
    if f["outcome"] == "inspector_decides":
        o = f.get("class_options") or []
        opts = o[0] if len(o) == 1 else ", ".join(o[:-1]) + " or " + o[-1] if o else ""
        return f"HPD treats this as a violation. Its inspector assigns the class ({opts}), which sets the time to correct it."
    return ""


MAX_AVAILABILITY, MAX_MAILING_ADDRESS = 120, 200  # characters (Task 017)


def _quotes(citations: list[dict], key: list[dict]) -> list[dict]:
    """Up to two quotes, picked by code: those from the sections the matrix says the violation rests on, in the
    explanation's order (Task 018). The law behind the class and deadline is named, not quoted, at the end of the
    class sentence (_basis_ref; Task 018, revised): its quotes ran to 600 characters and restated that sentence. With no
    violation quote, the first other citation stands, then the first of all; a finding never loses its only quote.
    The retaliation section has its own sentence."""
    cs = [c for c in citations if c["section_id"] != RETALIATION]
    violation = {k["section_id"] for k in key if k["role"] == "violation"}
    basis = {k["section_id"] for k in key if k["role"] == "basis"}
    picked: list[dict] = []
    for c in cs:
        if c["section_id"] in violation and (c["section_id"], c["quote"]) not in {(p["section_id"], p["quote"]) for p in picked}:
            picked.append(c)
    return picked[:2] or [c for c in cs if c["section_id"] not in basis][:1] or cs[:1]


def _basis_ref(key: list[dict], quoted: list[dict]) -> str:
    """The law behind the class and deadline, by citation: "NYC Admin Code § 27-2115". Sections already quoted
    are left out."""
    seen = {c["section_id"] for c in quoted}
    return "; ".join(k["citation"] for k in key if k["role"] == "basis" and k["section_id"] not in seen and k.get("citation"))


def _with_ref(sentence: str, ref: str) -> str:
    return f"{sentence[:-1]} ({ref})." if sentence and ref and sentence.endswith(".") else sentence


def _num(v) -> str | None:
    if isinstance(v, bool) or not isinstance(v, int | float):
        return None
    return str(int(v)) if float(v).is_integer() else f"{v:.1f}"


def _when_true(sentence: str):
    return lambda v: sentence if v is True else None


PESTS = {"rat": "rats", "mouse": "mice", "roach": "roaches", "bedbug": "bed bugs"}
LEAK_SOURCES = {"roof": "the roof", "pipe": "a pipe"}
# What the tenant found, in their own words for the letter and the 311 text (Task 018). Only facts that describe
# the condition: who lives in the apartment, and what the code worked out (hour, season, weather), stay out.
READINGS = {
    "indoor_temp_f": lambda v: _num(v) and f"The temperature in the apartment was {_num(v)}°F.",
    "water_temp_f": lambda v: _num(v) and f"The hot water at the tap was {_num(v)}°F.",
    "no_heat": _when_true("There was no heat at all."),
    "no_hot_water": _when_true("There was no hot water at all."),
    "mold_area_sqft": lambda v: _num(v) and f"The mold covers about {_num(v)} square feet.",
    "pest": lambda v: v in PESTS and f"I have seen {PESTS[v]}.",
    "leak_source": lambda v: v in LEAK_SOURCES and f"The water is coming from {LEAK_SOURCES[v]}.",
    "cascading": _when_true("Water is cascading or soaking electrical fixtures."),
    "collapse": _when_true("Part of the wall or ceiling has collapsed or is collapsing."),
}
TENANT_SOURCES = ("answer", "your description", "photo")


def _readings(f: dict) -> str:
    """The finding's facts that came from the tenant (an answer, their description or their photo), as sentences."""
    out: list[str] = []
    for u in f.get("facts_used") or []:
        make = READINGS.get(u.get("name"))
        s = make(u.get("value")) if make and u.get("source") in TENANT_SOURCES else None
        if s and s not in out:
            out.append(s)
    return " ".join(out)


def _join(*parts: str | None) -> str:
    return " ".join(p.strip() for p in parts if p and p.strip())


def _availability(text: str | None) -> str:
    """What the tenant typed, fitted into "I am available ...": a first word that isn't an acronym starts lower case,
    and the sentence's own full stop replaces theirs."""
    t = " ".join((text or "").split()).rstrip(".").strip()
    if not t:
        return "[days and times]"
    first = t.split()[0]
    return t if first.isupper() and len(first) > 1 else t[0].lower() + t[1:]


def _mailing_line(mailing_address: str | None, building: dict) -> str:
    """The line under "To:": what the tenant typed, else the managing agent on HPD's registration, else a blank."""
    typed = ", ".join(x.strip() for x in (mailing_address or "").splitlines() if x.strip())
    if typed:
        return typed
    agent = building.get("managing_agent") or {}
    if agent.get("address"):
        return ", ".join(x for x in (agent.get("name"), agent["address"]) if x)
    return "[mailing address]"


# The 311 article for each finding (Task 019): manifest ids in data/process/manifest.jsonl, picked by reading each
# article's text. 311's "Wall Complaint" is for stand-alone and retaining walls, and its "Window Guard Complaint" for
# a landlord who won't install guards on request, so walls, ceilings and windows go to Apartment Maintenance, which
# lists them.
ARTICLES_BY_TYPE = {
    "heat-hot-water": "proc-311-heat-hot-water-complaint",
    "mold": "proc-311-mold-complaint",
    "leak": "proc-311-water-leak-in-building",
    "pests": "proc-311-residential-pest-complaint",
    "exposed-wiring": "proc-311-electrical-complaint",
    "elevator": "proc-311-elevator-complaint",
    "blocked-exit": "proc-311-blocked-exit-fire-escape",
    "no-water-sewage": "proc-311-no-water-pressure-temperature",
}
ARTICLES_BY_RULE = {"EO-092": "proc-311-sewage-leak-indoors", "EO-088": "proc-311-stove-knob-covers-complaint"}
ARTICLES_BY_PEST = {"rat": "proc-311-rat-mouse-complaint", "bedbug": "proc-311-bed-bug-complaint"}
LEAD_ARTICLE = "proc-311-lead-paint"  # peeling or chipped paint where a child under 6 lives
NYCHA_ARTICLE = "proc-311-nycha-maintenance-complaint"
DEFAULT_ARTICLE = "proc-311-apartment-maintenance-complaint"
MANIFEST = config.DATA / "process/manifest.jsonl"


@cache
def _manifest() -> dict[str, dict]:
    return {r["id"]: r for r in (json.loads(ln) for ln in MANIFEST.read_text(encoding="utf-8").splitlines() if ln.strip())}


def article_id(f: dict) -> str:
    """The 311 article a finding is reported under."""
    facts = {u.get("name"): u.get("value") for u in f.get("facts_used") or []}
    # 311's Lead Paint article takes "Possible lead paint dangers in a NYCHA apartment" too, so it comes first
    if f["problem_type"] == "peeling-paint" and facts.get("child_under_6_resides") is True:
        return LEAD_ARTICLE
    if facts.get("building_kind") == "nycha":
        return NYCHA_ARTICLE
    if f.get("rule_id") in ARTICLES_BY_RULE:
        return ARTICLES_BY_RULE[f["rule_id"]]
    if f["problem_type"] == "pests":
        return ARTICLES_BY_PEST.get(facts.get("pest"), ARTICLES_BY_TYPE["pests"])
    return ARTICLES_BY_TYPE.get(f["problem_type"], DEFAULT_ARTICLE)


def article(f: dict) -> dict:
    r = _manifest()[article_id(f)]
    return {"problem_type": f["problem_type"], "title": r["title"].removesuffix(" (NYC311 article)"),
            "url": r["source_url"]}


def _today() -> date:
    """Today in New York, where the tenant is, whatever the server's clock zone."""
    return datetime.now(llm.NEW_YORK).date()


def fix_by_date(text: str | None) -> date | None:
    """The date the tenant asks the repair to be made by (Task 020; HPD: "asks for the repairs to be made by a
    certain date"). ValueError, with a sentence to show, for a date that doesn't parse or has passed."""
    if not (text or "").strip():
        return None
    try:
        d = date.fromisoformat(text.strip())
    except ValueError:
        raise ValueError("Use a date like 2026-12-31.") from None
    if d < _today():
        raise ValueError("The fix-by date has passed.")
    return d


def draft(analysis: dict, tenant_name: str | None = None, apartment: str | None = None,
          availability: str | None = None, mailing_address: str | None = None, fix_by: str | None = None) -> dict:
    by = fix_by_date(fix_by)
    findings = [f for f in analysis.get("findings", []) if f.get("outcome") in REPORTABLE]
    if not findings:
        raise ValueError("There is nothing to put in a letter: no finding is a condition the landlord must repair.")
    b = analysis.get("building") or {}
    address = b.get("address") or "[building address]"
    owner = b.get("owner") or "[Landlord or managing agent]"
    apt = apartment or "[apartment number]"
    name = tenant_name or "[Your name]"
    today = _today().strftime("%B %-d, %Y")

    conn = dbm.connect()
    try:
        protected = any(RETALIATION in [s["id"] for s in dbm.sections_for(conn, f["rule_id"])]
                        for f in findings if f.get("rule_id"))
        key = {f["rule_id"]: dbm.key_sections(conn, f["rule_id"]) for f in findings if f.get("rule_id")}
    finally:
        conn.close()

    items = []
    for i, f in enumerate(findings, 1):
        lines = [_join(f"{i}. {f['title']}.", f.get("description"), _readings(f))]
        if f.get("where"):
            lines.append(f"   Location: {f['where']}.".replace("..", "."))
        k = key.get(f.get("rule_id"), [])
        quoted = _quotes(f.get("citations", []), k)
        for c in quoted:
            lines.append(f"   {c['citation']} says: \"{c['quote']}\"")
        cs = _with_ref(_class_sentence(f), _basis_ref(k, quoted))
        if cs:
            lines.append(f"   {cs}")
        items.append("\n".join(lines))

    plural = len(findings) > 1
    letter = "\n\n".join([
        today,
        f"To: {owner}\n{_mailing_line(mailing_address, b)}\nRe: {'Conditions' if plural else 'A condition'} needing repair at {address}, Apartment {apt}",
        f"Dear {owner},",
        (f"I am the tenant of the apartment above. I am writing to tell you about the following "
        f"{'conditions' if plural else 'condition'} and to ask that you repair {'them' if plural else 'it'}."),
        "\n\n".join(items),
        *([f"Please make the {'repairs' if plural else 'repair'} by {by.strftime('%B %-d, %Y')}."] if by else []),
        f"Please contact me to arrange access for the repair. I am available {_availability(availability)}.",
        ("If this is not repaired, I may file a complaint with 311, which refers it to the Department of Housing "
        "Preservation and Development (HPD) for inspection."),
        *(["State law protects tenants from retaliation for making a complaint like this one (Real Property Law § 223-b)."]
          if protected else []),
        "I am keeping a copy of this letter and proof that it was delivered.",
        f"Sincerely,\n{name}\nApartment {apt}, {address}",
    ])
    complaint = "\n".join(
        _join(f"{f['title']} in apartment {apt} at {address}.", f.get("description"), _readings(f),
              f"Location: {f['where']}." if f.get("where") else None)
        for f in findings)
    return {
        "letter": letter,
        "complaint_311": complaint,
        "notes": [
            "This is a draft. Check every detail and fill in the parts in square brackets before you send it.",
            "Send the letter in a way that gives you proof of delivery, such as certified mail, and keep a copy.",
            "For 311, call 311 or use the 311 website or app, and keep the service request number.",
        ],
        "findings_included": [f["problem_type"] for f in findings],
        "articles_311": [article(f) for f in findings],
    }
