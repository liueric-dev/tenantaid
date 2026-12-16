# Task 017: The letter's inputs, 311 and tracking

## Why

Frontend build step 5 (`docs/frontend/build-spec.md` §6, components 12–15; `screen-api-map.md`, backend item 5).
Two gaps in `/api/letter` stop the letter screen being built:

- **The availability is a placeholder.** The letter always says "I am available [days and times]". The Letter board
  asks "When can the landlord come to fix it?" and puts the answer in the letter.
- **There is no mailing address.** "To:" is the owner's name from PLUTO, with no address, so the tenant has to find
  one before the letter can go. HPD's registration lists a managing agent with a business address for most
  multiple dwellings. Today only the case file fetches the registration contacts: `hpd_record.main()` queries
  dataset `feu5-w2e2`, and `case_file.responsible()` turns the rows into owners and agents.

The letter stays drafted by code. No model writes it, so every legal statement in it is one the pipeline already
produced.

## The order of the steps

The Letter board puts 311 first for hot water. The sources in the repo all put the landlord first, heat and hot
water included, so the frontend shows the letter first and 311 second:

- `data/problem-map/escalation.md`, step A1: "HPD and the court both say contact the landlord first"
  [proc-hpd-code-guide-what-to-expect; proc-court-hp-starting; proc-dhcr-fact-sheet-14].
- HPD's heat and hot water page [proc-hpd-heat-hot-water]: "If you are a tenant without heat or hot water, contact
  your landlord first. … If your landlord is unresponsive, file a complaint by: Calling 311 …"
- 311's heat or hot water article [proc-311-heat-hot-water-complaint]: "Before filing a complaint, you should try to
  resolve the issue with your landlord, managing agent, or superintendent."
- Housing Court, starting an HP proceeding [proc-court-hp-starting]: "Before you do this, you should contact the
  landlord … If you write to the landlord, keep a copy of the letter so that you can bring it to court."

The sources say *contact* the landlord first, not "wait for a letter to arrive". So the 311 card is usable at any
time: a tenant with no heat can call the super and then 311 the same day.

## What to build

**A. The managing agent on `/api/building`.** One registration-contacts lookup, shared with the case file.

- `responsible()` moves from `app/case_file.py` to `app/hpd_record.py`, next to the query that feeds it. The field
  list of the contacts query becomes `hpd_record.CONTACT_FIELDS`.
- `building._fetch` already queries HPD's registrations. When the registration has a `registrationid`, it also
  queries `hpd_record.CONTACTS` with `CONTACT_FIELDS`, and formats the rows with `hpd_record.responsible()`.
- New field `managing_agent`: `{"name", "address"}` for the first managing agent that has a business address, else
  `null`. A failed contacts query gives `null` and a warning in the log; it never fails the lookup.
- The field is cached with the rest of the building for a day. Buildings cached before this change read as `null`
  until their entry expires.
- It reaches `/api/analyze` in `building`, so the browser has it in the saved home and `/api/letter` gets it back in
  the analysis.

**B. `/api/letter` inputs.** Two new optional body fields.

- `availability` (at most 120 characters): replaces "[days and times]" in "I am available …". A first word that isn't
  all capitals gets a lower-case first letter ("Weekdays after 6 p.m." becomes "weekdays after 6 p.m."), and a
  trailing full stop is dropped, since the sentence adds its own.
- `mailing_address` (at most 200 characters; line breaks become ", "): the line under "To: {owner}". Without it,
  the managing agent from `building.managing_agent` is used, as "Name, address". With neither, the line is
  `[mailing address]`, which the existing note ("fill in the parts in square brackets") already covers.
- A longer value gets a 400: "Keep the availability under 120 characters." / "Keep the mailing address under 200
  characters."
- Nothing else in the letter's wording changes. No model call, and no network call; it still works after the day's
  limit.

**C. Demo server.** The `lookup` stub returns a `managing_agent` labelled "(made-up)", like its owner.

## Frontend (with this task)

- **"311 and the letter"** at `#/issue/<id>/letter`, opened from the notice's **Draft the letter** and **Report it to
  311** buttons (for a violation, a class the inspector picks, or a case the law doesn't settle, when the finding's
  next steps include A1 or A2). In this order:
  - The order, from the sources above: "HPD and 311 both say to contact your landlord first. If that doesn't get it
    fixed, report it to 311." Then the glossary line "TenantAid never contacts your landlord or 311 for you."
  - **LetterForm**: name, apartment (from the saved home), "When can the landlord come to fix it?", "Where should
    it go?" (filled in with the managing agent when HPD lists one). **Fill in the letter**.
  - **LetterView**: the letter in the serif face exactly as returned, a Draft badge, Edit / Copy / PDF (the
    browser's print dialog, printing only the letter), and "Read it before you send it. It's your letter."
  - **SendStatus**: Not sent yet / I sent it, nothing preselected; then the date and how. The delivery note comes from
    step B1 and the letter's own note: certified mail with a return receipt, or tracking.
  - **Report311Card**: why 311 (step A2: it sends it to HPD, which can inspect; keep the service request number),
    the `complaint_311` text, Copy text / Call 311 / 311 online, then Not yet / I reported it with the date and the
    service request number.
- **Timeline** under the notice, once a letter is drafted or anything is recorded: the letter, the 311 report, waiting
  for HPD to inspect (with "N days since your 311 complaint"), and "If it isn't fixed: Housing Court" with the
  legal-aid line. A "Now" tag on the first step not done. Only steps in the finding's next steps are shown.
- **Your issues**: the row says "N days since your 311 complaint" with a grey "Next: waiting for HPD to inspect", or
  an amber "Next: report it to 311" once the letter is sent.
- The browser record's `letter` and `complaint_311` fields (build-spec §4) are enough. `complaint_311.filed_at` is
  `null` until the tenant reports it.

## Out of scope

- **Escalation timings** (build-spec §7). The boards show only time elapsed since the tenant's own dates, and so does
  the timeline. The repo has sourced candidates for the research session (A2: "HPD aims to inspect within 30 days";
  A6: an HP action "can be filed if HPD hasn't issued a violation within 30 days of the tenant's request"), but they
  aren't shown until that session settles them.
- Checking HPD's records for an inspection (build step 8), and "Build my case file" (step 6).
- Recording the letter or 311 from the chat ("I sent it on the 16th"): chat actions are step 7.
- Keeping the form's inputs (name, availability, address) in the browser; a new draft after a reload asks again.

## Tests

- The letter: the availability replaces the placeholder and is lowercased; the tenant's address wins over the
  agent's; the agent is used when none is sent; `[mailing address]` when there is neither; the route's 400 for each
  over-long value.
- The building: `managing_agent` from stubbed contacts; `null` when the contacts query fails, and when there is no
  registration.
- The case file still lists owners and agents (`responsible()` moved, not changed).
- Frontend: the route; the timeline's steps and "Now"; the row's line and strip.

## Done when

- `make test`, ruff and the frontend checks pass; `docs/api.md` describes the new inputs and `managing_agent`.
- On the demo server, at 390 px and 1440 px: a hot water report reaches the notice; **Draft the letter** shows the
  made-up agent filled in; the letter has the availability and the address; "I sent it" and "I reported it" show
  on the timeline and on "Your issues".

## Built (Dec 16)

Built as above on `frontend-steps-1-2`. The owner chose while planning: the managing agent fetched with
`/api/building` (not by `/api/letter`), and the order of the steps from the sources (letter first), not the board.

- `app/hpd_record.py` holds `responsible()` and `CONTACT_FIELDS`; `app/building.py`'s `managing_agent()` makes the
  one extra query. `tests/test_building.py` covers the agent, no registration, an agent with no address, and a
  failed query. `tests/test_letter.py` covers the availability, the three mailing-address cases and the 400s.
- The frontend: `web/src/pages/Letter.tsx` and `components/Letter.tsx` (form, letter, send status, 311 card),
  `components/Timeline.tsx`, and `web/src/tracking.ts` for the steps and the row's line (`tracking.test.ts`).
- Checked in Chromium at 390 and 1440 px on the demo server, run from a throwaway `var/`: a hot water report at
  104°F reached its notice (`not_settled` at night, rule EO-067); **Draft the letter** showed the made-up agent
  filled in; the letter had the availability, the address and an edit; Copy put the edited text on the clipboard;
  "I sent it" (Dec 16, certified mail) and "I reported it" showed on the timeline with "Now" on waiting for HPD and
  "Add your 311 number", which opens the page at 311; "Your issues" showed the tracking line and the grey strip;
  print emulation showed the letter alone. A letter filled in with no name kept the brackets and the note to fill
  them in, and the apartment typed there was saved to the home.

Differences from the boards:

- The letter comes before 311 (see "The order of the steps").
- "Where your issue stands", not "Where your case stands" (glossary: "issue").
- "Reported to 311", not "311 complaint filed" (glossary: "report" for 311).
- No "… 3 more lines" fold: the whole letter is shown.
- The timeline and the row show only time elapsed since the tenant's dates.

Seen while checking, not changed (outside this task): the letter quotes up to two of the finding's citations, so
a heat finding can quote MDL § 302-a's line on which cities it covers, which says nothing about the repair.
