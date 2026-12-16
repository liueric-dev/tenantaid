# TenantAid frontend: build spec

Written Dec 15, 2026, as the hand-off from design to build. The build follows four sources:
- this doc;
- the mockups in `mockups/` (26 boards on 8 pages);
- `screen-api-map.md`, which says what each screen gets from the API;
- `decisions.md`, which says why.

Where the mockups and this doc disagree, this doc wins. Where either one disagrees with the API, `screen-api-map.md` says what's new backend work.

The stack is decided: React + Vite + Tailwind in `web/`, served by the FastAPI container. v1 is guest-only.

## 1. Design tokens

**Colour**

| Token | Hex | Use |
|---|---|---|
| paper | #F2F5F2 | Page background |
| sheet | #FBFCFB | Cards, inputs |
| ink | #1C2A33 | Body text, dark buttons |
| ink-2 | #2C3A42 | Long-form text in cards |
| ink-soft | #3C4C55 | Secondary text (5.9:1 on paper) |
| ink-muted | #4B5B64 / #55656E | Captions only; never below 12px |
| rule | #CDD7D1 | Card borders |
| rule-soft | #DBE3DE / #E3E9E5 | Dividers inside cards |
| control | #7D8D96 | Input and chip borders on light backgrounds |
| control-strong | #66767F | Borders on green panels (keeps 3:1) |
| stamp | #2E6A4E | Primary buttons, selected state |
| stamp-dark | #22513B | Links, text on stamp-tint |
| stamp-tint | #E2ECE6 | Selected chips, tip panels |
| user-bubble | #DFE9E3 | The tenant's messages |
| class A | #3F6E8F | Non-hazardous |
| class B | #8F5C0F (text on tint #7A4E0C) | Hazardous |
| class C | #B42D26 (text on tint #8E231E) | Immediately hazardous, safety alerts |
| amber tint | #F6ECD9, border #E2C99A, text #5C3C08 | "Next step" strips, weak-photo notes, drafts |
| red tint | #F6E1DF, border #E3B3AE | Safety alerts only |

The class colours mean hazard level and nothing else. Colour is never the only signal: every class mark carries its letter.

**Type:** Public Sans for everything; Source Serif 4 only for quoted law and the letter.
- Scale: 34 (phone h1) / 52 (desktop h1), 24–26 (notice headline), 19–22 (card titles), 15–16 (body), 14 (secondary), 13 (captions), 12 (fine print, minimum).
- Weights: 400, 600, 700, 800.

**Shape and space:**
- Radius: cards 12px; buttons 8–10px; chips and pill buttons 22px.
- Page padding: 16px on phone, 24–32px on desktop.
- Vertical gap between thread items: 14px.
- Every tap target is at least 44px tall, links included.

**Motion:** none decorative. A spinner on waiting steps (off under reduced motion); a notice card may fade in when it arrives.

## 2. Layouts

- **Phone:** one column.
  - Header: back, issue title, address line.
  - The thread.
  - The composer pinned at the bottom, with the disclaimer under it.
- **Desktop issue view:** three columns.
  - Left rail: address, "+ New issue", Open and Fixed issues.
  - Chat column: max 720px.
  - Right panel, the issue details: class, deadline, quote, rule line, timeline, documents, building.
- **Desktop first visit:**
  - Question and composer on the left.
  - The sample case open on the right.
  - The numbers band.
  - Footer with "Built by Eric".
- **Case file on desktop:** section list on the left, document on the right, Print and Download PDF.

## 3. Components

Each lists its states and where its data comes from (fields from `/api/analyze` unless noted).

1. **AppHeader**: logo, "How it works" (guest) / avatar (Phase 3).
2. **IssueHeader**: back, title, subtitle ("Most serious (class C) · Apt 4B").
3. **Composer**: photo button, text input, send; disclaimer line. States: idle, sending, offline (message queued, "Waiting to send").
4. **Message**: tenant bubble (right), agent text (left, no bubble).
5. **SuggestionChips**: one primary (filled) at most, the rest outlined. From the agent's `action` and the finding's `next_steps`.
6. **QuestionCard**: title "Confirm what's happening". Groups are rendered from `findings[].questions`:
   - `bool` → choice buttons with `aria-pressed`. Word them as answers, never as double negatives: "Warm, not hot / No hot water at all / Hot only sometimes".
   - `number` → an input with a unit toggle.
     - Temperatures: °F/°C.
     - Mold size, as bins: under 10, 10 to under 30 (about a door), 30 or more, not sure → 5 / 15 / 35 / unanswered.
   - `enum` → choice buttons with plain labels.
   - A help block where a tenant may not know ("No thermometer? Tell me how it feels…").

   One submit: "Check what the law says". It sends `answers` with the same `photo_id`.
7. **NoticeCard**: one component, six variants by `outcome`:
   - `violation`: ClassMark (letter + "Class"), title, class meaning, the tenant's own facts from `facts_used`, DeadlineBlock, QuoteBlock, RuleLine, RightsBlock.
   - `inspector_decides`: ClassMark with A/B/C from `class_options`, "Time to fix, from HPD's notice" per class, actions.
   - `not_landlord_responsibility`: neutral mark, plain explanation, chips ("The caulk is damaged", "How to clean it safely").
   - `no_violation`: neutral mark, why (with live facts such as the outdoor temperature), QuoteBlock.
   - `not_settled`: "?" mark, "The law isn't clear… I won't guess", actions only (log, 311, Legal Aid).
   - `needs_answer`: dashed border, QuestionCard inline, "It could be: …" from `possible_outcomes`.

   Sub-parts:
   - **DeadlineBlock** maps `deadline` to plain language (see the glossary below).
   - **QuoteBlock**: serif, "✓ Quote checked against [citation]" linked to `source_url`.
   - **RuleLine**: "Decided by rule, not AI · rule EO-064", expandable to `facts_used` with their sources.
   - **RightsBlock**: `explanation.tenant_rights` + the legal-aid line.
8. **WaitingSteps**: "Photo saved as evidence / Looking for problems in the photo / Looking up your building". After 10 s, the slow-records note with "Continue without building facts".
9. **AddressCard / BuildingRecord** (`/api/building`): address, built, units, owner, registration, open violations by class (bar + counts), most recent; "Is this your building?" States: found, not found (with a note about the exact house number), records down.
10. **EvidenceList / EvidenceItem**: thumbnail, title, "Taken [date, time]", "Photo's location matches your address · phone camera". A photo with no date asks for a "Date you entered". Add buttons: Take a photo / Choose from library.
11. **PhotoQualityNote** (`photo_quality`): "Good enough to check, weak as evidence" + `retake_requests` + "Add a better photo".
12. **Report311Card**: why 311, the `complaint_311` text, Copy text / Call 311 / 311 online, service request number field.
13. **LetterForm + LetterView** (`/api/letter`): name, apartment, availability, mailing address. The serif letter exactly as returned, Draft badge, Edit / Copy / PDF; "Read it before you send it. It's your letter."
14. **SendStatus**: "Not sent yet / I sent it" (nothing preselected), then date and method; delivery note (certified mail with return receipt, or tracking).
15. **Timeline**: steps done / now ("Now" tag) / future; "If it isn't fixed: Housing Court" with the legal-aid number.
16. **IssueList / IssueRow**: class mark, title, status line, "Next:" strip (amber for an action, grey for waiting). Sorted by urgency (class C first, then by date). Fixed section with reopen.
17. **StatusUpdateBanner**: "New since your last visit" + plain news ("An HPD inspector confirmed your hot water problem…") + actions. From the new HPD-check endpoint.
18. **CaseFileView** (`/api/case-file` markdown, rendered to sections): phone = summary, three stat tiles, accordion sections; desktop = document with section list. Matching violations in other apartments are labelled as such.
19. **Chat replies:**
    - **ChatAnswer**: answer text, QuoteBlock, legal-aid card when the API adds the referral.
    - **FixedReply** (off-topic, not covered): a bordered card.
    - **SafetyAlert**: red tint, the fixed message, Call 911 / Call 311 buttons.
20. **ErrorNotice**:
    - Daily limit and hourly limit, both with "Call 311 to report it now" and the 911 line.
    - Wrong file, offline, address not found.
    - Service down, with "Try again" / "Pick the problem yourself".
    - Never show the API's raw 503 text (it can contain technical names).
21. **Pages**: First visit (phone/desktop), Your issues, Empty home, How it works. Phase 3: SignInSheet, GuestMigration.

## 4. What the browser keeps (guest mode)

One record in localStorage, versioned:

```
{ version: 1,
  home: { address, apartment, bbl, building },          // from /api/building
  issues: [ {
    id, problem_type, title, created_at,
    analysis,            // last /api/analyze response for this finding
    answers,             // what the tenant answered
    photo_ids, evidence: [ { id, taken_at, location_match, entered_date, title } ],
    letter: { text, sent: false | { date, method } },
    complaint_311: { text, number, filed_at },
    status: "open" | "fixed", fixed_at,
    hpd_last_checked, hpd_seen: [violation ids],
    thread: [ { role, kind, payload, at } ]               // what the chat shows
  } ] }
```

Several findings from one report become separate issues sharing the photo id. Opening the app runs the HPD check for open issues and shows a StatusUpdateBanner for anything new.

## 5. Copy glossary

Use these phrasings everywhere; the reviews found the same thing worded several ways.

| Thing | Say | Don't say |
|---|---|---|
| The city agency | "HPD, the city's housing agency" on first use, then "HPD" | HPD unexplained |
| Filing with the city | "Report it to 311" | "report" for anything the app does |
| What the app does | "check", "save", "start an issue" | "reported", "filed" |
| A problem in the app | "issue" | "case" (except "case file") |
| Class in headers | "Most serious (class C)", "Serious (class B)", "Less serious (class A)" | bare "Class C" in headers |
| Class on the notice | "Immediately hazardous", "Hazardous", "Non-hazardous" with the letter | |
| Class B deadline | "30 days from when HPD mails the violation notice" | |
| Class A deadline | "90 days from when HPD mails the violation notice" | |
| Class C mold, pests, lead, window guards | "21 days after HPD serves the notice" | |
| Other class C | "24 hours after HPD's notice" | |
| Heat and hot water | "Must be fixed right away" + "The law gives no grace period. Once HPD posts a violation notice, fines can run every day. For a first violation, the landlord clears them by fixing it within 24 hours and paying $250." | "24 hrs to fix"; "fined for every day" alone |
| Where the decision came from | "Decided by rule, not AI · rule EO-064" | |
| A verified quote | "✓ Quote checked against [citation]" (only next to a quote) | under model-written text |
| Legal help | "A free tenant lawyer can look at your situation: Legal Aid Society 212-577-3300, or Legal Services NYC 917-661-4500, or call 311 and ask for the Tenant Helpline." | "consult a lawyer" |
| Disclaimer | "Information from NYC housing law, not legal advice." | |
| Emergency | "Gas smell, sparks or a ceiling coming down? Call 911." | |
| What the app never does | "TenantAid never contacts your landlord or 311 for you." | |
| HPD records | "HPD's public records show…" + "They can lag a few days." | "HPD hasn't inspected" as fact; "I'll keep track" |
| Photos | "evidence"; "Photo's location matches your address"; "Date you entered" | "proof" |
| Privacy | "The copy the AI reads has its location removed. Your building address is sent when you ask a question or build a case file." | "location is never sent to the AI" |
| The letter | "Read it before you send it. It's your letter." | |
| Buttons | Report it to 311 · Draft the letter · Add a photo · Build my case file · Check HPD's records now · Pick the problem yourself · Not sent yet / I sent it · Edit / Copy / PDF | variants of these |

Voice: the agent speaks as "I", the tenant is "you"; short sentences; no "please", no exclamation marks.

## 6. Build order (Phase 2)

1. Scaffold, tokens, AppHeader, Composer, Message, SuggestionChips; the demo server (`scripts/demo_server.py`, `make demo-api`) as the dev API.
2. Report by text: QuestionCard, NoticeCard (all six variants), DeadlineBlock mapping, AddressCard. Backend: text path, chosen-type path, mold location.
3. Your issues, issue thread, browser state; several findings → several issues.
4. Evidence: upload-only endpoint, evidence copy (under `var/` until step 10; owner's choice, Dec 16), EvidenceList, PhotoQualityNote, reporting with a photo (Task 016).
5. Letter, 311, SendStatus, Timeline; letter inputs (availability, mailing address). Done (Task 017). The page puts the landlord before 311, as HPD and 311 both say; the Letter board's 311-first order for hot water has no source.
6. Case file (phone and desktop).
7. Chat: general-law search, `action` field, ChatAnswer, FixedReply, SafetyAlert.
8. HPD check endpoint and StatusUpdateBanner.
9. Errors and waiting states; How it works; desktop layouts; "mold" spelling in the backend; CORS cleanup.
10. Deploy one container (Fly.io with a volume, or similar) with S3 credentials, moving evidence copies from `var/evidence/` to S3 (`app/evidence.py`); a review pass against this spec.

## 7. Still open

- Escalation timings on the tracking screen wait for a separate research session. Until then, keep the placeholders the mockups show.
- Small branches to settle while building:
  - the anti-scald question for showers;
  - picking another time;
  - what follows "Not sure" on mold size;
  - mapping "how it feels" answers when there's no thermometer.
