"""The case file: a tenant's findings set against their building's public HPD record.

    case = build_case(analysis, apartment="4B")   # from an /api/analyze result that has a building
    case_id = start(case)                         # records the case; status in_progress
    build(case_id)                                # fetches the record and writes the file (run in the background)
    status(case_id)                               # {'case_id', 'status', 'markdown', 'case', 'seconds'}

Every table, date, count and name is computed here from the case and the record. One model call writes the
summary and says which next step fits and why; if it fails, or its summary has a number that isn't in the facts
it was given, a summary written from a template is used instead. Nothing is ever sent anywhere.
Cases and results are kept in var/runtime.db.
"""
import json
import logging
import re
import sqlite3
import time
import uuid
from datetime import date, timedelta
from fnmatch import fnmatch

from app import config, hpd_record, llm
from app import db as dbm

log = logging.getLogger("tenant")
RUNTIME_DB = config.VAR / "runtime.db"

# HPD complaint categories ("major/minor") that bear on each problem type.
CATEGORIES = {
    "leak": ["WATER LEAK/*"],
    "mold": ["UNSANITARY CONDITION/MOLD"],
    "peeling-paint": ["PAINT/PLASTER/*"],
    "wall-ceiling-damage": ["PAINT/PLASTER/*"],
    "pests": ["UNSANITARY CONDITION/PESTS"],
    "smoke-co-detector": ["SAFETY/SMOKE DETECTOR", "SAFETY/CARBON MONOXIDE DETECTOR"],
    "window": ["DOOR/WINDOW/WINDOW FRAME", "DOOR/WINDOW/WINDOW PANE", "SAFETY/WINDOW GUARD BROKEN/MISSING"],
    "heat-hot-water": ["HEAT/HOT WATER/*"],
}
CLASS_DAYS = {"A": 90, "B": 30, "C": 1}  # Class C is 24 hours
C_21_DAYS = {"mold", "pests", "peeling-paint"}  # and window guards, judged from the violation's description
LIMITS = ("This is a draft to help the tenant organise their evidence. It is not legal advice, and nothing has been "
          "sent to anyone.")


# ---------------------------------------------------------------- storage

def _db() -> sqlite3.Connection:
    config.VAR.mkdir(exist_ok=True)
    db = sqlite3.connect(RUNTIME_DB)
    db.execute("""CREATE TABLE IF NOT EXISTS cases (
        id TEXT PRIMARY KEY, created REAL, bbl TEXT, case_json TEXT, status TEXT, markdown TEXT, finished REAL)""")
    return db


def start(case: dict) -> str:
    case_id = f"case-{uuid.uuid4().hex[:10]}"
    db = _db()
    try:
        db.execute("INSERT INTO cases (id, created, bbl, case_json, status) VALUES (?,?,?,?,?)",
                   (case_id, time.time(), case["building"]["bbl"], json.dumps(case), "in_progress"))
        db.commit()
    finally:
        db.close()
    return case_id


def _finish(case_id: str, state: str, markdown: str | None) -> None:
    db = _db()
    try:
        db.execute("UPDATE cases SET status = ?, markdown = ?, finished = ? WHERE id = ?",
                   (state, markdown, time.time(), case_id))
        db.commit()
    finally:
        db.close()


def build(case_id: str, today: date | None = None) -> None:
    """Fetch the record, write the case file and save it. Never raises: a failure is saved as status failed."""
    db = _db()
    try:
        row = db.execute("SELECT case_json FROM cases WHERE id = ?", (case_id,)).fetchone()
    finally:
        db.close()
    if not row:
        return
    try:
        case = json.loads(row[0])
        record = hpd_record.main(case["building"]["bbl"])
        _finish(case_id, "completed", write(case, record, today or date.today()))
    except Exception:  # the caller is a background task; the failure is logged and saved
        log.exception("case file failed")
        _finish(case_id, "failed", None)


def status(case_id: str) -> dict | None:
    db = _db()
    try:
        row = db.execute("SELECT created, status, markdown, case_json, finished FROM cases WHERE id = ?",
                         (case_id,)).fetchone()
    finally:
        db.close()
    if not row:
        return None
    created, state, markdown, case_json, finished = row
    return {"case_id": case_id, "status": state, "markdown": markdown, "case": json.loads(case_json),
            "seconds": round((finished or time.time()) - created, 1)}


# ---------------------------------------------------------------- the case

def _detail_text(detail) -> str:
    """A step's detail as one line. The analysis gives it as {heading: text}."""
    if isinstance(detail, dict):
        return " ".join(f"{k}: {str(v).rstrip('.')}." for k, v in detail.items() if v)
    return detail or ""


def build_case(analysis: dict, apartment: str | None = None) -> dict:
    """Turn an analyze() result into the small case record the file is built from."""
    b = analysis.get("building")
    if not b:
        raise ValueError("A case file needs a building. Run the analysis with an address.")
    conn = dbm.connect()
    try:
        steps = {r["code"]: dict(r) for r in conn.execute("SELECT code, path_title, summary, detail FROM escalation_steps")}
    finally:
        conn.close()
    findings, next_steps = [], {}
    for f in analysis.get("findings", []):
        findings.append({
            "problem_type": f.get("problem_type"),
            "problem": f["title"], "what_the_photo_shows": f.get("description"), "where": f.get("where"),
            "outcome": f["outcome"], "class": f.get("class"),
            # classes the inspector picks from, only when it is a violation at all: a row unsettled on that (EO-006,
            # EO-046) lists classes from HPD's data, which aren't the tenant's
            "class_options": f.get("class_options") if f["outcome"] == "inspector_decides" else None,
            "landlord_deadline": (f.get("deadline") or {}).get("text"),
            "hpd_orders": f.get("hpd_order"), "how_settled": f.get("certainty"),
            "citations": [{"citation": c["citation"], "quote": c["quote"]} for c in f.get("citations", [])],
        })
        for s in f.get("next_steps", []):
            next_steps[s["code"]] = {"code": s["code"], "path": s["path"], "step": s["title"],
                                     "detail": _detail_text(s.get("detail"))}
    b3 = steps.get("B3")
    return {
        "prepared_on": date.today().isoformat(),
        "building": {k: b.get(k) for k in ("address", "bbl", "year_built", "units_res", "building_kind", "rent_stabilized")},
        "apartment": apartment,
        "findings": findings,
        "next_steps": [next_steps[k] for k in sorted(next_steps)],
        "court_evidence": b3["summary"] if b3 else None,
    }


# ---------------------------------------------------------------- matching the record

def order_numbers(text: str | None) -> list[str]:
    """HPD order numbers named in a rule's free-text hpd_orders, such as "616, 617 or 624; else 556".
    A number followed by "excluded" is left out, and so is one inside a larger figure such as "1,900"."""
    found = []
    for m in re.finditer(r"(?<![\d.~])(?<!\d,)\d{3}(?!\d|,\d)", text or ""):
        if re.match(r"\s*excluded", text[m.end():]):
            continue
        if m.group() not in found:
            found.append(m.group())
    return found


def _apt(s: str | None) -> str:
    return re.sub(r"[^0-9A-Z]", "", (s or "").upper()).lstrip("0")


def grace_days(cls: str | None, problem_type: str, description: str = "") -> int | None:
    """Days the owner has after the inspection, by class. None when the class isn't known."""
    if problem_type == "heat-hot-water":
        return 0
    if cls == "C" and (problem_type in C_21_DAYS or "GUARD" in description.upper()):
        return 21
    return CLASS_DAYS.get(cls or "")


def overdue_days(row: dict, problem_type: str, today: date) -> int | None:
    """Days past the inspection date plus the class period, for an open violation. None if not overdue."""
    if not row.get("open") or not row.get("inspected"):
        return None
    days = grace_days(row.get("class"), problem_type, row.get("description") or "")
    if days is None:
        return None
    late = (today - (date.fromisoformat(row["inspected"]) + timedelta(days=days))).days
    return late if late > 0 else None


def match(case: dict, record: dict, today: date) -> list[dict]:
    """For each finding, the violations on the record with one of its order numbers. The tenant's apartment first."""
    rows = record.get("violations", {}).get("rows", [])
    mine = _apt(case.get("apartment"))
    out = []
    for f in case["findings"]:
        orders = order_numbers(f.get("hpd_orders"))
        hits = []
        for r in rows:
            if str(r.get("order")) not in orders:
                continue
            here = bool(mine) and _apt(r.get("apartment")) == mine
            hits.append({**r, "in_apartment": here, "overdue_days": overdue_days(r, f.get("problem_type") or "", today)})
        hits.sort(key=lambda r: r.get("inspected") or "", reverse=True)  # newest first,
        hits.sort(key=lambda r: not r["in_apartment"])  # then the tenant's own apartment ahead of the rest
        out.append({"problem": f["problem"], "problem_type": f.get("problem_type"), "orders": orders, "violations": hits})
    return out


def pattern(case: dict, record: dict) -> list[dict]:
    """Complaints of the last two years in the categories that bear on the tenant's problems."""
    by_cat = record.get("complaints_last_two_years", {}).get("by_category", {})
    third = record.get("one_third_of_units")
    wanted = [p for f in case["findings"] for p in CATEGORIES.get(f.get("problem_type") or "", [])]
    out = []
    for cat, d in by_cat.items():
        if any(fnmatch(cat, p) for p in wanted):
            out.append({"category": cat, **d,
                        "third_or_more": None if not third else d["apartments"] >= third})
    return sorted(out, key=lambda x: -x["complaints"])


def responsible(record: dict) -> dict:
    reg = record.get("registration") or {}
    people = []
    for c in reg.get("contacts", []):
        kind = c.get("type") or ""
        if not (kind.endswith("Owner") or kind == "Agent"):
            continue
        name = c.get("corporationname") or " ".join(x for x in (c.get("firstname"), c.get("lastname")) if x)
        street = " ".join(x for x in (c.get("businesshousenumber"), c.get("businessstreetname")) if x)
        place = " ".join(x for x in (c.get("businesscity"), c.get("businessstate"), c.get("businesszip")) if x)
        people.append({"role": "Managing agent" if kind == "Agent" else re.sub(r"(?<!^)([A-Z])", r" \1", kind).capitalize(),
                       "name": name or "(no name given)", "address": ", ".join(x for x in (street, place) if x) or None})
    return {"registered": bool(reg.get("registered")), "ends": reg.get("ends"), "people": people}


def timeline(matches: list[dict], pat: list[dict], retrieved: str) -> list[tuple[str, str]]:
    events = set()
    for m in matches:
        for v in m["violations"]:
            where = f"apartment {v['apartment']}" if v.get("apartment") else "the building"
            if v.get("inspected"):
                events.add((v["inspected"], (f"HPD inspected and recorded a Class {v.get('class') or '?'} violation "
                                            f"(order {v.get('order')}) in {where}")))
            if v.get("status_date") and v.get("status"):
                events.add((v["status_date"], f"Violation {v.get('id')} status: {v['status']}"))
    for p in pat:
        if p.get("latest"):
            events.add((p["latest"], f"Most recent complaint in {p['category']}"))
    events.add((retrieved, "HPD record retrieved for this case file"))
    return sorted(events)


# ---------------------------------------------------------------- the prose

PROSE_SCHEMA = {
    "type": "object",
    "properties": {"summary": {"type": "string"}, "next_step": {"type": "string"}, "why": {"type": "string"}},
    "required": ["summary", "next_step", "why"],
}


def _numbers(text: str) -> set[int]:
    return {int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", text) if n.replace(",", "").isdigit()}


def template_summary(facts: dict) -> str:
    probs = ", ".join(f["problem"].lower() for f in facts["findings"]) or "no problems"
    s = [f"The tenant documented {probs} at {facts['building'].get('address') or 'the building'}."]
    n = sum(len(m["violations"]) for m in facts["matches"])
    s.append(f"HPD's public record shows {n} violation{'s' if n != 1 else ''} with the same order numbers"
             if n else "HPD's public record shows no violations with the same order numbers")
    s[-1] += f", {facts['overdue']} of them open and past the class period." if facts["overdue"] else "."
    if facts["pattern"]:
        top = facts["pattern"][0]
        s.append(f"In the last two years there were {top['complaints']} complaints about "
                 f"{top['category'].lower()} from {top['apartments']} apartments.")
    return " ".join(s)


def prose(facts: dict, next_steps: list[dict]) -> dict:
    """The summary and the suggested next step. Falls back to a template; never raises."""
    codes = [s["code"] for s in next_steps]
    fallback = {"summary": template_summary(facts), "next_step": None, "why": None, "written_by": "template"}
    schema = json.loads(json.dumps(PROSE_SCHEMA))
    if codes:
        schema["properties"]["next_step"]["enum"] = codes
    prompt = (
        "You are writing part of a case file for a New York City tenant. Use only the facts below.\n"
        "- summary: three to five plain sentences on what the tenant documented, what HPD's record shows for "
        "those problems, and any pattern among neighbours' complaints. Use only numbers and dates that appear in "
        "the facts. Don't give legal advice and don't urge any action.\n"
        "- next_step: the code of the one step that fits best"
        + (f", from: {', '.join(codes)}" if codes else " (leave empty; there are none)") + ".\n"
        "- why: one or two sentences saying why that step fits these facts.\n\n"
        f"<facts>\n{json.dumps(facts, indent=1)}\n</facts>\n\n<steps>\n{json.dumps(next_steps, indent=1)}\n</steps>"
    )
    try:
        out = llm.generate_json([prompt], schema, config.TEXT_THINKING)
    except Exception:  # the file is still useful without the model's prose
        log.warning("case file prose failed", exc_info=True)
        return fallback
    summary = (out.get("summary") or "").strip()
    allowed = _numbers(json.dumps(facts)) | _numbers(json.dumps(next_steps))
    if not summary or not _numbers(summary) <= allowed:
        log.warning("case file summary had a number not in the facts; using the template")
        summary, written = fallback["summary"], "template"
    else:
        written = "model"
    step = out.get("next_step") if out.get("next_step") in codes else None
    return {"summary": summary, "next_step": step, "why": (out.get("why") or "").strip() if step else None,
            "written_by": written}


# ---------------------------------------------------------------- the file

def _quote(s: str) -> str:
    return s.replace("|", "/").replace("\n", " ")


def write(case: dict, record: dict, today: date) -> str:
    matches = match(case, record, today)
    pat = pattern(case, record)
    who = responsible(record)
    third = record.get("one_third_of_units")
    retrieved = record.get("retrieved") or today.isoformat()
    overdue = sum(1 for m in matches for v in m["violations"] if v["overdue_days"])
    facts = {
        "building": case["building"], "apartment": case.get("apartment"),
        "findings": [{k: f.get(k) for k in ("problem", "class", "class_options", "landlord_deadline")} for f in case["findings"]],
        "matches": [{"problem": m["problem"], "violations": [{k: v.get(k) for k in
                     ("class", "order", "inspected", "open", "apartment", "in_apartment", "overdue_days")}
                     for v in m["violations"]]} for m in matches],
        "overdue": overdue,
        "pattern": pat, "one_third_of_units": third,
        "registered": who["registered"],
    }
    words = prose(facts, case["next_steps"])
    b = case["building"]
    out = [f"# Case file: {b.get('address') or b.get('bbl')}" + (f", apartment {case['apartment']}" if case.get("apartment") else ""),
           f"Prepared {today.isoformat()}. BBL {b.get('bbl')}.", ""]

    out += ["## 1. Summary", "", words["summary"], ""]

    out += ["## 2. What the tenant documented", ""]
    for f in case["findings"]:
        cls = f"Class {f['class']}" if f.get("class") else (
            f"Class {', '.join(f['class_options'])}: the HPD inspector decides" if f.get("class_options") else "Class not settled")
        out.append(f"### {f['problem']}")
        out.append(f"- What the photo shows: {f.get('what_the_photo_shows') or 'not described'}"
                   + (f" ({f['where']})" if f.get("where") else ""))
        out.append(f"- {cls}. Landlord's deadline: {f.get('landlord_deadline') or 'not settled'}.")
        for c in f.get("citations", []):
            out.append(f"- {c['citation']}: \"{c['quote']}\"")
        out.append("")

    out += ["## 3. What HPD's record shows for these problems", ""]
    if not record.get("violations", {}).get("rows") and record.get("errors"):
        out += ["The violation records could not be retrieved (see Sources and limits).", ""]
    for m in matches:
        out.append(f"### {m['problem']}")
        if not m["orders"]:
            out += ["No HPD order number is linked to this problem, so the record can't be matched.", ""]
            continue
        if not m["violations"]:
            out += [f"No violations with order {', '.join(m['orders'])} were inspected in the last two years or are open.", ""]
            continue
        if not case.get("apartment"):
            out.append("No apartment was given, so these are building-wide.")
        out += ["", "| Inspected | Class | Order | Apartment | Open | Status |", "|---|---|---|---|---|---|"]
        for v in m["violations"]:
            where = (v.get("apartment") or "building") + (" (yours)" if v["in_apartment"] else "")
            state = "yes" if v.get("open") else "no"
            if v["overdue_days"]:
                state += f", appears overdue by {v['overdue_days']} days"
            out.append(f"| {v.get('inspected') or '?'} | {v.get('class') or '?'} | {v.get('order')} | {_quote(where)} | "
                       f"{state} | {_quote(v.get('status') or '')} |")
        out.append("")
    if overdue:
        out += [("\"Appears overdue\" counts from the inspection date. The legal deadline runs from HPD's notice to the "
                "owner, which isn't in the public data, so the real date may be later."), ""]

    out += ["## 4. The pattern in the building", ""]
    if not pat:
        out += ["No complaints in the related categories in the last two years.", ""]
    else:
        out += ["Complaints to HPD in the last two years:", "",
                "| Category | Complaints | Apartments | Most recent |", "|---|---|---|---|"]
        out += [f"| {p['category']} | {p['complaints']} | {p['apartments']} | {p.get('latest') or '?'} |" for p in pat]
        out.append("")
        if third:
            most = max(pat, key=lambda p: p["apartments"])
            cmp_ = "at least" if most["apartments"] >= third else "fewer than"
            out += [(f"The building has {b.get('units_res') or 'an unknown number of'} residential units; one third is {third}. "
                    f"The most apartments complaining in one category ({most['category']}) is {most['apartments']}, "
                    f"{cmp_} one third. A third or more of the tenants can ask Housing Court to appoint an administrator "
                    "(a 7-A proceeding)."), ""]

    out += ["## 5. Who is responsible for the building", ""]
    if not who["registered"]:
        out += ["The building has no current HPD registration on record.", ""]
    else:
        out += [f"- {p['role']}: {p['name']}" + (f", {p['address']}" if p["address"] else "") for p in who["people"]]
        if not who["people"]:
            out.append("- Registered, but no owner or managing agent is listed.")
        if who.get("ends"):
            out.append(f"- Registration ends {who['ends']}.")
        out.append("")

    out += ["## 6. Timeline", ""]
    out += [f"- {d}: {e}" for d, e in timeline(matches, pat, retrieved)] + [""]

    out += ["## 7. What to bring to Housing Court", "", case.get("court_evidence") or "Not available.", ""]

    out += ["## 8. Suggested next step", ""]
    steps = {s["code"]: s for s in case["next_steps"]}
    if words["next_step"]:
        s = steps[words["next_step"]]
        out += [f"**{s['step']}** ({s['path']}). {words['why']}", "", s.get("detail") or "", ""]
    elif steps:
        out += ["The steps that apply:", ""] + [f"- **{s['step']}** ({s['path']}). {s.get('detail') or ''}"
                                                for s in steps.values()] + [""]
    else:
        out += ["No escalation steps apply to these findings.", ""]

    out += ["## 9. Sources and limits", "",
            (f"- HPD violations, HPD complaints, HPD registrations and PLUTO from NYC Open Data, retrieved {retrieved}. "
            "This is public record."),
            "- Violations inspected in the last two years, plus any still open. Complaints from the last two years.",
            f"- The summary was written by {'a model from the facts above' if words['written_by'] == 'model' else 'a template'}.",
            f"- {LIMITS}"]
    out += [f"- A lookup failed: {e}" for e in record.get("errors", [])]
    return "\n".join(out) + "\n"
