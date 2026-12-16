# Task 016: Photos as evidence

## Why

Frontend build step 4 (`docs/frontend/build-spec.md` §6, components 10 and 11; `screen-api-map.md`, backend item 4).
Two gaps stop the Evidence screen being built:

- **Every upload goes through analysis.** `/api/analyze` is the only way to send a photo, so attaching a second photo
  of a problem that's already known costs a model call and counts against the photo cap. `decisions.md` says a photo
  for a known issue is attached with no model call.
- **No copy keeps what makes a photo evidence.** Since Task 007 every photo is re-saved from its pixels with no
  metadata, because EXIF can hold the GPS position of the tenant's home and the phone's serial, and that copy is
  served and sent to the model. That was right for the model's copy. But the date, the place and the camera are
  what a court asks about, and the Evidence board shows them ("Taken Dec 15, 7:42 p.m.", "Photo's location matches
  your address"). `decisions.md`: "Evidence copies keep the date, location and camera, and drop the device serial."

The frontend also has no photo path yet: the composer's photo button is wired to nothing. The owner chose (Dec 16)
to build reporting with a photo in this step too, since the weak-photo note (component 11) only follows an analysed
photo, and to save the evidence copy in the same request so the photo is uploaded once.

## What to build

**A. `app/evidence.py`: the evidence copy and where it is kept.** The only module that knows where evidence lives.
The owner chose (Dec 16) a local folder, `var/evidence/`, until deploy; S3 (a private bucket with short-lived signed
links) replaces the bodies of `save` and `load` in build step 10, behind the same endpoints.

- The copy is re-saved from the pixels, upright, with the long side at most 3000 px. JPEG at quality 90; PNG stays
  PNG (screenshots); HEIC and anything else become JPEG, which every browser shows. The colour profile is kept.
- **EXIF is rebuilt from an allowlist**, never copied and pruned, so a tag nobody thought of (a maker note, XMP) can't
  slip through:
  - from the main directory: `Make`, `Model`, `DateTime`;
  - from the Exif directory: `DateTimeOriginal`, `DateTimeDigitized`, `OffsetTime`, `OffsetTimeOriginal`,
    `OffsetTimeDigitized`;
  - the whole GPS directory (position, altitude, the GPS clock; none of it names the device).

  Everything else is left behind, including `BodySerialNumber`, `LensSerialNumber`, `CameraOwnerName`,
  `ImageUniqueID`, `MakerNote` (Apple's carries identifiers), XMP and `Orientation` (the pixels are already upright).
- A 400 px thumbnail with no metadata at all, for the list.
- Ids are `evidence-` and 32 hex characters (a uuid4). The copy holds the GPS position of the tenant's home, and
  anyone with the id can open it, as with a case file; so the id is long enough not to be guessed. An id is looked
  up, never used as a path.
- What is returned about a copy, read from the EXIF:
  - `taken_at`: `DateTimeOriginal` as ISO 8601, with its offset when the photo has one, else `null`. It is the
    phone's wall-clock time, shown as is.
  - `camera`: "Make Model" ("Apple iPhone 15"), else `null`.
  - `location_match`: `true` when the photo's GPS position is within **150 m** of the address's point from GeoSearch,
    `false` when farther, `null` when the photo has no position, no address was sent, or the address can't be found.
    150 m allows for a phone's GPS indoors and a large building's footprint. The position itself is never returned.

**B. Endpoints.**

- `POST /api/evidence`: a form with `photo` and, optionally, `address`. No model call. Returns
  `{id, url, thumb_url, taken_at, camera, location_match}`.
  - 413 over 20 MB, as for analyze; 415 for a file that isn't a photo (media's sentence) or a video ("Add a photo.
    Videos can't be kept as evidence yet.").
  - A new per-client cap, `evidence`: `LIMIT_EVIDENCE_PER_HOUR` (20) and `LIMIT_EVIDENCE_PER_DAY` (60). It costs no
    money, but each request can put 20 MB on the server's disk. The owner approved the cap (Dec 16).
- `GET /api/evidence/{id}` and `GET /api/evidence/{id}/thumb`: the copy (`Content-Disposition: inline` with a file
  name) and the thumbnail, `Cache-Control: private`.
- `/api/analyze` with an uploaded photo (not a follow-up on `photo_id`, not a video) also saves an evidence copy of
  the same bytes and returns it as `evidence`. The stripped copy the model reads is unchanged; the evidence copy is
  never sent to the model. It counts against the photo cap only.
- `building.geocode` also returns the point it found (`lat`, `lon`), so `/api/building` gains both fields.

**C. Demo server.** Its three made-up buildings get made-up points, by stubbing `building.geocode`, so a location
match can be shown without network. Evidence makes no model call, so nothing else changes.

## Frontend (with this task)

- **Attach to a known issue.** In an issue whose problem is settled, the photo button sends the photo to
  `/api/evidence` with the home's address. The thread shows the photo and "Saved as evidence", with a link to the
  Evidence screen. No model call.
- **Report with a photo.** From the home and first-visit composers, or in an issue with no problem yet, the photo goes
  to `/api/analyze`. Waiting steps: "Photo saved as evidence / Looking for problems in the photo / Looking up your
  building". Then the same questions, address and notice as a description. Follow-ups send the `photo_id`, unless the
  tenant picked the problem.
- **Evidence screen** (`#/issue/<id>/evidence`, `Evidence.dc.html`): the issue's photos, each with its thumbnail, a
  title the tenant can change ("Photo 1" by default), "Taken [date, time]", and one of "Photo's location matches your
  address" / "Photo's location doesn't match your address" / nothing, with the camera after a "·". A photo with no
  date says "No date in this file." and asks for a "Date you entered". Take a photo / Choose from library.
- **PhotoQualityNote** (`Errors.dc.html`): when `photo_quality.good_for_evidence` is false, "Good enough to check,
  weak as evidence", the `retake_requests`, and "Add a better photo", which attaches with no model call.
- Stored per evidence item (build-spec §4): `id`, `taken_at`, `location_match`, `entered_date`, `title`, plus
  `camera` (approved Dec 16, beyond the §4 sketch).

## Out of scope

- S3 (build step 10, with deploy).
- Evidence in the case file (step 6 and Phase 3).
- Deleting a photo, or any retention promise (`decisions.md`: dropped for now).
- Video as evidence.
- Guessing that a file is a screenshot; a photo with no date just says so.

## Tests

- A JPEG carrying `Make`, `Model`, `DateTimeOriginal` with an offset, GPS, `BodySerialNumber`, `LensSerialNumber`,
  `CameraOwnerName`, `ImageUniqueID`, `MakerNote` and XMP: the copy keeps the date, GPS and camera and none of the
  rest; one with `Orientation` 6 comes out upright.
- The thumbnail has no EXIF.
- `taken_at`, `camera` and `location_match` (near, far, no GPS, no address, address not found).
- 413, 415 (not a photo, a video) and 429 at the cap; a bad id is a 404.
- No model call is made by `/api/evidence`.
- `/api/analyze` with a photo returns `evidence`; its model copy still has no EXIF (Task 007's test).
- Frontend: the route, the evidence lines, follow-ups on a photo report.

## Done when

- `make test`, ruff and the frontend checks pass; `docs/api.md` describes the endpoints, the `evidence` field and
  the cap.
- On the demo server, at 390 px and 1440 px: a photo report reaches a notice and its photo is in the Evidence list; a
  photo attached to an issue with GPS at the demo building shows "Photo's location matches your address"; a PNG with
  no metadata asks for a date.
- The stored copy has the date, position and camera, and no serial.

## Built (Dec 16)

Built as above on `frontend-steps-1-2`. The owner chose, while planning: local storage until deploy, reporting with a
photo in this step, and the evidence cap. These were listed as proposals and approved with the plan: the `camera`
field stored in the browser, the 400 px thumbnail, and `lat`/`lon` on `/api/building`.

- `app/evidence.py`: the copy, the allowlist, the thumbnail, the 150 m match. `tests/test_evidence.py` (20 tests)
  covers the serials, maker note and XMP left behind, HEIC, the upright turn, the match cases, the endpoints, the
  cap, and a photo report keeping a copy while the model's copy still has none.
- The frontend: the photo buttons on the first visit, the home and the thread; the Evidence screen at
  `#/issue/<id>/evidence`; the weak-photo note under the notice. A photo report waits for the tenant's yes like a
  description: an issue with no description counts as picked only when it has no photo either (`issues.ts`).
- Checked in Chromium at 390 and 1440 px on the demo server, run from a throwaway `var/`: a photo report reached a
  class B mold notice with the weak-photo note; a photo with GPS at the demo building read "Photo's location matches
  your address · Apple iPhone 15", one taken in Brooklyn "doesn't match", and a PNG asked for a date. Titles and
  dates survived a reload. The stored copies held the model, date and GPS and none of the fake serial or maker note.

Differences from the boards:

- The privacy line says "for your records", not "for your case file": the case file doesn't include photos yet.
- The camera line names the camera ("Apple iPhone 15") in place of "phone camera".
- No "It looks like a screenshot" guess; a file with no date says "No date in this file."

Known gap: the photo that starts a first report is uploaded before the tenant has given an address, so its location
match is unknown (no line shown). Photos added once the home is saved are matched.
