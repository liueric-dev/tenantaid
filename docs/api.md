# What the backend returns

For whoever builds a screen on the backend. It runs on port 8000; every call is under `/api/...`.

A filled-in example of the main response is in [sample-response.json](sample-response.json). Design against that file: every field in it is one the backend will send.

**Disclaimer: every screen must show it.** The backend doesn't send it. Show this text wherever a tenant can upload a photo or use the chat, where it can be seen before they start:

> TenantAid explains NYC housing rules. It isn't legal advice and doesn't handle emergencies. For a fire, gas leak, carbon monoxide or danger to you, call 911. For legal help, call Legal Aid Society 212-577-3300 or Legal Services NYC 917-661-4500.

Emergencies (gas, carbon monoxide, fire, collapse) and other edge cases have no handling of their own; this text covers them for now. The chat's threat, lockout and self-harm messages (below) are separate and still apply.

## Endpoints

| Call | Status | What it does |
|---|---|---|
| `GET /api/health` | Working | Says whether the API, the keys and the database are ready |
| `GET /api/building?address=...` | Working | Address to building facts: year built, units, building type, rent-stabilized, open HPD violations, the managing agent HPD lists |
| `POST /api/analyze` | Working | A photo, a typed description or a problem the tenant picked (plus optional address and answers) to findings. This is the main one |
| `POST /api/explain` | Working | Adds the written explanation and checked quotes to an analysis made with `explain=false`. Takes `{"analysis": ...}` and returns it filled in |
| `POST /api/ask` | Working | Answers a question typed into the chat, using only the case, the rules and law for the kind of problem the question mentions, and the escalation steps. Takes `{"question": ..., "analysis": <optional /api/analyze response>, "history": <optional earlier exchange, [{"q": ..., "a": ...}]>}`; returns `answer`, `citations` and `covered` (false when there is no source or the question is off topic, and `answer` is then a fixed reply; see **Chat** below) |
| `GET /api/photos/{id}` | Working | The image for an upload |
| `POST /api/evidence` | Working | Keeps a photo as evidence, with its date, place and camera, and **no model call** (Task 016). Form: `photo`, optional `address`. See **Evidence** below |
| `GET /api/evidence/{id}` | Working | The evidence copy (with its date, GPS position and camera). `/thumb` after the id gives a small copy with no metadata |
| `POST /api/case-file` | Working | Starts building the case file. Returns a `case_id` at once |
| `GET /api/case-file/{case_id}` | Working | `status` is `in_progress` until the file is built (a few seconds, mostly NYC Open Data), then `completed` with the case file in `markdown`, or `failed` |
| `POST /api/letter` | Working | Drafts the letter to the landlord and the 311 complaint text. Takes `{"analysis": <the /api/analyze response>, "tenant_name": ..., "apartment": ..., "availability": ..., "mailing_address": ..., "fix_by": ...}`; returns `letter`, `complaint_311`, `notes` and `articles_311` (one `{problem_type, title, url}` per finding: the 311 article to report it under, from `data/process/manifest.jsonl`; Task 019). `availability` (at most 120 characters) fills "I am available …"; `mailing_address` (at most 200) goes under "To:", else the building's `managing_agent`, else `[mailing address]`. A longer value gets a 400 with a sentence to show. `fix_by` (YYYY-MM-DD, optional) adds "Please make the repair by <date>."; a date that doesn't parse or is before today in New York gets a 400 ("Use a date like 2026-12-31." / "The fix-by date has passed."). Each item quotes up to two of the finding's `citations`, chosen by code: those from the sections the matrix says the violation rests on, else the first citation. The law behind the class and deadline is named, not quoted, at the end of the class sentence ("…to correct it (NYC Admin Code § 27-2115)."). Each item and 311 line also gets the tenant's own readings from `facts_used` (temperatures, "no heat at all", mold size, the pest, the leak's source), never household facts. Instant: code fills it in, no model call and no network |

`POST /api/analyze` takes a form with one of three reports, and optionally `address` and `answers` (a JSON object such as `{"child_under_6_resides": true}`):

| Sent | Report | Model calls |
|---|---|---|
| `photo` (a file) or `photo_id` (an earlier upload), and optionally `note` | A photo. `note` is read for facts only | As below |
| `note` alone, at most 500 characters (a 400 otherwise: "Keep your description under 500 characters.") | **A description.** One text call proposes which of the eight problems it describes and runs the chat's safety check. It returns ids only, so no model-written words reach the tenant: a finding's `description` is `""`, and `out_of_scope` is `null`. Counts against the photo cap | One, plus the facts read from the note. For half an hour, a follow-up that sends **the same `note`** with `answers` makes none, and still works after the day's limit |
| `problem_type` (one of the eight ids: `leak`, `mold`, `peeling-paint`, `wall-ceiling-damage`, `pests`, `smoke-co-detector`, `window`, `heat-hot-water`) | **A problem the tenant picked** ("Pick the problem yourself"). Picking it is the tenant's yes, so there is no confirmation question. `note` is ignored. Not counted against a cap | None, so it works when the model is down or the day's limit is reached. A follow-up sends the same `problem_type` with `answers` |

Sending none of them gets a 400. With no photo, `photo` is `null` and there is no `photo_quality`. When several rows fit and only a photo could tell them apart, the first row by id is used (with a photo, the model picks).

**Safety.** A description about a threat, a lockout or self-harm (the model judges it, as in the chat) comes back with `findings: []` and `safety: {"kind": "lockout", "message": "..."}`, the same fixed message as the chat's (`data/safety/chat.json`). Show only that message. `safety` is `null` otherwise, and always `null` for a photo.

**Where the mold is.** A mold finding asks `{"fact": "location", "question": "Where is the mold?", "type": "enum", "options": ["dwelling unit", "common area"]}` right after the confirmation, until it is answered or the finding is decided. A common area has its own rows (hallway, laundry room). Left unanswered, it is the apartment. Once decided, `facts_used` includes `location`, with `source` `"answer"` or `"assumed"`.

**Photos.** Any format a phone sends is accepted, including HEIC. A photo wider than 1600 pixels is made smaller before the models see it, and a sideways one is turned upright. Every photo is re-saved without its metadata (EXIF: GPS position, phone model and serial, capture date), so `/api/photos/{id}` serves the copy without it. The tenant's phone keeps the original; for court, that file is the one to keep. A file that isn't a photo or a video gets a 415 with a sentence to show the tenant.

**Evidence** (Task 016). The copy above is the one the model reads. An **evidence copy** is a second, separate copy for the tenant's records, never sent to the model:
- It keeps the date and time taken (with the phone's UTC offset), the GPS position and the camera's make and model. Its EXIF is rebuilt from that list alone, so the device and lens serials, the owner's name, the image's unique id, the maker note, XMP and everything else are left behind. It is upright, at most 3000 pixels on the long side; a PNG stays PNG and anything else becomes JPEG.
- `POST /api/evidence` (a form with `photo`, and the home's `address` if known) saves one with no model call and returns `{"id", "url", "thumb_url", "taken_at", "camera", "location_match"}`:
  - `taken_at` is the phone's clock time, `"2026-12-15T19:42:00-05:00"`, or `null` when the file has no date (a screenshot, say). Show it as written; don't convert it to another time zone.
  - `camera` is `"Apple iPhone 15"`, or `null`.
  - `location_match` is `true` when the photo's GPS position is within 150 m of the address, `false` when it is farther, and `null` when the photo has no position, no address was sent, or the address can't be placed. The position itself is never in the response.
  - A file that isn't a photo, or a video, gets a 415 with a sentence to show; over 20 MB, a 413. Its own cap: 20 an hour and 60 a day.
- `POST /api/analyze` with an uploaded photo keeps an evidence copy of the same file and returns it as `evidence`, the same object, so a report's photo is uploaded once. It is `null` for a follow-up on `photo_id`, a description, a picked problem and a video.
- `GET /api/evidence/{id}` serves the copy; `GET /api/evidence/{id}/thumb` a 400-pixel copy with no metadata, for lists. The id is 32 random hex characters after `evidence-`: the copy shows where the tenant lives, and anyone with the id can open it.
- Copies are kept under `var/evidence/` until deploy, when they move to a private S3 bucket behind the same calls.

**Follow-ups.** The response's `photo.id` identifies the upload (a photo or a video). To send answers or an address for the same picture, send `photo_id` with that id and no file. For half an hour the models' reading of the picture is reused, so a follow-up takes under a second and the findings can't change between an answer and the next.

`POST /api/analyze` also takes `note`: what the tenant typed. It is read for facts the rules use (a child's age, the year built) and returned as `facts_from_description`. It is never used to decide what the photo shows.

**Chat.** `POST /api/ask` limits and fixed replies:
- A `question` over 500 characters gets a **400**: "Keep your question under 500 characters." Like an oversized body (below), it doesn't use a chat turn. Of the analysis sent, the chat reads at most 10 findings, and each text field is cut to 300 characters.
- **Off topic:** `answer` is "I can only help with problems in your apartment and your rights as a tenant in New York City.", `citations` is `[]` and `covered` is `false`. The model judges whether a message is about housing; when it says off topic this sentence is shown, with none of the model's own text.
- **No source:** when the material doesn't answer it, `answer` is the stock reply with the free legal-aid lines ("I only answer from housing law and your case, so I won't guess. …"), with none of the model's own text.
- **Threat, lockout or self-harm:** the model judges whether the message is about one of these, whatever its spelling or wording. If so, `answer` is that kind's fixed message from `data/safety/chat.json`, `citations` is `[]` and `covered` is `false`, with none of the model's own text. It is checked before off topic, so it holds for a message with nothing about housing. It costs a call and counts as a chat turn like any question. Each message ends "If you're safe and want to ask about your apartment, ask again in other words."
  - threat: call 911;
  - lockout, or utilities cut to force the tenant out: the city's steps (911, then 311 for the Tenant Helpline, Housing Court, and 311 for HPD about utilities) and the legal-aid lines;
  - self-harm: call or text 988, or 911 if in danger now.
- **What to do in a dispute** (withhold rent, break the lease, sue, settle, strike): the answer says what the law provides, its risks and the safe steps, then code adds "A free tenant lawyer can look at your situation: Legal Aid Society 212-577-3300, or Legal Services NYC 917-661-4500, or call 311 and ask for the Tenant Helpline." It isn't added again if the answer already has the legal-aid lines.
- Every reply above counts as a chat turn against the caps below.

**Request size.** `/api/ask`, `/api/explain`, `/api/case-file` and `/api/letter` take an `/api/analyze` response back. A body over 256 KB, or one without a `Content-Length`, gets a **413**: "That request is too large." A real response is under 100 KB (about 10 KB per explained finding, at most 8, plus the building).

**Limits.** A public demo caps the calls that cost money, for each client (its IP address). A request over a cap gets a 429 with a sentence to show, such as "You've reached your hourly limit. Try again later.": photos 5 an hour and 25 a day, videos (and follow-ups on a video) 2 and 4, case files 2 and 4, chat questions 20 and 100, evidence photos 20 and 60.

**The day's limit.** The whole app's model spend is capped per day (New York time). Once it is reached, a request that needs the model gets a **503** with a `Retry-After` header (seconds until midnight in New York) and `{"detail": "TenantAid has reached its limit for today. Try again tomorrow."}`. Show that sentence and don't retry before then. These still work after it: a follow-up on a photo or video read in the last half hour (`photo_id` with answers or an address), `/api/explain` for rows with a written explanation, `/api/letter`, `/api/building` and reading a case file. A case file started after the limit is still built, with its summary written from a template. Other 503s (the model or the city's records not answering) have no `Retry-After` and can be retried.

**Behind a proxy.** The host must set `TRUST_PROXY=1` when the app sits behind its proxy, so a client is the left-most address in `X-Forwarded-For`. Without it the header is ignored and the connection's address is used.

Each item in a finding's `next_steps` has `title` (what to do, in plain words), `who`, `how`, `when`, `path` (which goal it serves, such as "Get it fixed") and `code`. Show `title`; the code is only an id.

`POST /api/case-file` takes JSON: `{"analysis": <the whole /api/analyze response>, "apartment": "4B"}`. The analysis must include a building, so the photo has to be analysed with an address first.

## `POST /api/analyze`

Send a photo (or the id of a test photo), and optionally an address and answers to earlier questions. The response is the shape in `sample-response.json`.

A finding is one problem the app sees in the photo. Each finding has an `outcome`, and the screen should look different for each:

| `outcome` | Meaning | What to show |
|---|---|---|
| `violation` | The class and deadline are known | Class, deadline, the quoted law, next steps |
| `inspector_decides` | A violation, but HPD's inspector picks the class | The possible classes, the quoted law, next steps. No single deadline |
| `not_landlord_responsibility` | The rule says this is the tenant's own duty | A plain explanation. No class or deadline |
| `no_violation` | The facts mean it isn't a violation (for example, low indoor temperature outside heat season) | A plain explanation |
| `not_settled` | The sources don't settle the outcome, including rows unsettled on whether it's a violation at all (EO-006, EO-046), even where HPD's data shows a class | The next steps only, said honestly |
| `needs_answer` | The app needs an answer from the tenant first: whether the problem is there, or a fact | The `questions` as a short form, and `possible_outcomes` (what it could turn out to be); send the answers back |

**The tenant confirms every problem.** Nothing is reported until the tenant says yes to it. Until then a finding's `outcome` is `needs_answer` and its first question is the confirmation: `{"fact": "confirm_mold", "question": "Is this mould or mildew, and not dirt, soot or a shadow?", "type": "bool", "options": null}`, followed by any fact questions, so one reply answers both. The class, deadline and explanation come after the yes; `possible_outcomes` shows what it will be. Send the answer back in `answers` (`{"confirm_mold": true}`) with the same `photo_id`. `false` removes the problem from the findings. Only an answer sent in `answers` confirms a problem; the tenant's note never does. (The model reports problems that aren't there more often than it misses them, and the tenant knows their own apartment: `eval/results/confirm-simulation.json`.)

**Heat and hot water** are one problem type, so a report of either is asked which one it is: `{"fact": "hhw_problem", "type": "enum", "options": ["heat", "hot_water"]}`. A description that names one of them outright answers it: "my hot water isn't hot" is read as `hot_water`, isn't asked, and shows in `facts_used` with source `your description`. One that names both, or neither, leaves it to the question, and an answer the tenant sends wins over what was read. A heat report with no temperature is also asked `no_heat` ("Is there no heat at all?"). A reading at or above the minimum (68°F by day, 62°F at night in heat season; hot water 120 to 130°F) comes back as `no_violation`, and hot water below 110°F is a violation with or without an anti-scald valve (Task 014).

**Windows** cover three problems, so a window report is asked which one it is: `{"fact": "window_problem", "question": "What's wrong with the window?", "type": "enum", "options": ["guard", "glass_or_lock", "bars"]}`. The first card also asks `window_fire_escape_access` and `child_10_or_under`. Each matters only for some answers, so a screen can hold them back until the choice is made: the child and `written_request` questions for `guard`, the fire-escape question for `guard` or `bars`. `glass_or_lock` needs nothing more (EO-056). Bars on a fire-escape window are class B (EO-058); bars elsewhere are EO-057. A missing guard is EO-050 with a child 10 or under and EO-052 after a written request. On a fire-escape window it is always EO-053, "not a violation" (a guard must not go on that window). With no child, no written request and not a fire-escape window, it is EO-096, `no_violation`. A photo settles `window_problem` only when it shows broken glass, a broken frame or a lock (`glass_or_lock`). A guard and bars look alike, and mixing them up on a fire-escape window flips EO-053 and EO-058, so those are always the tenant's answer. A description that names the problem answers it, as for heat and hot water (Task 015).

Other states the screens need:
- **Nothing found:** `nothing_found` is true and `findings` is empty. This includes a photo whose every proposed problem the tenant said no to.
- **Unclear:** `unclear` is always empty now; the tenant's yes or no replaced the model's own check. The key stays so screens built for it keep working. A finding can carry a `retake_request` next to its `questions`, when a clearer photo could answer the question (mould size is the main case).
- **Outside the decision tree:** `out_of_scope` describes what the photo shows and whether it looks like the tenant's responsibility. A product suggestion would attach here.
- **A weak photo:** `photo_quality` is present whenever a problem is reported. `good_for_evidence` is false when the photo is blurry or dark, too far away, shows no surroundings, or (for mould) has nothing to show scale. `retake_requests` lists what to fix, in plain words. The problem is still reported; this is advice for the tenant's own records.
- **Address not found:** the building call returns a 404 with a message. The geocoder's match is kept only if its house number is the one that was typed. A 503 means the city's records didn't answer, which is not the same thing; inside `/api/analyze` that case sets `building_error` and the photo is still answered.
- **Facts the app looks up itself:** the year built (from the building record; asked of the tenant when there is no address) and, for heat, the outdoor temperature (National Weather Service, Central Park).

## Video

`POST /api/analyze` also takes a video in the `photo` field (mp4, mov, webm and the other common formats, up to 100 MB). The app samples a still frame about every 3 seconds (at most 16) and asks the model which problems each shows. A problem is reported only if at least two frames show it; it then gets one closer look (its facts and the photo's quality), on the middle frame that showed it, and like a photo it waits for the tenant's yes. Sound is ignored.

The response has the same shape, with these additions:
- `media_type` is `"video"`, and `video` gives the duration, the frame times, and how many frames saw each problem.
- Each finding has `time_s` (the frame it was looked at closely), `seen_at_s` (every time it was seen), `time_range_s`, `frames_confirming` (how many frames showed it), and `frame`, a saved still with a `url` you can show beside the finding.
- `photo_quality` is on each finding, for that frame.

A video takes longer than a photo: roughly 15 to 40 seconds before the explanation, depending on length.

## Things the backend can't give you

- **Boxes on the photo.** The models describe where a problem is in words. They don't return coordinates.
- **A deadline date before HPD acts.** The deadline is a length of time (30 days), and the clock starts when HPD issues a violation notice. Don't show a calendar date as if it were already running.
- **A probability or confidence.** The model answers yes or no. `probabilities` is always `{}`, and a finding's `probability` and `confidence` (and an `unclear` item's `probability`) are always `null`. The keys stay so screens built for the Gemini version keep working.

## Timing

**To show the answer in two stages:** call `POST /api/analyze` with the form field `explain=false`. It returns the findings with class, deadline, questions and next steps, but no written explanation or quotes. Show that, then send the whole response to `POST /api/explain` and fill in each finding's `explanation` and `citations` when it returns.

**If the network fails:** for test photos, `/api/analyze` returns the last good answer for that photo with `from_cache: true` and a `cache_note`. Show the note when it's present.

Each citation has `support`: `true` when a second check agreed the quote supports the statement, or `null` if that check couldn't be made. Quotes it judged `false` are removed before you see them; `citations_unsupported` counts them.

`photo_quality.scores` values are `true` or `false`; each `false` comes with a line in `retake_requests`.

A full answer takes about 10 to 15 seconds. The parts arrive at different times: the photo read in about 4 seconds (10 for the slowest tenth), the building facts in 1 to 5, and the law explanation last. Design each part to appear when it is ready.

## `GET /api/building`

Try it with one of the demo buildings:

| Address | What it shows |
|---|---|
| 122 West 167th Street, Bronx | Built 1929, 4 units |
| 39-06 114th Street, Queens | Rent-stabilized, 70 units |
| 466 Columbia Street, Brooklyn | NYCHA public housing |
| 1180 Mace Avenue, Bronx | A two-family house |
| 1048 Washington Avenue, Bronx | Built 1899, under a vacate order |

The answer includes `lat` and `lon`, where NYC GeoSearch puts the address (used to match evidence photos; `null` if GeoSearch gives no point).

It also includes `managing_agent`: `{"name", "address"}` for the first managing agent with a business address on the building's HPD registration, from the same registration contacts the case file reads (`null` with no registration, no such agent, or when the contacts can't be fetched). The letter uses it as the mailing address when the tenant gives none (Task 017).

The rent-stabilized answer comes from a file that exists only on Eric's machine. Anywhere else it comes back as unknown (`null`).
