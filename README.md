# Soultied Stage 2: the Second Seat Engine

**Don't acquire users. Complete rooms.**

The case's biggest leak is rooms where one person has moved in and the other hasn't. This engine listens to Soultied's product events (the starter-pack shape on case page 11). It helps the person who built the room bring their person in, then makes the first week together feel good. A person approves every piece of wording before anything can be sent.

> All user data here is mocked from the case's illustrative numbers. This is not a live integration with Soultied.

## Submission documents

- [docs/RUNSHEET.md](docs/RUNSHEET.md): the one-page run sheet
- [docs/RESEARCH.md](docs/RESEARCH.md): research, competitor checks and the strategy decisions
- [PLAN.md](PLAN.md): the full plan (funnel map, deck outline, video script, timeline)

Team Signalforge: Amisha, Justin, Nitin, Harshit.

## Run it (about 2 minutes)

```powershell
pip install -r requirements.txt
python run_demo.py                     # wording approval -> scenarios -> cohort impact
python -m unittest discover tests      # 35 rule tests (Stage 1 + Stage 2)
python tests/audit_cohort.py           # checks all ~4,300 messages in the 697-room run against the hard rules
python run_demo.py sample              # just the starter pack's own events-sample.json
```

You need Python 3.10 or later. It runs without an API key, using the hand-written seed wording. If you set `ANTHROPIC_API_KEY`, Claude drafts extra wording variants. Those drafts go through the brand check and then wait for the founder's approval.

Outputs:

| File | What it is |
|---|---|
| `approvals/templates.csv` | The approval queue. Open it in Sheets or Excel and set `status` to `approved`. |
| `out/scenario_outbox.jsonl` | Every message, with its status (`sent`, `cancelled`, `held`) and the reason |
| `out/scenario_decisions.jsonl` | The decision log, one line per thing the engine did |
| `out/dead_letter.jsonl` | Events the engine refused to act on, with the reason |
| `out/cohort_metrics.json` | Baseline vs engine numbers, plus every assumption used |

## What it does

| Trigger (event) | What happens | Who gets it | Number to watch |
|---|---|---|---|
| `place_created`, and no invite after 2h | An in-app card says the room is ready, with one seat waiting | Creator (in-app only) | invite share rate |
| `invite_shared`, then no join for 20h | Reminder 1, with a line they can paste into their own chat app | Creator only | **second seat ≤72h** |
| …still no join at 52h | Reminder 2, the last one ("we won't keep reminding you") | Creator only | second seat ≤7d |
| `partner_joined` | **Cancels every pending reminder.** Shows a welcome card to both and starts the first-week plan. | Both | time to second seat |
| Day 1 / 3 / 4 / 7 | First letter, first game, first movie night (at an evening that suits both time zones), one week of the fire | Both | **both back in week 2** |
| `letter_opened`, `movie_night` | Skips the suggestion for whatever they've already done | n/a | n/a |
| `went_quiet` | One gentle "your room is here", at most once every 14 days | Both | week-4 retention |
| `limit_reached` | Handed to Stage 3 as a Plus moment (mapped, not built) | n/a | Plus starts |

**Where AI is used:** Claude drafts wording variants for each moment. Rules do everything else: timing, consent, stop conditions, caps and dedupe. Those decisions must be predictable and free to run.

## Rules it enforces

These are re-checked at the moment of sending, not only when a message is scheduled.

- **The partner is never contacted before they join.** Before then, messages go only to the creator, who gave consent. The creator re-sends the link in their own words on their own app.
- **Consent decides the channel:**
  - email only if `consent.email` is true
  - push only if `consent.push` is true
  - otherwise an in-app card, which makes no notification
- **Consent is tracked per person and read again at the moment of sending.** In the starter pack, consent only arrives on `signed_up` and `invite_shared`, so:
  - A person whose consent we have never seen gets in-app cards only.
  - A withdrawal applies immediately.
- **No late-night messages.** Messages are only sent between 6 PM and 10 PM in the recipient's own time zone.
- **Caps:** at most 2 reminders per room, and at most 1 notification per person per day.
- **Only approved wording is sent.** If a moment has no approved wording, the message is **held**, not sent. You can also set `SOULTIED_APPROVAL_MODE=every_message`, so a person approves each individual message.
- **The brand check auto-rejects** hype, pressure and guilt phrases, hearts and emoji, "stitches" or "After dark" used without explanation, explicit content, and the demo couple (Aanya and Rohan) presented as a real testimonial. Rejected wording cannot be approved, even by the founder.
- **Messy data is handled:**
  - Duplicate events are ignored.
  - Malformed events go to the dead-letter file with a reason.
  - Out-of-order events are parked and replayed.
  - A creator "joining" their own room is refused.

## Illustrative impact

697 mock places, calibrated to the case's four weeks:

| | Baseline | With engine |
|---|---|---|
| Second seat within 72h | 247 | 362 |
| Second seat within 7 days (case definition) | 301 (43.2%) | 405 (58.1%) |
| Both back in week 2 | 147 | 235 |
| Plus couples (7.2% of week-2, held constant) | 10.6 | 16.9 |
| Expected Plus revenue / month (₹, blended India ₹149 / elsewhere $3.99) | 3,075 | 4,994 |

**Assumptions, not measurements:**

| Assumption | Value |
|---|---|
| Chance a reminder leads to a join | email 20%, push 15%, in-app 8% |
| Share prompt works | 25% |
| First-week plan lift to week-2 return | +15% relative |
| Plus conversion | held constant at the case's 7.2% |

The way to replace these is an A/B holdout. Leave 20% of rooms without reminders and compare second-seat rates by day 7. Each sent message carries `utm_content=<template_id>`, so wording variants can be compared too.

## Run sheet (for the founder)

| | |
|---|---|
| **Runs when** | On every event, from Soultied's webhook or an event-export file. Sending is checked every 15 minutes. |
| **A person approves** | Every wording template, before first use. Claude's new drafts take about 20 minutes a week to review. |
| **Founder hours** | About 1 hour a week: 20 min wording review, 15 min metrics, 10 min dead letters, 15 min A/B readout |
| **Monthly cost** | Claude drafts about 20 calls a month, which costs under $1. Email uses the free tier of a transactional email service (check its daily limits). Hosting is ₹0 locally, or a small VM at about ₹500. **Total: well under ₹1,000 of the ₹4,000 cap.** |
| **What breaks first at 10×** | (1) In-memory state, so move to SQLite or Postgres. (2) Email free-tier daily quota, so batch or move to a paid tier. (3) Wording fatigue, since the same 1–2 variants are seen by many, so rotate more approved variants. Approval time does **not** grow with volume in template mode. |

## Stage 1: FIND (second running stage)

```powershell
python run_demo.py find                      # run on stage1/inputs.csv, approve the top item, link it to Stage 2
python -m find_engine run                    # daily: process new threads into the queue
python -m find_engine list                   # what's waiting for the founder
python -m find_engine approve <id> [--text "edited reply"]
python -m find_engine reject <id>
python -m find_engine posted <id> <url>      # after the founder posts it themselves
```

**Inputs:** `stage1/inputs.csv` holds public threads that a person pasted in. It has columns `url`, `platform`, `community`, `posted_on` and `text`. There is no scraping, because Reddit's API now needs approval.

The file ships with **14 MOCK threads**, marked "MOCK" in the text. Replace them with real public ones and copy no usernames.

**Community rules:** `stage1/community_rules.csv` sets a `promo_mode` for each community:
- `help_only`: no product, no link.
- `disclosed_mention`: Soultied may be mentioned once, with the words "I make Soultied".

Unknown communities are treated as `help_only`. **The shipped rows are marked UNVERIFIED. Check each sidebar before use.**

**Pipeline:**

| Step | What it does | Who does it |
|---|---|---|
| Dedupe | Skip any URL already processed, across days | Rules |
| Redact | Remove usernames, handles, emails and phone numbers | Rules |
| Keyword filter | Keep only relevant threads, so the rest cost no AI call | Rules |
| Safety gate | Skip breakups, grief, crisis, possible abuse and possible minors. These are never sent to AI. | Rules |
| Classify and draft | Score intent, timing and fit (0–100), and draft a helpful reply. Thread text is treated as untrusted data, and injection attempts are flagged. | **Claude** |
| Checks | See below | Rules |
| Approval | The queue is `approvals/stage1_queue.csv`. The founder approves, edits or rejects. | Founder |
| Post | The founder posts from their own account. The tracking link `utm_content=<item_id>` is only added on approval. | Founder |

The checks run after Claude, and a draft that fails any of them is rejected automatically:
- Brand voice
- No links written by the AI
- The community's promotion rule
- "I make Soultied" disclosure whenever Soultied is mentioned
- No testimonial-style claims
- A score under 40

**If Claude is unavailable,** items are **held** (nothing drafted, nothing invented) and retried on the next run.

**Closing the loop:** the approved link's `utm_content` becomes the `source` on the `signed_up` and `place_created` events. Stage 2 then reports **second seats by source**, so each community is judged by the whole couples it brings, not by sign-ups.

**Cost:** each AI call is about 1–2k tokens.
- The default model is Claude Haiku 5.5. A live run of 14 posts cost $0.0027, so 300 calls a month cost a few cents.
- To use another model, set `SOULTIED_MODEL` in `.env` (for example `claude-sonnet-5-5`).

## Starter pack compatibility

`data/events-sample.json` and `data/illustrative-data.csv` are copied unchanged from the case's starter pack.

The engine processes the sample file with **zero rejected events**. The engine accepts the sample's shape as it is:
- `signed_up` has no `place_id`.
- Letters, movie nights, limits and `went_quiet` have no `user_id`.
- The partner never shares consent.

The sample's `went_quiet` refers to a place (`plc_c01d55`) that never appears in the file. That event is parked, not acted on.

The mock cohort uses the same shape and is calibrated to the CSV:
- 697 places
- 7-day second seat by source: 38 / 41 / 49 / 27 / 55 %
- 43.2% simulated vs 43.8% in the case

## Layout

```
seat_engine/config.py      every tunable number and brand rule
seat_engine/events.py      starter-pack event validation, dedupe keys
seat_engine/engine.py      the state machine, scheduler and rule checks
seat_engine/copywriter.py  seed wording, Claude drafting, brand check, approval queue
seat_engine/mock.py        mock events calibrated to the case data
seat_engine/simulate.py    baseline vs engine cohort run
run_demo.py                the demo
tests/test_engine.py       Stage 2 rule tests
tests/test_find.py         Stage 1 rule tests
find_engine/pipeline.py    Stage 1: filter, safety, Claude classify + draft, checks, queue
find_engine/__main__.py    Stage 1 founder commands
stage1/                    inputs (mock threads) and community rules
data/                      starter-pack sample events and illustrative data (unchanged)
```
