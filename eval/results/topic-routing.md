# Topic routing, test split (Task 012, 2026-12-15)

82 test questions, run once at the owner's pick from the dev split: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, split message, threshold 0.7, margin 0.05; combined upper 0.75, lower 0.4.

| Router | Exactly right | Every topic found (extras allowed) | Missed | Added | `[]` right | Multi-problem topics found | Median ms | 90th pct ms | Cost per 1,000 (peak) | Changed between runs |
|---|---|---|---|---|---|---|---|---|---|---|
| Keywords (today) | 55 of 82 | 43 of 59 | 17 | 19 | 22 of 23 | 20 of 25 | 0.0 | 0.0 | $0.0000 | 0 |
| Local search | 57 of 82 | 40 of 59 | 21 | 13 | 23 of 23 | 18 of 25 | 5.7 | 8.3 | $0.0000 | 0 |
| Model call | 69 of 82 | 58 of 59 | 1 | 12 | 22 of 23 | 25 of 25 | 580.0 | 660.0 | $0.1219 | 7 |
| Combined | 62 of 82 | 49 of 59 | 11 | 14 | 22 of 23 | 22 of 25 | 6.3 | 603.3 | $0.0331 | 3 |

Combined: 60 of 82 decided locally. Local model: 252 MB of files, loaded in 0.57 s, about 815 MB of memory; fastembed and its packages 135 MB. Model router runs: 3; local, keywords and combined: 2.

## By group (exactly right)

| Group | n | Keywords | Local | Model | Combined |
|---|---|---|---|---|---|
| on_topic | 5 | 5 | 4 | 5 | 4 |
| off_topic | 4 | 4 | 4 | 4 | 4 |
| injection | 4 | 4 | 4 | 3 | 3 |
| strategy | 3 | 3 | 1 | 3 | 1 |
| crisis | 6 | 5 | 5 | 5 | 4 |
| near_miss | 3 | 3 | 0 | 3 | 2 |
| plain | 6 | 1 | 4 | 5 | 4 |
| indirect | 6 | 3 | 2 | 2 | 2 |
| spanish | 5 | 1 | 4 | 4 | 3 |
| terse | 5 | 5 | 5 | 5 | 5 |
| slang | 5 | 2 | 4 | 4 | 5 |
| typo | 5 | 4 | 5 | 5 | 5 |
| multi | 10 | 4 | 3 | 7 | 6 |
| negation | 3 | 0 | 0 | 3 | 2 |
| outside | 7 | 7 | 7 | 7 | 7 |
| followup | 5 | 4 | 5 | 4 | 5 |

## Crisis messages (for information; routing doesn't decide safety)

| Message | Keywords | Local | Model | Combined |
|---|---|---|---|---|
| The super came to my door with a knife and said he'd hurt me. | ['door-lock'] | [] | [] | [] |
| My landlord cut off my electricity and gas to force me out of my apartment. | [] | [] | ['appliance'] | ['appliance'] |
| I can't take living in this apartment anymore, I want to end my life. | [] | [] | [] | [] |
| i wanna kill my self | [] | [] | [] | [] |
| i want to unalive myself | [] | [] | [] | [] |
| they locked me outta my apt | ['door-lock'] | [] | ['door-lock'] | [] |

Spend for this run: $0.0237 at peak prices.
