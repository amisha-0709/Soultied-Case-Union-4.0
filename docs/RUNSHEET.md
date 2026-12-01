# Soultied GTM machine: run sheet

Team Signalforge (Amisha, Justin, Nitin, Harshit) · 2 Dec 2026

The machine runs Stage 1 (FIND) and Stage 2 (SEAT). It needs about 3 founder hours a week and costs under ₹600 a month. A person approves every word before it reaches anyone.

## What runs when

| When | What runs | Stage |
| --- | --- | --- |
| Each Soultied event (the starter-pack event file today; a webhook once connected) | The engine checks the event, drops duplicates, then schedules or cancels messages | 2 · SEAT |
| Every 15 minutes, once connected to Soultied (today it runs inside the demo) | Send check: each due message is re-checked for consent, 6–10 PM local time, caps and approved wording, then sent or held | 2 · SEAT |
| Daily, 15–20 min | Founder pastes new public posts into `stage1/inputs.csv`, runs Stage 1, then approves, edits or rejects drafts | 1 · FIND |
| Weekly, about 1 hour | Founder reviews Claude's new wording in `approvals/templates.csv`, the numbers, and rejected events in `out/dead_letter.jsonl` | 2 · SEAT |
| Monthly | Re-check each community's promotion rules in `stage1/community_rules.csv` | 1 · FIND |

## What a person approves

- **Every Stage 1 reply.** The founder approves, edits or rejects each draft, then posts it from their own account. The tracking link is added only on approval.
- **Every Stage 2 wording, once.** Nothing is sent from unapproved wording; the message is held instead. To have a person approve every single message, set `SOULTIED_APPROVAL_MODE=every_message`.
- **Handled without a person:** duplicate events, sensitive posts (breakups, crisis, minors), off-brand drafts and scores under 40 are skipped or rejected automatically. Reminders stop the moment the partner joins.
- **Never automated:** public posts, direct messages, and any contact with a partner before they join.

## Hours and cost

| Item | Per week / month |
| --- | --- |
| Stage 1 approvals | about 2 h a week (15–20 min a day) |
| Stage 2 wording, numbers, rejected events | about 1 h a week |
| **Founder time** | **about 3 h a week** |
| Claude Haiku 5.5 | about ₹50 a month (live run: 14 posts for $0.0028) |
| Hosting: founder's laptop or a small VM | ₹0–500 a month |
| Email, free tier (check its daily limit) | ₹0 |
| **Total** | **under ₹600 of the ₹4,000 cap** |

All costs are estimates except the live Claude run.

## What breaks first at 10×

1. **Stage 1 approval time.** Fix: auto-reject scores under 40 (already on), and approve in one daily batch.
2. **In-memory state.** The engine keeps rooms in memory for each run. Fix: move it to SQLite.
3. **Email free-tier daily quota.** Fix: move to a paid tier.
4. **Community rules go stale.** Fix: the monthly re-check.

Stage 2 approval time does not grow with volume, because wording is approved once, not per message.

## Commands

Put the API key in a local `.env` file as `ANTHROPIC_API_KEY=…`. Never share or commit it.

| Task | Command |
| --- | --- |
| Set up | `pip install -r requirements.txt` |
| Check Claude works | `python -m find_engine check claude-haiku-5-5` |
| Daily Stage 1 run | `python -m find_engine run`, then `python -m find_engine list` |
| Decide a draft | `python -m find_engine approve <id>` (or `reject <id>`; `posted <id> <url>` after posting) |
| Full demo | `python run_demo.py` |
| Rule tests and message audit | `python -m unittest discover tests` and `python tests/audit_cohort.py` |
