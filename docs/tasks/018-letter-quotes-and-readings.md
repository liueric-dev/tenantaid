# Task 018: Which law the letter quotes, and the tenant's readings in it

## Why

Two gaps found while checking build step 5 (Task 017, "Built"), both in `app/letter.py`. Both should be settled
before the case file (build step 6), which quotes law too.

- **The letter quotes whatever comes first.** For each finding it quotes `citations[:2]`. That is the order the
  explanation listed them in. Code checked every quote word for word, but code didn't pick which ones come first.
  Night hot water (EO-067), as written in `data/problem-map/explanations.json`, quotes HMC § 27-2031 and then MDL
  § 302-a: "The provisions of this section shall apply to all cities with a population of four hundred thousand or
  more." That is true, but it tells a landlord nothing about hot water. Across the 95 written explanations, some
  letters lead with a section that isn't the one the violation rests on. Examples are Fire Code 1027.7.2 for window
  gates (EO-058) and Health Code 131.15 ahead of HMC § 27-2043.1 for lead (EO-050, EO-054).
- **The letter leaves out what the tenant measured.** A typed report has no `description`, so a hot water item reads
  "1. Heat and hot water." followed by the quote. The tenant's own answers ("104°F at the tap") are in the finding's
  `facts_used`, but neither the letter nor the 311 text uses them.

## What to build

### A. Code picks the quotes

The decision matrix already says which law each row rests on, in three places:

- `expected_sections`, the sections the violation rests on, such as "HMC 27-2029(a)(1); 27-2028". Today this is not
  loaded into `var/tenant.db`.
- `class_basis` and `deadline_basis`, which hold the law behind the class and the deadline as section ids, such as
  "nyc-hmc-27-2115 (k)(1)(i)-(ii)". These are already loaded, as columns of `rules`.

The changes:

- **New table `rule_key_sections (rule_id, section_id, ord, role)`** in `scripts/build_db.py`.
  - `role = 'violation'` comes from `expected_sections`. The section numbers are matched to section ids: HMC,
    MDL, Health Code, RCNY and Admin/Fire/Electrical Code. A reference that matches no section in `sections`
    is skipped.
  - `role = 'basis'` comes from section ids named in `class_basis`/`deadline_basis`.
  - The table is separate on purpose. A new column on `rules` would change `explanation_hash` for every row. All 95
    written explanations would go stale and be rewritten live by the model.
  - No change to the CSV, the matrix, `decide()` or any law text.
- **`app/db.py`:** `key_sections(conn, rule_id)` returns the ordered list.
- **`app/letter.py`** picks up to two quotes per finding:
  1. citations from the row's violation sections, in the explanation's order;
  2. then citations from its class/deadline sections;
  3. if neither matches, the first citation, as today, so a finding never loses its only quote.

  The retaliation section is still skipped. It keeps its own sentence. The same citation can't be quoted twice,
  but two different quotes from one section can.
- **Measured on the written explanations** with the HMC/MDL parse: 16 of 95 letters change. The full list will be in
  "Built". Night hot water quotes HMC § 27-2031 alone.

### B. The tenant's readings

`letter.py` gets a fixed table of plain sentences for the facts that describe the condition. Each sentence is used
only when the fact's `source` is the tenant's: `answer`, `your description` or `photo`.

| Fact | Sentence |
|---|---|
| `indoor_temp_f` | The temperature in the apartment was {n}°F. |
| `water_temp_f` | The hot water at the tap was {n}°F. |
| `no_heat` (true) | There was no heat at all. |
| `no_hot_water` (true) | There was no hot water at all. |
| `mold_area_sqft` | The mold covers about {n} square feet. |
| `pest` (rat, mouse, roach, bedbug) | I have seen rats / mice / roaches / bed bugs. |
| `leak_source` | The water is coming from the roof / a pipe. |
| `cascading` (true) | Water is cascading or soaking electrical fixtures. |
| `collapse` (true) | Part of the wall or ceiling has collapsed or is collapsing. |

- **In the letter**, the sentences follow the item's title and description:
  "1. Heat and hot water. The hot water at the tap was 104°F."
- **In the 311 text**, the same sentences follow the item's line.
- **Left out on purpose:**
  - facts about the household (children, a voucher, owner occupancy, lead knowledge);
  - facts the code worked out (hour, season, outside temperature, year built, building type);
  - answers that only steer the rule (`hhw_problem`, `anti_scald_valve`, `window_problem`).

  A letter to the landlord says what is wrong. It doesn't need to say who lives there.
- The sentences are the tenant's own facts in the first person, not legal wording. Spelled "mold".

## Out of scope

- The notice card's citations and `facts_used` labels shown in the app (for example "Water temp f",
  "Mould area"). The labels and the backend "mould" spelling are build step 9.
- The case file's quotes (build step 6 will reuse `key_sections`).
- Keeping the letter form's inputs (P1) and a 311 article per problem (P3).
- Rewriting any written explanation.

## Tests

- `tests/test_db.py`: `rule_key_sections` has violation sections for EO-064 (`nyc-hmc-27-2031`) and EO-059
  (`nyc-hmc-27-2029`, `nyc-hmc-27-2028`), and a basis section (`nyc-hmc-27-2115`) for EO-059. Every row with a
  written explanation has at least one key section, or is named in a short allowlist of rows whose sections aren't
  in the corpus.
- `tests/test_explanations.py` (or wherever the hash is checked): the written explanations are still current after
  the build.
- `tests/test_letter.py`:
  - EO-067's citations as written give one quote, HMC § 27-2031, and no MDL § 302-a;
  - violation sections come before basis sections, whatever the explanation's order;
  - with no key section matched, the first citation is kept;
  - the readings appear in the letter and the 311 text;
  - household facts and facts from the building/weather/derived sources don't;
  - a `false` boolean adds nothing.

## Done when

- `make db` builds the new table. `make test` and `uv run ruff check .` pass. `web/` lint, test and build pass
  (no frontend change expected).
- In the browser on the demo server (throwaway `var/`), a typed hot water report's letter shows the reading and the
  HMC § 27-2031 quote, at 390px.
- `docs/api.md`'s `/api/letter` row says how the quotes are chosen and that readings are included.
