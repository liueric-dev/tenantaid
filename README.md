# TenantAid

An advocate for NYC tenants. A tenant takes a photo of a problem in their apartment and gives their address. TenantAid says whether it is a housing violation, quotes the section of NYC law it breaks, gives the violation class and the landlord's deadline to fix it, and drafts the letter to the landlord and the 311 complaint. It also builds a case file from the building's public record.

This repo is the backend, the rules and the evaluation: the law text, the decision matrix, the API, and the frozen test set that measures the photo pipeline. It started from the Gemini 4 NYC Hackathon build (November 21, 2026), which stays as it was in [liueric-dev/gemini4-nyc](https://github.com/liueric-dev/gemini4-nyc), with its web screens.

## How it works

| Step | Who does it | What happens |
|---|---|---|
| Propose | DeepSeek **deepseek-flash** | Looks at the photo and says which of eight housing problems it shows, with a description of each |
| Second look | DeepSeek **deepseek-flash** | Made only when something was proposed. One call confirms wall and ceiling damage and peeling paint (yes or no; the other types are kept as proposed), reads facts from the photo such as mould size and which pest, and answers four photo-quality questions. If the photo isn't sharp, close enough or showing scale, the tenant is asked for a better one |
| Video | Code | A clip is cut into stills, about one every 3 seconds. Each goes through the steps above, and a problem is reported only if two or more frames confirm it, shown at a frame judged good enough for evidence |
| Building facts | Code, NYC Open Data | The address gives year built, units, building type and open HPD violations |
| Decide | Code, no model | The problem type and the facts select a row of a 92-row decision matrix: class, deadline, law sections. If a fact is missing, the app asks the tenant |
| Explain | DeepSeek **deepseek-flash** | Writes the tenant's rights and the landlord's duties from only the law sections for that row |
| Check | Code and DeepSeek | A quote is kept only if it appears word for word in the cited section and a second call agrees it supports the claim |
| Letter | Code | Fills in a letter to the landlord and a 311 complaint from the checked results |
| Case file | Code, NYC Open Data, and one DeepSeek call | Code pulls the building's HPD record, matches the tenant's problems to violations on file, checks deadlines, counts neighbours' complaints and writes the file. The model writes only the summary and picks the next step; a summary with a number that isn't in the facts is replaced by a template |

Every model call goes through `app/llm.py` to one model, `deepseek-flash`, with thinking low for photos and off for text. It replaced Gemini (Argon and the Decisions API) in Task 004 because it costs far less, at some loss of accuracy on photos (see The evaluation). Its base URL is one setting in `app/config.py`, so it can move to another host serving the same model.

No model writes the class or the deadline. Code reads them from the decision matrix, using facts from the photo, the building record and the tenant's answers. The matrix was built from the text of the Housing Maintenance Code and HPD's own violation records.

## Run it

Needs Python 3.12 with [uv](https://docs.astral.sh/uv/), and `ffmpeg` for video.

```
make setup              # install dependencies
cp .env.example .env    # then add DEEPSEEK_API_KEY and NYC_OPENDATA_APP_TOKEN
make db                 # build var/tenant.db from data/
make dev                # API on http://localhost:8000 (docs at /docs)
make test               # no network needed
```

To host it, build the `Dockerfile`. One container serves the API and builds the database from `data/`. Set `DEEPSEEK_API_KEY` and `NYC_OPENDATA_APP_TOKEN` in the host's settings. `LIMIT_ANALYZE_PER_HOUR` (default 300) and `LIMIT_CASE_FILES_PER_HOUR` (default 30) cap the calls that cost money.

## The evaluation

The photo pipeline is scored against a frozen test set: 179 photos and 24 videos whose labels were reviewed by hand and frozen with checksums on November 21, 2026, before any app code existed (`data/media/review/freeze.json`). 90 items show no problem or a look-alike, so false alarms are measured. The baseline is a single model call.

| Frozen test set, run once each | DeepSeek `deepseek-flash` (now, Dec 14) | Gemini, Argon + Decisions API (hackathon, Nov 21) |
|---|---|---|
| Photos exactly right | **119 of 175 (68%)** | 147 of 175 (84%) |
| Real problems found | 79 of 98 | 85 of 98 |
| Wrong reports | 50 | 27 |
| False alarms on photos with no problem | 13 of 66 | 4 of 66 |
| False alarms on look-alikes | 10 of 24 | 3 of 24 |
| Videos exactly right | **18 of 22**, no false alarms on clips with no problem | 17 of 22, none |
| Cost | about $0.0013 a photo, $0.01 a clip (peak prices; half off-peak) | not measured |
| Median time to read a photo | 4.4 s | 6.2 s |

**The move to DeepSeek lost 28 photos.** Of the 33 photos only Gemini got right, 28 come from DeepSeek reporting a problem that isn't there, most often a smoke or CO detector, peeling paint or a leak, and 9 from missing one (4 do both). DeepSeek got 5 right that Gemini missed. The yes/no check on wall damage and peeling paint gained one photo over the proposals alone (118). Practice photos had put the gap at about 8 points; on the test set Gemini did better than on practice photos, so the gap is 16. The owner chose DeepSeek for cost, for a low-traffic demo (`eval/results/deepseek-trial.md`). Full results are in `eval/results/`, the Gemini runs in `eval/results/gemini/`; scoring rules are in `data/media/review/scoring-rules.md`.

```
uv run python eval/run.py --set dev --limit 220    # practice photos (model calls)
uv run python eval/run.py --set test --only system # the frozen test set (model calls)
uv run python eval/run_video.py --set test         # the reviewed test clips (model calls)
uv run python eval/report.py                       # write eval/results/ from cached results (no calls)
uv run python eval/run_explain.py                  # are the explanations' quotes word for word? (model calls)
uv run python scripts/smoke.py                     # one photo call and one text call
```

Use it whenever the model or a prompt changes: try the change on dev photos first, then run the test set once. Don't edit the frozen files: `data/media/review/decisions.json`, `review_set.json` and `scoring-rules.md`.

**What is and isn't committed.** The manifest (source, licence, checksum and draft labels for all 1,319 items), the frozen labels and the 80 redistributable samples in `data/media/samples/` are in git. The full media (`images/`, `videos/`, `local/` with unsure licences, `fallback/` with copyrighted contractor photos) and the cached model results (`var/eval/`) are git-ignored and exist only on the machine where the data was collected. Of the 203 test items, 88 are in `local/`. `fallback/` is never in the headline numbers; it backs a side check on mould size, using contractor jobs with a stated area.

## Where things are

| Path | What |
|---|---|
| `app/pipeline.py`, `app/video.py` | The pipeline: propose, second look, decide, explain, check. Video is cut into frames |
| `app/llm.py` | The model client: every model call, the JSON check and retries, token and cost records |
| `app/db.py`, `app/rule_conditions.json` | The decision matrix lookups and the conditions that select a row |
| `app/thresholds.json` | How many questions to ask, and how many video frames to read and require |
| `app/building.py`, `app/weather.py` | Address to building facts; the outdoor temperature the heat rules need |
| `app/letter.py` | The letter and 311 drafts |
| `app/case_file.py`, `app/hpd_record.py` | The case file, and the building's HPD record it is built from |
| `scripts/build_db.py` | Builds the SQLite database from `data/` |
| `eval/` | Baseline, scoring, results (the Gemini-era results are in `eval/results/gemini/`) |
| `docs/plan.md` | The system design, from the hackathon plan |
| `docs/api.md`, `docs/sample-response.json` | What the backend returns |
| `docs/decision-matrix.md` | The decision matrix, readable (generated by `scripts/render_decision_matrix.py`) |
| `data/problem-map/` | The decision matrix (`expected-outcomes.csv`), problem types and escalation paths |
| `data/law-nyc/`, `data/law-state/` | The law text: NYC Housing Maintenance Code, HPD rules, Admin Code Title 26, state and federal law |
| `data/open-data/` | HPD violation types and classes, complaint categories, endpoint docs, demo buildings |
| `data/media/` | The test set: manifest, frozen review labels, scoring rules, redistributable samples |
| `data/SUMMARY.md` | What was collected, the gaps, and the open questions |

## Working in this repo

- `data/problem-map/expected-outcomes.csv` is the source of truth for classes and deadlines. It is still a draft: 41 of 92 rows are settled. After changing it, run `make db` and `scripts/render_decision_matrix.py`.
- Some data exists only on the machine where it was collected and is git-ignored: every `data/*/local/` folder (secondary sources, nyc.gov process pages, the rent-stabilized building list, test media with unsure licences), the full test media, the cached eval results in `var/eval/`, and `.env`. Without the rent-stabilized list the app can't say whether a building is rent-stabilized.
- `data/README.md` is the original collection spec, kept as a record.
- Don't commit `.env` or any `local/` folder.

## Sources and credits

- Law text: NYC Administrative Code and Rules (American Legal Publishing), New York State law (NY Senate Open Legislation), federal regulations (eCFR). Public law, collected November 21, 2026.
- Building and violation data: NYC Open Data (HPD, Department of City Planning), NYC GeoSearch. Free to use under NYC Administrative Code § 23-502.
- Rent-stabilized buildings: NYS Homes and Community Renewal 2025 building registration file, published by the NYC Rent Guidelines Board.

TenantAid helps a tenant organise evidence and understand the law. It is not legal advice, and it never sends anything on the tenant's behalf.
