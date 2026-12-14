# Task 006: A daily spend cap, and caps per client

## Why

Task 005 set count caps that are shared by the whole app (photos 5 an hour and 25 a day, and so on). One busy person
can use up the day for everyone. Moving the caps to each client fixes that, but then the total spend grows with the
number of clients. So a dollar cap on the whole app's model spend per day becomes the backstop.

This is the usual pattern: per-user limits for fairness and abuse, plus a global spend counter that stops model calls
once the day's total passes a set amount. Free tiers elsewhere are tighter than our chat cap: ChatGPT and Claude
reportedly allow roughly 10 to 40 messages per 5 hours, Perplexity 5 Pro searches a day.

Typical cost of one tenant's day (5 photos, 10 chat questions) is about $0.03 at peak prices. So $10 a day covers
roughly 300 such tenants.

## What to build

1. **A daily spend cap on model calls.**
   - `LIMIT_USD_PER_DAY`, default `10`.
   - The day runs midnight to midnight, New York time.
   - Every model call's cost is added to the day's total when it returns, at DeepSeek's **peak** prices, so the total
     never undercounts (off-peak calls are counted at twice their price).
   - The check is in `llm.generate_json`, before the request is sent. When the day's total has reached the cap it
     raises `BudgetReached` and sends nothing.
     - Code that catches model failures to carry on (the second look, the note reader, the support check) must let
       `BudgetReached` through, so a request doesn't quietly return a weaker answer. The case file's summary may
       fall back to its template as it does today, since that costs nothing.
     - The API answers `BudgetReached` with 503, a `Retry-After` header until midnight New York time, and the text
       "TenantAid has reached its limit for today. Try again tomorrow."
   - A request that makes no model call still works after the cap: a follow-up answer on a saved reading, an
     explanation read from `explanations.json`, a letter.
   - Calls already in flight finish and are counted. At most a video's frame calls can pass the cap at once (about
     $0.014).
   - The day's total is kept in `var/runtime.db`, in a new table `spend (day TEXT PRIMARY KEY, usd REAL)`, so a
     restart doesn't reset it. This is the only stored field added.
2. **Count caps per client, not for the whole app.**
   - A client is identified by its IP address, through one function (`client_key(request)`), so a later account id
     can replace it in one place.
     - Behind the host's proxy, the IP is the left-most address in `X-Forwarded-For` only when
       `TRUST_PROXY=1`. Otherwise it's the connection's address. Without that setting anyone could send a fake
       header and get fresh caps.
     - An account id sent by the frontend is **not** used: there is no sign-in yet, so an unverified id would let
       anyone get fresh caps by changing it. It is used once accounts are verified (not in this task).
   - Same kinds, same environment variables, now per client. Defaults:
     - photos 5 an hour and 25 a day;
     - videos 2 and 4;
     - case files 2 and 4;
     - chat questions **20 and 100** (down from 60 and 300).
   - The app-wide count caps go: the dollar cap replaces them.
   - Old entries are pruned so memory stays bounded (a client with nothing in the last 24 hours is dropped).
   - The 429 text says "you've reached" rather than "this demo has reached".
3. **Docs.** README: the caps table (per client), the dollar cap, and the worst day: about $0.58 for one client at
   every cap, and $10 for the app. `docs/api.md`: the 503 and `TRUST_PROXY`.

## Known limits

- Clients sharing an IP share caps: a building's wifi, a mobile carrier's shared address. The dollar cap still holds.
- The host's disk: if the container's `var/` is wiped on each deploy, the day's total resets on deploy. That needs a
  persistent disk on the host, which is part of the hosting decision, not this task.

## Tests

Offline, with the model stubbed and `runtime.db` in a temporary directory:
- a call that would start after the day's total reaches the cap raises `BudgetReached` and sends no request;
- the total adds each call's cost at peak prices, and a new New York day starts from zero;
- the total survives a restart (read back from the table);
- `BudgetReached` inside the second look, the note reader or the support check fails the request with 503, and the
  case-file summary falls back to its template;
- a follow-up on a saved reading still answers after the cap;
- each kind's hourly and daily cap applies per client: one client at its cap gets 429 while another is served;
- `X-Forwarded-For` is used only with `TRUST_PROXY=1`;
- idle clients are pruned.

## Out of scope

Accounts and sign-in, spend per client in dollars, alerts when the cap is near, a spend figure on `/api/health`, and
the hosting decision. Any of these can be proposed as a later task.

## Done when

- `make lint` and `make test` pass.
- README and `docs/api.md` are updated.
- On the dev server, using a throwaway `runtime.db` (not the one in `var/`): with `LIMIT_USD_PER_DAY=0.002`, the first
  photo is answered, the next new photo gets 503, and a follow-up answer on the first still works. (The cap is checked
  before each call, so it has to fit one whole photo: a photo with a problem is two calls, about $0.0013 and $0.0006.
  At $0.001 the first call alone reaches the cap, so the second look is refused and even the first photo gets 503.)
