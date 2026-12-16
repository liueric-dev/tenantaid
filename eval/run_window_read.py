"""Task 015: does the second look read broken glass as glass_or_lock? The review set's 10 window photos.

    uv run python eval/run_window_read.py --var <throwaway dir>

Each photo goes through pipeline.look() as an upload would (re-saved by media.prepare_image first): the proposal, and
the second look when something is proposed. A photo not proposed as a window gets one second_look(["window"]) call
on its own, so f_window_problem is still read for it. --var points config.VAR (the spend record in runtime.db) at a
throwaway folder so the run never touches var/runtime.db. All 10 photos are broken glass, none a guard or bars
(docs/tasks/015-window-rows.md), so this measures only the read the safe read keeps. The result is written to
eval/results/window-read.json.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

args = argparse.ArgumentParser()
args.add_argument("--var", required=True, help="a throwaway folder for runtime.db")
opts = args.parse_args()

from app import config

config.VAR = Path(opts.var)  # before llm and media read it at import
config.VAR.mkdir(parents=True, exist_ok=True)

from app import llm, media, pipeline

MEDIA = ROOT / "data/media"
OUT = ROOT / "eval/results/window-read.json"


def main() -> None:
    review = json.loads((MEDIA / "review/review_set.json").read_text())["items"]
    items = [x for x in review if x["draft_label"] == ["window"]]
    rows, records = [], []
    for item in items:
        llm.reset()
        image, mime = media.prepare_image((MEDIA / item["file"]).read_bytes())
        seen = pipeline.look(image, mime)
        proposed = [f["problem_type"] for f in seen["desc"].get("findings", [])]
        check = seen["check"]
        if "window" not in proposed:
            check = pipeline.second_look(image, mime, ["window"])
        calls = llm.calls()
        records += calls
        read = check.get("f_window_problem")
        rows.append({"id": item["id"], "draft_facts": item["draft_facts"], "proposed": proposed,
                     "f_window_problem": read, "f_fire_escape": check.get("f_fire_escape"),
                     "window_problem_set": pipeline.photo_facts("window", check).get("window_problem"),
                     "usd_peak": round(llm.summarise(calls)["usd_peak"], 5)})
        print(f"{item['id']}: proposed {proposed}, read {read}", flush=True)
    total = llm.summarise(records)
    out = {"_about": __doc__.strip().splitlines()[0], "model": config.MODEL, "photos": len(rows),
           "read_glass_or_lock": sum(r["f_window_problem"] == "glass_or_lock" for r in rows),
           "proposed_window": sum("window" in r["proposed"] for r in rows),
           "calls": len(records), "usd_peak": round(total["usd_peak"], 4), "usd_off_peak": round(total["usd_off_peak"], 4),
           "rows": rows}
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
