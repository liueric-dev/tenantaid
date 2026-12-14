"""Write the explanation of every decision-matrix row that has law sections, once (Task 005).

    uv run python scripts/build_explanations.py

For each row, pipeline.explain writes the explanation from the row and its law alone (no photo line), then
pipeline.check_citations and pipeline.check_support check its quotes. A quote is kept only if it passes both.
The result is data/problem-map/explanations.json, committed so a person can read and correct it; the app uses an
entry only while its hash matches the row and its sections (pipeline.add_explanations).

A row whose entry still matches is skipped, so a hand correction survives a rerun and an interrupted run picks up
where it stopped. To write a row again, delete its entry. What the checks removed, and the cost, are written to
eval/results/explanations-build.json.
"""
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, llm, pipeline
from app import db as dbm

FIELDS = ("summary", "landlord_duties", "tenant_rights", "tenant_responsibilities")
ABOUT = ("Plain-language explanation of each row of the decision matrix, written once by the model from the row "
         "and its law sections and checked: every quote is word for word in its section, and the model agreed it "
         "supports its statement. Written by scripts/build_explanations.py; corrections by hand are welcome. An entry "
         "is used only while `hash` matches its row and sections (app/pipeline.py, explanation_hash).")
SUMMARY = config.ROOT / "eval/results/explanations-build.json"


def rows(conn) -> list[dict]:
    """Every row that has law sections, as pipeline.explain takes it, with no photo description."""
    out = []
    for r in conn.execute("SELECT id FROM rules ORDER BY id"):
        rule = dbm.get_rule(conn, r["id"])
        sections = dbm.sections_for(conn, r["id"])
        if sections:
            out.append({"problem_type": rule["problem_type"], "description": None, "rule": rule,
                        "sections": sections, "finding": {}})
    return out


def write_one(item: dict) -> tuple[dict, dict]:
    """(entry, what the checks removed). Raises if the model gives no usable explanation or support answer."""
    w = pipeline.explain([item]).get(item["problem_type"])
    if not w:
        raise ValueError("no explanation for this problem type in the reply")
    kept, dropped = pipeline.check_citations(w.get("citations", []), {s["id"]: s for s in item["sections"]})
    support = pipeline.check_support(kept)
    good = [{**c, "support": True} for c, ok in zip(kept, support, strict=True) if ok is True]
    entry = {"hash": pipeline.explanation_hash(item["rule"], item["sections"]), "model": config.MODEL,
             "date": date.today().isoformat(), "explanation": {k: w.get(k, "") for k in FIELDS}, "citations": good}
    return entry, {"quotes": len(w.get("citations", [])), "not_word_for_word": dropped,
                   "unsupported": len(kept) - len(good)}


def build(conn, existing: dict[str, dict], workers: int = 8, on_entry=None) -> tuple[dict[str, dict], dict]:
    """Write every missing or stale entry. Returns (all entries, summary). on_entry(entries) is called with all
    entries so far each time one is written, so the caller can save progress."""
    entries = dict(existing)
    every = rows(conn)
    todo = [it for it in every
            if (existing.get(it["rule"]["id"]) or {}).get("hash") != pipeline.explanation_hash(it["rule"], it["sections"])]
    lock = threading.Lock()

    def one(item):
        llm.reset()
        rule_id = item["rule"]["id"]
        try:
            entry, removed = write_one(item)
        except Exception as e:  # noqa: BLE001 - a row that fails is reported and left for the next run
            return {"rule_id": rule_id, "error": f"{type(e).__name__}: {str(e)[:300]}", "calls": llm.calls()}
        with lock:
            entries[rule_id] = entry
            if on_entry:
                on_entry(dict(entries))
        return {"rule_id": rule_id, **removed, "calls": llm.calls()}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        done = list(pool.map(one, todo))
    ok = [d for d in done if "error" not in d]
    spend = llm.summarise([c for d in done for c in d["calls"]])
    summary = {
        "model": config.MODEL, "text_thinking": config.TEXT_THINKING, "run_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "rows_with_sections": len(every), "already_up_to_date": len(every) - len(todo), "written_now": len(ok),
        "failed": {d["rule_id"]: d["error"] for d in done if "error" in d},
        "quotes_written": sum(d["quotes"] for d in ok),
        "removed_not_word_for_word": sum(d["not_word_for_word"] for d in ok),
        "removed_unsupported": sum(d["unsupported"] for d in ok),
        "tokens_and_cost": spend,
    }
    return entries, summary


def save(path: Path, entries: dict[str, dict]) -> None:
    path.write_text(json.dumps({"_about": ABOUT, "rows": dict(sorted(entries.items()))}, indent=1,
                               ensure_ascii=False) + "\n")


def main() -> None:
    path = pipeline.EXPLANATIONS
    existing = json.loads(path.read_text())["rows"] if path.exists() else {}
    conn = dbm.connect()
    try:
        entries, summary = build(conn, existing, on_entry=lambda so_far: save(path, so_far))
    finally:
        conn.close()
    save(path, entries)
    SUMMARY.write_text(json.dumps(summary, indent=1) + "\n")
    s = summary
    print(f"{s['written_now']} written, {len(s['failed'])} failed, of {s['rows_with_sections']} rows with sections")
    print(f"quotes: {s['quotes_written']} written by the model; removed {s['removed_not_word_for_word']} not word for word, "
          f"{s['removed_unsupported']} not supporting their statement")
    print(f"cost: ${s['tokens_and_cost']['usd_peak']:.4f} peak, ${s['tokens_and_cost']['usd_off_peak']:.4f} off-peak")
    if s["failed"]:
        print("failed:", s["failed"])
    print(f"wrote {path} and {SUMMARY}")



if __name__ == "__main__":
    main()
