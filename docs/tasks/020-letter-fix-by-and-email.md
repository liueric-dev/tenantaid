# Task 020: A fix-by date, the letter for every repair, and email

## Why

The owner asked whether a letter or an email is better, and whether the letter is an escalation step. The sources
in the repo say:

- **The letter is a step on the ladder.** HPD's *Tenants' Rights and Responsibilities*
  [proc-hpd-tenants-rights-and-responsibilities] and *ABCs of Housing* [proc-hpd-abcs-of-housing-tenants] both give
  the same order:
  1. tell the owner or super;
  2. if nothing happens, send written notice;
  3. then 311.

  The court says "Before going to court, you must notify your landlord… The best thing to do is to write your
  landlord a letter" [proc-court-video-getting-repairs-transcript]. DHCR gives the owner more time if no letter is
  attached to an RA-81 [proc-dhcr-form-ra-81].
- **But 33 of 96 matrix rows have no A1 step,** so the app offers no letter for them. That includes every pests row,
  blocked exits, elevators, no water or sewage, and some heat and paint rows. No source says to skip the landlord for
  any of them: the HPD guide covers "roaches, leaks, or other needed repairs", and 311's pest, elevator and water
  articles say to "try to resolve the issue with your landlord" first.
- **The letter has no "fix by" date.** HPD says the letter should ask "for the repairs to be made by a certain date"
  [proc-hpd-tenants-rights-and-responsibilities].
- **Email counts too.** HPD: "Send written notification through certified mail, with a return receipt requested, or
  via email" [proc-hpd-abcs-of-housing-tenants]. The app's delivery note names only certified mail and tracking.

## What to build

### A. `/api/letter` takes `fix_by`

- **The input:** a date as YYYY-MM-DD, optional.
  - When given, the letter adds "Please make the repair by December 31, 2026." ("the repairs" for more than one),
    just before the line about arranging access.
  - When absent, there is no sentence. HPD recommends a date but the law doesn't require one, so no bracket.
- **Rejected with a 400:**
  - a date that doesn't parse: "Use a date like 2026-12-31."
  - a date before today: "The fix-by date has passed."
- No model call. The class, the deadline and the rest of the letter are unchanged. The date is the tenant's choice;
  the app doesn't suggest one, because picking a deadline would be advice.

### B. The frontend

- **Every repair gets the letter.** `actions()` offers "Draft the letter" for every outcome the API drafts a letter
  for (`violation`, `inspector_decides`, `not_settled`), whether or not the row lists A1. The 311 button still
  follows A2. A row with no step of its own says "Next: draft the letter" (`rowStatus`). The matrix and the notice's
  list of next steps don't change.
- **The fix-by field:**
  - a date input on the letter form, "Ask for the repair by", with the hint "HPD suggests asking for the repair by a
    certain date.";
  - it can't be set before today, and it is optional;
  - it is kept on the issue (`letter.fix_by`), not the home, because each repair has its own date. A refill keeps it.
- **The delivery note:** "Send it by certified mail with a return receipt, or by email. HPD accepts both. Keep a copy,
  and the receipt or the sent email." The source is HPD's *ABCs of Housing*.

## Out of scope

- A line saying the tenant will go to court (the court's suggested wording). The owner didn't pick it.
- Changing the matrix's escalation column (the owner's review).
- A landlord email address. HPD's registration has none.

## Tests

- `tests/test_letter.py`:
  - `fix_by` adds the sentence, singular and plural;
  - no `fix_by`, no sentence;
  - the route's two 400s.
- `web/src/tracking.test.ts`: a reportable finding with no A1 still offers the letter. `issues.test.ts`, or the
  tracking tests: the row's next step.

## Done when

- `make test`, ruff, and in `web/` lint, test and build pass. `docs/api.md` documents `fix_by`.
- Playwright at 390px on the demo server, with a throwaway `var/`:
  - a rats report offers "Draft the letter";
  - a letter with a fix-by date shows the sentence;
  - the delivery note names email.

## Built (Dec 16)

- Built as above.
- **Also changed:** the letter's own date is now New York's today, like the fix-by check. Before, it used the
  server's clock, so on a UTC server after 7 p.m. in New York the letter would be dated tomorrow, and a fix-by of
  "today" could be refused.
- **Verified:**
  - `make test` (283 passed, 1 skipped) and ruff pass. In `web/`, lint (no warnings), tests (59) and build pass.
  - One frontend test changed on purpose: a row without A1 now says "Next: draft the letter", not "Next: report it
    to 311".
  - Playwright at 390px on the demo server, with a throwaway `var/`. A rats report (EO-035, no A1) now offers
    "Draft the letter" and "Report it to 311". With a fix-by of Dec 31 the letter says "Please make the repair by
    December 31, 2026." The date stays after "Change the details". The delivery note names email, and 311 links
    the Rat or Mouse article. No console errors.
