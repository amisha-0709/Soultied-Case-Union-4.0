"""Audit every message the engine produced in the 697-room cohort against the hard rules.
Run: python tests/audit_cohort.py   (exits non-zero on any violation)"""
import os
import sys
from collections import Counter
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from seat_engine import config  # noqa: E402
from seat_engine.copywriter import TemplateStore  # noqa: E402
from seat_engine.engine import PRE_JOIN_KINDS  # noqa: E402
from seat_engine import simulate  # noqa: E402

store = TemplateStore(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "approvals", "templates.csv"))
sim = simulate.Simulator(store, with_effect=True)
sim.run()
e = sim.engine
sent = [m for m in e.messages if m.status == "sent"]
problems = Counter()
per_day = Counter()
lo, hi = config.SEND_WINDOW_LOCAL

for m in sent:
    p = e.places[m.place_id]
    who = p.creator if m.to_user == p.creator.user_id else p.partner
    if who is None:
        problems["message to someone not in the room"] += 1
        continue
    if who is p.partner and (p.joined_at is None or m.sent_at < p.joined_at):
        problems["partner contacted before joining"] += 1
    if m.kind in PRE_JOIN_KINDS and p.joined_at and m.sent_at >= p.joined_at:
        problems["seat reminder sent after partner joined"] += 1
    if m.channel == "email" and not e.consent.get(m.to_user, {}).get("email"):
        problems["email without email consent"] += 1
    if m.channel == "push" and not e.consent.get(m.to_user, {}).get("push"):
        problems["push without push consent"] += 1
    if m.channel != "in_app":
        local = m.sent_at.astimezone(ZoneInfo(who.tz))
        if not lo <= local.hour < hi:
            problems["notification outside 6-10 PM local"] += 1
        per_day[(m.to_user, local.date())] += 1
    if not m.template_id or store.items[m.template_id].status != "approved":
        problems["sent with unapproved wording"] += 1

for (user, day), n in per_day.items():
    if n > config.MAX_MESSAGES_PER_USER_PER_DAY:
        problems["more than 1 notification per person per day"] += 1
nudges = Counter(m.place_id for m in sent if m.kind.startswith("seat_nudge"))
problems["more than 2 reminders in a room"] += sum(1 for n in nudges.values() if n > config.MAX_SEAT_NUDGES)

channels = Counter(m.channel for m in sent)
print(f"Audited {len(sent)} sent messages across {len(e.places)} rooms  (channels: {dict(channels)})")
rules = ["partner contacted before joining", "seat reminder sent after partner joined",
         "email without email consent", "push without push consent", "notification outside 6-10 PM local",
         "more than 1 notification per person per day", "more than 2 reminders in a room",
         "sent with unapproved wording", "message to someone not in the room"]
for r in rules:
    print(f"  {'PASS' if problems[r] == 0 else 'FAIL'}  {r}: {problems[r]}")
sys.exit(1 if sum(problems.values()) else 0)
