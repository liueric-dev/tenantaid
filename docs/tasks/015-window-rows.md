# Task 015: Window reports without a photo land on the wrong row

## Why

Found while checking frontend build step 2 (Dec 16). This is the same kind of fault as Task 014. One problem type,
`window`, covers three different problems:

- missing or broken window guards (EO-050 to 055);
- broken glass, a broken sash, or a window that won't close or lock (EO-056);
- bars or gates on a window (EO-057 and 058).

Only the guard rows have conditions. EO-056, 057 and 058 have none (`when: [[]]`), so they are matched on every
window report. With a photo, `pick_by_scenario` breaks the tie between them by asking the model which scenario the
photo shows. Without a photo (a typed report or a picked problem, build step 2) nothing separates them, and the guard
questions are asked of every window report.

Today's results: `decide()` on `multiple_dwelling`, in the tenant's apartment, with the answers given.

| What the tenant gave | Row today | Right row | Right? |
|---|---|---|---|
| Nothing yet | asks child, fire escape, written request | | Asks guard questions of every window report |
| Broken glass, no child, no request, not a fire-escape window | EO-056 (tie with 057, 058; first by id) | EO-056 | Right only by id order |
| Broken glass, child at home | **EO-050**: guard violation | EO-056 | **No** |
| Bars on a fire-escape window, no child | **EO-053**: "not a violation" | EO-058: class B violation | **No: tells the tenant it isn't a violation** |
| Bars, not a fire-escape window | asks child and written request | EO-057 | Asks the wrong questions |
| Guard missing, child at home | EO-050 | EO-050 | Yes |
| Guard missing, fire-escape window | EO-053 | EO-053 | Yes |
| Guard missing, no child, no written request | **EO-056**: broken glass | none exists (see B) | **No** |

The bars case is the serious one. A tenant with bars on a fire-escape window is told there is no violation, while
EO-058 says it is a class B violation (its legal basis column: HMC 27-2005, 27-2007 and Fire Code 1027.7.2).

## What to build (recommended: A, B, C and D)

The proposal was measured on a throwaway copy of `var/tenant.db`, with the change applied in a script (Dec 16).

**A. Say which window problem it is, as a fact the rows test.** A data change in `app/rule_conditions.json`.

- New fact `window_problem`, an enum of `guard`, `glass_or_lock` and `bars`. Question: "What's wrong with the window?"
  Source `photo`, as with `window_fire_escape_access`: read from a photo when it shows (C), asked otherwise.
- Conditions:

| Row | Today | Proposed |
|---|---|---|
| EO-050 | child ≤ 10, not a fire-escape window | + `window_problem = guard` |
| EO-051 | child ≤ 10 in the building (common area) | + `window_problem = guard` |
| EO-052 | written request, no child | + `window_problem = guard` |
| EO-053 | fire-escape window | + `window_problem = guard` |
| EO-054, EO-055 | child ≤ 10 (condo; one- or two-family) | + `window_problem = guard` |
| EO-056 | none | `window_problem = glass_or_lock` |
| EO-057 | none | `window_problem = bars`, not a fire-escape window |
| EO-058 | none | `window_problem = bars`, fire-escape window |

The split between EO-057 and EO-058 uses the existing fact `window_fire_escape_access`. Their scenarios already
differ on it ("not a fire escape window" / "a fire escape window").

**B. A row for a missing guard that the landlord doesn't have to install.** Health Code § 131.15 requires guards in
two cases: where a child of 10 or under lives, in subdivision (a)(1) ("on the windows of each apartment in which a
child or children ten (10) years of age and under reside"), and on a tenant's written request, in subdivision (c)
("regardless of whether such is required by subdivision (a), except that this section shall not apply to windows
giving access to fire escapes"). With neither, there is no duty. No row says so today, so with A alone that report
matches nothing.

- New row **EO-096**: window, multiple dwelling, dwelling unit, "window guard missing, no child 10 or under, no
  written request". Violation "no (not required)". Conditions: `window_problem = guard`, `child_10_or_under = false`,
  `written_request = false`. Sources: Health Code § 131.15(a)(1) and (c).
- Its written explanation is written by hand from those quotes, as for EO-093 to 095, and says what the tenant
  can do: ask in writing, after which the landlord must install guards (except on a fire-escape window).
- This appends a row to `data/problem-map/expected-outcomes.csv`, which is frozen except for Task 014's rows. **It
  needs your approval.**

**C. Read the window problem from a photo.** The second look (`second_look`, one call already made for every photo
with a proposal) already reads `f_fire_escape` for windows. Add `f_window_problem` with options guard missing or
broken / glass, frame or lock / bars or gate / can't tell, mapped to `window_problem`; "can't tell" leaves it to the
question. No new call. Without C, every window photo gets one more question.

**D. Read it from the description.** Add `window_problem` to `NOTE_FACTS`, as `hhw_problem` was on Dec 16, so
"there are bars on my fire escape window" isn't asked which problem it is. The demo server's stand-in reads it by
keyword.

Measured with A and B (C and D only fill the fact earlier):

| What the tenant gave | Row |
|---|---|
| Nothing yet | asks `window_problem`, then fire escape and child |
| Broken glass (first answer only) | EO-056, no more questions |
| Broken glass, child at home | EO-056 |
| Bars on a fire-escape window | EO-058 |
| Bars, not a fire-escape window | EO-057 |
| Bars (first answer only) | asks fire escape only |
| Guard missing, child at home | EO-050 |
| Guard missing, fire-escape window | EO-053 |
| Guard missing, no child, no written request | EO-096 |

## Frontend (with this task)

- `copy.ts`: wording for `window_problem` ("A window guard is missing or broken", "Glass, frame or lock is broken",
  "Bars or a gate on the window") and its rule-line label.
- The card already folds the heat and hot water confirmation into the choice (Dec 16). Do the same for
  `confirm_window` and `window_problem`, with "Neither".
- Show the child and written-request questions only after "guard", and the fire-escape question only after "guard"
  or "bars". `shownFacts` takes one value per fact today; it needs a list.

## Cost: the written explanations

Conditions are part of each entry's stamp, so EO-050 to 058 go stale. Their text doesn't depend on the conditions;
check that it still fits, then restamp. EO-096 is new and written by hand. No model call.

## Out of scope

- The same no-duty gap for a condo (EO-054) or a one- or two-family house (EO-055) with no child. Only the multiple
  dwelling case is common enough to add now; list it here.
- `pick_by_scenario` stays for photos. With conditions on every window row it should rarely be reached.
- The photo read in C can only be partly measured: the review set has 10 window photos, all broken glass, none of
  guards or bars. A run over those 10 (DeepSeek, a few cents) would show whether broken glass is read as
  `glass_or_lock`. Guards and bars stay unmeasured.

## Tests

- `decide()`, for every row in the measured table above.
- The no-photo path: a picked window problem with `window_problem = bars` and a fire-escape window is EO-058, a
  class B violation.
- EO-096 is "not a violation" and its explanation quotes § 131.15(c).
- The second look maps each `f_window_problem` option, and "can't tell" leaves the question.
- The description reader's schema includes `window_problem`.
- Every committed explanation is current and its quotes word for word (the existing test).
- Frontend: the window confirmation folds into the choice; child and fire escape show only for the right choice.

## Questions for the owner

1. Add row EO-096 to the CSV (B)?
2. Read the window problem from photos (C), or ask it every time?
3. Run the photo read over the 10 broken-glass photos before merging?

## Done when

- The measured table above holds in tests, on the no-photo path.
- `make test` and the frontend checks pass; `docs/api.md` describes the new question.
- A typed report of bars on a fire-escape window reaches EO-058 on the demo server.

## Owner's answers (Dec 16)

1. EO-096: approved.
2. Read the window problem from photos: yes, the **safe read** (decided Dec 16): take only `glass_or_lock` from
   the photo, and ask when it reads guard or bars.
3. Test the photo reading on the 10 broken-glass photos in the review set: yes.

The ways a photo could set `window_problem` that were weighed:

- **Read it and use it (C as written).** No extra tap. But a window guard and window bars look alike, and a guard
  read as bars (or the reverse) on a fire-escape window flips the outcome between EO-053 "not a violation" and
  EO-058 "class B". That is the same wrong answer this task fixes, made by the model instead.
- **Use only the safe read.** Take `glass_or_lock` from the photo; when it reads guard or bars, ask. Broken glass,
  which the review set suggests is the common photo, gets no extra question, and the look-alike pair is always
  the tenant's call.
- **Pre-select, the tenant confirms.** The photo's read is shown already picked on the card and sent only when the
  tenant submits. One tap, never silent. Needs the API to return it as a suggestion rather than a settled fact.
- **Always ask.** One more tap on every window photo, no model risk.

Chosen: the safe read. If the 10-photo run shows the model mislabels broken glass, bring it back to the owner
(always ask, or pre-select).

## Built (Dec 16)

Built as above (A, B, C with the safe read, D), with two additions the owner approved while planning:

- **The fire-escape exception on EO-052 and EO-096.** Health Code § 131.15(c) and HMC 27-2043.1(d) say the
  written-request duty does not apply to a window giving access to a fire escape. EO-052 had no such condition,
  so a guard, a written request and a fire-escape window gave EO-052 (class C) instead of EO-053. EO-096 would
  have beaten EO-053 the same way and told the tenant to ask in writing. Both rows now also need
  `window_fire_escape_access = false`.
- **Bars in the wording.** `DEFINITIONS["window"]` (what the model proposes from) and `CONFIRM_QUESTIONS["window"]`
  named only broken windows, locks and guards, so a typed report of bars might not be proposed as a window problem,
  and its confirmation left bars out. Both now name bars or a gate. On the card, a confirmation whose problem the
  description already named is worded for it ("Are there bars or a gate on the window?").

`decide()` as built, multiple dwelling, in the apartment (`tests/test_pipeline.py`):

| What the tenant gave | Row |
|---|---|
| Nothing yet | asks `window_problem`, fire escape, child |
| Glass, frame or lock (with or without a child) | EO-056 |
| Bars, fire-escape window | EO-058, class B |
| Bars, not a fire-escape window | EO-057 |
| Bars (first answer only) | asks fire escape only |
| Guard, child, not a fire-escape window | EO-050 |
| Guard, fire-escape window (anything else) | EO-053 |
| Guard, no child, no written request, not a fire-escape window | EO-096 |
| Guard, no child, no written request | asks fire escape |
| Guard, written request, no child, not a fire-escape window | EO-052 |

The photo read (`eval/run_window_read.py`, `eval/results/window-read.json`): DeepSeek read 9 of the 10 broken-glass
photos as `glass_or_lock` and none as a guard or bars. The tenth, med-0672 (glass on the floor, the window not in the
frame, no problem proposed), read `cannot_tell`, which leaves the question to the tenant. 21 calls, $0.0173 at peak.
The owner kept the safe read.

Explanations: EO-050 to 058 restamped with their text kept (none depends on the window problem); EO-096 written by hand
from § 131.15, quoting (a)(1) and (c), both checked word for word by `pipeline.check_citations`.

Still out of scope: the no-duty gap for a condo (EO-054) or a one- or two-family house (EO-055) with no child.
