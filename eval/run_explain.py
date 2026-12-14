"""Score the explanation step on DeepSeek: does each quote appear word for word in the law it cites? (Task 003)

    uv run python eval/run_explain.py --provider deepseek --thinking off

Runs pipeline.explain once for each decision-matrix rule of the eight core problem types that has law sections, with
the problem's definition as the photo description, and checks the result with pipeline.check_citations, the check
the app itself uses. Each result is cached under var/eval/explain/<model>-<thinking>/ so an interrupted run resumes.
Writes a summary JSON and a side-by-side file of 10 explanations for a person to read.
"""
import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, pipeline
from app import db as dbm
from eval import deepseek

FIELDS = ("summary", "landlord_duties", "tenant_rights", "tenant_responsibilities")


def rules() -> list[dict]:
    conn = dbm.connect()
    try:
        out = []
        for r in conn.execute("SELECT id, problem_type FROM rules ORDER BY id"):
            if r["problem_type"] not in pipeline.DEFINITIONS:
                continue
            sections = dbm.sections_for(conn, r["id"])
            if sections:
                out.append({"problem_type": r["problem_type"], "description": pipeline.DEFINITIONS[r["problem_type"]],
                            "rule": dbm.get_rule(conn, r["id"]), "sections": sections, "finding": {}})
        return out
    finally:
        conn.close()


def one(item: dict, out_dir: Path) -> dict:
    cache = out_dir / f"{item['rule']['id']}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    deepseek.reset()
    t = time.perf_counter()
    try:
        w = pipeline.explain([item]).get(item["problem_type"])
        if not w:
            raise ValueError("no explanation for this problem type in the reply")
        kept, dropped = pipeline.check_citations(w.get("citations", []), {s["id"]: s for s in item["sections"]})
        res = {"ok": True, "explanation": {k: w.get(k, "") for k in FIELDS}, "citations": w.get("citations", []),
               "kept": len(kept), "dropped": dropped}
    except Exception as e:  # noqa: BLE001 - every failed call is recorded and reported, never hidden
        res = {"ok": False, "error": f"{type(e).__name__}: {str(e)[:300]}"}
    res.update({"rule_id": item["rule"]["id"], "problem_type": item["problem_type"],
                "scenario": item["rule"]["scenario"], "seconds": round(time.perf_counter() - t, 2),
                "calls": deepseek.calls()})
    if res["ok"]:
        cache.write_text(json.dumps(res))
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", choices=["deepseek"], required=True)
    ap.add_argument("--thinking", choices=sorted(deepseek.THINKING), default="off")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    pipeline._generate_json = deepseek.generator(args.thinking)

    name = f"{deepseek.MODEL}-{args.thinking}"
    out_dir = config.VAR / "eval" / "explain" / name
    out_dir.mkdir(parents=True, exist_ok=True)
    items = rules()
    print(f"{len(items)} rules on {deepseek.MODEL}, thinking {args.thinking}")
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(lambda it: one(it, out_dir), items))

    ok = [r for r in results if r["ok"]]
    kept = sum(r["kept"] for r in ok)
    quotes = kept + sum(r["dropped"] for r in ok)
    secs = sorted(r["seconds"] for r in ok)
    spend = deepseek.summarise([c for r in ok for c in r["calls"]])
    summary = {
        "model": deepseek.MODEL, "thinking": args.thinking, "run_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "rules": len(items), "failed": len(items) - len(ok),
        "quotes_word_for_word": [kept, quotes],
        "rules_with_a_verified_quote": [sum(1 for r in ok if r["kept"]), len(items)],
        "seconds": {"median": secs[len(secs) // 2] if secs else None,
                    "p90": secs[max(0, int(0.9 * len(secs)) - 1)] if secs else None},
        "tokens_and_cost": spend,
        "per_rule": {k: round(spend[k] / len(ok), 6) if ok else None
                     for k in ("prompt_tokens", "completion_tokens", "reasoning_tokens", "usd_peak", "usd_off_peak")},
        "errors": {r["rule_id"]: r["error"] for r in results if not r["ok"]},
    }
    (config.VAR / "eval" / f"explain-results-{name}.json").write_text(json.dumps(summary, indent=1))

    sample = ok[:: max(1, len(ok) // 10)][:10]
    lines = [f"# Explanations from {deepseek.MODEL} (thinking {args.thinking}): 10 of {len(items)} rules", ""]
    for r in sample:
        lines += [f"## {r['rule_id']} ({r['problem_type']}): {r['scenario']}", ""]
        lines += [f"**{k.replace('_', ' ').capitalize()}.** {r['explanation'][k]}" for k in FIELDS]
        lines += ["", f"Quotes: {r['kept']} found word for word, {r['dropped']} dropped."]
        lines += [f"- {c.get('section_id')}: \"{c.get('quote')}\" ({c.get('supports')})" for c in r["citations"]] + [""]
    sample_file = config.VAR / "eval" / f"explain-sample-{name}.md"
    sample_file.write_text("\n".join(lines))

    q, v = summary["quotes_word_for_word"], summary["rules_with_a_verified_quote"]
    pr = summary["per_rule"]
    print(f"\n== explain on {name}: {summary['failed']} failed of {len(items)}")
    print(f"   quotes word for word {q[0]}/{q[1]} ({100 * q[0] / max(1, q[1]):.0f}%) | rules with a verified quote "
          f"{v[0]}/{v[1]} | median {summary['seconds']['median']} s, slowest 10% {summary['seconds']['p90']} s")
    print(f"   per rule: {pr['prompt_tokens']} input, {pr['completion_tokens']} output ({pr['reasoning_tokens']} thinking) "
          f"tokens; ${pr['usd_peak']} peak, ${pr['usd_off_peak']} off-peak")
    print(f"\nwrote {sample_file}")


if __name__ == "__main__":
    main()
