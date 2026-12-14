# Task 004: Move every model call to DeepSeek

## Why

Task 003 measured DeepSeek (`deepseek-flash`). It passed the explanation test easily: 99% of quotes word for word,
2.4 s, $0.002 each. It failed the photo test in every setup, about 3 to 6 photos per 55 behind production, mostly from
reporting extra problems. The owner chose DeepSeek for every job anyway (`eval/results/deepseek-trial.md`, Decision).
This task removes Gemini, including the Decisions API and the google-genai dependency. It supersedes Task 002.

## The setup carried forward

| Job | Today | After |
|---|---|---|
| Propose what the photo shows | Argon, p1 prompt | DeepSeek, p1 prompt unchanged, thinking low |
| Confirm proposals | Decisions API, per-type cut-offs | One DeepSeek yes/no call, made only when wall-ceiling-damage or peeling-paint is proposed. Other types are kept as proposed (the Task 003 follow-up 2 setup) |
| Photo facts (mould size, tile only, pest, device, wall severity, cascading water, fire escape) | Decisions API | Asked in that same second call, for the proposed types only, with the same options as today, including `none` and `cannot_tell` |
| Photo quality (4 questions) | Decisions API | Asked in that same second call |
| Tie between matrix rows | Decisions API choice | One DeepSeek call with the photo; the answer must be one of the tied row ids |
| Quote supports its statement | Decisions API | One DeepSeek text call, thinking off: yes or no per citation |
| Explain, chat answers, facts from the note, case-file summary | Argon | DeepSeek, thinking off |

So a photo with nothing proposed costs one call. A photo with a problem costs two: the proposal, then one call for the
check, the facts and the quality. The proposing prompt stays exactly as measured.

## What to build

1. **`app/llm.py`:** the DeepSeek client, moved from `eval/deepseek.py`.
   - It takes image bytes directly, not google-genai Parts.
   - It keeps the JSON mode, the schema check, the retries on blank or off-schema replies, the token record and the
     cost helpers.
   - One function, `generate_json(parts, schema, thinking)`, replaces `pipeline._generate_json`.
   - `eval/deepseek.py` is removed and the eval imports `app.llm`.
2. **`app/pipeline.py`:** implement the table above.
   - Remove `client()`, `detect`, `detected_types`, `_detect_questions`, the Decisions API version of `photo_quality`
     and `check_support`, and every google-genai import.
   - Keep `look()`'s caching contract: a follow-up on the same picture never asks the model again.
3. **`app/config.py` and settings:**
   - One model id (`deepseek-flash`), `PHOTO_THINKING = "low"` and `TEXT_THINKING = "off"`.
   - Delete the Gemini model ids, `DECISIONS_API_VERSION`, `DECISIONS_TIMEOUT_S` and the thinking levels.
   - `REQUIRED_KEYS` becomes `DEEPSEEK_API_KEY` and `NYC_OPENDATA_APP_TOKEN`.
   - Update `.env.example`, the Dockerfile comment and README setup.
   - Remove `google-genai` from `pyproject.toml` and `uv.lock`.
4. **`app/thresholds.json`:** remove `detect`, `confirm`, `_tuned`, `fact`, `quality`, `support` and `confidence`, which
   no longer have probabilities to cut. Keep `max_questions` and `video`. Remove `eval/tune.py`, which only tuned those
   cut-offs.
5. **Response shape.** The same keys stay, so the frontend keeps working.
   - `probabilities` becomes `{}`.
   - A finding's `probability` and `confidence` become `null`.
   - `unclear` lists types proposed but not confirmed by the check, with `probability: null`.
   - `photo_quality.scores` values and `citations[].support` become `true`/`false`.
   - `docs/api.md` and `docs/sample-response.json` say so.
6. **`scripts/smoke.py`:** one DeepSeek photo call and one text call.
7. **Docs:** README's model table and headline numbers. Mark `docs/GEMINI.md` as the hackathon record, no longer what
   runs. Update the model rows of `docs/plan.md`.

## Measuring it

- `eval/run.py`'s `system_predict` runs the new photo path.
- The frozen test set is run **once** for the new system: `--set test` for photos and `eval/run_video.py --set test`.
  The Gemini results stay in `eval/results/` for comparison.
- README's headline states the new numbers next to the old ones, including the loss.
- No tuning on the test set.

## Data

Production prompts carry the tenant's photo, building, findings, questions and note. **Open: who serves
`deepseek-flash` in production** (DeepSeek's own API, run from China, or a US host). Implement against DeepSeek's API
with the base URL in config, so changing host is one setting. Don't deploy until the owner has decided.

## Tests

Offline, with the client stubbed:
- the request shape for photo and text calls;
- the second call is made only when a type is proposed, and the check only for the two types;
- facts and quality map into today's fields;
- a check that says no puts the type in `unclear`;
- support false drops a citation;
- the tie-break answer must be one of the tied ids;
- a follow-up reuses the cached look.

Existing pipeline and API tests are updated for the new fields.

## Out of scope

New prompts, other providers, re-tuning the video settings, and the hosting decision itself.

## Done when

`make lint` and `make test` pass. `uv.lock` has no google-genai. The frozen test runs are committed, with README
updated. On the dev server, `/api/analyze` works on one photo and one video, `/api/ask` on one question, and
`/api/case-file` on one building, all with real DeepSeek calls.
