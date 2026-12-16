"""Scoring a router's topics against the labels (Task 012)."""
from collections import defaultdict


def one(expected: list[str], got: list[str]) -> dict:
    e, g = set(expected), set(got)
    return {"exact": e == g, "missed": sorted(e - g), "added": sorted(g - e),
            "found": len(e & g), "of": len(e)}


def summary(items: list[dict], answers: dict[str, list[str]]) -> dict:
    """items: the questions ({id, group, topics}); answers: id -> topics. Overall and per group:
    exactly right; questions with topics where every one was found (extra topics allowed); topics missed and
    wrongly added; [] right on questions labelled []; and, on questions with more
    than one labelled topic, the share of their topics found."""
    def block(subset: list[dict]) -> dict:
        rows = [one(i["topics"], answers[i["id"]]) for i in subset]
        empty = [r for i, r in zip(subset, rows) if not i["topics"]]
        multi = [r for i, r in zip(subset, rows) if len(i["topics"]) > 1]
        return {"n": len(rows), "exact": sum(r["exact"] for r in rows),
                "all_found": sum(not r["missed"] for i, r in zip(subset, rows) if i["topics"]),
                "all_found_of": sum(1 for i in subset if i["topics"]),
                "missed": sum(len(r["missed"]) for r in rows), "added": sum(len(r["added"]) for r in rows),
                "none_right": sum(r["exact"] for r in empty), "none_of": len(empty),
                "multi_found": sum(r["found"] for r in multi), "multi_of": sum(r["of"] for r in multi)}
    groups: dict[str, list[dict]] = defaultdict(list)
    for i in items:
        groups[i["group"]].append(i)
    return {"overall": block(items), "groups": {g: block(v) for g, v in groups.items()}}


def changed(runs: list[dict[str, list[str]]]) -> list[str]:
    """Ids whose topics differ between any two runs (order ignored)."""
    ids = runs[0].keys()
    return sorted(i for i in ids if len({frozenset(r[i]) for r in runs}) > 1)
