"""Gemini vs DeepSeek on today's photo steps, stage 1: what each costs (Task 011).

    uv run python eval/compare_photo_models.py            # 20 dev photos, both models
    options: --photos N   --gemini-model ID (default gemini-4-hydrogen)   --limit-usd X (Gemini spend; default 1)
             --gemini-per-minute N (pace Gemini requests; the free tier allows 5)
             --tag NAME (keep Gemini results in their own folder, e.g. "paid", so earlier ones aren't reused)

Runs pipeline.look (the proposal, then the second look when something is proposed) on the same dev photos, first on
DeepSeek through app/llm.py, then on Gemini through eval/gemini.py, with the same prompts and schemas. The photos are
an even spread of the 165 dev photos Task 003 saved (var/eval/dev/propose-verify-deepseek-flash-low-p1/), scored
against their draft labels. Each photo's result is cached under var/eval/compare-photo-models/ so an interrupted run
resumes. DeepSeek spend goes to that folder's own runtime.db, not var/runtime.db. Twenty photos are too few to judge
accuracy; it is reported for reference only. Writes eval/results/photo-models-cost.json and .md.
"""
import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, llm, pipeline
from eval import gemini
from eval.run import CORE, MEDIA, MIME, _core, _manifest, pct, run_all, score_detection

SAVED = config.VAR / "eval/dev/propose-verify-deepseek-flash-low-p1"
ROOT = config.VAR / "eval/compare-photo-models"
OUT = config.ROOT / "eval/results"


def items(n: int) -> list[dict]:
    """An even spread of n of the saved dev photos, in id order."""
    man = _manifest()
    ids = sorted(f.stem for f in SAVED.glob("*.json") if json.loads(f.read_text())["ok"])
    picked = ids[:: max(1, len(ids) // n)][:n]
    return [{"id": i, "file": MEDIA / man[i]["raw_file"], "key": _core(man[i]["draft_label"]),
             "category": man[i].get("category")} for i in picked]


def predictor(reset, read):
    def predict(item: dict) -> dict:
        reset()
        seen = pipeline.look(item["file"].read_bytes(), MIME[item["file"].suffix.lower()])
        return {"proposed": sorted({f["problem_type"] for f in seen["desc"].get("findings", [])} & set(CORE)),
                "check": seen["check"], "_calls": read()}
    return predict


def rates(usd: dict[str, float], places: int = 5) -> str:
    return ", ".join(f"${v:.{places}f} {k.replace('_', '-')}" for k, v in usd.items())


def token_split(t: dict) -> tuple[int, int, int]:
    """(input, answer, thinking) tokens. DeepSeek counts thinking inside completion_tokens; Gemini counts it apart."""
    if "completion_tokens" in t:
        return t.get("prompt_tokens", 0), t["completion_tokens"] - t.get("reasoning_tokens", 0), t.get("reasoning_tokens", 0)
    return t.get("prompt_tokens", 0), t.get("output_tokens", 0), t.get("thinking_tokens", 0)


def summary(its: list[dict], res: dict[str, dict], costs: dict) -> dict:
    ok = {i: r["result"] for i, r in res.items() if r["ok"]}
    keys = {it["id"]: it["key"] for it in its}
    calls = [c for r in ok.values() for c in r["_calls"]]
    tokens: dict[str, int] = {}
    for c in calls:
        for k, v in c["usage"].items():
            tokens[k] = tokens.get(k, 0) + v
    found = [r for r in ok.values() if r["proposed"]]
    secs = sorted(r["seconds"] for r in res.values() if r["ok"])
    n = max(1, len(ok))
    usd = {rate: sum(fn(c["usage"]) for c in calls) for rate, fn in costs.items()}
    return {
        "photos": len(ok), "failed": {i: r["error"] for i, r in res.items() if not r["ok"]},
        "calls": len(calls), "photos_with_a_proposal": len(found),
        "tokens_per_photo": {k: round(v / n) for k, v in tokens.items()},
        "usd_total": {k: round(v, 5) for k, v in usd.items()},
        "usd_per_photo": {k: round(v / n, 6) for k, v in usd.items()},
        "usd_per_photo_with_a_proposal": {
            k: round(sum(fn(c["usage"]) for r in found for c in r["_calls"]) / max(1, len(found)), 6)
            for k, fn in costs.items()},
        "median_seconds": secs[len(secs) // 2] if secs else None,
        "accuracy_too_few_to_judge": {
            "always_yes": score_detection(its, {i: r["proposed"] for i, r in ok.items()})["exact_match"],
            "truthful": score_detection(its, {i: [t for t in r["proposed"] if t in keys[i]]
                                              for i, r in ok.items()})["exact_match"],
            "found": score_detection(its, {i: r["proposed"] for i, r in ok.items()})["recall"]},
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--photos", type=int, default=20)
    ap.add_argument("--limit-usd", type=float, default=1.0)
    ap.add_argument("--gemini-model", default=gemini.MODEL, choices=sorted(gemini.PRICES))
    ap.add_argument("--gemini-per-minute", type=float, default=0, help="pace Gemini requests (free tier: 5)")
    ap.add_argument("--tag", default="", help="a name for this Gemini run's own cache folder, such as paid")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    gemini.limit_usd, gemini.MODEL = args.limit_usd, args.gemini_model
    gemini.min_interval_s = 60 / args.gemini_per_minute if args.gemini_per_minute else 0.0
    its = items(args.photos)
    ROOT.mkdir(parents=True, exist_ok=True)
    llm.RUNTIME_DB = ROOT / "runtime.db"  # this run's DeepSeek spend stays out of the app's daily total
    started = datetime.now(UTC)
    print(f"{len(its)} dev photos; started {started:%Y-%m-%d %H:%M:%S} UTC")

    ds = run_all(its, "deepseek", predictor(llm.reset, llm.calls), ROOT / f"deepseek-{config.MODEL}", args.workers)
    ask_deepseek = llm.generate_json
    llm.generate_json = gemini.generate_json  # pipeline calls llm.generate_json, so the same steps now go to Gemini
    try:
        gm = run_all(its, "gemini", predictor(gemini.reset, gemini.calls),
                     ROOT / f"gemini-{gemini.MODEL}{'-' + args.tag if args.tag else ''}", args.workers)
    finally:
        llm.generate_json = ask_deepseek
    ended = datetime.now(UTC)

    report = {
        "task": "011 stage 1", "tag": args.tag, "photos": [it["id"] for it in its],
        "started_utc": f"{started:%Y-%m-%dT%H:%M:%SZ}", "ended_utc": f"{ended:%Y-%m-%dT%H:%M:%SZ}",
        "deepseek": {"model": config.MODEL, "thinking": config.PHOTO_THINKING,
                     "prices_per_1m": llm.PRICES,
                     **summary(its, ds, {k: (lambda u, p=p: llm.cost(u, p)) for k, p in llm.PRICES.items()})},
        "gemini": {"model": gemini.MODEL, "thinking": gemini.LEVELS[config.PHOTO_THINKING],
                   "prices_per_1m": gemini.prices(),
                   **summary(its, gm, {k: (lambda u, p=p: gemini.cost(u, p)) for k, p in gemini.prices().items()})},
    }
    name = f"photo-models-cost{'-' + args.tag if args.tag else ''}"
    (OUT / f"{name}.json").write_text(json.dumps(report, indent=1))
    d, g = report["deepseek"], report["gemini"]
    lines = [
        f"# Photo reading cost: DeepSeek vs Gemini (Task 011 stage 1, {report['started_utc'][:10]})", "",
        (f"{len(its)} dev photos (an even spread of Task 003's 165), today's photo steps (`pipeline.look`) with the "
         f"same prompts on both. Run {report['started_utc']} to {report['ended_utc']}. Costs are computed from each "
         "reply's token counts and the published prices; check them against each provider's billing."), "",
        "| | DeepSeek `" + d["model"] + "` | Gemini `" + g["model"] + "` |", "|---|---|---|",
        f"| Calls (failed photos) | {d['calls']} ({len(d['failed'])}) | {g['calls']} ({len(g['failed'])}) |",
        f"| Photos with a proposal (a second look) | {d['photos_with_a_proposal']} | {g['photos_with_a_proposal']} |",
        "| Tokens per photo: input / answer / thinking | "
        + " | ".join("{:,} / {:,} / {:,}".format(*token_split(s["tokens_per_photo"])) for s in (d, g)) + " |",
        (f"| Cost per photo | ${d['usd_per_photo']['peak']:.5f} peak, ${d['usd_per_photo']['off_peak']:.5f} off-peak "
         f"| {rates(g['usd_per_photo'])} |"),
        (f"| Cost per photo with a proposal | ${d['usd_per_photo_with_a_proposal']['peak']:.5f} peak "
        f"| {rates(g['usd_per_photo_with_a_proposal'])} |"),
        f"| Total for this run | ${d['usd_total']['peak']:.4f} peak | {rates(g['usd_total'], 4)} |",
        f"| Median seconds per photo | {d['median_seconds']} | {g['median_seconds']} |",
        "", "Accuracy on these 20, for reference only (too few photos to judge; draft labels):", "",
        "| | DeepSeek | Gemini |", "|---|---|---|"]
    for k, label in (("always_yes", "Exactly right, tenant says yes to all"),
                     ("truthful", "Exactly right, tenant answers truthfully"), ("found", "Real problems found")):
        lines.append(f"| {label} | {pct(d['accuracy_too_few_to_judge'][k])} | {pct(g['accuracy_too_few_to_judge'][k])} |")
    (OUT / f"{name}.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nwrote {OUT / (name + '.md')}")


if __name__ == "__main__":
    main()
