# Task 013: The chat's topic picked by the model

## Why

Task 012 compared four ways to pick which problem types a chat question is about. The owner chose one
`deepseek-flash` call (Dec 15). On 82 frozen test questions:

| | Exactly right | Every topic found, extras allowed | Median time | Cost per question |
|---|---|---|---|---|
| Keywords (`TOPIC_WORDS`, today) | 55 | 43 of 59 | under 1 ms | $0 |
| Model call | 69 | 58 of 59 | 580 ms | about $0.000125 |

- **What the keywords miss.** Typos ("roches"), Spanish ("moho"), indirect wording ("the ceiling is falling down")
  and negation. When they miss, the answer is written from the three general law sections alone, without the law
  for the problem.
- **What the model gets wrong.** Its misses are mostly an extra neighbouring topic, such as radiator and leak for a
  leaking radiator.
- **The cost.** One extra call before the answer: about 0.6 s and $0.000125 a question.

This task puts that call into the chat. Results and the decision are in `docs/tasks/012-topic-routing-comparison.md`.

## What to build

1. **`pipeline.route_topics(question, earlier)`** returns a list of problem-type ids, at most `MAX_TOPICS`, or
   `[]`.
   - One `llm.generate_json` call with thinking off.
   - The prompt and schema measured in Task 012 move from `eval/routing/routers.py` into `app/pipeline.py`. The
     instructions and the 19 types come first, then the earlier questions, then the question.
     `eval/routing/routers.py` imports them from the app, so the measured prompt and the live one can't drift apart.
   - The types are read from the database (`dbm.problem_types`).
   - The topics come back in a fixed order (the order of `TOPIC_WORDS`), so the same topics always give the same
     prompt and DeepSeek's cache still works (Task 010).
2. **`pipeline.ask`** calls `route_topics(question, [the earlier questions])` instead of `topics(...)`. Everything
   after that is unchanged: types already in the case are skipped, and each topic's rows and law go into the answer
   prompt as today.
3. **When the routing call fails.**
   - `llm.BudgetReached` is raised as today: `/api/ask` returns the 503 with `Retry-After`. The answer call would
     fail the same way.
   - Any other failure (`BadReply` after its retries, a timeout) logs a warning and falls back to the keywords
     (`topics`), and the answer goes ahead. `TOPIC_WORDS` stays, only as this fallback.
4. **Caps.** The routing call is part of the chat turn. It doesn't count as a second turn, and there is no new cap.
   Its cost goes into the day's total like every call.

## Measuring it

No pass rule is set in advance: the owner looks at the results and decides.
- **Chat guardrails.** Re-run `eval/run_chat_guardrails.py` once, about $0.05–0.10. Report next to Task 010's run
  (`eval/results/chat-guardrails.md`):
  - each group, handled right;
  - the cost per message and the cache-hit share;
  - the three-message conversation.
  - Task 010 got every group fully right except crisis, 12 of 13: "landlord chaged the locks" was answered as a
    door-lock question.
  - **Shown first:** the crisis group, and for each lockout message, the topics it was routed to and whether it got
    the lockout message. The model routes lockouts to door-lock, so door-lock law sits in front of them: the case
    where Task 010's miss happened.
- **Cost and time per chat message,** from the same run: the routing call's share, and seconds added at the median.

## Tests

Offline, with the model stubbed. The chat tests that stub `llm.generate_json` answer the routing call (schema with
`topics`) and the answer call separately.
- The routing call is made before the answer call, with the earlier questions, and its topics' `<rules>` blocks
  are in the answer prompt.
- A question whose routing returns `["pests"]` gets the pest rules even though no keyword matches ("my apartmnet has
  roches").
- Types already in the case aren't added again.
- The same topics in a different order give the same answer prompt.
- `BadReply` from the routing call falls back to the keywords; `BudgetReached` is raised.
- The routing schema allows only the 19 ids and an empty list.
- The existing tests for `topics` stay, since it is the fallback.

## Out of scope

- Local semantic search, or the combined router (Task 012).
- Folding the routing into the answer call.
- The safety, off-topic and strategy decisions, the answer prompt's instructions, and the quote checks.
- Searching law outside the decision matrix.
- `/api/analyze` and photos.
- The API's response shape.

## Done when

- `make lint` and `make test` pass.
- The guardrail run is committed, with notes.
- README:
  - the chat's step in "How it works" and the Guardrails section say the model picks the topic, with the keywords as
    a fallback;
  - the chat row of the cost table and the worst-case day include the routing call (about $0.0125 more a day at
    100 questions).
- `docs/api.md`: if it states how long a chat answer takes, add the routing call's time.
- On the dev server, with the throwaway `var/` launcher, "my apartmnet has roches" gets an answer that quotes the pest
  law.
- The owner's decision on the guardrail results is recorded here.
