"""The TenantAid API. Run with `make dev`."""
import hashlib
import json
import logging
import mimetypes
import os
import threading
import time
from collections import deque
from pathlib import Path
from typing import Annotated

from fastapi import BackgroundTasks, Body, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app import building, case_file, config, evidence, letter, llm, media, pipeline, video

app = FastAPI(title="TenantAid")
log = logging.getLogger("tenant")  # failures are written here with their cause; the tenant sees a plain sentence

# The endpoints that take an /api/analyze response back from the client refuse a body over MAX_BODY (Task 007). It is
# checked from Content-Length before the body is read, so a padded request is never read in or parsed. A real response
# is under 100 KB: about 10 KB per explained finding, at most 8 findings, and the building record. The chat also cuts
# what of it reaches the prompt (pipeline.MAX_FINDINGS, MAX_FIELD).
MAX_BODY = 256 * 1024  # bytes
SIZED_PATHS = {"/api/ask", "/api/explain", "/api/case-file", "/api/letter"}


async def limit_body(request: Request, call_next):
    if request.method == "POST" and request.url.path in SIZED_PATHS:
        size = request.headers.get("content-length")
        if not size or not size.isdigit() or int(size) > MAX_BODY:
            return JSONResponse({"detail": "That request is too large."}, status_code=413)
    return await call_next(request)


app.add_middleware(BaseHTTPMiddleware, dispatch=limit_body)  # added first, so it runs inside CORS
# The chat prototype (hey-niia/tenard) is served from another origin and calls this API from the browser.
app.add_middleware(CORSMiddleware, allow_origins=["https://hey-niia.github.io", "http://localhost:5180"],
                   allow_methods=["GET", "POST"], allow_headers=["*"])


# ---- caps on the calls that cost money. Each client has an hourly and a daily cap per kind (rolling windows), each
# set by an environment variable, so one busy person can't use up the day for everyone. The whole app's model spend
# is capped in dollars per day in app/llm.py (LIMIT_USD_PER_DAY). The README gives the worst-case daily spend.
CAPS = {  # kind: ((variable, default) per hour, (variable, default) per day)
    "analyze": (("LIMIT_ANALYZE_PER_HOUR", 5), ("LIMIT_ANALYZE_PER_DAY", 25)),
    "video": (("LIMIT_VIDEO_PER_HOUR", 2), ("LIMIT_VIDEO_PER_DAY", 4)),
    "case": (("LIMIT_CASE_FILES_PER_HOUR", 2), ("LIMIT_CASE_FILES_PER_DAY", 4)),
    "chat": (("LIMIT_CHAT_PER_HOUR", 20), ("LIMIT_CHAT_PER_DAY", 100)),
    # no model call, but each one can put 20 MB on the server's disk (Task 016)
    "evidence": (("LIMIT_EVIDENCE_PER_HOUR", 20), ("LIMIT_EVIDENCE_PER_DAY", 60)),
}
LIMITS = {k: tuple(int(os.environ.get(name, str(default))) for name, default in v) for k, v in CAPS.items()}
# Behind the host's proxy every request comes from the proxy, and the client's address is in X-Forwarded-For. That
# header is trusted only when TRUST_PROXY=1; otherwise anyone could send a fake one and get fresh caps.
TRUST_PROXY = os.environ.get("TRUST_PROXY") == "1"
DAY = 24 * 3600
_calls: dict[str, dict[str, deque]] = {}  # client: kind: times of its requests in the last day
_calls_lock = threading.Lock()


def client_key(request: Request) -> str:
    """Who a request is from, for the caps. An IP address today; a verified account id can replace it here.
    An account id sent by the frontend is not used: without sign-in, changing it would give fresh caps."""
    if TRUST_PROXY:
        first = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if first:
            return first
    return request.client.host if request.client else "unknown"


def spend(kind: str, client: str) -> None:
    with _calls_lock:
        now = time.time()
        for c in [c for c, kinds in _calls.items() if all(not q or now - q[-1] > DAY for q in kinds.values())]:
            del _calls[c]  # nothing in the last day: dropped, so memory stays bounded
        q = _calls.setdefault(client, {k: deque() for k in LIMITS})[kind]
        while q and now - q[0] > DAY:
            q.popleft()
        per_hour, per_day = LIMITS[kind]
        if len(q) >= per_day:
            raise HTTPException(429, "You've reached your daily limit. Try again tomorrow.")
        if sum(1 for t in q if now - t <= 3600) >= per_hour:
            raise HTTPException(429, "You've reached your hourly limit. Try again later.")
        q.append(now)


BUDGET_TEXT = "TenantAid has reached its limit for today. Try again tomorrow."


@app.exception_handler(llm.BudgetReached)
def budget_reached(request: Request, exc: llm.BudgetReached) -> JSONResponse:
    """The whole app's model spend for the day has reached LIMIT_USD_PER_DAY. Requests that make no model call
    (a follow-up on a saved reading, a written explanation, a letter) still work."""
    return JSONResponse({"detail": BUDGET_TEXT}, status_code=503,
                        headers={"Retry-After": str(llm.retry_after_seconds())})


@app.get("/api/health")
def health() -> dict:
    return {
        "ok": True,
        # which commit is running: Render sets RENDER_GIT_COMMIT; on a laptop this says "local"
        "commit": os.environ.get("RENDER_GIT_COMMIT", "")[:7] or "local",
        "missing_keys": config.missing_keys(),
        "database_built": config.DB_PATH.exists(),
    }


@app.get("/api/building")
def get_building(address: str) -> dict:
    """Address to building facts: year built, units, building kind, open HPD violations."""
    try:
        return building.lookup(address)
    except building.AddressNotFound:
        raise HTTPException(404, f"No NYC address found for: {address}") from None
    except Exception:
        log.exception("building lookup failed")
        raise HTTPException(503, "The city's building records did not respond. Try again.") from None


@app.get("/api/photos/{photo_id}")
def get_photo(photo_id: str) -> Response:
    found = media.load(photo_id)
    if not found:
        raise HTTPException(404, "No such photo on this machine")
    return Response(content=found[0], media_type=found[1], headers={"Cache-Control": "max-age=3600"})


def is_video(f: UploadFile) -> bool:
    """Is the upload a video? Goes by the declared type, then the file name, because some clients send no
    type or a generic one. Anything that isn't a video is read as a photo, and media.prepare_image says so
    if it isn't one either."""
    declared = (f.content_type or "").split(";")[0].strip().lower()
    if declared.startswith(("image/", "video/")):
        return declared.startswith("video/")
    name = f.filename or ""
    return (mimetypes.guess_type(name)[0] or "").startswith("video/") or Path(name).suffix.lower() in media.VIDEO_SUFFIXES


MAX_UPLOAD = 20 * 1024 * 1024
MAX_VIDEO = 100 * 1024 * 1024
SEEN_SECONDS = 30 * 60


def _seen_file(media_id: str) -> Path:
    return config.VAR / "cache" / "vision" / f"{media_id}.json"


def load_seen(media_id: str) -> dict:
    """What the models read from this photo or video in the last half hour, or {}. A follow-up on the same
    picture (an answer to a question, an address added later) reuses it; see pipeline.look."""
    try:
        f = _seen_file(media_id)
        if time.time() - f.stat().st_mtime < SEEN_SECONDS:
            return json.loads(f.read_text())
    except (OSError, ValueError):
        pass
    return {}


def save_seen(media_id: str, seen: dict) -> None:
    if seen and not _seen_file(media_id).exists():
        _seen_file(media_id).parent.mkdir(parents=True, exist_ok=True)
        _seen_file(media_id).write_text(json.dumps(seen))


@app.post("/api/evidence")
def add_evidence(
    request: Request,
    photo: Annotated[UploadFile, File()],
    address: Annotated[str | None, Form()] = None,
) -> dict:
    """Keep a photo as evidence, with its date, place and camera, and no model call (Task 016). With an address,
    says whether the photo was taken there."""
    if is_video(photo):
        raise HTTPException(415, "Add a photo. Videos can't be kept as evidence yet.")
    spend("evidence", client_key(request))
    data = photo.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "Photo is larger than 20 MB")
    try:
        return evidence.save(data, address or None)
    except ValueError as e:
        raise HTTPException(415, str(e)) from None


@app.get("/api/evidence/{evidence_id}")
def get_evidence(evidence_id: str) -> Response:
    found = evidence.load(evidence_id)
    if not found:
        raise HTTPException(404, "No such photo on this machine")
    return Response(content=found[0], media_type=found[1],
                    headers={"Cache-Control": "private, max-age=3600",
                             "Content-Disposition": f'inline; filename="{found[2]}"'})


@app.get("/api/evidence/{evidence_id}/thumb")
def get_evidence_thumb(evidence_id: str) -> Response:
    found = evidence.load_thumb(evidence_id)
    if not found:
        raise HTTPException(404, "No such photo on this machine")
    return Response(content=found, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


@app.post("/api/analyze")
def analyze(
    request: Request,
    photo: Annotated[UploadFile | None, File()] = None,
    photo_id: Annotated[str | None, Form()] = None,
    address: Annotated[str | None, Form()] = None,
    answers: Annotated[str | None, Form()] = None,
    explain: Annotated[bool, Form()] = True,
    note: Annotated[str | None, Form()] = None,
    problem_type: Annotated[str | None, Form()] = None,
) -> dict:
    """A report to findings. Send one of: an uploaded photo or the id of an earlier one (note, if sent, is read for
    facts only); a problem the tenant picked (problem_type, no model call); or a description alone (note). Plus an
    optional address and answers (a JSON object of fact name to value) to questions from an earlier response."""
    try:
        parsed = json.loads(answers) if answers else {}
    except json.JSONDecodeError:
        raise HTTPException(400, "answers must be a JSON object") from None
    if not isinstance(parsed, dict):
        raise HTTPException(400, "answers must be a JSON object")
    if photo is None and not photo_id:
        return analyze_without_photo(request, problem_type, note, address, parsed, explain)
    # a clip, or a follow-up on one, counts against the video cap; anything else against the photo cap
    about_video = (photo is not None and is_video(photo)) or (photo is None and (photo_id or "").startswith("video-"))
    spend("video" if about_video else "analyze", client_key(request))
    clip = None  # the saved video, when this request is about one
    kept = None  # the evidence copy, when this request uploads a photo
    if photo is not None and is_video(photo):
        data = photo.file.read(MAX_VIDEO + 1)
        if len(data) > MAX_VIDEO:
            raise HTTPException(413, "Video is larger than 100 MB")
        clip = media.save_video(data, Path(photo.filename or "").suffix.lower())
    elif photo is None and photo_id and photo_id.startswith("video-"):
        clip = media.video_path(photo_id)  # a follow-up on a video sent earlier: no second upload
        if not clip:
            raise HTTPException(404, "No such video on this machine")
    if clip:
        seen = load_seen(clip.stem)
        try:
            result = video.analyze_video(clip, address=address or None, answers=parsed, with_explanation=explain,
                                         note=note, seen=seen)
        except ValueError as e:
            raise HTTPException(415, str(e)) from None
        except llm.BudgetReached:
            raise
        except Exception as e:
            log.exception("video analysis failed")
            raise HTTPException(503, f"The video could not be analysed ({type(e).__name__}). Try again.") from None
        save_seen(clip.stem, seen)
        result["evidence"] = None
        result["photo"] = {"id": clip.stem}  # send this back as photo_id with answers, in place of the file
        return result
    if photo is not None:
        data = photo.file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "Photo is larger than 20 MB")
        try:
            photo_id = media.save_upload(data)
            # the same bytes, kept as evidence with their date, place and camera; never sent to the model (Task 016)
            kept = evidence.save(data, address or None)
        except ValueError as e:
            raise HTTPException(415, str(e)) from None
    if not photo_id:
        raise HTTPException(400, "Send a photo or a photo_id")
    found = media.load(photo_id)
    if not found:
        raise HTTPException(404, "No such photo on this machine")
    key = hashlib.sha256(json.dumps([photo_id, address or "", parsed, explain, note or ""], sort_keys=True).encode()).hexdigest()[:16]
    saved = config.VAR / "cache" / "analyze" / f"{key}.json"
    seen = load_seen(photo_id)
    try:
        result = pipeline.analyze(found[0], found[1], address=address or None, answers=parsed, with_explanation=explain,
                                  note=note, seen=seen)
    except llm.BudgetReached:
        raise  # a 503, not the saved answer: the day's limit is not a dropped call
    except Exception as e:  # the venue network drops calls; fall back to the last good answer if there is one
        log.exception("photo analysis failed")
        if saved.exists():
            return {**json.loads(saved.read_text()), "evidence": kept, "from_cache": True,
                    "cache_note": "The live call failed, so this is the answer saved from the last successful run."}
        raise HTTPException(503, f"The model service did not respond ({type(e).__name__}). Try again.") from None
    save_seen(photo_id, seen)
    result["photo"] = {"id": photo_id, "url": f"/api/photos/{photo_id}"}
    result["from_cache"] = False
    saved.parent.mkdir(parents=True, exist_ok=True)
    saved.write_text(json.dumps(result))
    return {**result, "evidence": kept}  # not in the saved answer: a cached reply belongs to no new upload


def analyze_without_photo(request: Request, problem_type: str | None, note: str | None, address: str | None,
                          answers: dict, explain: bool) -> dict:
    """The two reports with no photo (frontend build step 2).

    A problem the tenant picked: no model call, so it isn't counted against a cap and still works after the day's
    limit; picking it is the tenant's yes. A description: one text call proposes the problems (and checks safety, as
    the chat does); what it read is kept for half an hour under the description's hash, so a follow-up (the same
    note, with answers) makes no model call.
    """
    if problem_type:
        if problem_type not in pipeline.DEFINITIONS:
            raise HTTPException(400, "Pick one of the eight problems.")
        seen = pipeline.chosen(problem_type)
        answers = {**answers, pipeline.confirm_fact(problem_type): True}
    elif note and note.strip():
        if len(note.strip()) > pipeline.MAX_NOTE:
            raise HTTPException(400, f"Keep your description under {pipeline.MAX_NOTE} characters.")
        spend("analyze", client_key(request))
        text_id = "text-" + hashlib.sha256(note.strip().encode()).hexdigest()[:16]
        seen = load_seen(text_id)
        if not seen:
            try:
                seen = pipeline.read_text(note)
            except llm.BudgetReached:
                raise
            except Exception as e:
                log.exception("reading the description failed")
                raise HTTPException(503, f"The model service did not respond ({type(e).__name__}). Try again.") from None
            save_seen(text_id, seen)
    else:
        raise HTTPException(400, "Send a photo, a description or a problem type")
    try:
        result = pipeline.analyze(None, address=address or None, answers=answers, with_explanation=explain, seen=seen)
    except llm.BudgetReached:
        raise
    except Exception as e:
        log.exception("analysis without a photo failed")
        raise HTTPException(503, f"The model service did not respond ({type(e).__name__}). Try again.") from None
    result["photo"] = None
    result["evidence"] = None
    result["from_cache"] = False
    return result


@app.post("/api/explain")
def explain_findings(analysis: Annotated[dict, Body(embed=True)]) -> dict:
    """Add the written explanation and checked citations to an analysis made with explain=false.
    Lets a screen show the class and deadline first, then fill this in when it arrives."""
    try:
        return pipeline.add_explanations(analysis)
    except llm.BudgetReached:
        raise
    except Exception as e:
        log.exception("explanation failed")
        raise HTTPException(503, f"The model service did not respond ({type(e).__name__}). Try again.") from None


@app.post("/api/case-file")
def start_case_file(
    request: Request,
    background: BackgroundTasks,
    analysis: Annotated[dict, Body(embed=True)],
    apartment: Annotated[str | None, Body(embed=True)] = None,
) -> dict:
    """Start building the case file. Send the response from /api/analyze (it must include a building).
    Returns a case_id straight away; the file takes a few seconds. Poll GET /api/case-file/{case_id}."""
    try:
        case = case_file.build_case(analysis, apartment)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    spend("case", client_key(request))
    case_id = case_file.start(case)
    background.add_task(case_file.build, case_id)
    return {"case_id": case_id, "status": "in_progress"}


@app.get("/api/case-file/{case_id}")
def get_case_file(case_id: str) -> dict:
    """status is in_progress until the file is built, then completed (markdown holds it) or failed."""
    found = case_file.status(case_id)
    if not found:
        raise HTTPException(404, "No such case")
    return found


@app.post("/api/letter")
def draft_letter(
    analysis: Annotated[dict, Body(embed=True)],
    tenant_name: Annotated[str | None, Body(embed=True)] = None,
    apartment: Annotated[str | None, Body(embed=True)] = None,
    availability: Annotated[str | None, Body(embed=True)] = None,
    mailing_address: Annotated[str | None, Body(embed=True)] = None,
    fix_by: Annotated[str | None, Body(embed=True)] = None,
) -> dict:
    """Draft the letter to the landlord and the 311 complaint text from an /api/analyze response. availability and
    mailing_address go into the letter; without an address, the managing agent on HPD's registration is used.
    fix_by (YYYY-MM-DD) asks for the repair by that date."""
    if len((availability or "").strip()) > letter.MAX_AVAILABILITY:
        raise HTTPException(400, f"Keep the availability under {letter.MAX_AVAILABILITY} characters.")
    if len((mailing_address or "").strip()) > letter.MAX_MAILING_ADDRESS:
        raise HTTPException(400, f"Keep the mailing address under {letter.MAX_MAILING_ADDRESS} characters.")
    try:
        return letter.draft(analysis, tenant_name, apartment, availability, mailing_address, fix_by)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None


MAX_QUESTION = 500  # characters


@app.post("/api/ask")
def ask_question(
    request: Request,
    question: Annotated[str, Body(embed=True)],
    analysis: Annotated[dict | None, Body(embed=True)] = None,
    history: Annotated[list[dict] | None, Body(embed=True)] = None,
) -> dict:
    """Answer a question typed into the chat, using only the case, the rules and law for the kind of problem it
    mentions, and the escalation steps. history is the earlier exchange, [{"q": ..., "a": ...}].
    Returns answer, citations (quotes checked against the law) and covered (false when there is no source)."""
    # Task 007: checked before the chat cap so an oversized question doesn't use a turn (the body size is checked
    # earlier, by limit_body)
    if not question.strip():
        raise HTTPException(400, "Ask a question")
    if len(question.strip()) > MAX_QUESTION:
        raise HTTPException(400, f"Keep your question under {MAX_QUESTION} characters.")
    spend("chat", client_key(request))
    try:
        return pipeline.ask(question, analysis, history)
    except llm.BudgetReached:
        raise
    except Exception as e:
        log.exception("question failed")
        raise HTTPException(503, f"The model service did not respond ({type(e).__name__}). Try again.") from None
