# DeepSeek trial (Task 003)

Run 2026-12-14 at about 04:50 UTC, off-peak, on `deepseek-flash` (DeepSeek V4.1-Flash) through DeepSeek's own API.
Only public dev-split photos were sent; no tenant data. The pass rule was fixed in `docs/tasks/003-deepseek-trial.md`
before any call. Raw numbers are in `deepseek-trial.json`.

## Verdict

- **Photos: fail** with both thinking settings. DeepSeek finds the real problems as well as production does, but it
  lists extra problems alongside the right one, so far fewer photos come out exactly right.
- **Explanations: pass** with both settings, by a wide margin, and faster than the Gemini timing on record.

## Photos (55 dev photos: every fourth item of `load_dev(220)`)

Same single-call prompt (`BASELINE_PROMPT`) that the Argon baseline was scored on.

| | Exactly right | Problems found | False alarms: clean / look-alike | Failed calls | Median / slowest 10% | Cost per photo (peak) |
|---|---|---|---|---|---|---|
| **To pass** | **≥ 44** | **≥ 33/39** | **≤ 2/14, ≤ 1/7** | **≤ 1** | **< 6 s** | |
| DeepSeek, thinking off | 32 ✗ | 33/39 ✓ | 1/14 ✓, 3/7 ✗ | 0 ✓ | 1.5 s / 2.0 s ✓ | $0.00045 |
| DeepSeek, thinking low | 38 ✗ | 33/39 ✓ | 2/14 ✓, 1/7 ✓ | 0 ✓ | 6.0 s / 13.9 s ✗ | $0.0018 |
| Gemini Argon, one call (cached) | 45 | 36/39 | 1/14, 1/7 | 0 | 6.8 s / 9.4 s | |
| Production: Argon + Decisions API (cached) | 44 | 33/39 | 1/14, 0/7 | 0 | 6.0 s / 10.1 s | |

What went wrong, by kind of mistake (photos not exactly right):

| | Wrong | Right type plus extra types | False alarm | Wrong type | Missed one | Extra types reported |
|---|---|---|---|---|---|---|
| DeepSeek, thinking off | 23 | 13 | 4 | 3 | 3 | wall-ceiling-damage 12, leak 4, mold 3, peeling-paint 3, heat 2, pests 1 |
| DeepSeek, thinking low | 17 | 8 | 3 | 4 | 2 | wall-ceiling-damage 10, mold 4, peeling-paint 4, leak 3, pests 1, smoke 1 |
| Gemini Argon, one call | 10 | 5 | 2 | 2 | 1 | wall-ceiling-damage 5, peeling-paint 3, mold 2, leak 1, pests 1 |

Thinking off found none of the 3 smoke detectors. Thinking low found 1. Mould (3 photos) and heat (1) are too few to
judge by type. The dev labels are unreviewed drafts.

## Explanations (69 decision-matrix rules, the app's own explain step and quote check)

| | Failed | Quotes word for word | Rules with a verified quote | Median / slowest 10% | Cost per explanation (peak) |
|---|---|---|---|---|---|
| **To pass** | | **≥ 90%** | **≥ 62/69** | **< 12 s** | |
| DeepSeek, thinking off | 0 | 194/196 (99%) ✓ | 69/69 ✓ | 2.4 s / 3.0 s ✓ | $0.0019 |
| DeepSeek, thinking low | 0 | 201/201 (100%) ✓ | 69/69 ✓ | 4.8 s / 8.3 s ✓ | $0.0028 |

For reference, the one recorded Argon explanation took 10.6 s (`docs/GEMINI.md`, Nov 21, on an unreliable network).
`deepseek-explain-sample.md` has 10 explanations (thinking off) to read. Two flaws seen there: EO-013 says "you
have been given a Class A notice" when no notice exists yet, and its tenant-responsibilities field is empty.

## Cost of this trial

About $0.44 at peak prices for 110 photo calls and 138 explanations; it ran off-peak, at half that.
