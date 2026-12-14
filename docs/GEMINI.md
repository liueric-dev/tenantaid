# Gemini 4 capabilities

> **The hackathon record, no longer what runs.** Since Task 004 every model call goes to DeepSeek's `deepseek-flash` through `app/llm.py`; see `docs/tasks/004-move-to-deepseek.md` and `eval/results/deepseek-trial.md`. This page stays as the record of what the hackathon build used.

From the Gemini API docs (https://aistudio.google.com/docs), checked 2026-11-19 and 2026-11-20. "Not stated" means the docs read didn't say. Fuller notes with quotes: `../../gemini4/api-facts.md`.

## The four Gemini 4 models

Shared by all four:
- Input: text, image, video, audio, PDF; Office/OpenDocument files since Nov 18.
- Output: **text only**. No image or audio generation.
- Context 1,048,576 tokens. Output 65,536 by default, up to 1M with long decode.
- **Live API: not supported.**
- Function calling, structured output, code execution, Google Search and Maps grounding, URL context, file search, computer use, Batch. Implicit caching only.

| Model | ID | Docs' positioning | Thinking levels | Price in/out per 1M |
|---|---|---|---|---|
| Carbon | `gemini-4-carbon` | "most capable reasoning model" | low, medium, high | $2 / $10 through Nov 30 |
| Neon | `gemini-4-neon` | "fast end-to-end task completion" | low, medium, high, xhigh | $3 / $15, paid tier only |
| Hydrogen | `gemini-4-hydrogen` | "speed and efficiency for everyday" coding and agents | low, medium, high, xhigh | $1.50 / $7.50, free tier too |
| Argon | `gemini-4-argon` | "efficient" frontier reasoning, faster and cheaper than Carbon | low, medium, high | not stated |

No quality or benchmark comparison between them in the docs.

## Decisions API (`gemini-decision-1`)
- Not described as a Gemini 4 model.
- Input: text, image, audio, video or PDF. Up to 100 MB inline (50 MB PDF), 15 MB per external URL, 262,144-token context shared across input and questions.
- 1 to 1,000 questions per request. Types: `noul` (yes/no probability), `choice` (2 to 255 options), `score` (2 to 255 levels).
- Each answer returns probabilities and a `confidence`. Zero output tokens; billed on input only (price not found).
- Not supported: conversation history, tool calls, YouTube or `gs://` URLs, caching, Batch. v1beta only, SDK 3.2+.
- No latency or accuracy figures published. Docs say to set thresholds from your own labelled examples.
- Rate limits: free 200 RPM; tier 1 1,500 RPM.

## Other models (not Gemini 4)
| Job | Model |
|---|---|
| Live voice / video in | `gemini-3.8-live` (sub-second latency; images up to 1 FPS; function calling) |
| Speech out | `gemini-3.8-flash-tts` (voice design from a description, cloning with consent audio) |
| Transcription | `gemini-3.5-transcribe`, `-live` (voice-driven editing since Nov 17) |
| Images | `gemini-nano-banana-2.1` |
| Video | `gemini-omni-1.2-flash` (15 s clips) |
| Interactive worlds | `genie-4`: GA Nov 19, real-time 24 fps video + audio, Interactions API, paid only |
| Music | `lyria-3.5` |
| Robotics | `gemini-robotics-er-2-preview` (preview) |

## Features released Nov 10 to 19
- Nov 10 Carbon GA · Nov 11 Decisions API · Nov 12 Hydrogen GA · Nov 17 Transcribe voice editing
- Nov 18 Neon GA; Office file input; slicing by page, sheet, cell range or time interval in prompts and function responses
- Nov 19 Genie 4 GA; tool retrieval (preview): load tool schemas on demand

Video details: about 100 tokens/s at default resolution, 1 FPS default (custom up to 24), max 10 videos per request, clip with `start_offset`/`end_offset`. Slicing with the Decisions API is not documented; clip client-side.

## Managed Agents (public preview)
- Hosted Ubuntu sandbox (Python 3.12, Node 22); agents Antigravity (default model Hydrogen, selectable) and Deep Research.
- Custom agents via `AGENTS.md` and `SKILL.md`; remote MCP; custom functions; hooks; network allowlist; credentials injected at egress.
- Scheduled triggers (cron), default 600 s timeout per run. Computer use not supported in Antigravity.
- About 100k to 3M tokens per interaction; sandbox compute free during preview.

## Unknown
- Argon price; free-tier status of Carbon, Neon, Argon
- Decisions API price and latency
- Live API session limits
- Whether Google DeepMind provides credits on the day ("coming soon" in the guide)

## Measured on Nov 21 (`scripts/smoke.py`)

One call each, from a laptop at the venue. Single samples, not averages.

| Call | Time | Notes |
|---|---|---|
| Hydrogen, one photo in, two sentences out | 6.5 s | 1,158 input tokens for a 254 KB photo; 385 thinking tokens at the default level |
| Carbon, text only, one word out | 5.1 s | Mostly fixed overhead at the default thinking level |
| Decisions API, one photo, 3 questions | 1.1–1.3 s | About 1,100 tokens per photo; zero output tokens; each answer has probabilities |
| Managed Agents (Antigravity), fetch one row from NYC Open Data | 20 s | 11,620 tokens; the sandbox reached `data.cityofnewyork.us` with default network settings |

Things the SDK (google-genai 3.6.1) needs that the docs didn't make obvious:
- **The Decisions API and agent environments work only on `v1beta`.** Pass `api_version="v1beta"`; the default version returns 404 for decisions and 400 for an agent's `environment`.
- **Decisions call:** `client.decisions.create(model="gemini-decision-1", api_version="v1beta", input=[{"type": "image", "data": <base64>, "mime_type": "image/jpeg"}], questions={id: {"type": "noul" | "choice" | "score", "instructions": ...}})`. A `choice` question takes `criteria` as a map of option id to description.
- **Agent run:** `client.interactions.create(agent="antigravity-preview-09-2026", input=..., environment={"type": "remote"}, api_version="v1beta")`. `environment` is required.

Explanation step, one finding, low thinking, structured output with quotes (single samples, Nov 21 about 13:45):

| Model | Time | Quotes found word for word in the cited section |
|---|---|---|
| Argon | 10.6 s | 3 of 3 |
| Hydrogen | 17.2 s | 3 of 3 |
| Carbon | 103.8 s | 3 of 3 |

**These timings were taken while the venue network was unreliable, so treat them as rough.** On them, the app uses Hydrogen to describe the photo and Argon to explain the law. The choice is one line in `app/config.py` (`MODEL_EXPLAIN`); re-time before the demo and switch back to Carbon if it is comparable.
The venue network also dropped or stalled some requests (one Decisions call took 33 s against a normal 1 s), so every model call has a time limit and one retry.
