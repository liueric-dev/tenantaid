"""Video support by frames: sample still frames, run the photo pipeline on each, and merge.

    analyze_video(path, address=None, answers=None) -> dict   (same shape as pipeline.analyze, plus timestamps)

Model calls: one per frame, plus one per frame chosen for a second look (second_look_frames).

Every frame gets the proposal call. A problem is reported only if it is proposed in at least
`min_confirming_frames` frames (one frame for a very short clip), which keeps a single odd frame from raising a
false alarm. It then gets one second look (its facts and the photo's quality), on the middle frame that proposed
it, and like a photo it waits for the tenant's yes (pipeline.CONFIRM_QUESTIONS). Each reported problem carries the
times it was seen and that frame, saved as a still so it can be shown and used as evidence. Sound is ignored.
Needs ffmpeg on the machine.
"""
import logging
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app import building as building_mod
from app import llm, media, pipeline

VIDEO_TYPES = {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm", ".m4v": "video/x-m4v"}
log = logging.getLogger("tenant")


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, timeout=30, check=False).stdout.strip()
    try:
        return float(out or 0)
    except ValueError:  # a clip recorded in the browser can report "N/A"
        return 0.0


def frame_times(seconds: float) -> list[float]:
    """Evenly spaced times: one about every `seconds_per_frame`, between `min_frames` and `max_frames` of them."""
    v = pipeline.THRESHOLDS["video"]
    n = max(v["min_frames"], min(v["max_frames"], round(seconds / v["seconds_per_frame"])))
    if seconds <= 0:
        return [0.0]
    return [round(seconds * (i + 0.5) / n, 2) for i in range(n)]


def grab(path: Path, t: float) -> bytes | None:
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1",
         "-vf", "scale='min(1280,iw)':-2", "-q:v", "3", "-f", "image2pipe", "-vcodec", "mjpeg", "-"],
        capture_output=True, timeout=60, check=False)
    return r.stdout if r.returncode == 0 and r.stdout else None


def frames(path: Path) -> list[tuple[float, bytes]]:
    times = frame_times(duration(path))
    with ThreadPoolExecutor(max_workers=6) as pool:
        got = list(pool.map(lambda t: grab(path, t), times))
    return [(t, b) for t, b in zip(times, got, strict=True) if b]


def confirming_frames_needed(frame_count: int) -> int:
    need = pipeline.THRESHOLDS["video"]["min_confirming_frames"]
    return 1 if frame_count <= pipeline.THRESHOLDS["video"]["min_frames"] else need


def second_look_frames(proposals: dict[float, list[str]], need: int) -> dict[float, list[str]]:
    """Where each problem worth reporting gets its one second look: {frame time: [problem types]}.

    A type proposed in at least `need` frames is looked at again on the middle frame that proposed it. Types whose
    middle frame is the same share one call; a type proposed in fewer frames gets none."""
    hits: dict[str, list[float]] = {}
    for t in sorted(proposals):
        for k in dict.fromkeys(proposals[t]):
            hits.setdefault(k, []).append(t)
    out: dict[float, list[str]] = {}
    for k, times in hits.items():
        if len(times) >= need:
            out.setdefault(times[len(times) // 2], []).append(k)
    return out


def analyze_video(path: Path, address: str | None = None, answers: dict | None = None,
                  with_explanation: bool = True, save_frames: bool = True, note: str | None = None,
                  seen: dict | None = None) -> dict:
    """note: what the tenant typed, read once for facts (never shown to the step that looks at the frames).
    seen: what the models read from each frame on an earlier run of this video, keyed by frame time:
    {"desc": the proposal, "check": the second look, on the frames that had one}. Pass the same dict back for a
    follow-up (an answer, an address) and the frames are not looked at again; an empty dict is filled in."""
    t0 = time.perf_counter()
    stills = frames(path)
    if not stills:
        raise ValueError("No frames could be read from this video")
    bld, bld_error = None, None
    if address:
        try:
            bld = building_mod.lookup(address)
        except building_mod.AddressNotFound:
            bld_error = f"No NYC address found for: {address}"
        except Exception:  # the city's records being down must not lose the video's answer
            log.warning("building lookup failed", exc_info=True)
            bld_error = "The city's building records could not be reached just now."
    said = {}
    if note and note.strip():
        try:
            said = pipeline.facts_from_note(note)
        except llm.BudgetReached:
            raise
        except Exception:  # noqa: BLE001 - reading the note is a convenience; the answer doesn't depend on it
            said = {}
    answers = {**said, **(answers or {})}
    seen = {} if seen is None else seen
    by_time = dict(stills)

    def propose(item):
        t, data = item
        got = seen.get(f"{t:.2f}") or {}
        if "desc" not in got:
            try:
                got = {"desc": pipeline.propose(data, "image/jpeg")}
            except llm.BudgetReached:
                raise
            except Exception:  # one frame the model didn't answer for must not lose the other fifteen
                log.warning("frame at %.1f s failed", t, exc_info=True)
                return None
            seen[f"{t:.2f}"] = got
        return t, got["desc"]

    # Every frame at once (there are at most `max_frames`), so the wait is one frame's time, not two rounds of
    # it. Measured Nov 21 on a 37 s clip of 12 frames: 12 s with 8 at a time, 7 s with all at once.
    with ThreadPoolExecutor(max_workers=len(stills)) as pool:
        proposals = dict(r for r in pool.map(propose, stills) if r)
    if not proposals:
        raise RuntimeError("No frame of the video could be analysed")
    proposed = {t: [f["problem_type"] for f in d.get("findings", [])] for t, d in proposals.items()}
    need = confirming_frames_needed(len(proposals))
    looks = second_look_frames(proposed, need)

    def look(t):
        """The second look on one frame, for the types it was chosen for, then the photo pipeline's decisions on
        it with no further model call (except the tie-break, which waits for the tenant's yes)."""
        frame_seen = seen[f"{t:.2f}"]
        if "check" not in frame_seen:
            try:
                frame_seen["check"] = pipeline.second_look(by_time[t], "image/jpeg", looks[t])
            except llm.BudgetReached:
                raise
            except Exception:  # logged; without it the facts are asked of the tenant instead
                log.warning("second look at %.1f s failed", t, exc_info=True)
                frame_seen["check"] = {}
        mine = {"findings": [f for f in proposals[t].get("findings", []) if f["problem_type"] in looks[t]]}
        try:
            return t, pipeline.analyze(by_time[t], "image/jpeg", answers=answers, with_explanation=False,
                                       building=bld, seen={"desc": mine, "check": frame_seen["check"]})
        except llm.BudgetReached:
            raise
        except Exception:  # one problem that can't be decided must not lose the others
            log.warning("deciding the frame at %.1f s failed", t, exc_info=True)
            return None

    with ThreadPoolExecutor(max_workers=max(1, len(looks))) as pool:
        looked = [r for r in pool.map(look, sorted(looks)) if r]
    findings, unclear, saved = [], [], {}
    for t, res in looked:
        unclear += res.get("unclear", [])
        for f in res["findings"]:
            times = sorted(s for s, types in proposed.items() if f["problem_type"] in types)
            f.update({"time_s": t, "seen_at_s": times, "time_range_s": [times[0], times[-1]],
                      "frames_confirming": len(times), "photo_quality": res.get("photo_quality")})
            if save_frames:
                if t not in saved:
                    saved[t] = media.save_upload(by_time[t], "image/jpeg")
                f["frame"] = {"photo_id": saved[t], "url": f"/api/photos/{saved[t]}", "time_s": t}
            findings.append(f)
    findings.sort(key=lambda f: -f["frames_confirming"])
    counts: dict[str, int] = {}
    for types in proposed.values():
        for k in dict.fromkeys(types):
            counts[k] = counts.get(k, 0) + 1
    result = {
        "status": "ok",
        "media_type": "video",
        "video": {"duration_s": round(duration(path), 1), "frames_analysed": len(proposals),
                  "frame_times_s": sorted(proposals), "confirming_frames_needed": need, "seen_in_frames": counts},
        "nothing_found": not findings,
        "building": bld,
        "building_error": bld_error,
        "findings": findings,
        "facts_from_description": said,
        "unclear": unclear,
        "out_of_scope": None,
        "timings": {"frames_s": round(time.perf_counter() - t0, 2)},
    }
    if with_explanation:
        pipeline.add_explanations(result)
    result["timings"]["total_s"] = round(time.perf_counter() - t0, 2)
    return result
