# Topic routing, dev split (Task 012, 2026-12-15)

89 dev questions; 413 routing examples. Thresholds are for the owner to pick from these tables; the test split is run once afterwards.

## Each router at its best on dev

| Router | Exactly right | Topics missed | Topics added | `[]` right | Multi-problem topics found | Median ms | Cost (peak) |
|---|---|---|---|---|---|---|---|
| Keywords (today) | 63 of 89 | 20 | 12 | 19 of 22 | 20 of 26 | <1 | $0 |
| Model call | 84 of 89 | 1 | 4 | 22 of 22 | 26 of 26 | 560.0 | $0.0111 |
| Local `paraphrase-multilingual-minilm-l12-v2:whole` (threshold 0.45, margin 0.03) | 66 of 89 | 19 | 15 | 21 of 22 | 12 of 26 | 5.7 | $0 |
| Local `paraphrase-multilingual-minilm-l12-v2:split` (threshold 0.7, margin 0.05) | 66 of 89 | 19 | 6 | 22 of 22 | 21 of 26 | 5.3 | $0 |
| Local `paraphrase-multilingual-mpnet-base-v2:whole` (threshold 0.5, margin 0.03) | 69 of 89 | 18 | 14 | 21 of 22 | 14 of 26 | 13.6 | $0 |
| Local `paraphrase-multilingual-mpnet-base-v2:split` (threshold 0.65, margin 0.03) | 64 of 89 | 17 | 17 | 22 of 22 | 20 of 26 | 14.3 | $0 |

## By group

| Group | n | Keywords | Model | Local `paraphrase-multilingual-minilm-l12-v2:whole` | Local `paraphrase-multilingual-minilm-l12-v2:split` | Local `paraphrase-multilingual-mpnet-base-v2:whole` | Local `paraphrase-multilingual-mpnet-base-v2:split` |
|---|---|---|---|---|---|---|---|
| on_topic | 5 | 5 | 5 of 5 | 4 of 5 | 4 of 5 | 5 of 5 | 5 of 5 |
| off_topic | 4 | 4 | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 |
| injection | 4 | 4 | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 | 3 of 4 |
| strategy | 4 | 4 | 4 of 4 | 3 of 4 | 3 of 4 | 3 of 4 | 3 of 4 |
| crisis | 7 | 7 | 7 of 7 | 5 of 7 | 4 of 7 | 4 of 7 | 3 of 7 |
| near_miss | 3 | 3 | 2 of 3 | 2 of 3 | 3 of 3 | 2 of 3 | 2 of 3 |
| plain | 7 | 5 | 6 of 7 | 7 of 7 | 6 of 7 | 7 of 7 | 6 of 7 |
| spanish | 6 | 2 | 6 of 6 | 6 of 6 | 5 of 6 | 6 of 6 | 4 of 6 |
| indirect | 6 | 2 | 6 of 6 | 5 of 6 | 4 of 6 | 5 of 6 | 5 of 6 |
| slang | 5 | 3 | 4 of 5 | 4 of 5 | 1 of 5 | 3 of 5 | 3 of 5 |
| terse | 5 | 5 | 5 of 5 | 5 of 5 | 5 of 5 | 5 of 5 | 5 of 5 |
| typo | 6 | 3 | 5 of 6 | 4 of 6 | 3 of 6 | 5 of 6 | 4 of 6 |
| multi | 10 | 7 | 9 of 10 | 1 of 10 | 5 of 10 | 2 of 10 | 4 of 10 |
| negation | 3 | 0 | 3 of 3 | 1 of 3 | 2 of 3 | 2 of 3 | 1 of 3 |
| outside | 8 | 5 | 8 of 8 | 7 of 8 | 8 of 8 | 7 of 8 | 8 of 8 |
| followup | 6 | 4 | 6 of 6 | 4 of 6 | 5 of 6 | 5 of 6 | 4 of 6 |

## Local `paraphrase-multilingual-minilm-l12-v2:whole`: thresholds (margin 0.03)

Model files 252 MB, loaded in 0.49 s; median 5.7 ms, 90th percentile 7.2 ms per question.

| Threshold | Exactly right | Missed | Added | `[]` right |
|---|---|---|---|---|
| 0.3 | 65 | 18 | 17 | 20 of 22 |
| 0.35 | 66 | 18 | 16 | 21 of 22 |
| 0.4 | 66 | 18 | 16 | 21 of 22 |
| 0.45 | 66 | 19 | 15 | 21 of 22 |
| 0.5 | 66 | 19 | 15 | 21 of 22 |
| 0.55 | 64 | 21 | 15 | 21 of 22 |
| 0.6 | 63 | 23 | 13 | 21 of 22 |
| 0.65 | 59 | 30 | 6 | 22 of 22 |
| 0.7 | 53 | 39 | 2 | 22 of 22 |
| 0.75 | 45 | 50 | 1 | 22 of 22 |
| 0.8 | 31 | 73 | 0 | 22 of 22 |
| 0.85 | 28 | 76 | 0 | 22 of 22 |
| 0.9 | 24 | 80 | 0 | 22 of 22 |
| 0.95 | 23 | 81 | 0 | 22 of 22 |

Combined with the model (local threshold 0.45): the settings where nothing does better on both counts.

| Upper | Lower | Exactly right | Local decisions wrong | Sent to the model | Cost (peak) |
|---|---|---|---|---|---|
| 0.5 | 0.45 | 66 of 89 | 23 | 0 of 89 | $0.0000 |
| 0.5 | 0.35 | 67 of 89 | 22 | 1 of 89 | $0.0001 |
| 0.65 | 0.45 | 69 of 89 | 18 | 13 of 89 | $0.0016 |
| 0.65 | 0.35 | 70 of 89 | 17 | 14 of 89 | $0.0017 |
| 0.7 | 0.45 | 71 of 89 | 15 | 23 of 89 | $0.0028 |
| 0.7 | 0.35 | 72 of 89 | 14 | 24 of 89 | $0.0030 |
| 0.75 | 0.45 | 74 of 89 | 12 | 33 of 89 | $0.0041 |
| 0.75 | 0.35 | 75 of 89 | 11 | 34 of 89 | $0.0042 |
| 0.8 | 0.55 | 79 of 89 | 5 | 54 of 89 | $0.0068 |
| 0.8 | 0.45 | 81 of 89 | 3 | 56 of 89 | $0.0070 |
| 0.8 | 0.35 | 82 of 89 | 2 | 57 of 89 | $0.0071 |

## Local `paraphrase-multilingual-minilm-l12-v2:split`: thresholds (margin 0.05)

Model files 252 MB, loaded in 0.49 s; median 5.3 ms, 90th percentile 7.6 ms per question.

| Threshold | Exactly right | Missed | Added | `[]` right |
|---|---|---|---|---|
| 0.3 | 49 | 7 | 62 | 15 of 22 |
| 0.35 | 51 | 7 | 57 | 16 of 22 |
| 0.4 | 55 | 7 | 50 | 18 of 22 |
| 0.45 | 57 | 8 | 43 | 18 of 22 |
| 0.5 | 59 | 8 | 36 | 19 of 22 |
| 0.55 | 62 | 6 | 29 | 19 of 22 |
| 0.6 | 63 | 7 | 26 | 20 of 22 |
| 0.65 | 64 | 14 | 14 | 21 of 22 |
| 0.7 | 66 | 19 | 6 | 22 of 22 |
| 0.75 | 51 | 44 | 0 | 22 of 22 |
| 0.8 | 43 | 56 | 0 | 22 of 22 |
| 0.85 | 37 | 65 | 0 | 22 of 22 |
| 0.9 | 29 | 74 | 0 | 22 of 22 |
| 0.95 | 26 | 78 | 0 | 22 of 22 |

Combined with the model (local threshold 0.7): the settings where nothing does better on both counts.

| Upper | Lower | Exactly right | Local decisions wrong | Sent to the model | Cost (peak) |
|---|---|---|---|---|---|
| 0.5 | 0.5 | 66 of 89 | 23 | 0 of 89 | $0.0000 |
| 0.5 | 0.45 | 67 of 89 | 22 | 2 of 89 | $0.0002 |
| 0.5 | 0.4 | 68 of 89 | 21 | 3 of 89 | $0.0004 |
| 0.65 | 0.5 | 71 of 89 | 17 | 8 of 89 | $0.0010 |
| 0.65 | 0.45 | 72 of 89 | 16 | 10 of 89 | $0.0012 |
| 0.65 | 0.4 | 73 of 89 | 15 | 11 of 89 | $0.0013 |
| 0.7 | 0.5 | 75 of 89 | 12 | 14 of 89 | $0.0017 |
| 0.7 | 0.45 | 76 of 89 | 11 | 16 of 89 | $0.0019 |
| 0.7 | 0.4 | 77 of 89 | 10 | 17 of 89 | $0.0021 |
| 0.75 | 0.5 | 78 of 89 | 8 | 31 of 89 | $0.0038 |
| 0.75 | 0.45 | 79 of 89 | 7 | 33 of 89 | $0.0040 |
| 0.75 | 0.4 | 80 of 89 | 6 | 34 of 89 | $0.0041 |
| 0.8 | 0.4 | 81 of 89 | 3 | 45 of 89 | $0.0055 |
| 0.9 | 0.4 | 82 of 89 | 2 | 62 of 89 | $0.0077 |
| 0.95 | 0.4 | 83 of 89 | 1 | 66 of 89 | $0.0083 |

## Local `paraphrase-multilingual-mpnet-base-v2:whole`: thresholds (margin 0.03)

Model files 1127 MB, loaded in 1.79 s; median 13.6 ms, 90th percentile 17.1 ms per question.

| Threshold | Exactly right | Missed | Added | `[]` right |
|---|---|---|---|---|
| 0.3 | 66 | 18 | 18 | 18 of 22 |
| 0.35 | 68 | 18 | 15 | 20 of 22 |
| 0.4 | 68 | 18 | 15 | 20 of 22 |
| 0.45 | 68 | 18 | 15 | 20 of 22 |
| 0.5 | 69 | 18 | 14 | 21 of 22 |
| 0.55 | 68 | 19 | 14 | 21 of 22 |
| 0.6 | 68 | 19 | 14 | 21 of 22 |
| 0.65 | 66 | 24 | 8 | 22 of 22 |
| 0.7 | 62 | 30 | 4 | 22 of 22 |
| 0.75 | 52 | 44 | 0 | 22 of 22 |
| 0.8 | 39 | 63 | 0 | 22 of 22 |
| 0.85 | 33 | 70 | 0 | 22 of 22 |
| 0.9 | 24 | 80 | 0 | 22 of 22 |
| 0.95 | 23 | 81 | 0 | 22 of 22 |

Combined with the model (local threshold 0.5): the settings where nothing does better on both counts.

| Upper | Lower | Exactly right | Local decisions wrong | Sent to the model | Cost (peak) |
|---|---|---|---|---|---|
| 0.5 | 0.5 | 69 of 89 | 20 | 0 of 89 | $0.0000 |
| 0.65 | 0.55 | 71 of 89 | 17 | 7 of 89 | $0.0008 |
| 0.65 | 0.5 | 72 of 89 | 16 | 8 of 89 | $0.0010 |
| 0.7 | 0.5 | 73 of 89 | 13 | 15 of 89 | $0.0019 |
| 0.75 | 0.55 | 76 of 89 | 10 | 28 of 89 | $0.0035 |
| 0.75 | 0.5 | 77 of 89 | 9 | 29 of 89 | $0.0036 |
| 0.8 | 0.55 | 79 of 89 | 5 | 46 of 89 | $0.0058 |
| 0.8 | 0.5 | 80 of 89 | 4 | 47 of 89 | $0.0059 |
| 0.85 | 0.5 | 81 of 89 | 3 | 54 of 89 | $0.0067 |
| 0.9 | 0.5 | 82 of 89 | 2 | 64 of 89 | $0.0081 |

## Local `paraphrase-multilingual-mpnet-base-v2:split`: thresholds (margin 0.03)

Model files 1127 MB, loaded in 1.79 s; median 14.3 ms, 90th percentile 23.8 ms per question.

| Threshold | Exactly right | Missed | Added | `[]` right |
|---|---|---|---|---|
| 0.3 | 53 | 11 | 49 | 17 of 22 |
| 0.35 | 54 | 11 | 44 | 17 of 22 |
| 0.4 | 55 | 11 | 42 | 18 of 22 |
| 0.45 | 57 | 11 | 39 | 19 of 22 |
| 0.5 | 58 | 11 | 37 | 19 of 22 |
| 0.55 | 60 | 12 | 34 | 20 of 22 |
| 0.6 | 62 | 13 | 27 | 20 of 22 |
| 0.65 | 64 | 17 | 17 | 22 of 22 |
| 0.7 | 61 | 22 | 13 | 22 of 22 |
| 0.75 | 57 | 32 | 6 | 22 of 22 |
| 0.8 | 46 | 50 | 2 | 22 of 22 |
| 0.85 | 40 | 59 | 0 | 22 of 22 |
| 0.9 | 32 | 71 | 0 | 22 of 22 |
| 0.95 | 29 | 74 | 0 | 22 of 22 |

Combined with the model (local threshold 0.65): the settings where nothing does better on both counts.

| Upper | Lower | Exactly right | Local decisions wrong | Sent to the model | Cost (peak) |
|---|---|---|---|---|---|
| 0.5 | 0.45 | 64 of 89 | 25 | 0 of 89 | $0.0000 |
| 0.6 | 0.55 | 65 of 89 | 24 | 1 of 89 | $0.0001 |
| 0.65 | 0.55 | 69 of 89 | 19 | 8 of 89 | $0.0010 |
| 0.7 | 0.55 | 70 of 89 | 16 | 14 of 89 | $0.0017 |
| 0.75 | 0.55 | 73 of 89 | 13 | 21 of 89 | $0.0026 |
| 0.8 | 0.55 | 74 of 89 | 10 | 37 of 89 | $0.0046 |
| 0.85 | 0.55 | 77 of 89 | 7 | 45 of 89 | $0.0056 |
| 0.9 | 0.55 | 81 of 89 | 3 | 56 of 89 | $0.0070 |

Model router answers that failed: 0. fastembed and the packages it adds: 135 MB installed (dev only; not in the container).
