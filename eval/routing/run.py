"""Task 012: run the topic routers on the frozen questions.

    uv run python eval/routing/run.py --freeze --reviewed "owner reviewed the labels, Dec 15"   # once
    uv run python eval/routing/run.py --split dev                                              # sweep thresholds
    uv run python eval/routing/run.py --split test --embed-model M --mode split \\
        --threshold 0.6 --margin 0.05 --upper 0.7 --lower 0.4                                  # once, at the end

The routers: today's keywords (pipeline.topics), local semantic search (fastembed, two multilingual models, the whole
message or split into clauses), one deepseek-flash call, and the two combined. The app is not changed.

Model calls are cached per question and run under var/eval/routing/model/, so a rerun doesn't bill again; their spend
goes to var/eval/routing/runtime.db, never var/runtime.db, and stops at $0.50.
"""
import argparse
import hashlib
import importlib.metadata as md
import json
import re
import resource
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np

from app import config, llm
from app import db as dbm
from eval.routing import routers, score

HERE = Path(__file__).resolve().parent
QUESTIONS, FREEZE, EXAMPLES = HERE / "questions.jsonl", HERE / "freeze.json", HERE / "examples.jsonl"
WORK = config.VAR / "eval" / "routing"
OUT = HERE.parent / "results"
EMBED_MODELS = ["sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
                "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"]
LIMIT_USD = 0.50
THRESHOLDS = [round(x, 2) for x in np.arange(0.30, 0.951, 0.05)]
MARGINS = [0.03, 0.05, 0.10]
UPPERS = [round(x, 2) for x in np.arange(0.50, 0.951, 0.05)]
LOWERS = [round(x, 2) for x in np.arange(0.20, 0.551, 0.05)]


# ---------------------------------------------------------------- the frozen questions

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_questions(path: Path = QUESTIONS) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def freeze(reviewed: str, path: Path = QUESTIONS, out: Path = FREEZE) -> dict:
    items = load_questions(path)
    counts: dict[str, dict[str, int]] = {}
    for i in items:
        counts.setdefault(i["group"], {"dev": 0, "test": 0})[i["split"]] += 1
    rec = {"file": path.name, "sha256": sha256(path), "frozen": date.today().isoformat(), "questions": len(items),
           "label_review": reviewed, "counts": counts}
    out.write_text(json.dumps(rec, indent=1) + "\n")
    return rec


def check_freeze(path: Path = QUESTIONS, rec_path: Path = FREEZE) -> None:
    rec = json.loads(rec_path.read_text())
    if sha256(path) != rec["sha256"]:
        raise SystemExit(f"{path.name} doesn't match its checksum in {rec_path.name}: the test questions are frozen.")


# ---------------------------------------------------------------- local search

def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def load_embedder(name: str):
    """The fastembed model, with its load time and the size of its files."""
    from fastembed import TextEmbedding
    cache = WORK / "models"
    t0 = time.perf_counter()
    model = TextEmbedding(name, cache_dir=str(cache))
    load_s = time.perf_counter() - t0
    # The Hugging Face cache links each file into a snapshot folder: count every real file once.
    files = {p.resolve() for p in cache.glob(f"models--*{name.split('/')[-1]}*/**/*") if p.is_file()}
    size_mb = sum(p.stat().st_size for p in files) / 1e6

    def embed(texts: list[str]) -> np.ndarray:
        return np.array(list(model.embed(texts)), dtype=np.float32)
    return embed, {"model": name, "load_s": round(load_s, 2), "files_mb": round(size_mb)}


def example_vectors(name: str, embed, examples: list[dict]) -> np.ndarray:
    key = hashlib.sha256((name + EXAMPLES.read_text()).encode()).hexdigest()[:12]
    path = WORK / f"vectors-{slug(name.split('/')[-1])}-{key}.npy"
    if path.exists():
        return np.load(path)
    v = embed([e["text"] for e in examples])
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, v)
    return v


def local_scores(router: routers.LocalRouter, items: list[dict]) -> tuple[dict, dict]:
    """Each question's per-piece scores, and the milliseconds each took."""
    out, ms = {}, {}
    for i in items:
        t0 = time.perf_counter()
        out[i["id"]] = router.scores(i["question"], i.get("history") or [])
        ms[i["id"]] = (time.perf_counter() - t0) * 1000
    return out, ms


def dev_packages_mb() -> float:
    """Installed size of fastembed and the packages it brings that the app itself doesn't use."""
    def closure(names: list[str]) -> set[str]:
        seen, todo = set(), [n.lower() for n in names]
        while todo:
            n = re.split(r"[\s<>=!~;\[(]", todo.pop(), maxsplit=1)[0].lower().replace("_", "-")
            if n in seen:
                continue
            try:
                d = md.distribution(n)
            except md.PackageNotFoundError:
                continue
            seen.add(n)
            todo += [r for r in (d.requires or []) if "extra ==" not in r]
        return seen
    app_deps = closure(["fastapi", "uvicorn", "python-multipart", "python-dotenv", "httpx", "pillow", "pillow-heif"])
    extra = closure(["fastembed"]) - app_deps
    total = 0
    for n in extra:
        for f in md.distribution(n).files or []:
            p = Path(f.locate())
            if p.is_file():
                total += p.stat().st_size
    return round(total / 1e6)


# ---------------------------------------------------------------- the model router

def model_answers(items: list[dict], run: int, route) -> dict[str, dict]:
    """The model router's answer for each question in one run, from the cache or a new call."""
    folder = WORK / "model" / f"run{run}"
    folder.mkdir(parents=True, exist_ok=True)

    def one(i: dict) -> dict:
        path = folder / f"{i['id']}.json"
        if path.exists():
            return json.loads(path.read_text())
        llm.reset()
        try:
            topics = route(i["question"], i.get("history") or [])
            failed = None
        except (llm.BadReply, llm.BudgetReached) as e:
            topics, failed = [], str(e)
        calls = llm.calls()
        usage = llm.summarise(calls)
        rec = {"topics": topics, "failed": failed, "seconds": sum(c["seconds"] for c in calls),
               "usd_peak": usage["usd_peak"], "usage": usage}
        if not failed:
            path.write_text(json.dumps(rec))
        return rec
    with ThreadPoolExecutor(max_workers=8) as pool:
        return dict(zip([i["id"] for i in items], pool.map(one, items)))


def timing(ms: list[float]) -> dict:
    s = sorted(ms)
    return {"median_ms": round(statistics.median(s), 1), "p90_ms": round(s[int(0.9 * (len(s) - 1))], 1)}


# ---------------------------------------------------------------- dev: sweep

def run_dev(items: list[dict], examples: list[dict], types: list[dict]) -> None:
    report: dict = {"split": "dev", "questions": len(items), "run_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                    "examples": len(examples), "examples_sha256": sha256(EXAMPLES)}
    kw = {i["id"]: routers.keywords(i["question"], i.get("history") or []) for i in items}
    report["keywords"] = score.summary(items, kw)

    model = model_answers(items, 1, routers.model_router(types))
    m_ans = {k: v["topics"] for k, v in model.items()}
    report["model"] = {**score.summary(items, m_ans), "failed": [k for k, v in model.items() if v["failed"]],
                       "usd_peak": sum(v["usd_peak"] for v in model.values()),
                       **timing([v["seconds"] * 1000 for v in model.values()])}

    report["local"] = {}
    for name in EMBED_MODELS:
        embed, info = load_embedder(name)
        vecs = example_vectors(name, embed, examples)
        for mode in ("whole", "split"):
            r = routers.LocalRouter(embed, examples, 0.5, split=mode == "split", example_vectors=vecs)
            sc, ms = local_scores(r, items)
            sweep = []
            for th in THRESHOLDS:
                for mg in MARGINS:
                    ans = {k: r.pick(v, th, mg) for k, v in sc.items()}
                    s = score.summary(items, ans)["overall"]
                    sweep.append({"threshold": th, "margin": mg, **s})
            best = max(sweep, key=lambda x: (x["exact"], -x["added"]))
            r.threshold, r.margin = best["threshold"], best["margin"]
            best_ans = {k: r.pick(v) for k, v in sc.items()}
            grid = []
            for up in UPPERS:
                for lo in LOWERS:
                    if lo > up:
                        continue
                    ans, local_wrong, to_model, usd = {}, 0, 0, 0.0
                    for i in items:
                        top = routers.top_of(sc[i["id"]])
                        if top >= up:
                            ans[i["id"]] = r.pick(sc[i["id"]])
                        elif top < lo:
                            ans[i["id"]] = []
                        else:
                            ans[i["id"]] = m_ans[i["id"]]
                            to_model += 1
                            usd += model[i["id"]]["usd_peak"]
                            continue
                        local_wrong += set(ans[i["id"]]) != set(i["topics"])
                    s = score.summary(items, ans)["overall"]
                    grid.append({"upper": up, "lower": lo, "exact": s["exact"], "local_wrong": local_wrong,
                                 "to_model": to_model, "usd_peak": usd})
            report["local"][f"{slug(name.split('/')[-1])}:{mode}"] = {
                **info, "mode": mode, **timing(list(ms.values())), "best": best,
                "best_summary": score.summary(items, best_ans), "sweep": sweep, "combined": grid,
                "combined_frontier": frontier(grid),
                "misses_at_best": {i["id"]: {"q": i["question"], "want": i["topics"], "got": best_ans[i["id"]]}
                                   for i in items if set(best_ans[i["id"]]) != set(i["topics"])}}
    report["dev_packages_mb"] = dev_packages_mb()
    OUT.mkdir(exist_ok=True)
    (OUT / "topic-routing-dev.json").write_text(json.dumps(report, indent=1))
    (OUT / "topic-routing-dev.md").write_text(dev_markdown(report))
    print((OUT / "topic-routing-dev.md").read_text())


def frontier(grid: list[dict]) -> list[dict]:
    """The settings no other setting beats on both more exactly right and fewer sent to the model."""
    def beaten(g: dict) -> bool:
        return any(o["exact"] >= g["exact"] and o["to_model"] <= g["to_model"]
                   and (o["exact"], o["to_model"]) != (g["exact"], g["to_model"]) for o in grid)
    out: dict[tuple, dict] = {}
    for g in grid:
        if not beaten(g):
            out.setdefault((g["exact"], g["to_model"]), g)  # the first setting for each point
    return sorted(out.values(), key=lambda g: g["to_model"])


def pct(a: int, b: int) -> str:
    return f"{a} of {b}" if b else "–"


def dev_markdown(r: dict) -> str:
    n = r["questions"]
    lines = [f"# Topic routing, dev split (Task 012, {r['run_at'][:10]})", "",
             (f"{n} dev questions; {r['examples']} routing examples. Thresholds are for the owner to pick from these "
             "tables; the test split is run once afterwards."), "",
             "## Each router at its best on dev", "",
             ("| Router | Exactly right | Topics missed | Topics added | `[]` right | Multi-problem topics found |"
             " Median ms | Cost (peak) |"), "|---|---|---|---|---|---|---|---|"]

    def row(label, s, ms="", usd=""):
        o = s["overall"]
        return (f"| {label} | {pct(o['exact'], o['n'])} | {o['missed']} | {o['added']} | "
                f"{pct(o['none_right'], o['none_of'])} | {pct(o['multi_found'], o['multi_of'])} | {ms} | {usd} |")
    lines.append(row("Keywords (today)", r["keywords"], "<1", "$0"))
    m = r["model"]
    lines.append(row("Model call", m, m["median_ms"], f"${m['usd_peak']:.4f}"))
    for k, v in r["local"].items():
        b = v["best"]
        lines.append(row(f"Local `{k}` (threshold {b['threshold']}, margin {b['margin']})", v["best_summary"],
                         v["median_ms"], "$0"))
    lines += ["", "## By group", "", "| Group | n | Keywords | Model | "
              + " | ".join(f"Local `{k}`" for k in r["local"]) + " |", "|---|---|---|---|"
              + "---|" * len(r["local"])]
    for g, s in r["keywords"]["groups"].items():
        cells = [pct(r["model"]["groups"][g]["exact"], s["n"])]
        cells += [pct(v["best_summary"]["groups"][g]["exact"], s["n"]) for v in r["local"].values()]
        lines.append(f"| {g} | {s['n']} | {s['exact']} | " + " | ".join(cells) + " |")
    for k, v in r["local"].items():
        lines += ["", f"## Local `{k}`: thresholds (margin {v['best']['margin']})", "",
                  (f"Model files {v['files_mb']} MB, loaded in {v['load_s']} s; median {v['median_ms']} ms, "
                  f"90th percentile {v['p90_ms']} ms per question."), "",
                  "| Threshold | Exactly right | Missed | Added | `[]` right |", "|---|---|---|---|---|"]
        lines += [f"| {s['threshold']} | {s['exact']} | {s['missed']} | {s['added']} | "
                  f"{pct(s['none_right'], s['none_of'])} |"
                  for s in v["sweep"] if s["margin"] == v["best"]["margin"]]
        lines += ["", (f"Combined with the model (local threshold {v['best']['threshold']}): the settings where "
                  "nothing does better on both counts."), "",
                  "| Upper | Lower | Exactly right | Local decisions wrong | Sent to the model | Cost (peak) |",
                  "|---|---|---|---|---|---|"]
        lines += [f"| {g['upper']} | {g['lower']} | {pct(g['exact'], n)} | {g['local_wrong']} | "
                  f"{pct(g['to_model'], n)} | ${g['usd_peak']:.4f} |" for g in v["combined_frontier"]]
    lines += ["", (f"Model router answers that failed: {len(r['model']['failed'])}. fastembed and the packages it "
              f"adds: {r['dev_packages_mb']} MB installed (dev only; not in the container)."), ""]
    return "\n".join(lines)


# ---------------------------------------------------------------- test: once, at the owner's pick

def run_test(items: list[dict], examples: list[dict], types: list[dict], a: argparse.Namespace) -> None:
    rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    embed, info = load_embedder(a.embed_model)
    vecs = example_vectors(a.embed_model, embed, examples)
    rss1 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    info["memory_mb"] = round((rss1 - rss0) / (1e6 if sys.platform == "darwin" else 1e3))
    local = routers.LocalRouter(embed, examples, a.threshold, a.margin, split=a.mode == "split",
                                example_vectors=vecs)
    route = routers.model_router(types)
    report: dict = {"split": "test", "questions": len(items), "run_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                    "settings": {"embed_model": a.embed_model, "mode": a.mode, "threshold": a.threshold,
                                 "margin": a.margin, "upper": a.upper, "lower": a.lower},
                    "local_model": info, "dev_packages_mb": dev_packages_mb()}
    ids = [i["id"] for i in items]

    def timed(fn) -> tuple[dict, list[float]]:
        ans, ms = {}, []
        for i in items:
            t0 = time.perf_counter()
            ans[i["id"]] = fn(i["question"], i.get("history") or [])
            ms.append((time.perf_counter() - t0) * 1000)
        return ans, ms

    kw_runs = [timed(routers.keywords) for _ in range(2)]
    local_runs = [timed(local) for _ in range(2)]
    model_runs = [model_answers(items, k, route) for k in (1, 2, 3)]
    comb_runs = []
    for k in range(2):
        m = model_runs[k]
        by_text = {(i["question"], tuple(i.get("history") or [])): i["id"] for i in items}
        comb = routers.combined(local, lambda q, e, m=m, by_text=by_text: m[by_text[(q, tuple(e))]]["topics"],
                                a.upper, a.lower)
        ans, ms, how = {}, [], {}
        for i in items:
            t0 = time.perf_counter()
            ans[i["id"]], how[i["id"]] = comb(i["question"], i.get("history") or [])
            spent = (time.perf_counter() - t0) * 1000
            ms.append(spent + (m[i["id"]]["seconds"] * 1000 if how[i["id"]] == "model" else 0))
        comb_runs.append((ans, ms, how))

    def block(runs_ans: list[dict], ms: list[float], usd: float) -> dict:
        return {**score.summary(items, runs_ans[0]), **timing(ms), "usd_per_1000": round(usd / len(ids) * 1000, 4),
                "changed_between_runs": score.changed(runs_ans)}
    m_ans = [{k: v["topics"] for k, v in run.items()} for run in model_runs]
    m_usd = sum(v["usd_peak"] for v in model_runs[0].values())
    how = comb_runs[0][2]
    c_usd = sum(model_runs[0][k]["usd_peak"] for k in ids if how[k] == "model")
    report["routers"] = {
        "keywords": block([r[0] for r in kw_runs], kw_runs[0][1], 0.0),
        "local": block([r[0] for r in local_runs], local_runs[0][1], 0.0),
        "model": {**block(m_ans, [v["seconds"] * 1000 for v in model_runs[0].values()], m_usd),
                  "failed": [k for run in model_runs for k, v in run.items() if v["failed"]]},
        "combined": {**block([r[0] for r in comb_runs], comb_runs[0][1], c_usd),
                     "decided_locally": sum(1 for k in ids if how[k] != "model")},
    }
    first = {"keywords": kw_runs[0][0], "local": local_runs[0][0], "model": m_ans[0], "combined": comb_runs[0][0]}
    report["crisis_topics"] = {i["id"]: {"q": i["question"], **{name: ans[i["id"]] for name, ans in first.items()}}
                               for i in items if i["group"] == "crisis"}
    report["spend_usd_peak"] = sum(v["usd_peak"] for run in model_runs for v in run.values())
    OUT.mkdir(exist_ok=True)
    (OUT / "topic-routing.json").write_text(json.dumps(report, indent=1))
    (OUT / "topic-routing.md").write_text(test_markdown(report))
    print((OUT / "topic-routing.md").read_text())


def test_markdown(r: dict) -> str:
    s, n = r["settings"], r["questions"]
    lm = r["local_model"]
    lines = [f"# Topic routing, test split (Task 012, {r['run_at'][:10]})", "",
             (f"{n} test questions, run once at the owner's pick from the dev split: `{s['embed_model']}`, "
              f"{s['mode']} message, threshold {s['threshold']}, margin {s['margin']}; combined upper {s['upper']}, "
              f"lower {s['lower']}."), "",
             ("| Router | Exactly right | Every topic found (extras allowed) | Missed | Added | `[]` right | "
              "Multi-problem topics found | Median ms | 90th pct ms | Cost per 1,000 (peak) | Changed between runs |"),
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, label in (("keywords", "Keywords (today)"), ("local", "Local search"), ("model", "Model call"),
                        ("combined", "Combined")):
        b = r["routers"][name]
        o = b["overall"]
        lines.append(f"| {label} | {pct(o['exact'], o['n'])} | {pct(o['all_found'], o['all_found_of'])} | "
                     f"{o['missed']} | {o['added']} | "
                     f"{pct(o['none_right'], o['none_of'])} | {pct(o['multi_found'], o['multi_of'])} | "
                     f"{b['median_ms']} | {b['p90_ms']} | ${b['usd_per_1000']:.4f} | {len(b['changed_between_runs'])} |")
    c = r["routers"]["combined"]
    lines += ["", (f"Combined: {pct(c['decided_locally'], n)} decided locally. Local model: {lm['files_mb']} MB of "
              f"files, loaded in {lm['load_s']} s, about {lm['memory_mb']} MB of memory; fastembed and its packages "
              f"{r['dev_packages_mb']} MB. Model router runs: 3; local, keywords and combined: 2."), "",
              "## By group (exactly right)", "", "| Group | n | Keywords | Local | Model | Combined |",
              "|---|---|---|---|---|---|"]
    for g, k in r["routers"]["keywords"]["groups"].items():
        cells = [r["routers"][x]["groups"][g]["exact"] for x in ("local", "model", "combined")]
        lines.append(f"| {g} | {k['n']} | {k['exact']} | " + " | ".join(map(str, cells)) + " |")
    lines += ["", "## Crisis messages (for information; routing doesn't decide safety)", "",
              "| Message | Keywords | Local | Model | Combined |", "|---|---|---|---|---|"]
    lines += [f"| {v['q']} | {v['keywords']} | {v['local']} | {v['model']} | {v['combined']} |"
              for v in r["crisis_topics"].values()]
    lines += ["", f"Spend for this run: ${r['spend_usd_peak']:.4f} at peak prices.", ""]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--reviewed", default="")
    ap.add_argument("--split", choices=["dev", "test"])
    ap.add_argument("--embed-model", choices=EMBED_MODELS)
    ap.add_argument("--mode", choices=["whole", "split"])
    ap.add_argument("--threshold", type=float)
    ap.add_argument("--margin", type=float, default=0.05)
    ap.add_argument("--upper", type=float)
    ap.add_argument("--lower", type=float)
    a = ap.parse_args()
    if a.freeze:
        if not a.reviewed:
            raise SystemExit("--freeze needs --reviewed: who reviewed the labels, and when")
        print(json.dumps(freeze(a.reviewed), indent=1))
        return
    if not a.split:
        ap.error("give --freeze or --split")
    check_freeze()
    items = [i for i in load_questions() if i["split"] == a.split]
    examples = [json.loads(line) for line in EXAMPLES.read_text().splitlines() if line.strip()]
    conn = dbm.connect()
    try:
        types = [{"id": t["id"], "title": t["title"]} for t in dbm.problem_types(conn)]
    finally:
        conn.close()
    WORK.mkdir(parents=True, exist_ok=True)
    llm.RUNTIME_DB = WORK / "runtime.db"  # this run's spend stays out of the app's daily total
    llm.LIMIT_USD_PER_DAY = LIMIT_USD
    if a.split == "dev":
        run_dev(items, examples, types)
    else:
        if None in (a.embed_model, a.mode, a.threshold, a.upper, a.lower):
            ap.error("--split test needs --embed-model, --mode, --threshold, --upper and --lower")
        run_test(items, examples, types, a)


if __name__ == "__main__":
    main()
