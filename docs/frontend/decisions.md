# TenantAid frontend: decisions

These decisions were made in design sessions on Dec 15, 2026. This doc covers the why. `build-spec.md` covers the what, and `screen-api-map.md` covers the API gaps.

## Goals

- A frontend a tenant can actually use, and that a recruiter spending 30 seconds can read. The engineering should be visible:
  - answers grounded in law;
  - quotes checked word for word;
  - code, not a model, deciding the class and deadline.
- Low running cost. Model spend should stay at cents a month; hosting is the main bill. The daily cost cap stays at $10 (`LIMIT_USD_PER_DAY`).

## Scope (v1)

- **Repairs, plus general NYC tenant-law questions in the chat.**
  - Repairs cover the eight problem types in the decision matrix, reported by **text** (the main path) or photo.
  - The chat answers tenant-law questions from the law corpus, with the same guardrails.
- **Out of scope:**
  - video (dropped);
  - lease review;
  - accounts (Phase 3);
  - retention and deletion promises (dropped for now; the copy makes none).
- **Guest-only.** Issue state lives in the browser (localStorage). Photos and case files live on the server under unguessable ids. Evidence copies go to S3 (under `var/evidence/` until deploy; Task 016).

## Structure

- **Chat first.** A first visit lands in the chat.
- **Returning tenants see their issues.** They land on a home screen listing their issues, with a composer on top to start a new one.
  - Each issue has its own thread and shows its state: class, status, next step.
  - Issues are sorted by urgency, not recency. Fixed issues move to a Fixed section.
- **One rental by default, but the home is a real record.**
  - Each issue belongs to a home: an address, a building record, and a status of current or archived. Issues never store their own address.
  - The address shows once, in the header.
  - Don't write copy, caps or lookups that assume exactly one home. Several rentals should stay a UI change later.

## The agent

- **Results are cards rendered from backend output, not model-written prose.** The notice card's class, deadline and quoted law come straight from the API, so the model can't misstate them. Confirm questions are buttons, and only the tenant's explicit answer confirms a problem.
- **One model call per typed message, no tool loop.**
  - Code fetches context: the building, HPD records and the landlord.
  - `/api/ask` gains an `action` field (answer, ask for a photo, start an issue, draft the letter, build the case file), and code carries out the action.
  - Taps on buttons and chips cost no model call.
- **The chat safety check stays in front of everything.** A threat, a lockout or self-harm gets a fixed message.
- **Ask follow-up questions only when the answer changes the outcome.** Location (apartment vs. hallway) is asked for mold only.
- **Readings are typed by the tenant.** A photo of the thermometer is evidence; the app doesn't read the number from it.
- **Several problems in one photo become one issue each.**
- **Photos are mainly evidence.** For an issue that's already known, a photo is attached with no model call. Evidence copies keep the date, location and camera, and drop the device serial.

## Escalation: guided, never automatic

The app prepares everything, and the tenant sends it:
- the letter (drafted by code, `/api/letter`);
- the 311 text, to copy and paste;
- the case file.

The app then tracks the dates the tenant enters. The status refreshes when the app opens, by checking HPD's records on demand. There is no scheduled job, and reminders are in-app only. "TenantAid never contacts your landlord or 311 for you."

## Visual direction

The look is municipal paperwork:
- pale form-green paper, slate ink and a stamp green;
- HPD's three violation classes as the only strong colours;
- Public Sans for the UI, and Source Serif 4 only for quoted law and letters.

The notice card is the one bold element, with a big class letter and the deadline set large. Use the chosen card style, not the "official form" variant. Tokens are in `build-spec.md`.

## Transparency

"How it works" shows the pipeline, the evaluation results as measured, the guardrails, the costs, the repo link and "Built by Eric". It shouldn't overclaim. The numbers are on `mockups/HowItWorks.dc.html` and come from the frozen eval set.

## Phases

1. Design: done. The boards are in `mockups/`.
2. **Build v1 (guest-only):**
   - the frontend in `web/` and the backend gaps in `screen-api-map.md`;
   - deploy one container with a persistent disk for `var/` and S3 credentials.
   - This is the resume link.
3. Accounts:
   - Google sign-in (Google Identity Services ID token verified by FastAPI);
   - saved homes and issues;
   - per-account caps.
4. Later: leases (homes become visible), and anything proactive beyond in-app status.

## Open

- Hosting choice (Fly.io with a volume, or similar).
- Escalation timings, from a separate research session.
- The rent-stabilized list ships only if the source's terms allow it. Until then, `rent_stabilized` is `null` in hosted builds, so hide it.
