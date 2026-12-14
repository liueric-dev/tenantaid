"""Copy the test runs into eval/results/ (committed) and list, photo by photo, where the system and the Gemini system
it replaced (eval/results/gemini/) agree with the answer key.

    uv run python eval/report.py

Reads the cached per-photo outputs of `eval/run.py --set test`; makes no model calls.
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, pipeline
from eval.run import load_test, system_bin, system_labels

SRC = config.VAR / "eval"
OUT = config.ROOT / "eval" / "results"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy(SRC / "test-results.json", OUT / "test-results.json")
    if (SRC / "test-video-results.json").exists():
        shutil.copy(SRC / "test-video-results.json", OUT / "test-video-results.json")
    gemini = {r["id"]: r for r in json.loads((OUT / "gemini" / "test-items.json").read_text())}
    items, _ = load_test()
    sys_dir = SRC / "test" / f"system-{config.MODEL}-{config.PROPOSE_VERSION}"
    rows = []
    for it in items:
        s = json.loads((sys_dir / f"{it['id']}.json").read_text())["result"]
        g = gemini.get(it["id"])
        sl = system_labels(s)
        rows.append({
            "id": it["id"], "category": it["category"], "answer": it["key"],
            "system": sl, "system_right": sl == it["key"],
            "gemini_system": g and g["system"], "gemini_right": g and g["system_right"],
            "proposed_by_model": s["proposed"],
            "second_look": {k: v for k, v in s["check"].items() if k in pipeline.CHECKED_TYPES or k.startswith("f_")},
            "mold_bin": {"reviewer": it["mold_bin"], "system": system_bin(s),
                         "gemini_system": g and (g.get("mold_bin") or {}).get("system")} if it["mold_bin"] else None,
        })
    (OUT / "test-items.json").write_text(json.dumps(rows, indent=1))
    both = sum(r["system_right"] and r["gemini_right"] for r in rows)
    only_s = sum(r["system_right"] and not r["gemini_right"] for r in rows)
    only_g = sum(bool(r["gemini_right"]) and not r["system_right"] for r in rows)
    neither = sum(not r["system_right"] and not r["gemini_right"] for r in rows)
    print(f"{len(rows)} photos: both right {both}, only {config.MODEL} {only_s}, only Gemini {only_g}, neither {neither}")
    print(f"wrote {OUT / 'test-results.json'} and {OUT / 'test-items.json'}")


if __name__ == "__main__":
    main()
