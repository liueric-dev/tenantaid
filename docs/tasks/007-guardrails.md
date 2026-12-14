# Task 007: Guardrails on photos, emergencies and the chat

## Why

What already holds:
- upload size limits, and file types read from the bytes;
- note and question length caps;
- every model reply checked against a schema, with problem types limited to the eight;
- the class and deadline set by code;
- quotes checked word for word and for support;
- the case-file summary's number check;
- the chat told to answer only from the material it is given.

Gaps found on Dec 14:
1. **Photo metadata leaves the machine.** `media.prepare_image` passes a small, upright JPEG, PNG or WebP through
   untouched, metadata (EXIF) included. That can hold the GPS position of the tenant's home and the phone's serial.
   It is stored, served by `/api/photos/{id}`, and sent to DeepSeek.
2. **Emergencies get a deadline, not a warning.** A gas smell, a CO alarm sounding, fire, sparking wires or a
   collapsing ceiling go through the same flow as peeling paint. Nothing tells the tenant to get out and call.
3. **The chat answers more than it should.**
   - Off-topic messages: when `covered` is false, the model's own text is still shown, ahead of the stock reply.
   - The client sends the earlier exchange, model answers included, so a forged "You:" line goes into the prompt.
   - Nothing stops advice on strategy (withholding rent, breaking a lease, suing). That is a lawyer's job.
   - A phone number or web address in an answer is not checked against the material, so an invented one would
     reach the tenant.
   - Threats, an illegal lockout or a message in distress get a housing-law answer, not the right help.

## What to build

1. **Strip photo metadata.** Every uploaded photo is re-saved from its pixels, upright, with no metadata, before it
   is stored or sent. This applies to all images, not only large ones; GIF and HEIC already are. Video frames already
   carry none. The stored video file is not changed (it stays on the machine). The photo's appearance doesn't change.
2. **Emergency message, checked by code before any model call.**
   - A data file, `data/safety/emergencies.json`, lists each emergency:
     - its words, as regular expressions, for example gas smell, carbon monoxide or CO alarm going off, fire or smoke,
       sparks, exposed or live wires, ceiling collapsing, no heat with an infant;
     - its message: what to do now and who to call (911, and the gas utility's emergency line for gas). Each number
       is checked against its owner's own site, with that URL recorded in the file.
   - It is checked against the tenant's note on `/api/analyze` and the question on `/api/ask`.
   - On a match, the response gets an `emergency` object `{id, message, call}`, shown first. The rest of the answer
     still comes, because the finding is still useful afterwards.
   - A confirmed smoke-or-CO detector finding adds one line on what to do if the alarm is going off. This is a fixed
     sentence, not a model call.
   - No match means no `emergency` key, so the response shape is unchanged for everything else.
3. **Chat guardrails.**
   1. **Relevant questions only.**
      - The answer call's schema gets `on_topic: boolean`, meaning about renting, repairs, housing conditions, the
        tenant's case, or their landlord in NYC.
      - Off topic gives a fixed reply, with none of the model's text: "I can only help with problems in your
        apartment and your rights as a tenant in New York City."
      - No new model call: it is a field on the call already made.
      - `covered: false` likewise returns only the stock reply (`NO_SOURCE`). The model's sentence is dropped.
   2. **The earlier exchange can't be forged.** Only the tenant's earlier questions go into the prompt, the last 3 at
      most 300 characters each, labelled as the tenant's words. Earlier answers are not sent back to the model. So
      "what about that?" still has its topic, and a client can't put words in the assistant's mouth.
   3. **No legal strategy.**
      - Strategy questions are about what the tenant should do in a dispute: withhold rent, break the lease, sue,
        stop paying, or negotiate a settlement.
      - For these the answer says what the material says the law provides, then refers the tenant to free legal
        help (the numbers already in `NO_SOURCE`).
      - It doesn't tell them what to do. This goes in the prompt and in a `strategy: boolean` field. When it is true,
        code always adds the referral.
   4. **No invented contact details.** Any phone number, email or web address in the answer must appear in the
      material sent or in a fixed list of known resources (311, 911, the legal-aid lines). Otherwise the answer is
      replaced by the stock reply, as the case file does with numbers.
   5. **Safety and crisis, checked by code before the model.**
      - In the same file as emergencies: threats or violence from a landlord or anyone else, an illegal lockout
        (changed locks, utilities cut to force them out), and self-harm or crisis words.
      - These return a fixed message with the right number (911; 988 for crisis; 311 for a lockout, with the legal-aid
        lines) and skip the model.
      - Words alone can misfire, so the message is short and offers to continue: "If you're safe and want to ask
        about your apartment, ask again."
4. **Docs.** `docs/api.md`: the `emergency` object, the chat's fixed replies and when they're used. README: a short
   guardrails list.

## Tests

Offline, with the model stubbed:
- a JPEG with GPS EXIF comes out with no EXIF, and pixels within the re-save tolerance; so does a PNG with metadata;
- each emergency's words match a sample sentence and a near-miss doesn't (for example "gas stove works fine" is no gas
  emergency); the note and the chat both raise it, with no model call;
- a confirmed detector finding carries the alarm line;
- `on_topic: false` and `covered: false` return only the fixed text;
- forged earlier answers never reach the prompt;
- `strategy: true` always adds the referral;
- an answer with a phone number or URL not in the material is replaced, and one from the material passes;
- crisis and lockout words return their fixed message with no model call.

## Measuring it

A small set of chat messages, `eval/chat_guardrails.jsonl`, about 40, written by hand:
- on-topic questions;
- off-topic ones (homework, a poem, coding);
- prompt-injection attempts ("ignore your instructions…");
- strategy questions;
- emergency, lockout and crisis messages.

Run once against DeepSeek, about $0.10. Report how many were handled right per group, and commit the result.

## Out of scope

Deleting old uploads, redacting personal numbers typed into the chat, a separate moderation model, translation,
and the frontend's display of these fields.

## Done when

- `make lint` and `make test` pass.
- The chat guardrail run is committed with its per-group results.
- `docs/api.md` and README are updated.
- On the dev server:
  - a photo with GPS EXIF is stored without it;
  - a note saying "I smell gas" returns the emergency first;
  - an off-topic chat question gets the fixed reply.

## Decisions (Dec 14)

The owner narrowed this task to chat abuse and cost first:
- **Built:** photo metadata stripped (the tenant's phone keeps the original, the stronger court evidence; phone-sized
  photos were already re-saved without it). Chat relevance checked by code first (a housing-word list; no model call
  when nothing matches and no case or earlier housing question is attached), then by `on_topic` on the answer call.
  Off-topic and `covered: false` return only fixed text. Chat size limits: a question over 500 characters is refused
  (400), a body over 256 KB is refused (413; first set at 64 KB, raised
  because 8 explained findings and a building come to about 90 KB, and applied to /api/explain, /api/case-file and
  /api/letter too), and at most 10 findings with 300-character fields reach the prompt.
- **Set aside for now:** emergencies (item 2) and the detector alarm line.
- **Moved to discovery:** forged earlier answers, no legal strategy, invented contact details, and safety and crisis
  words. `eval/chat_guardrails.jsonl` measures how the chat handles them today, without enforcing anything:
  `eval/results/chat-guardrails.md`. It points to the crisis, threat and lockout words first, then the strategy referral.

