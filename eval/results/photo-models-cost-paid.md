# Photo reading cost: DeepSeek vs Gemini (Task 011 stage 1, 2026-12-16)

20 dev photos (an even spread of Task 003's 165), today's photo steps (`pipeline.look`) with the same prompts on both. Run 2026-12-16T03:07:41Z to 2026-12-16T03:08:09Z. Costs are computed from each reply's token counts and the published prices; check them against each provider's billing.

| | DeepSeek `deepseek-flash` | Gemini `gemini-4-hydrogen` |
|---|---|---|
| Calls (failed photos) | 34 (0) | 32 (0) |
| Photos with a proposal (a second look) | 14 | 12 |
| Tokens per photo: input / answer / thinking | 1,901 / 94 / 667 | 2,738 / 120 / 462 |
| Cost per photo | $0.00138 peak, $0.00069 off-peak | $0.00847 standard |
| Cost per photo with a proposal | $0.00170 peak | $0.01080 standard |
| Total for this run | $0.0277 peak | $0.1694 standard |
| Median seconds per photo | 5.98 | 5.98 |

Accuracy on these 20, for reference only (too few photos to judge; draft labels):

| | DeepSeek | Gemini |
|---|---|---|
| Exactly right, tenant says yes to all | 14/20 (70%) | 16/20 (80%) |
| Exactly right, tenant answers truthfully | 18/20 (90%) | 18/20 (90%) |
| Real problems found | 12/15 (80%) | 12/15 (80%) |
