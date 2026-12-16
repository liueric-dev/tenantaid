# Task 019: Keep the letter's details, and link the right 311 article

## Why

Proposals P1 and P3 from Task 017, approved by the owner on Dec 16.

- **P1. The letter form forgets.** The name, availability and mailing address are asked again every time the form
  opens. The apartment is already kept on the home (Task 017).
- **P3. "311 online" opens the portal's home page.** The tenant then has to find the right complaint form. The repo
  has 311's own articles, with their URLs, in `data/process/manifest.jsonl`. These are the pages with the "Report"
  buttons for each kind of complaint.

## What to build

### A. The 311 article for each finding (backend)

- **In `app/letter.py`,** a table from each finding to a manifest id. The table was chosen by reading each article's
  text in `data/process/local/`:

  | Finding | Article |
  |---|---|
  | peeling-paint with a child under 6, any building | Lead Paint (KA-02134), which also takes "Possible lead paint dangers in a NYCHA apartment" |
| NYCHA building (any other problem) | NYCHA Public Housing Maintenance Complaint (KA-01076) |
  | heat-hot-water | Heat or Hot Water Complaint in a Residential Building (KA-01036) |
  | mold | Mold Complaint (KA-02262) |
  | leak | Water Leak in a Building (KA-01509) |
  | pests: rats | Rat or Mouse Complaint (KA-01107) |
  | pests: bed bugs | Bed Bug Complaint (KA-01236) |
  | pests: anything else | Residential Pest Complaint (KA-02278) |
    | exposed-wiring | Electrical Complaint (KA-01048) |
  | elevator | Elevator or Escalator Complaint (KA-02015) |
  | blocked-exit | Blocked Building Exit or Fire Escape (KA-02233) |
  | no water (EO-091) | No Water, Low Water Pressure, or Water Temperature Complaint (KA-01405) |
  | sewage (EO-092) | Sewage Leak or Odor Indoors (KA-01068) |
  | no stove knob covers (EO-088) | Child Proof Stove Knob Covers Complaint (KA-03159) |
  | everything else | Apartment Maintenance Complaint (KA-01074) |

  The articles list what each one covers. "Everything else" includes peeling paint without a child, wall and
  ceiling damage, windows and window guards, detectors, doors and locks, floors, plumbing fixtures, radiators,
  appliances, stairs and garbage. It is the article 311 lists those under.
  - 311's "Wall Complaint" is for stand-alone and retaining walls, not apartment walls, so it isn't used.
  - "Window Guard Complaint" is for a landlord who refuses to install guards on request, so a broken or missing
    guard goes to Apartment Maintenance, which lists it.
- **`/api/letter` returns `articles_311`:** a list of `{problem_type, title, url}`, one per finding in the letter.
  The title and URL are read from the manifest, and the title drops its " (NYC311 article)" suffix.
- No model call, and no change to the letter or the 311 text.

### B. The frontend

- **P3, in `Issue.complaint_311`:** a new optional `article: {title, url} | null`. It is saved when the 311 text
  arrives. In the 311 card, "311 online" opens it, with a line under the buttons naming the page:
  "311 online opens 311's page: {title}." A record saved before this task has no article: the page fetches it once
  on opening, keeping the saved text and number, and uses the portal's home page until then.
- **P1, in `Home`:** a new optional `letter_details: {tenant_name, availability, mailing_address}`, saved when the
  tenant presses **Fill in the letter**.
  - The form opens with these saved values. The mailing address falls back to HPD's managing agent, as now.
  - The details are kept on the home, not the issue, so a second issue's letter doesn't ask again. Like the
    apartment, they go when the home changes.
  - With no home there is nowhere to keep them, and nothing is saved.
- **Privacy:** this puts the tenant's name in `localStorage`. The browser record already holds their address and
  apartment. The app has no "forget me" control yet (noted below; not built here).

## Out of scope

- A control to clear the browser record. It's worth having once a name is stored. I'll propose it separately.
- 311 articles for chat answers, and any per-problem link outside the 311 card.

## Tests

- `tests/test_letter.py`:
  - every problem type maps to an id that's in the manifest;
  - heat gives KA-01036, rats KA-01107, a NYCHA building KA-01076, and peeling paint with and without a child under 6
    gives Lead Paint and Apartment Maintenance;
  - the route returns `articles_311`.
- `web/`: Letter page logic is covered by the browser check. The saved-details helper gets a unit test if one is
  pulled out.

## Done when

- `make test`, ruff, and in `web/` lint, test and build pass. `docs/api.md` lists `articles_311`.
- Playwright at 390px on the demo server, with a throwaway `var/`:
  - a hot water report's 311 card links KA-01036;
  - after the letter is filled in once, a reload and a second issue's form open with the name, availability and
    address filled in.

## Built (Dec 16)

- Built as above. The frontend's only lint warning (`downloadText` in `ui.tsx`) moved to `web/src/download.ts` in
  its own commit. It is still unused, and kept for the case file.
- **Verified:**
  - `make test` (281 passed, 1 skipped) and ruff pass. In `web/`, lint (no warnings), tests (58) and build pass.
  - Playwright at 390px on the demo server, with a throwaway `var/`. The hot water 311 card links KA-01036 and
    names the page. After **Fill in the letter**, `home.letter_details` holds what was typed. A reload, and a
    second issue (mold), open the form filled in. Mold's card links KA-02262. No console errors.
- **Seen, not changed:** a rats report offers "Report it to 311" but no "Draft the letter". `actions()` offers the
  letter only for rows whose escalation includes A1. In `expected-outcomes.csv`, 33 of 96 rows have no A1: all 10
  pests rows, both blocked-exit rows, elevator, both no-water-sewage rows, 6 of 10 peeling-paint rows, 5 of 15
  heat-hot-water rows and others. 311's own pest article says "Before filing a complaint, you should try to resolve
  the issue with your landlord, managing agent, or superintendent" [proc-311-residential-pest-complaint]. This is
  matrix data, so it is for the owner's review.
