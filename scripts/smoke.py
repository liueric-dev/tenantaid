"""Smoke test: one photo call and one text call to the model the app depends on (config.MODEL, via app/llm.py).

Run from the repo root:
    uv run python scripts/smoke.py

Uses one dev-split photo only (never a test item). Prints timings, tokens and cost, and writes var/smoke.json.
The questions here are placeholders to prove the calls work; they are not the app's prompts.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, llm

MOULD_PHOTO = config.DATA / "media/images/med-0157.jpg"  # dev split, draft label: mold
results: dict[str, dict] = {}


def run(name: str, fn) -> None:
    llm.reset()
    start = time.perf_counter()
    try:
        out = fn()
        results[name] = {"ok": True, "seconds": round(time.perf_counter() - start, 2), "reply": out}
    except Exception as e:  # noqa: BLE001 - report every failure, don't stop at the first
        results[name] = {"ok": False, "seconds": round(time.perf_counter() - start, 2),
                         "error": f"{type(e).__name__}: {str(e)[:600]}"}
    results[name]["spend"] = llm.summarise(llm.calls())
    print(f"\n== {name}\n{json.dumps(results[name], indent=1)[:2500]}", flush=True)


def photo() -> dict:
    schema = {"type": "object", "properties": {"shows_mould": {"type": "boolean"}, "what_is_shown": {"type": "string"}},
              "required": ["shows_mould", "what_is_shown"]}
    return llm.generate_json([llm.Image(MOULD_PHOTO.read_bytes(), "image/jpeg"),
                              "Does this photo show mould? Say in one sentence what it shows."], schema,
                             config.PHOTO_THINKING)


def text() -> dict:
    schema = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]}
    return llm.generate_json(["In one sentence: what is a warranty of habitability?"], schema, config.TEXT_THINKING)


if __name__ == "__main__":
    run(f"photo ({config.MODEL}, thinking {config.PHOTO_THINKING})", photo)
    run(f"text ({config.MODEL}, thinking {config.TEXT_THINKING})", text)
    config.VAR.mkdir(exist_ok=True)
    (config.VAR / "smoke.json").write_text(json.dumps(results, indent=1))
    failed = [k for k, v in results.items() if not v["ok"]]
    print("\nFAILED: " + ", ".join(failed) if failed else "\nAll calls returned.")
    sys.exit(1 if failed else 0)
