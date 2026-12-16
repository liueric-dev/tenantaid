# Task 011: Gemini vs DeepSeek for reading photos

## Why

The owner is weighing moving photo (and video frame) reading back to Gemini, with chat and text staying on DeepSeek.

**What the earlier runs showed, on the frozen test set of 175 photos:**
- Exactly right on their own: Gemini 147 (Nov 21, Argon + Decisions API), DeepSeek 119 (Dec 14).
- Replayed from the saved answers with today's tenant confirmation (no new calls):
  - exactly right if the tenant answers truthfully: Gemini 163, DeepSeek 158;
  - questions about problems that aren't there: Gemini 32, DeepSeek 53;
  - real problems found: Gemini 85, DeepSeek 81.

**What isn't known:**
- Gemini's cost per photo. It was never measured.
- Its price per token. Sources found on Dec 15 disagree: Argon is $2 / $10 per million tokens at the intro rate and $4 / $20 after it.

## Stage 1: cost (this task)

- **Photos.** 20 of the 165 dev photos saved by Task 003, an even spread: every 8th, in id order. The frozen test set is not used.
- **What each model runs.** Today's photo steps, `pipeline.look`: the proposal, then the second look when something is proposed. Both models get the same prompts and schemas.
  - DeepSeek: as the app runs it.
  - Gemini: `gemini-4-argon` with thinking low, through an adapter in `eval/` that is called like `llm.generate_json`.
  - The app itself doesn't change.
- **What is recorded.**
  - For each photo and model: tokens in, out and thinking; cost; seconds; and the answers.
  - Gemini's cost at both rates, until Google's page settles which applies. DeepSeek's at peak and off-peak.
  - The run's start and end times, so the owner can check them against each provider's billing.
- **Accuracy.** Reported, but marked as too few to judge. It decides nothing.
- **Spend.**
  - Gemini spend is not counted in the app's daily cap.
  - DeepSeek spend goes to the run's own `runtime.db`, not `var/runtime.db`.
  - The script stops sending once Gemini's spend at the higher rate reaches $1.
  - Expected: about $0.03 for DeepSeek and $0.25–0.55 for Gemini.

## Stage 2: accuracy (decided after stage 1)

Only if the owner wants it after seeing the cost: all 165 dev photos, with a pass rule fixed before the run.

## Out of scope

- Changing the app's model.
- Video.
- The Decisions API: the tenant's confirmation replaced its cut-offs in Task 005.
- Other providers.

## Stage 1 result (Dec 16)

- **Argon is gone.** `gemini-4-argon` returned 404: "no longer available to new users". The owner chose `gemini-4-hydrogen`, which scored the same on the 165 dev photos (128 against Argon's 129, with the Decisions API). Its price is $1.50 / $7.50 per 1M tokens, one rate (third-party listings, Dec 16).
- **The Gemini key is on the free tier.** Hydrogen allows 5 requests a minute and 20 a day there, and the free tier bills nothing. The run was paced to stay under the per-minute limit, and 13 of 20 photos finished before the daily limit. The other 7 failed with no answer and are left out.
- **Cost on the 13 photos both models finished,** 23 calls each:

  | | DeepSeek | Gemini Hydrogen |
  |---|---|---|
  | Cost per photo, peak / paid rate | $0.00143 | **$0.00672** (4.7 times) |
  | Tokens per photo: input / answer / thinking (DeepSeek over all 20) | 1,901 / 94 / 667 | 2,245 / 102 / 345 |

  Gemini's cost comes from its reported token counts times the paid rate. With nothing billed, it can't be checked against an invoice until billing is on.
- **What it would mean for the app.** At 4.7 times the cost, photos would go from about $0.0013 to about $0.0065 each. A typical tenant day (5 photos) would add about $0.026, and the $10 daily cap would cover fewer tenants. Video frames would scale the same way: about $0.0075 a clip now, roughly $0.035.
- **Speed and accuracy can't be read from this run.** Gemini's times include the pacing waits, and 13 photos are too few to judge accuracy. The results file is `eval/results/photo-models-cost.md`.
- **Stage 2,** if wanted, needs billing on the Gemini key: about $1.10 for the 165 dev photos at this cost per photo, and minutes rather than days of free-tier limits. Production would need the paid tier anyway, because the free tier's terms let Google use what is sent.

### The billed run (Dec 16, 03:07:41–03:08:09 UTC)

- **The setup.** The owner switched to a Gemini key on the paid tier. Eight calls at once all went through, where the free tier allows 5 a minute, so the key is billed. The same 20 photos then went to Hydrogen fresh (`--tag paid`). DeepSeek's saved results were reused, so DeepSeek wasn't called again.
- **All 20 photos finished:** 32 calls, no retries.

| All 20 photos | DeepSeek | Gemini Hydrogen |
|---|---|---|
| Cost per photo, peak / paid rate | $0.00138 | **$0.00847** (6.1 times) |
| Cost per photo with a proposal | $0.00170 | $0.01080 (6.4 times) |
| Tokens per photo: input / answer / thinking | 1,901 / 94 / 667 | 2,738 / 120 / 462 |
| Median seconds per call | 2.9 | 3.2 |
| Total | $0.028 (billed: $0.03) | $0.169 computed |

- **Why the cost is higher than the free-tier run.** Gemini's cost per photo is higher here than the 13-photo figure ($0.0067). This run includes the 7 photos the free tier didn't finish, and Gemini counts more input tokens per photo than DeepSeek does.
- **What it would mean for the app.**
  - A photo would cost about $0.0085 instead of $0.0013.
  - A typical tenant day (5 photos) would cost about $0.035 more.
  - Video clips would go from about $0.0075 to roughly $0.046, if frames switched too.
  - Stage 2 (165 photos) would cost about $1.40 on Gemini.
- **Checking against the bill.** Gemini's $0.169 is computed from the reported tokens at $1.50 / $7.50 per 1M, and is to be compared with the owner's Gemini bill once it updates. The tier checks before the run add about $0.01. Accuracy on 20 photos is for reference only: on these 20, both models get 18 exactly right with a truthful tenant.
- **Billed (owner, Dec 16).**
  - Gemini reached **$0.20** after a lag. An hour in, it read $0.04. The computed figure was $0.18 ($0.169 for the run, about $0.01 for the 11 tier-check calls), so the bill came in about 10% above it.
  - DeepSeek billed $0.03 against $0.028 computed.
  - Per photo as billed: DeepSeek about $0.0015, Gemini about $0.0085–0.010, roughly 6–7 times.

## Decision (Dec 16)

**The owner's decision: DeepSeek stays for photos, for this app as it is now.**
- Gemini Hydrogen costs about 6–7 times as much per photo, as billed.
- With the tenant's confirmation, the accuracy gap on record is about 3 points on the frozen test set (163 against 158 of 175).
- Stage 2 is not run.
- The evaluation-only Gemini adapter and the comparison script stay in `eval/`, in case the question comes back: for example, if traffic, prices or the accuracy gap change.
