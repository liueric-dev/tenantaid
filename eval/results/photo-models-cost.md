# Photo reading cost: DeepSeek vs Gemini (Task 011 stage 1, 2026-12-16)

> **Partial run, read with care.** Gemini 4 Argon, the hackathon's photo model, is no longer available to new users (404), so Gemini here is Hydrogen. The Gemini key is on Google's free tier (5 requests a minute, 20 a day for Hydrogen): 13 of 20 photos finished before the daily limit, and the free tier bills nothing, so Gemini's cost is computed from its token counts at the paid rate ($1.50 / $7.50 per 1M). On the 13 photos both models finished, with 23 calls each: DeepSeek $0.00143 a photo, Gemini $0.00672, 4.7 times as much. Gemini's seconds include the pacing waits and say nothing about its speed. DeepSeek ran 02:41:55-02:42:30 UTC; Gemini's photos ran 02:44-02:56 UTC.

20 dev photos (an even spread of Task 003's 165), today's photo steps (`pipeline.look`) with the same prompts on both. Run 2026-12-16T02:45:22Z to 2026-12-16T02:55:49Z. Costs are computed from each reply's token counts and the published prices; check them against each provider's billing.

| | DeepSeek `deepseek-flash` | Gemini `gemini-4-hydrogen` |
|---|---|---|
| Calls (failed photos) | 34 (0) | 23 (7) |
| Photos with a proposal (a second look) | 14 | 10 |
| Tokens per photo: input / answer / thinking | 1,901 / 94 / 667 | 2,245 / 102 / 345 |
| Cost per photo | $0.00138 peak, $0.00069 off-peak | $0.00672 standard |
| Cost per photo with a proposal | $0.00170 peak | $0.00732 standard |
| Total for this run | $0.0277 peak | $0.0874 standard |
| Median seconds per photo | 5.98 | 43.58 |

Accuracy on these 20, for reference only (too few photos to judge; draft labels):

| | DeepSeek | Gemini |
|---|---|---|
| Exactly right, tenant says yes to all | 14/20 (70%) | 9/13 (69%) |
| Exactly right, tenant answers truthfully | 18/20 (90%) | 11/13 (85%) |
| Real problems found | 12/15 (80%) | 8/11 (73%) |
