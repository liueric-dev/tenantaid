# Task 014: Heat and hot water reports land on the wrong row

## Why

Found while planning frontend build step 2 (Dec 15). Hot water and heat are one problem type
(`heat-hot-water`), and one of its rows, **EO-063 "no heating system or no heat at all"**, has no conditions. Its
`facts` column in `data/problem-map/expected-outcomes.csv` is empty, and `app/rule_conditions.json` has no entry for
it, so it is built with `when: [[]]`. A row with no conditions is always `matched`. That breaks `decide()` in two
ways:

1. **It wins whenever the remaining rows share its signature.** When every row still in play is "violation, class
   C, no grace period", `decide()` returns `(matched or possible)[0]`, so the catch-all comes first.
2. **It keeps hot-water questions alive for a heat report.** Even after the heat rows are ruled out, EO-063 stays
   matched and the hot-water rows stay possible, so the tenant is asked about tap water.

Today's results (`decide()` on `multiple_dwelling`, 7:30 p.m. in heat season, 38°F outside):

| What the tenant gave | Row today | Scenario shown | Right? |
|---|---|---|---|
| Nothing yet | asks water temp, anti-scald, indoor temp | | Asks about both problems |
| Hot water 104°F, anti-scald skipped | **EO-063** | no heating system or no heat at all | No: should be EO-064 |
| Hot water 104°F, no valve | EO-064 | tap water below 120 F | Yes |
| Hot water 104°F, has a valve | **EO-063** | no heating system or no heat at all | No: no row fits (see Gap) |
| Hot water 115°F, has a valve | EO-065 | anti-scald valve at 110–119 F | Yes |
| Hot water 135°F | EO-068 | scalding | Yes |
| Apartment 60°F | EO-059 | daytime, cold outside, below 68 F | Yes |
| Apartment 70°F | asks water temp and anti-scald | | No: should be no violation |
| No hot water at all, 2 a.m. | EO-066 | | Yes |

The class and deadline in the wrong cases happen to match (C, no grace period). But the tenant sees the wrong
scenario, and the explanation and quote are about heat (§ 27-2028) when they reported hot water. The photo path has
the same bug, but it rarely reaches it, because photos don't read temperatures. The text path (build step 2) reaches
it on its main example, "My hot water isn't hot".

## What to build (recommended: A and D together)

The cases were measured on a throwaway copy of `var/tenant.db`, with the change applied in a script (Dec 15).
Neither change works alone.

**A. Say which problem it is, as a fact the rows test.** This is a data change in `app/rule_conditions.json`.
- A new fact, `hhw_problem`: an enum of `heat` / `hot_water`, with source `ask`. Its question is "Is the problem the
  heat or the hot water?".
- Every multiple-dwelling heat row gets the clause `["hhw_problem", "eq", "heat"]`: EO-059, 060, 061, 062, 063.
  Every hot-water row gets `["hhw_problem", "eq", "hot_water"]`: EO-064 to 068. The clause goes in each alternative,
  so EO-061's two alternatives both get it.
- EO-063 gets a condition of its own: a new `no_heat` fact (bool, ask: "Is there no heat at all?") and
  `when: [[["hhw_problem","eq","heat"],["no_heat","eq",true]]]`. The source fits: HPD order 664, "PROVIDE ADEQUATE
  HEAT", cites § 27-2028, which requires the heating system itself.
- Leave the one- or two-family row (EO-069) and the NYCHA row (EO-070) alone. They already settle by building kind.
- The frontend can answer `hhw_problem` itself when the report makes it plain (the "What's the problem?" group on
  `mockups/ReportText.dc.html`). Otherwise `decide()` asks it, as the most common missing fact.

**D. One line in `decide()`: the same-signature shortcut needs a matched row.** Today, when every row still in play
has the same signature, `decide()` returns the first one, even if none of them is matched. The question is skipped
because "the answer doesn't change the outcome", but the answer can rule them all out, and then there is no
violation at all. The change is to skip the question only when at least one row is matched:
`if matched and len({_signature(r) for r in rows}) == 1:`.

Measured results (7:30 p.m. in heat season, 38°F outside, `multiple_dwelling`):

| What the tenant gave | Today | A only | D only | **A + D** |
|---|---|---|---|---|
| Nothing yet | asks water, anti-scald, indoor | asks hhw_problem, water, anti-scald | as today | **asks hhw_problem, water, anti-scald** |
| hot water, 104°F, anti-scald skipped | EO-063 ✗ | EO-064 | EO-063 ✗ | **asks anti-scald** |
| hot water, 104°F, no valve | EO-064 | EO-064 | EO-064 | **EO-064** |
| hot water, 104°F, has a valve | EO-063 ✗ | no row | EO-063 ✗ | **no row: not_settled** (see Gap) |
| heat, 60°F | EO-059 | EO-059 | EO-059 | **EO-059** |
| heat, 70°F | asks water ✗ | EO-063 ✗ | asks water ✗ | **asks "no heat at all?"** |
| heat, 70°F, has some heat | asks water ✗ | EO-063 ✗ | asks water ✗ | **no row: not_settled** (see question 3) |
| heat, nothing typed | asks water ✗ | EO-059 ✗ (no temperature given) | asks water ✗ | **asks indoor temp, "no heat at all?"** |
| heat, no heat at all | EO-063 | EO-063 | asks water ✗ | **EO-063** |
| heat, 60°F at 11 p.m. | EO-061 | EO-061 | EO-061 | **EO-061** |

**D also changes two other cases, in the same way.** Over the seven other core types × three building kinds × eight
fact sets, only these change. Both look like the same bug:
- NYCHA peeling paint with no child under 6: today EO-025 ("unit occupied by the owner or owner's family", no
  violation), picked without asking. With D, it asks `owner_occupied_unit`.
- Window in a one- or two-family house, nothing known: today EO-055 ("window guard missing, child 10 or under", no
  violation), picked without asking. With D, it asks `child_10_or_under`.

Leak, wall and the window rows in a multiple dwelling don't change: their no-condition row is matched, so the
shortcut still applies, and `test_leak_needs_no_question_because_no_answer_changes_the_outcome` holds.

**Rejected:**
- Changing `decide()` so a no-condition row never wins: it breaks the leak, wall and window defaults.
- Frontend only (every question required): it doesn't fix "has a valve" or "70°F".

**CLAUDE.md says not to change `decide()` to make a screen easier.** D isn't for a screen. It fixes `decide()`
deciding a row whose facts it doesn't know, which the owner is asked to approve here.

## Cost: the written explanations

`pipeline.explanation_hash` covers the whole row, conditions included. Changing the conditions of EO-059 to EO-068
makes those ten entries in `data/problem-map/explanations.json` stale, and a stale row is explained live: a model
call per report, and no explanation at all on the demo server. One of two things has to happen:
- **Rebuild them:** `uv run python scripts/build_explanations.py` after deleting the ten entries. Ten rows, a few
  cents, and it needs the owner's `.env`. The new text then gets reviewed like any written explanation.
- Or decide that a change only to conditions shouldn't count, and take `conditions` out of the hash. That's a
  separate change with its own test; it isn't proposed here.

## Gap found (not fixed here)

There is no row for **hot water below 110°F at a fixture with an anti-scald valve**. EO-064 requires no valve, and
EO-065 covers 110 to 119°F. With A + D this comes out `not_settled` ("the law doesn't settle this one"), which is
honest but probably wrong: § 27-2031's 120°F minimum has an anti-scald allowance only down to 110°F. Adding a row
needs the law checked and the CSV's owner, so it gets its own task.

**Also seen:** the window rows EO-056, 057 and 058 all have no conditions. A photo breaks the tie with the model
(`pick_by_scenario`). With no photo (the text and chosen paths in step 2) the first one wins, by id. It's not wrong
in the same way, because they are separate scenarios and the tie is real. It's worth a question later ("broken
glass, or bars on the window?").

## Tests

- `tests/test_pipeline.py`: one parametrized test over the A + D column, with `decide()` on the test database. Plus
  the two side cases under D (NYCHA paint asks `owner_occupied_unit`; one- or two-family window asks
  `child_10_or_under`).
- The existing heat tests stay green after adding `hhw_problem` to their facts: `test_heat_has_no_grace_period`,
  `test_heat_uses_the_outdoor_temperature`.
- `tests/test_db.py`: the two new facts are built from `rule_conditions.json` (`fact_defs` has them, with source
  `ask`).
- `tests/test_explanations.py`: every row in `explanations.json` still matches its hash, if that test exists. If
  not, add it, so a stale entry is caught in CI instead of on the demo server.
- `make test` green.

## Out of scope

- The decision matrix CSV itself, which is frozen. This changes `rule_conditions.json` only, which is where the
  machine-testable conditions are written by hand.
- `decide()` beyond the one line in D; the class and deadline of any row; the law text.
- The anti-scald gap row, and the window tie question.
- How the frontend words the new questions (build step 2).

## Questions for the owner

1. A + D: the two new facts `hhw_problem` and `no_heat`, and the one-line `decide()` change, including its two side
   effects?
2. The stale explanations: rebuild the ten rows (needs your key; a few cents), or another way?
3. Heat at 70°F during the day, with some heat: `not_settled` (no row fits) is what A + D gives. EO-062 ("apartment cold outside heat
   season") is a no-violation row, but it is for outside heat season. Leave it as `not_settled`, or add a
   "warm enough: no violation" row in a later task?

## Done when

- The A + D table passes as a test, and `make test` is green.
- The ten explanations are current (rebuilt or re-hashed as decided), and the demo server explains EO-064.
- `docs/api.md` mentions `hhw_problem` and `no_heat` as questions a heat or hot-water report can get.

## Decision and result (Dec 16)

The owner approved A + D, and asked for accuracy over "not settled": the three cases with no row got rows. Built:
- **Three rows added to `expected-outcomes.csv`** (its "frozen" note in `rule_conditions.json` now names them). Each
  comes from the law text in `var/tenant.db`:
  - EO-093: tap water below 110°F, daytime or evening, **with or without a valve**. This is a violation, class C,
    order 670, with the same deadline as EO-064. § 27-2031 lets valves run below 120°F "but in no event less than
    one hundred ten degrees Fahrenheit". It has no valve clause, so 104°F needs no valve question: EO-093 matches
    either way, and EO-064 is more specific when there is no valve.
  - EO-094: apartment at or above the minimum in heat season. § 27-2029 (a): 68°F from 6 a.m. to 10 p.m. (required
    when it is below 55°F outside), and 62°F at night. No violation.
  - EO-095: tap water 120 to 130°F, daytime or evening. § 27-2031's 120°F minimum is met, and above 130°F is EO-068.
    No violation.
- **A**: `hhw_problem` on EO-059 to 068 and the new rows, and `no_heat` on EO-063. **D**: the one line in `decide()`.
- **Explanations, written without a model call.** The ten re-stamped rows (EO-059 to 068) keep their Dec 14 text. It
  is written from the situation, class, deadline and law, none of which changed, and it was re-read against each
  row. The three new entries were written by hand in the Claude Code session (`"model": "claude-opus-5-5"`) from the
  sections' text. Every quote passed `pipeline.check_citations`, and their `support` is that session's judgement in
  place of the model check. No DeepSeek spend.
- **A new test**, `test_every_committed_explanation_is_current_and_its_quotes_are_word_for_word`, catches a stale
  entry in CI.
- Measured after the change (7:30 p.m., heat season, 38°F outside):

| What the tenant gave | Row |
|---|---|
| Nothing | asks `hhw_problem` |
| hot water, 104°F (valve unknown, yes or no) | EO-093 (EO-064 when "no valve") |
| hot water, 115°F | asks the valve; EO-065 with a valve |
| hot water, 125°F | EO-095, no violation |
| hot water, 135°F | EO-068 |
| heat, 60°F / 70°F | EO-059 / EO-094, no violation |
| heat, nothing typed | asks indoor temperature and `no_heat` |
| heat, no heat at all | EO-063 |
| heat, 64°F at 11 p.m. | EO-094, no violation |

- `make test`: 170 passed, 1 skipped.
- **Noticed, not changed:** EO-066's Dec 14 summary says "between midnight and 6 a.m." and then "the law requires hot
  water during the hours of 6 a.m. to midnight", which reads as a contradiction. It's worth a hand correction later.
