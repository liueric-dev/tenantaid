# TenantAid: screens mapped to the API

Written Dec 15, 2026 from the code at commit 4d206d0 and `docs/api.md`. This doc covers each board in `mockups/`: what it shows, where that comes from, and what's missing. The Status column uses three labels:
- **Exists**: the API returns it today.
- **Frontend**: the browser holds it (guest mode).
- **New**: backend work.

## First visit (phone and desktop)

| Shown | Source | Status |
|---|---|---|
| Starter prompts, composer | Static copy | Frontend |
| Sample case (notice card, "Decided by rule" panel) | A saved `/api/analyze` response for a sample, rendered like any finding | Frontend (ship the saved response as a file) |
| Links to How it works, GitHub | Static | Frontend |

## Your issues (home) and empty home

| Shown | Source | Status |
|---|---|---|
| Address in the header | `building.address` from the first analysis with an address | Frontend stores it. Done (build step 3) |
| Issue list: class, title, status, next step | Each issue's saved analysis (`findings[].class`, `.title`) plus tracking fields | Frontend (localStorage). Done (build step 3); the tracking lines added in step 5 (Task 017); **New** in Phase 3 (saved server-side) |
| Status line ("5 days since your 311 complaint") | Tracking fields the tenant enters | Frontend. Done (build step 5, `web/src/tracking.ts`) |
| "Something new?" composer | Starts a report (see Report by text) | Depends on the text path |
| "What I can check" list | The eight problem types (`problem_types` titles) | Static; switch titles to "mold" |

## Report by text (the main path)

| Step | Source | Status |
|---|---|---|
| Identify which of the eight problems the description is about | One text model call over the description | Done (build step 2): `note` alone proposes types with one text call; see `docs/api.md` |
| Confirm and follow-up questions | `findings[].questions` (`fact`, `question`, `type`, `options`) | Exists once the text path proposes types |
| Readings typed by the tenant (temperature) | Fact questions `water_temp_f`, `indoor_temp_f` (type number) | Exists (asked when the photo doesn't settle them) |
| Facts from the tenant's own words | `note` → `facts_from_description` | Exists |
| Mold location (apartment vs. hallway) | `decide(..., location=)`, fed from the `location` answer | Done (build step 2): a `location` answer, asked for mold |

## Report with only a photo

| Step | Source | Status |
|---|---|---|
| Upload, metadata stripped, HEIC handled | `/api/analyze` `photo` | Exists |
| Proposed problems, confirm questions | `findings[]` with `outcome: needs_answer` | Exists |
| Photo quality advice | `photo_quality.good_for_evidence`, `retake_requests`; `findings[].retake_request` | Exists |
| "Your thermometer reads 104°F" | Not read from photos. The second look reads mold size, pest, device, wall damage, cascading water and fire escape | Dropped by decision: the tenant types readings |
| Several problems in one photo | `findings[]` is a list | Exists; the frontend creates one issue each. Done (build step 3) for a description: one card asks about each, and an issue opens for each one the tenant confirms |
| Nothing found / outside scope | `nothing_found`, `out_of_scope` | Exists |

## Photos as evidence

| Shown | Source | Status |
|---|---|---|
| Attach a photo to a known issue, no analysis | `POST /api/evidence` | Done (build step 4, Task 016): no model call, its own cap |
| Evidence copy with date, location, camera | `/api/evidence` response, and `evidence` on `/api/analyze` with a photo | Done (build step 4): EXIF rebuilt from an allowlist, no serial; `location_match` within 150 m. Kept under `var/evidence/` until deploy |
| Evidence list in the issue and case file | Browser record (`evidence[]`) | Done in the issue (Evidence screen); the case file still takes only the analysis (step 6, Phase 3) |

## Notice card (all six outcomes)

| Shown | Source | Status |
|---|---|---|
| Class letter and meaning | `findings[].class`, `class_meaning` | Exists |
| Inspector decides: possible classes | `class_options` | Exists |
| Deadline / "No grace period" | `deadline.text`, `deadline.value`, `deadline.unit` | Exists. The text for heat and hot water ("none: penalties run from day notice affixed…") needs a plain-language mapping in the frontend |
| Quote and "checked against §" | `citations[].quote`, `.citation`, `.source_url`, `.support` | Exists (arrives with `/api/explain` if `explain=false`) |
| Your rights, duties | `explanation.tenant_rights`, `landlord_duties`, `tenant_responsibilities` | Exists |
| "Decided by rule, not AI" panel | `rule_id`, `scenario`, `facts_used[]` (`label`, `value`, `source`) | Exists |
| Tenant's reading on the card | `facts_used` (when the tenant typed it) | Exists |
| Needs an answer: questions, "it could be" | `questions[]`, `possible_outcomes[]` | Exists |
| Not settled: actions | `next_steps[]` | Exists |
| Legal-aid line | Same text as `pipeline.REFERRAL` | Frontend copy (or expose from the API) |
| Two-stage loading | `explain=false`, then `/api/explain` | Exists |

## Address and building record

| Shown | Source | Status |
|---|---|---|
| Building facts | `/api/building`: `address`, `year_built`, `units_res`, `building_kind`, `owner`, `hpd_registered`, `open_violations.total`, `.by_class`, `.recent[]` | Exists |
| Rent-stabilized | `rent_stabilized` | Exists, but the list is only on the owner's machine; it's `null` elsewhere, so hide it when null |
| Address not found | 404 with a message; inside analyze, `building_error` | Exists |
| Apartment number | Sent to `/api/letter` and `/api/case-file` as `apartment` | Exists |

## Letter and 311

| Shown | Source | Status |
|---|---|---|
| Letter text, 311 complaint text | `/api/letter` → `letter`, `complaint_311`, `notes` (takes `tenant_name`, `apartment`, `availability`, `mailing_address`) | Done (build step 5, Task 017) |
| Mailing address | `managing_agent` on `/api/building` (HPD's registration contacts, the case file's query), or what the tenant types | Done (Task 017) |
| Copy, download PDF | — | Frontend. Done: PDF is the browser's print dialog, printing the letter alone |
| Mark sent, letter date, 311 number | — | Frontend (guest). Done (build step 5); **New** in Phase 3 |
| "Open 311 with the text ready" | Link to the 311 site; the tenant pastes the text | Frontend. Done: Copy text, Call 311, 311 online |

## Tracking and returning status

| Shown | Source | Status |
|---|---|---|
| Timeline (letter sent, 311 filed, waiting, next) | Tracking fields plus `next_steps[]` codes (A1 letter, A2 311, A6 HP action) | Frontend. Done (build step 5) with time elapsed only; expected timings pending research |
| "Check HPD's records now" / status on open | `hpd_record.main(bbl)` returns violations and complaints, but no endpoint matches them to one issue | **New**: an endpoint that checks one issue against HPD's records (no model call) |
| Case file | `/api/case-file` → `case_id`; `GET /api/case-file/{id}` → `status`, `markdown` | Exists |

## Chat

| Shown | Source | Status |
|---|---|---|
| Answers about the issue and the eight types, with quotes | `/api/ask` → `answer`, `citations`, `covered` | Exists |
| Safety, off-topic, not covered | Fixed replies from `/api/ask` | Exists |
| Dispute questions with legal-aid referral | Added by code to `answer` | Exists |
| General NYC tenant-law questions | Today only law for the eight types the question mentions | **New**: search over the ~1,500 law sections (SQLite full-text search) |
| Agent decides what happens next (photo, new issue, letter) | — | **New**: an `action` field on the `/api/ask` reply |

## Sign-in (Phase 3)

| Shown | Source | Status |
|---|---|---|
| Google sign-in, saved issues | — | **New** (Phase 3) |

## Errors

| Shown | Source | Status |
|---|---|---|
| Daily limit | 503 with `Retry-After` and fixed text | Exists |
| Hourly limit | 429 with fixed text | Exists |
| Wrong file | 415 with a sentence to show | Exists |
| Request too large | 413 | Exists |
| City records down | 503 without `Retry-After`; `building_error` inside analyze | Exists |
| Model didn't respond | 503 whose text includes a technical name ("…did not respond (ReadTimeout)") | Exists; the frontend shows its own plain message instead of the API text |
| "Pick the problem yourself" when the AI is down | Choosing one of the eight types skips the model; the decision is code | Done (build step 2): `problem_type`, no model call and not counted against a limit |

## Backend work this implies (v1, guest-only)

1. **Text path in `/api/analyze`:** a description without a photo proposes problem types (one text call), then the existing questions and decision run. *Done in build step 2.*
2. **Accept a chosen problem type** in `/api/analyze` (no model call), for "Pick the problem yourself". *Done in build step 2.*
3. **Mold location** passed to `decide()`. *Done in build step 2.*
4. **Upload-only endpoint** for evidence photos (no model call).
   - Add an **evidence copy** that keeps the date, location and camera model, stored in **S3** (a private bucket; the app hands out short-lived signed links).
   - The stripped copy for the model stays on the server as today.
   - *Done in build step 4 (Task 016)*, stored under `var/evidence/` until deploy; S3 moves to step 10, behind the same endpoints (`app/evidence.py` is the only module that knows where copies live).
5. **Letter inputs:** `/api/letter` should take the tenant's availability (today it always writes "[days and times]") and a mailing address. The mailing address is the managing agent from the HPD registration contacts, or what the tenant types. Only the owner's name comes from PLUTO today. *Done in build step 5 (Task 017)*: `/api/building` returns `managing_agent`, from the same contacts query as the case file.
6. **Case file wording:** the template summary states "open and past the class period" as fact. It should say "appears", like the table's "appears overdue", and say which apartment a matching violation is in.
7. **Feeling-based hot water answers** ("too hot to keep my hand under / warm / cold") when there's no thermometer. This needs a mapping in the questions, or an outcome that says an HPD inspector will measure.
8. **General-law search** for `/api/ask`, and an **`action` field** on its reply.
9. **Check one issue against HPD's records** with no model call. The frontend sends the issue's building and problem when the app opens and shows any new violation or inspection.
10. **"Mold" spelling** in problem titles, confirm questions and written explanations.
11. **CORS:** remove `hey-niia.github.io` (no longer used) and serve the built frontend from the same container.

Phase 3: Google sign-in, saved homes and issues, per-account caps, tracking fields server-side, and a case file that includes evidence photos.
