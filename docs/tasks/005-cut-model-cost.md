# Task 005: Cut the model cost of each request

## Why

The owner pays for model calls out of pocket, so the goal is the lowest cost per request at the accuracy chosen.
Costs below are at DeepSeek peak prices (half off-peak), from the token records of Tasks 003 and 004.

| Model call | When | Cost |
|---|---|---|
| Explanation (`pipeline.explain`) | every photo with a rule | $0.0019 (measured, 69 rules, Task 003) |
| Quote-support check (`check_support`) | every explanation | about $0.0002 (estimate) |
| Photo proposal | every photo | $0.0006–0.0008 |
| Second look | photos with a proposal | about $0.0005 |
| Video | every clip | $0.010 (measured, 22 test clips): proposal and second look on up to 16 frames |
| Chat answer, case-file summary | per question, per case file | about $0.002 each (estimate) |

The explanation is the largest cost of a photo request. Its input is the matrix row and that row's law sections, which
never change, plus one line saying what the photo shows. The app already shows that line separately, from the proposal.
So the explanation can be written once per row ahead of time. A photo with a finding then drops from about $0.0034 to
about $0.0012.

Caps limit the worst case more than the model choice does. At 300 analyses an hour (today's default), a public link
being abused could cost about $20 to $70 a day, depending on whether it is sent photos or videos.

## What to build

1. **Explanations written once per matrix row.**
   - A script, `scripts/build_explanations.py`, writes `data/problem-map/explanations.json`.
     - It covers every row that has law sections.
     - It uses `pipeline.explain` with the photo line left out of the prompt, then `check_citations` and
       `check_support`.
     - Each entry records the explanation, its kept citations with `support`, the model, the date, and a hash of
       the row and its section texts.
     - The file is committed, so a person can read and correct it.
   - `add_explanations` reads the entry for the finding's row.
     - It makes no model call when the entry's hash matches the current row and sections.
     - A missing or stale entry falls back to today's live call and logs a warning, so a new or edited row never
       loses its explanation.
   - The response shape of `/api/analyze` and `/api/explain` does not change.
2. **Video: one second look per problem, not one per frame.**
   - Every frame still gets the proposal call.
   - For each problem type proposed in enough frames to report (`confirming_frames_needed`), the second look is made
     once, on the middle frame that proposed it.
     - Types whose middle frame is the same share one call.
     - The check, the facts and the photo quality for that type come from that call.
     - A checked type it doesn't confirm is reported as `unclear`.
   - The reported frame for a finding is the one the second look was made on.
   - A follow-up on the same clip still makes no model call (the `seen` contract).
3. **Lower caps, plus a daily cap.**
   - Defaults:
     - analyses: 60 an hour and 300 a day;
     - videos: their own cap, 10 an hour and 40 a day;
     - case files: 10 an hour and 40 a day;
     - chat questions: their own cap, 60 an hour and 300 a day.
   - Each cap is set by an environment variable, like today's `LIMIT_ANALYZE_PER_HOUR`.
   - README states the worst-case daily spend at the default caps.

## Measuring it

- **Explanations:** score `explanations.json` the way `eval/run_explain.py` does: words quoted word for word,
  supported quotes, and every row with sections covered. Commit the summary.
- **Video:**
  - Run on the dev clips first.
  - Then run on the reviewed test clips once, reported next to Task 004's 18 of 22.
  - Record the cost per clip.
- **Photo detection doesn't change**, so the photo test set is not run again.

## Not decided here: the photo model

The photo path stays as Task 004 built it, until the owner chooses. The evidence so far (Dec 14):

| | Test photos exactly right | Cost of reading a photo (peak) |
|---|---|---|
| DeepSeek, Task 004 | 119/175 (68%) | $0.0013 |
| DeepSeek proposal + Decisions API, Argon-era cut-offs (scored from saved answers, no new calls) | 123/175 (70%) | about $0.001 |
| Gemini Argon + Decisions, hackathon | 147/175 (84%) | Argon is no longer available |
| Gemini Hydrogen + Decisions | 22/27 on the first 27 of every 4th test photo, against Argon 23/27 and DeepSeek 17/27 | about $0.005 paid |

- **DeepSeek's misses:** most are extra reports.
  - Working smoke detectors are reported as the problem. The Decisions API scored those low (0.15–0.42), under
    cut-offs set to 0.05 for Argon.
  - Stains are reported as leaks. The Decisions API agreed with those (mostly 0.89 or higher).
- **Gemini free tier:**
  - Hydrogen allows 20 requests a day, which is too few to run the app.
  - The Decisions API allows 10,000 requests a day.
  - Content sent on the free tier is used to improve Google's products.
- **Untested:** Gemini Flash and Flash-Lite models (for example `gemini-3.8-flash-lite`) are available to this key.
  They would need a dev-photo run before any test run.
- **The test set has now been used for four photo setups.** Any further setup should be chosen on dev photos and run on
  the test set once.

## Tests

Offline, with the model stubbed:
- an explanation entry with a matching hash is used with no model call;
- a stale or missing entry falls back to the live call;
- the build script keeps only citations that pass both checks;
- a video makes one second look per reported type, and types sharing a middle frame share it;
- a frame type never reported gets no second look;
- each cap returns 429 at its hourly and its daily limit.

## Out of scope

The photo model choice, new prompts for the photo path, the number of video frames, the case-file summary (its
template fallback already exists), and the hosting decision.

## Done when

- `make lint` and `make test` pass.
- `explanations.json` and its score are committed.
- The video dev and test runs are committed, with README updated: video results, caps and worst-case spend.
- On the dev server, `/api/analyze` on one photo makes exactly two model calls (proposal and second look), and one
  video makes one call per frame plus one per reported type.
