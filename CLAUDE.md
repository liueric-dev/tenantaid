# TenantAid: notes for Claude Code

TenantAid is an advocate app for NYC tenants. The backend is FastAPI with Python 3.12 and uv, and uses SQLite. The frontend is being built now in `web/`, with React, Vite, Tailwind 4 and TypeScript. The owner is Eric (liueric-dev). It's a resume project, so the code and the UI are both meant to be read.

## Where things are

- `app/`: the API.
  - `main.py` has the routes and caps.
  - `pipeline.py` handles analyze and ask.
  - `llm.py` makes every model call (DeepSeek `deepseek-flash`).
  - `letter.py` and `case_file.py` build the letter and the case file.
  - `building.py` and `hpd_record.py` fetch NYC Open Data.
- `docs/api.md`: the API contract. Update it when you change an endpoint.
- `docs/frontend/`: the frontend spec. **Read `build-spec.md` first.**
  - `screen-api-map.md` says what each screen uses and lists the new backend work.
  - `decisions.md` says why.
  - `mockups/` holds the 26 design boards (HTML with inline styles; see `mockups/README.md`).
  - Where the mockups and `build-spec.md` disagree, the spec wins.
- `docs/tasks/`: one write-up per past backend change. Follow that pattern for sizeable backend work.
- `data/problem-map/`: the decision matrix and the pre-written explanations.

## Running it

```
make setup && make db        # once (var/tenant.db)
make demo-api                # API on :8000 with the model and city records stubbed; no keys needed
make web                     # frontend on :5173, proxies /api to :8000
make test                    # backend tests, no network (145 pass)
cd web && npm run build      # type-check and build the frontend
```

`scripts/demo_server.py` runs the real app with fixed answers in place of the model, NYC Open Data and the weather.
- The sample photos in `web/public/samples/` get the readings written for them. Any other upload reads as mold of unknown size.
- Its building facts are made up and must never be presented as real records.
- When you add a backend path that calls the model (for example the text path), stub it in the demo server too, so the frontend works without keys.

`make dev` runs against the real model and needs `.env` (`DEEPSEEK_API_KEY`, `NYC_OPENDATA_APP_TOKEN`). Never commit `.env`, `var/` or anything under `data/*/local/`; the repo is public.

## Rules

- **Code decides the class and deadline, never the model.** Don't change the decision matrix, `decide()`, or the law text to make a screen easier. If a screen needs something the API doesn't return, add it to the API.
- **Legal copy is checked, not written from memory.**
  - Quotes shown to tenants come from the API's `citations` (checked word for word) or from the law text in `var/tenant.db`.
  - Deadlines and phone numbers use the glossary in `build-spec.md` section 5.
  - If you need new legal wording, find the source in the repo and say where it came from.
- **Use the copy glossary** (`build-spec.md` §5).
  - "issue", not "case" (except "case file").
  - "report" only for 311.
  - Spell it "mold", not "mould".
  - "Information from NYC housing law, not legal advice."
  - Never say the app contacts the landlord or 311.
- **Keep the guardrails:** the per-client caps, the $10/day dollar cap, the chat safety check in front of everything, fixed replies (never model text) for off-topic, not covered and safety messages, the 256 KB body limit, and metadata stripping on the copy the model sees.
- **Never show the API's raw 503 text.** The frontend has its own messages (`build-spec.md` component 20).
- **Accessibility:**
  - Tap targets are at least 44px.
  - Colour is never the only signal; class marks carry their letter.
  - Choice buttons use `aria-pressed`.
  - Focus is visible, and reduced motion is respected.
- **Tests:** add backend tests for new endpoints and paths, and keep `make test` green. Run `npm run build` before you call frontend work done.
- **Work on a branch,** with small commits named for what changed. Don't push to `main` unless Eric asks.

## Build order

`build-spec.md` §6 gives the order. In brief:
1. Scaffold and chat shell.
2. Report by text, with the notice card.
3. The issues list and browser state.
4. Evidence.
5. Letter and 311.
6. Case file.
7. Chat answers.
8. HPD check.
9. Errors, How it works and desktop.
10. Deploy.

At the end of each step, check the screens against the matching mockups at 390px and 1440px.
