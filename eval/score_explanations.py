"""Score the written explanations (data/problem-map/explanations.json) the way eval/run_explain.py scores live ones.

    uv run python eval/score_explanations.py

No model calls. Every kept quote is checked again against the current section text, which catches a correction by
hand that broke a quote. Reports:
  - coverage: rows with law sections that have an up-to-date entry;
  - quotes word for word: kept quotes still found in their section, out of every quote the model wrote (the quotes
    the build removed come from eval/results/explanations-build.json);
  - supported quotes: of the word-for-word quotes, those the model agreed support their statement;
  - rows with a verified quote.
Also writes 5 rows side by side with Task 003's live explanations (written with the photo line) for a person to read.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, pipeline
from app import db as dbm
from eval.run import pct
from scripts.build_explanations import FIELDS, SUMMARY, rows

OUT = config.ROOT / "eval/results/explanations-score.json"
SAMPLE = config.ROOT / "eval/results/explanations-sample.md"
LIVE = config.VAR / "eval/explain/deepseek-flash-off"  # Task 003's cached live explanations, one file per rule


def main() -> None:
    written = json.loads(pipeline.EXPLANATIONS.read_text())["rows"]
    build = json.loads(SUMMARY.read_text()) if SUMMARY.exists() else {}
    conn = dbm.connect()
    try:
        items = rows(conn)
    finally:
        conn.close()
    fresh = still_quoted = with_quote = 0
    for it in items:
        e = written.get(it["rule"]["id"])
        if not e or e["hash"] != pipeline.explanation_hash(it["rule"], it["sections"]):
            continue
        fresh += 1
        kept, _ = pipeline.check_citations(e["citations"], {s["id"]: s for s in it["sections"]})
        still_quoted += len(kept)
        with_quote += bool(kept)
    kept_total = sum(len(e["citations"]) for e in written.values())
    removed_quote = build.get("removed_not_word_for_word", 0)
    removed_support = build.get("removed_unsupported", 0)
    report = {
        "rows_with_sections": len(items),
        "covered_up_to_date": [fresh, len(items)],
        "quotes_word_for_word": [still_quoted + removed_support, kept_total + removed_quote + removed_support],
        "supported_quotes": [still_quoted, still_quoted + removed_support],
        "kept_quotes_still_word_for_word": [still_quoted, kept_total],
        "rows_with_a_verified_quote": [with_quote, len(items)],
        "build": {k: build.get(k) for k in ("model", "run_at", "written_now", "failed", "tokens_and_cost")},
    }
    OUT.write_text(json.dumps(report, indent=1) + "\n")

    lines = ["# Written explanations next to live ones (Task 005)", "",
             ("Written: once per row, from the row and its law alone (`data/problem-map/explanations.json`). "
             "Live: Task 003's run, with the problem's definition as the photo line. Quotes shown passed every check "
             "the version went through."), ""]
    core = [it for it in items if it["problem_type"] in pipeline.DEFINITIONS and (LIVE / f"{it['rule']['id']}.json").exists()]
    for it in core[:: max(1, len(core) // 5)][:5]:
        rid = it["rule"]["id"]
        live, w = json.loads((LIVE / f"{rid}.json").read_text()), written.get(rid)
        lines += [f"## {rid} ({it['problem_type']}): {it['rule']['scenario']}", ""]
        for name, ex, cites in (("Written", w and w["explanation"], w and w["citations"]),
                                ("Live", live.get("explanation"), live.get("citations"))):
            lines += [f"**{name}.**", ""] + [f"- *{k.replace('_', ' ')}:* {(ex or {}).get(k, '')}" for k in FIELDS]
            lines += [f"- *quote* ({c.get('section_id')}): \"{c.get('quote')}\"" for c in (cites or [])] + [""]
    SAMPLE.write_text("\n".join(lines))

    print(f"covered {pct(report['covered_up_to_date'])} | quotes word for word {pct(report['quotes_word_for_word'])} | "
          f"supported {pct(report['supported_quotes'])} | rows with a verified quote "
          f"{pct(report['rows_with_a_verified_quote'])}")
    print(f"wrote {OUT} and {SAMPLE}")


if __name__ == "__main__":
    main()
