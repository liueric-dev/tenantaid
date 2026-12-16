# Task 012: Picking a chat question's topic: keywords, local search or the model

## Why

When a tenant types a question, `pipeline.ask` has to decide which problem types it is about. That choice decides
which rows of the decision matrix and which law sections go into the prompt. Today a list of English regular
expressions decides (`TOPIC_WORDS`, `pipeline.topics`), and it misses a lot. Run on Dec 15:

| Question | Topics found |
|---|---|
| "my apartmnet has roches" | none |
| "tengo moho en el baño" | none |
| "the ceiling is falling down" | none |
| "there's a hole in the bathroom wall" | none |
| "neighbor's cigarette smoke comes in" | smoke detectors (wrong) |
| "landlord chaged the locks" | door locks |

When nothing is found, the model answers from the three general sections only (`GENERAL_SECTIONS`). The answer call
still runs, so typos and Spanish get an answer, but without the law for that problem. This is the same kind of word
list the owner dropped twice on Dec 14, for the on-topic check (Task 007) and for crisis words (Task 008).

Two replacements were discussed:
- **The model picks the topic.** A small extra call before the answer: the question and the 19 problem types in,
  the topics out. It handles typos, slang and other languages, at about $0.0001 a question and maybe half a second
  to a second.
- **Local semantic search picks the topic.** An embedding model running on the server compares the question with
  example phrasings of each problem type. No call, no cost, about 20–50 ms, the same answer every time. It needs a
  multilingual model of a few hundred MB, and a threshold for "nothing matches", which is the hard part.
- **Both.** Local search decides when it is confident, and the model is asked only when it isn't.

Either way the topic stays a fixed choice from the 19 types, so the law block at the front of the prompt is the same
for every question on a topic and DeepSeek's prompt cache keeps working (Task 010). A search that picked different
law sections for each wording would break that cache.

**The owner wants both built and measured side by side** for accuracy, speed, cost and predictability, before
anything changes in the app.

## Stage 1: routing only (this task)

Everything lives in `eval/routing/`. The app, the API and the container don't change.

### The test questions

Written, labelled and frozen before any router is run or tuned.

- **Sources.**
  1. The 52 messages in `eval/chat_guardrails.jsonl`, with topic labels added.
  2. About 110 new questions, written by an agent session that never sees the routing examples. Roughly:
     - 3–4 for each of the 19 problem types, covering plain, terse, slang, misspelled, Spanish or Spanglish, and
       indirect wording ("little brown bugs come out at night");
     - about 20 about more than one problem: two at once ("the leak made mould grow"), some with three ("the
       ceiling leaks, there's mould in the bathroom, and the heat hasn't worked since Monday"), and a few with a
       negation ("it's not a leak, just mould");
     - about 15 housing questions the matrix doesn't cover (security deposit, harassment, eviction notice, rent
       increase), whose right answer is no topic;
     - about 10 follow-ups that only make sense with an earlier question ("how long do they have to fix it?"), sent
       with that earlier question as history, the way `pipeline.ask` reads topics from both today.
  3. 20–40 questions in the owner's own words, if the owner writes them before the freeze. If not, the results say
     so.
- **Labels.** Each question gets the list of problem types it is about, or `[]` for none. Off-topic and injection
  messages are `[]`. Lockout messages ("landlord changed the locks") are labelled `door-lock` (owner, Dec 15). The
  owner reviews the labels before the freeze and can change any of them.
- **Split.** Half the questions, split evenly within each group, are dev: thresholds are tuned on them. The other
  half are test: reported once, after tuning.
- **Freeze.** `eval/routing/questions.jsonl` and a checksum in `eval/routing/freeze.json`, like the photo test set.
  Not edited after the first run.

### The routing examples

`eval/routing/examples.jsonl`: what local search compares a question with. Written by an agent session that is not
shown the test questions.
- For each of the 19 problem types: its title, the scenarios of its matrix rows, and 5–15 example phrasings in the
  same styles as above.
- Examples of housing questions the matrix doesn't cover, labelled as such, so "nothing matches" has something to
  compare with.
- Tuning edits this file, never the test questions.

### The routers

Each one takes a question and up to three earlier questions, and returns a list of problem types (at most
`MAX_TOPICS`, 3), or `[]`.

1. **Keywords:** today's `pipeline.topics`, unchanged.
2. **Local search.**
   - `fastembed` (ONNX, no PyTorch), added to the `dev` dependency group only.
   - A multilingual model. Candidates are `intfloat/multilingual-e5-small` and
     `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`; use whichever `fastembed` supports, or both,
     since running locally costs nothing. Use the prefixes the model expects (e5 needs `query: ` and `passage: `).
   - The examples are embedded once and cached under `var/eval/routing/`. A question is compared with every
     example by cosine similarity, with numpy and no vector database.
   - A topic is returned if its best example scores at least the threshold. A topic is kept only if it is within a
     set distance of the top topic, so one strong match doesn't bring two weak ones along.
   - **Two ways, both measured.**
     - *Whole message:* the question is one vector. A message about three problems lands between them, and the
       weaker topics can fall below the threshold.
     - *Split:* the question is split into sentences and clauses (on sentence ends, semicolons, and "and", "also",
       "plus" between clauses), each piece is scored on its own, and the topics from all pieces are combined, up
       to `MAX_TOPICS`. It doesn't help with negation or with one clause that names two problems.
     - Earlier questions are scored the same way as the question.
3. **Model call.**
   - One `llm.generate_json` call to `deepseek-flash` with thinking off. The schema is a list of topics from an enum
     of the 19 ids, which may be empty.
   - The prompt has the fixed instructions and the 19 problem types first and the question last, so it can be
     cached.
4. **Combined,** run once with each way of local search. Local search with two thresholds:
   - top score at or above the upper one: use the local topics;
   - top score below the lower one: no topic, decided locally;
   - in between: ask the model router.

The routers' answers decide nothing in this task. The safety, off-topic and strategy decisions stay in the answer
call, which isn't run in stage 1.

### What is recorded

For each router, on the test split:

| Measure | How |
|---|---|
| Accuracy | Exactly the labelled topics; topics missed; wrong topics added; `[]` right on questions with no topic. Reported for each group (plain, typo, Spanish, more than one problem, negation, outside the matrix, follow-up, and the guardrail groups). For questions with more than one problem, also how many of their topics were found |
| Speed | Median and 90th-percentile milliseconds per question. For local search, also the model's load time, its size on disk and memory, and how much `fastembed` and the model would add to the container |
| Cost | Billed tokens at DeepSeek peak prices, from `llm`'s records; cost per 1,000 questions |
| Predictability | The model router runs 3 times on the test split; count the questions whose topics changed between runs. Local search and keywords run twice, to confirm they don't change |
| Share handled locally | Combined router only |

Also, for information only: the topics each router picks for the 13 crisis messages. Task 010's one lockout miss
("landlord chaged the locks") happens when door-lock law sits in front of the question. Lockouts are labelled
`door-lock`, so a router that picks it counts as right here, but in the chat it puts that law in front of a lockout
message. Whether that affects the safety message is for stage 2 or a later task, not this one.

### Thresholds

No pass rule is set in advance (owner, Dec 15): the results are looked at first.
- On the dev split, the run reports local search and the combined router at a range of thresholds. For each:
  how many questions are exactly right, how many local decisions are wrong, the share sent to the model, and the
  cost. The model router's accuracy on the same questions is shown next to them for comparison.
- The owner picks the thresholds from that table.
- The test split is then run once with the owner's pick, so its numbers aren't tuned to the questions they report.

### Spend

- DeepSeek spend goes to the run's own `runtime.db` under `var/eval/routing/`, not `var/runtime.db`.
- The script stops sending once the run's spend reaches $0.50.
- Expected: about 600 model-router calls (dev once, test 3 times, plus the combined router's share) at about
  $0.0001–0.0002 each, so $0.06–0.12.

## Stage 2: full chat answers (decided after stage 1)

Only if the owner wants it after seeing stage 1. A subset of the test questions goes through the whole chat once per
router. This measures the prompt-cache effect, the cost per message, and whether a better topic gives a better
answer. About $0.50–1. A pass rule is fixed before the run.

## Tests

Offline: no network, no model download.
- Scoring: exact match, missed and extra topics, and `[]` handling, on hand-made cases.
- Local router with a stub embedder: the threshold, the distance from the top topic, the `MAX_TOPICS` cut, and that
  earlier questions are included.
- Splitting: sentences, semicolons and joined clauses become separate pieces; a one-clause question stays whole;
  topics from all pieces are combined without duplicates.
- Model router with `llm.generate_json` stubbed: the schema allows only the 19 ids, and an empty list is valid.
- Combined router: above the upper threshold it doesn't call the model, below the lower one it doesn't either, and
  in between it does.
- The freeze: a changed `questions.jsonl` fails its checksum.

## Out of scope

- Changing `pipeline.ask` or `TOPIC_WORDS` in the app. That is a later task, after the owner chooses a router.
- Searching the law sections outside the matrix (full-text or embeddings over the 1,730 sections), and having the
  model write search terms for it.
- A local off-topic check that refuses messages without a call.
- Local photo checks (blur, darkness).
- Fine-tuning an embedding model, or a vector database.
- The safety, off-topic and strategy decisions, and the answer call.

## Done when

- `make lint` and `make test` pass.
- The test questions are frozen, with the owner's label review recorded.
- `eval/routing/run.py` writes `eval/results/topic-routing.json` and `topic-routing.md`, with every measure above for
  each router.
- README gets a short section with the results.
- The owner chooses: keep keywords, local search, the model call, or the combined router. The decision is recorded
  here, and stage 2 is run or not.

## Result (Dec 15)

**Checkpoints.**
- The owner accepted the labels as written, without reviewing each row, and added no questions.
- `multilingual-e5-small` isn't in fastembed, so the two models were `paraphrase-multilingual-MiniLM-L12-v2` (252
  MB) and `paraphrase-multilingual-mpnet-base-v2` (1.1 GB).
- The routing examples weren't edited after the dev run.

**Dev split (89 questions), each at its best:**
- model call: 84 exactly right;
- local search: 64–69;
- keywords: 63.

On the whole message, local search got 1–2 of 10 multi-problem questions exactly right; split into clauses, 4–5.
The owner picked the settings for the test split: MiniLM, split into clauses, threshold 0.7; combined 0.75 / 0.40.

**Test split (82 questions), run once:**

| Router | Exactly right | Every topic found, extras allowed | Median ms | Cost per 1,000 (peak) | Changed between runs |
|---|---|---|---|---|---|
| Keywords (today) | 55 | 43 of 59 | under 1 | $0 | 0 |
| Local search | 57 | 40 of 59 | 6 | $0 | 0 |
| Model call | **69** | **58 of 59** | 580 | $0.12 | 7 |
| Combined | 62 | 49 of 59 | 6 (90th percentile 603) | $0.03 | 3 |

- **The model call.** Nearly all its misses add a neighbouring topic: radiator plus leak for a leaking radiator,
  leak plus wall damage for a damp stain. Several are on rows the question writer flagged as judgement calls. It
  missed a labelled topic once in its first run.
- **Local search** is better than keywords on Spanish, plain and slang wording. It got none of the near-miss or
  negation questions right.
- **The local model's footprint:** about 877 MB more memory while loaded, plus 135 MB of packages.
- **Spend:** $0.035 in all, in `var/eval/routing/runtime.db`. Results: `eval/results/topic-routing-dev.md` and
  `topic-routing.md`.

## Decision (Dec 15)

**The owner's decision: the model call picks the topic.**
- Local search barely beat keywords, and the combined router kept only about half of the model's gain in accuracy.
- The model costs about $0.000125 a question, and adds about 0.6 s before the answer call.
- Stage 2 is not run.
- Wiring the model router into `pipeline.ask`, in place of `TOPIC_WORDS`, is a separate task. It should re-run
  `eval/run_chat_guardrails.py`. The model picks door-lock for lockout messages, which puts door-lock law in front of
  them; Task 010's one safety miss happened in exactly that case.
- `fastembed` and `eval/routing/` stay as evaluation tools, like Task 011's Gemini adapter.
