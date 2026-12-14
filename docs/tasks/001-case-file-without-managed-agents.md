# Task 001: Build the case file in code, without Managed Agents

## Why

The case file runs as a Gemini Managed Agents job (`antigravity-preview-09-2026`, a preview) in Google's hosted
sandbox. `docs/GEMINI.md` puts a run at roughly 100k to 3M tokens, and it takes a minute or two. Most of the work
is deterministic: fetching the HPD record, matching order numbers, deadline arithmetic, counting complaints, the
one-third test, naming the owner. The skill has to tell the model "never fill a gap from memory" because nothing
guarantees the numbers. Code can guarantee them.

## What to build

1. **Move the record fetch into the app.** Move `agent/hpd_record.py` to `app/hpd_record.py`. Keep it
   standard-library only and keep its CLI (`python -m app.hpd_record <BBL>`). Group complaints by
   `major_category/minor_category`, not by major category alone, so pests and mould (both
   `UNSANITARY CONDITION`) can be told apart.

2. **Write the case file in code** (`app/case_file.py`, replacing `app/case_agent.py`). From `build_case()`'s
   record and the HPD record, compute each section the skill (`agent/SKILL.md`) asks for, in the same order:
   1. Summary
   2. What the tenant documented: the findings, with class, deadline and the citations from the analysis
      (quoted as given, never rewritten)
   3. What HPD's record shows: violations whose order number is in the finding's `hpd_orders`. Show the tenant's
      apartment first if one was given, otherwise label matches as building-wide. Give the date inspected,
      class, apartment, and whether each is open
   4. The pattern in the building (see the category table below): complaints, distinct apartments and the
      latest date, compared plainly with `one_third_of_units`. No urging
   5. Who is responsible: the registered owner and managing agent with business address, or "not registered"
   6. Timeline: dated events, oldest first
   7. What to bring to Housing Court: `court_evidence`
   8. Suggested next step
   9. Sources and limits: the retrieval date, that this is public record from NYC Open Data, and that it is a
      draft to help organise evidence, not legal advice. Also list any fetch errors from the record

   **Overdue check:** for an open matching violation, use the inspection date plus the class period. A is 90 days,
   B 30 days, C 24 hours. Class C mould, pests, peeling paint (lead) and window guards get 21 days. Heat and hot
   water get no grace period. Say "appears overdue by N days". The legal clock runs from HPD's notice, which isn't
   in the data, so don't state it as certain. This is the table from the current skill.

   **Complaint categories per problem type:**

   | Problem type | HPD complaint categories |
   |---|---|
   | leak | `WATER LEAK/*` |
   | mold | `UNSANITARY CONDITION/MOLD` |
   | peeling-paint, wall-ceiling-damage | `PAINT/PLASTER/*` |
   | pests | `UNSANITARY CONDITION/PESTS` |
   | smoke-co-detector | `SAFETY/SMOKE DETECTOR`, `SAFETY/CARBON MONOXIDE DETECTOR` |
   | window | `DOOR/WINDOW/WINDOW FRAME`, `DOOR/WINDOW/WINDOW PANE`, `SAFETY/WINDOW GUARD BROKEN/MISSING` |
   | heat-hot-water | `HEAT/HOT WATER/*` |

3. **One model call, for the prose only.** Use `pipeline._generate_json` with `config.MODEL_EXPLAIN` and give it
   only the computed facts. It returns `summary` (three to five sentences), `next_step` (constrained to one of the
   `next_steps` codes) and `why` (one or two sentences). It never produces a table, a date or a count.
   - **Number check:** if the summary contains a number that doesn't appear in the computed facts, replace it with
     a summary written from a template.
   - **If the model call fails:** the case file is still returned, with the template summary and every next step
     listed without a pick.

4. **Keep the API contract.** `POST /api/case-file` still returns `{"case_id", "status": "in_progress"}` and does
   the work in a FastAPI background task. `GET /api/case-file/{case_id}` returns the same fields as today
   (`case_id`, `status`, `markdown`, `case`, `seconds`). Rows stay in `var/runtime.db`, in the same table. Drop the
   now-unused `interaction_id` and `usage` columns only if this can be done without breaking existing rows;
   otherwise leave them null. A failed build sets `status` to `failed`.

5. **Remove Managed Agents:**
   - Delete `app/case_agent.py`, `agent/SKILL.md` and `agent/`.
   - Delete `MODEL_AGENT` from `app/config.py`.
   - Delete the `--agent` run from `scripts/smoke.py`.
   - Update the case-file rows in `README.md` and `docs/api.md`, which says "about 1 to 2 minutes".
   - Drop the agent row of the table in `docs/plan.md`, or mark it as replaced.

## Tests

- Matching, apartment-first ordering, overdue arithmetic (each class, plus the 21-day and heat exceptions), the
  category table, the one-third comparison, an unregistered building, and fetch errors appearing under Sources
  and limits. Use a fixture HPD record. No network.
- Number check: a summary with an invented number falls back to the template.
- Model failure: the case file is still produced.
- API: POST then GET returns a completed case file, with the record fetch and the model call stubbed.

## Out of scope

Any change to `/api/analyze`, the Decisions API or model choice; that is Task 002. Also out of scope: new case-file
fields or sections, and persisting case records beyond what `runtime.db` already holds.

## Done when

`make lint`, `make test` and the app start-up all pass. A real case file is built against the dev server for one
of the demo buildings in `data/open-data/` (with network). The output and its time are noted in the commit.
