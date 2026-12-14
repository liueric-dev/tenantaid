# Task 003: Test DeepSeek on the dev photos and the law explanations

## Why

DeepSeek's `deepseek-flash` (V4.1-Flash) reads images. Per its docs (checked 2026-12-13) it costs $0.30 per 1M input tokens
and $1.20 per 1M output at peak hours, half that off-peak, with each image capped at 1,024 tokens. That would make one
analysis cost a fraction of a cent. If it is as accurate as the Gemini setup it replaces, it is the production model.
This task only measures; it changes nothing in the app.

## The reference

A quarter of the 220 dev photos: every fourth item of `load_dev(220)`, which is the set the Gemini runs in
`var/eval/dev/` were scored on. 55 photos: 34 with a problem, 14 with none, 7 look-alikes. Gemini on those 55:

| | Exactly right | Problems found | False alarms: clean / look-alike | Median / slowest 10% |
|---|---|---|---|---|
| One Argon call (baseline) | 45 | 36/39 | 1/14, 1/7 | 6.8 s / 9.4 s |
| Argon proposes, Decisions API confirms (production) | 44 | 33/39 | 1/14, 0/7 | 6.0 s / 10.1 s |
| Hydrogen proposes, Decisions API confirms | 44 | 33/39 | 1/14, 0/7 | 2.7 s / 4.2 s |

This is a screen, not a verdict: one photo is about 2 points, and mould (3 photos) and heat (1) are too thin to judge
by type. A model that passes is confirmed by one run on the frozen test set before it goes to production.

## What to build (eval only; no file under `app/` changes)

1. **`eval/deepseek.py`: a stand-in for `pipeline._generate_json`.** Same arguments. It sends to
   `https://api.deepseek.com/chat/completions` with `httpx`, which is already a dependency.
   - A photo part becomes a base64 `image_url` block, and text becomes a text block.
   - It sets `response_format: {"type": "json_object"}` and adds the JSON schema and the word "json" to the prompt, as
     DeepSeek's docs require.
   - Thinking is set by an option: `{"thinking": {"type": "disabled"}}`, or `reasoning_effort: "low"`.
   - DeepSeek doesn't enforce a schema, so every reply is checked in code: required keys, types and enum values. A blank
     or malformed reply is retried twice and then counted as a failed call, never fixed up.
   - It records input, output and reasoning tokens and the seconds for each call.
   - The key comes from `DEEPSEEK_API_KEY` in `.env`.
2. **Photo test:** add `--provider deepseek --thinking off|low` to `eval/run.py`, for the dev set only, with
   `--every 4` to score every fourth item of the 220.
   - It runs the existing single-call baseline (`BASELINE_PROMPT`, `BASELINE_SCHEMA`) with `pipeline._generate_json`
     replaced, so the prompt is the one Argon was scored on.
   - Results are cached under `var/eval/dev/baseline-deepseek-flash-<thinking>/`.
   - The report adds failed calls, median and slowest-10% seconds, and average tokens and cost per photo at peak and
     off-peak prices.
3. **Explanation test:** `eval/run_explain.py --provider deepseek --thinking off|low`.
   - It runs `pipeline.explain` once for each of the 69 decision-matrix rules for the eight core problem types that
     have law sections, using the problem's definition as the description.
   - Each result is scored with `pipeline.check_citations`, the same check the app uses: quotes kept and dropped, and
     rules with at least one quote found word for word.
   - It records seconds and tokens per call.
   - It writes `var/eval/explain/<model>/` and a side-by-side file of 10 explanations for a person to read.
   - Gemini has no cached explanations and the Gemini key is rejected, so this test is judged against the fixed
     thresholds below instead of a Gemini run.

## Pass rule (fixed before running)

DeepSeek passes if one thinking setting meets all of these:
- **Photos (55):** no worse than production today on correctness: at least 44 exactly right and at least 33 of 39
  problems found. False alarms within one of the best Gemini result: no more than 2 of 14 clean photos and 1 of 7
  look-alikes. No more than 1 failed call, and a median under 6 s.
- **Explanations:** at least 90% of quotes found word for word, at least 62 of 69 rules with a verified quote, and a
  median under 12 s.

Where both settings pass, choose the cheaper one. Also report the per-type numbers, noting which types have too few photos to judge.

## Follow-up: production's proposing prompt (added 2026-12-14, before running it)

The single-call run failed on photos because DeepSeek listed extra types next to the right one. Production's
proposing prompt (`pipeline.propose`, version p1: "list only the problems that are clearly visible; most photos show
one or none") was written against exactly that. It is run on the same 55 photos with both thinking settings
(`--prompt propose`), with no confirming step, and judged by the same photo pass rule above. Gemini with this prompt
and no confirming step scores 43/55 exactly right, 34/39 found, and 1/14 and 0/7 false alarms (cached).

## Follow-up 2: a yes/no check for the two over-reported types (added 2026-12-14, before running it)

With production's prompt and thinking low, DeepSeek's remaining extras were mostly wall-ceiling-damage and
peeling-paint, the two types production's Decisions API step filters hardest. So: propose with p1 (thinking low),
then, if either type was proposed, one more DeepSeek call (thinking low) asks whether the photo clearly shows each
one, and a type is kept only on a yes. The other six types are kept as proposed.

Scored on a **fresh 55 dev photos** (every fourth item of `load_dev(220)` starting at the second, `--start 1`), so the
check isn't judged on the photos that suggested it. Gemini on those 55 (cached): production 42 exactly right, 34/40
found, false alarms 1/13 and 0/7; the one-call baseline 41, 35/40, 1/13 and 2/7. **Pass:** at least 42 exactly right, at
least 34 of 40 found, no more than 2 of 13 clean and 1 of 7 look-alike false alarms, no more than 1 failed call, median
under 6 s. The proposals alone are scored from the same calls, to show what the check adds.

## Follow-up 3: thinking on high (added 2026-12-14, before running it)

Thinking low clearly beat off in both earlier runs; high is DeepSeek's default and untested. Production's proposing
prompt (p1), thinking high, no check, no confirming step (`--prompt propose --thinking high`), on a third set of 55
dev photos not used for any choice so far (`--start 2`). Gemini on those 55 (cached): production 43 exactly right,
38/41 found, false alarms 1/15 and 1/4; Hydrogen with the Decisions API 44, 36/41, 0/15 and 1/4. **Pass:** at least 43
exactly right, at least 38 of 41 found, no more than 1 of 15 clean and 2 of 4 look-alike false alarms, no more than 1
failed call, median under 6 s.

## Data

The dev photos are public, licensed images (`load_dev` already excludes copyrighted and `fallback/` items) that were
sent to Gemini before. No tenant data is sent. DeepSeek's API is run from China. Whether production traffic may go
there, or must go through a US host of the open weights, is a separate decision made after this test.

## Out of scope

Changing the app's model; that is the next task if DeepSeek passes. Also out of scope: the frozen test set (run once,
after the choice), and `/api/ask`, which uses the same prompt pattern as explain and is covered by it.

## Done when

`make lint` and `make test` pass, with offline tests for the stand-in: building the request, checking replies against
the schema, retrying on a blank reply, and the token record. Both tests have run on 55 photos and 69 rules, and the results table and pass/fail
verdict are written to `eval/results/deepseek-trial.md` and committed.
