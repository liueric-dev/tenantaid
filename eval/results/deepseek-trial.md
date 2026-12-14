# DeepSeek trial (Task 003)

Run 2026-12-14 at about 04:50 UTC, off-peak, on `deepseek-flash` (DeepSeek V4.1-Flash) through DeepSeek's own API.
Only public dev-split photos were sent; no tenant data. The pass rule was fixed in `docs/tasks/003-deepseek-trial.md`
before any call. Raw numbers are in `deepseek-trial.json`.

## Verdict

- **Photos: fail** with both thinking settings. DeepSeek finds the real problems as well as production does, but it
  lists extra problems alongside the right one, so far fewer photos come out exactly right.
- **Explanations: pass** with both settings, by a wide margin, and faster than the Gemini timing on record.
- **Follow-up, production's proposing prompt: still fails on photos.** Thinking low comes closest: 40 of 55 exactly
  right (44 needed), the most problems found of any run (34/39), 2.0 s, $0.0006 a photo.
- **Follow-up 2, plus a yes/no check for wall-ceiling-damage and peeling-paint, on a fresh 55 photos: still fails.**
  39 of 55 exactly right (42 needed), 34 needed found and 33 got. Across both 55-photo sets, DeepSeek's best setup is 7
  photos of 110 behind production (79 against 86), a gap that held on both halves.
- **Follow-up 3, thinking high, on a third 55 photos: fails by more.** 37 of 55 exactly right (43 needed), 36/41 found
  (38 needed). Across the three 55-photo sets, DeepSeek's runs are 116 of 165 against production's 129.

## Decision (2026-12-14)

DeepSeek failed the photo pass rule in every setup tried. The owner chose DeepSeek for every job anyway, accepting the
loss on photos: about 3 to 6 fewer photos exactly right per 55, almost all from extra problems reported rather than
real problems missed, in exchange for a much cheaper and faster analysis. The setup carried forward is production's
proposing prompt with thinking low, plus the yes/no check for wall-ceiling-damage and peeling-paint (Task 004). It is
measured once on the frozen test set before release.

## All three photo sets together (165 dev photos)

The Task 004 setup (production's proposing prompt, thinking low, plus the yes/no check) was also run on the first and
third sets, so it is measured on all 165 photos. One call means the proposals alone, scored from the same runs.

| | Exactly right | Problems found | Reports right | False alarms: clean / look-alike | Median |
|---|---|---|---|---|---|
| DeepSeek, one call | 112 (68%) | 98/120 | 98/143 | 5/42, 7/18 | 2.4 s |
| DeepSeek, proposal + check (Task 004) | 115 (70%) | 98/120 | 98/140 | 5/42, 5/18 | 2.9 s |
| Gemini production: Argon + Decisions API | 129 (78%) | 105/120 | 105/139 | 3/42, 1/18 | about 6 s |
| Gemini Hydrogen + Decisions API | 128 (78%) | 104/120 | 104/135 | 2/42, 2/18 | about 3 s |
| Gemini Argon, one call | 129 (78%) | 111/120 | 111/152 | 3/42, 4/18 | about 6 s |

The check call was needed on 44 of 165 photos. Over 165 photos DeepSeek also misses more real problems than Gemini
(98 found against 104 to 111), which the single 55-photo sets did not show.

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

## Follow-up: production's proposing prompt (p1), no confirming step

Added after the first run failed, and recorded in the spec before it ran. Same 55 photos, same pass rule.

| | Exactly right | Problems found | False alarms: clean / look-alike | Failed calls | Median / slowest 10% | Cost per photo (peak) |
|---|---|---|---|---|---|---|
| **To pass** | **≥ 44** | **≥ 33/39** | **≤ 2/14, ≤ 1/7** | **≤ 1** | **< 6 s** | |
| DeepSeek, thinking off | 34 ✗ | 32/39 ✗ | 2/14 ✓, 5/7 ✗ | 0 ✓ | 1.3 s / 1.8 s ✓ | $0.00028 |
| DeepSeek, thinking low | 40 ✗ | 34/39 ✓ | 2/14 ✓, 1/7 ✓ | 0 ✓ | 2.0 s / 5.1 s ✓ | $0.00063 |
| Gemini Argon or Hydrogen, same prompt, no confirming step (cached) | 43 | 34/39 | 1/14, 0/7 | 0 | | |

Thinking low misses only on exactly right. Its remaining extras are mostly wall-ceiling-damage (7 false reports)
and peeling-paint (4). Production's Decisions API step filters exactly these two types (cut-offs 0.85 and 0.65).

## Follow-up 2: plus a yes/no check, on a fresh 55 photos

Recorded in the spec before running. Every fourth item of `load_dev(220)` starting at the second: 35 with a problem,
13 with none, 7 look-alikes. Thinking low for both calls.

| | Exactly right | Problems found | False alarms: clean / look-alike | Failed calls | Median / slowest 10% | Cost per photo (peak) |
|---|---|---|---|---|---|---|
| **To pass** | **≥ 42** | **≥ 34/40** | **≤ 2/13, ≤ 1/7** | **≤ 1** | **< 6 s** | |
| DeepSeek, propose + check | 39 ✗ | 33/40 ✗ | 2/13 ✓, 1/7 ✓ | 0 ✓ | 3.2 s / 5.6 s ✓ | $0.00094 |
| DeepSeek, proposals alone (same calls) | 37 | 33/40 | 2/13, 2/7 | | | |
| Production: Argon + Decisions API (cached) | 42 | 34/40 | 1/13, 0/7 | 0 | 6.0 s | |
| Hydrogen + Decisions API (cached) | 40 | 35/40 | 1/13, 1/7 | 0 | 3.3 s | |
| Gemini Argon, one call (cached) | 41 | 35/40 | 1/13, 2/7 | 0 | 5.8 s | |

The check confirmed most of the peeling-paint proposals it was asked about: 6 false peeling-paint reports remain.
Mould found 1 of 3.

## Follow-up 3: thinking high, on a third 55 photos

Recorded in the spec before running. Every fourth item of `load_dev(220)` starting at the third: 36 with a problem, 15
with none, 4 look-alikes. Production's proposing prompt, no check, no confirming step.

| | Exactly right | Problems found | False alarms: clean / look-alike | Failed calls | Median / slowest 10% | Cost per photo (peak) |
|---|---|---|---|---|---|---|
| **To pass** | **≥ 43** | **≥ 38/41** | **≤ 1/15, ≤ 2/4** | **≤ 1** | **< 6 s** | |
| DeepSeek, thinking high | 37 ✗ | 36/41 ✗ | 2/15 ✗, 1/4 ✓ | 0 ✓ | 2.9 s / 7.2 s ✓ | $0.0010 |
| Production: Argon + Decisions API (cached) | 43 | 38/41 | 1/15, 1/4 | 0 | 5.9 s | |
| Hydrogen + Decisions API (cached) | 44 | 36/41 | 0/15, 1/4 | 0 | 2.8 s | |
| Argon proposals alone, no confirming step (cached) | 39 | 39/41 | 2/15, 1/4 | | | |

Peeling paint was reported falsely 9 times. High used about 480 thinking tokens a photo, against about 290 on low.

## Also checked, at no cost: DeepSeek proposes, the Decisions API confirms

The Decisions API's probabilities for every dev photo are cached, so DeepSeek's proposals were also scored with
production's confirming step and cut-offs, without new calls: 41 of 55 on the first set (production 44) and 39 of 55
on the second (production 42). Gemini's confirming step doesn't close the gap either.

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
