"""What the tenant's confirmation (Task 005) does to photo accuracy, from saved model answers: no model calls.

    uv run python eval/confirm_simulation.py

The app now reports a proposed problem only once the tenant says yes to it (pipeline.CONFIRM_QUESTIONS). Real tenants
can't be replayed, so this gives the two bounds:
  - always yes: a tenant who confirms everything gets the model's proposals;
  - truthful:  a tenant who answers every question truthfully gets the proposals that are right.
Next to them: the model's own yes/no check on wall-ceiling-damage and peeling-paint, which this replaced.

Dev: the 165 dev photos saved by Task 003 (var/eval/dev/propose-verify-deepseek-flash-low-p1/), draft labels.
Test: the 175 test photos saved by Task 004 (var/eval/test/system-deepseek-flash-p1/). Replayed once, here.
Writes eval/results/confirm-simulation.json.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config
from eval.run import CORE, _core, _manifest, load_test, pct, score_detection

OLD_CHECKED = ("wall-ceiling-damage", "peeling-paint")  # what Task 004's second look checked
OUT = config.ROOT / "eval/results/confirm-simulation.json"


def dev_items() -> tuple[list[dict], dict[str, dict]]:
    man, items, saved = _manifest(), [], {}
    for f in sorted((config.VAR / "eval/dev/propose-verify-deepseek-flash-low-p1").glob("*.json")):
        r = json.loads(f.read_text())
        if not r["ok"]:
            continue
        o = man[f.stem]
        items.append({"id": f.stem, "key": _core(o["draft_label"]), "category": o.get("category")})
        res = r["result"]
        saved[f.stem] = {"proposed": sorted({t for t in res["proposed"] if t in CORE}),
                         "model_check": sorted({t for t in res["kept"] if t in CORE})}
    return items, saved


def test_items() -> tuple[list[dict], dict[str, dict]]:
    items, _ = load_test()
    saved = {}
    for it in items:
        res = json.loads((config.VAR / "eval/test/system-deepseek-flash-p1" / f"{it['id']}.json").read_text())["result"]
        proposed = sorted({t for t in res["proposed"] if t in CORE})
        saved[it["id"]] = {"proposed": proposed,
                           "model_check": [t for t in proposed if t not in OLD_CHECKED or res["check"].get(t) is True]}
    return items, saved


def simulate(items: list[dict], saved: dict[str, dict]) -> dict:
    keys = {it["id"]: it["key"] for it in items}
    n = len(saved)
    return {
        "photos": n,
        "model_check_task_004": score_detection(items, {i: s["model_check"] for i, s in saved.items()}),
        "tenant_always_yes": score_detection(items, {i: s["proposed"] for i, s in saved.items()}),
        "tenant_truthful": score_detection(items, {i: [t for t in s["proposed"] if t in keys[i]] for i, s in saved.items()}),
        "confirm_questions_per_photo": round(sum(len(s["proposed"]) for s in saved.values()) / max(1, n), 2),
        "photos_with_a_missed_problem": sum(1 for i, s in saved.items() if set(keys[i]) - set(s["proposed"])),
    }


def main() -> None:
    report = {"about": __doc__.strip().splitlines()[0], "dev": simulate(*dev_items()), "test": simulate(*test_items())}
    OUT.write_text(json.dumps(report, indent=1) + "\n")
    for name in ("dev", "test"):
        r = report[name]
        print(f"== {name}: {r['photos']} photos, {r['confirm_questions_per_photo']} confirmation questions per photo")
        for label, k in (("model check (Task 004)", "model_check_task_004"), ("tenant always says yes", "tenant_always_yes"),
                         ("tenant answers truthfully", "tenant_truthful")):
            d = r[k]
            print(f"   {label:26s} exact {pct(d['exact_match'])} | found {pct(d['recall'])} | reports right "
                  f"{pct(d['precision'])}")
        print(f"   photos with a problem the model missed (asking can't fix): {r['photos_with_a_missed_problem']}")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
