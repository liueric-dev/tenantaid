# Task 002: Decide whether to keep the Decisions API, using the dev photos

**Superseded by Task 004** (2026-12-14): the app moves to DeepSeek for every job, so the Decisions API goes away with the rest of Gemini. Part A's replacements are carried into Task 004.

## Why

The Decisions API (`gemini-decision-1`) is v1beta only, its price and latency weren't published as of the
2026-11-19/20 notes, and it is the one part of the pipeline no other provider offers. It is used in five places,
and only one of them depends on tuned probabilities:

| Use | Function | How its output is used today |
|---|---|---|
| Confirm a proposed problem | `detect`, `confirmed_types` | Per-type cut-offs tuned on 220 dev photos. Only peeling-paint (0.65), wall-ceiling-damage (0.85) and window (0.35) actually filter; the other five are at 0.05 |
| Photo facts (mould size, mould on tile only, pest, device, wall severity, cascading water, fire escape) | `detect`, `photo_facts` | Kept if confidence ≥ `fact` (0.5, untuned) |
| Photo quality | `photo_quality` | Cut-off `quality` (0.5, untuned) |
| Quote supports its statement | `check_support` | Cut-off `support` (0.5, untuned) |
| Choose between tied matrix rows | `pick_by_scenario` | Takes the top choice |

On the frozen test set, the system (propose, then confirm) got 147 of 175 photos exactly right. A single Argon
call got 145. The system had fewer false reports (precision 85/112 vs 91/132) but missed more problems (recall
85/98 vs 91/98).

## Part A: Replace the four untuned uses with structured output

- **Facts and quality:** add the photo facts and the four quality questions as fields in `propose`'s JSON schema.
  Use the same options as the current `choice` questions, including `none` and `cannot_tell`. `photo_facts` and
  `quality_report` keep their outputs, so the response shape of `/api/analyze` doesn't change. A fact the photo
  doesn't settle is left out, as today.
- **Quote support:** `check_support` becomes one structured call returning a yes or no per citation. A failure
  keeps the current "say so instead of dropping quotes" behaviour (`support: null`).
- **Tie-break:** `pick_by_scenario` becomes one structured call whose answer must be one of the tied row ids. Give
  it a timeout and retry like the other calls.
- **Field names:** where today's values are probabilities (`photo_quality.scores`, `citations[].support`, a fact's
  `confidence`), report `1.0` or `0.0` and say so in `docs/api.md`. Alternatively, drop the number and keep the
  verdict; list that as a proposal in the plan rather than deciding it here.
- **Bump `PROPOSE_VERSION`**, since the prompt and schema change.

## Part B: Compare confirm variants on dev photos only

Add a `--confirm` option to `eval/run.py` for the dev set:
- `decisions`: today's behaviour.
- `verify`: a second structured yes/no call ("does this photo show X?") for each proposed type.
- `none`: report every proposed type.

All variants use the Part A proposer. Cache each variant's results separately under `var/eval/dev/`.

Re-tune the `decisions` variant with `eval/tune.py`, because its proposer changed. Report each variant's
cross-validated exact match, recall, precision and look-alike false alarms. Also report the mould-size bin
agreement from Part A's facts against the old Decisions API facts.

**Decision rule, fixed now:**
- Keep the Decisions API for confirm only if its cross-validated exact match beats the best other variant by
  more than 3 photos of 220, and recall doesn't drop by more than 3 problems.
- Otherwise use `verify` or `none`, whichever has the higher exact match. If they tie, use `none`.

## Part C: Apply the decision and run the test set once

1. Apply the winning variant.
2. If the Decisions API is dropped:
   - Delete `detect`, `detected_types`, `_detect_questions`, `MODEL_DECIDE` and `DECISIONS_API_VERSION`.
   - Remove the Decisions calls from `scripts/smoke.py`.
   - Remove `detect` and `confirm` from `thresholds.json` (or keep `confirm` only for `verify`).
3. Run `eval/run.py --set test` once for the new system. Reuse the cached baseline results.
4. Run `eval/run_video.py --set test` once.
5. Regenerate `eval/results/`, update the README's headline numbers and fix the stale model names in
   `pipeline.py`'s docstrings.

## Out of scope

Changing the generating model or provider; that follows once nothing depends on Gemini-only APIs. Also out of
scope: the explain and ask prompts, and the frozen files under `data/media/review/`.

## Done when

`make lint` and `make test` pass. The dev comparison table and the decision are in the commit message. The test
set has been run exactly once for the new system and the results are committed. `/api/analyze` has been checked
against the dev server with one photo and one video.
