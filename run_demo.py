"""Soultied Stage 2 (SEAT) demo.

    python run_demo.py            # everything: Stage 1, approvals, scenarios, cohort impact
    python run_demo.py find       # just Stage 1 (FIND)
    python run_demo.py scenarios  # just the hand-made couples, incl. things going wrong
    python run_demo.py cohort     # just the 697-place baseline vs engine run

Outputs go to ./out (outbox, decision log, dead letters, metrics, report) and
./approvals/templates.csv (the wording approval queue; open it in Sheets or Excel).
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone

from seat_engine import config
from seat_engine.copywriter import TemplateStore, draft_variants_with_claude, has_claude_credentials
from seat_engine.engine import SeatEngine
from seat_engine import simulate

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles default to cp1252

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
APPROVALS = os.path.join(HERE, "approvals", "templates.csv")


def say(title):
    print(f"\n{'=' * 78}\n{title}\n{'=' * 78}")


def jdump(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, default=str, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- 0. Stage 1 FIND
def run_find(store: TemplateStore | None = None):
    say("STAGE 1 · FIND: public threads -> rules -> Claude -> checks -> founder approval")
    from find_engine.__main__ import QUEUE, run, show
    from find_engine.pipeline import attribution_events
    if os.path.exists(QUEUE):
        os.remove(QUEUE)
    q, items = run()
    pending = sorted((i for i in items if i.status == "pending"), key=lambda i: -i.score)
    if not pending:
        if any(i.status == "held_no_ai" for i in items):
            print("\n  Claude unavailable (no key, rate limit or API error; see [claude] lines above):")
            print("  relevant, safe threads are HELD (nothing drafted, nothing invented) and retried next run.")
            print("  The rules (dedupe, filter, safety, community modes) ran above without AI.")
        return
    top = next((i for i in pending if i.mode == "disclosed_mention"), pending[0])
    print(f"\n  FOUNDER approves the top item {top.item_id} (they post it themselves, from their own account):")
    q.approve(top.item_id, "founder")
    q.save()
    show(q.items[top.item_id], full=True)
    if top.tracking_link and store is not None:
        print("\n  Someone arrives through that link and builds a room -> Stage 2 sees where they came from:")
        engine = SeatEngine(store)
        at = datetime(2026, 12, 3, 20, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
        for e in attribution_events(top, at, "usr_from_find", "plc_from_find", "Asia/Kolkata",
                                    {"email": True, "push": False}):
            engine.ingest(e)
            print(f"    event: {e['event']:<14} source={e['source']} utm_content={e['utm_content']}")
        print(f"    Stage 2 place plc_from_find has source = {engine.places['plc_from_find'].source!r}; "
              f"its second seat is now counted against that source.")


# ---------------------------------------------------------------- 1. wording
def prepare_templates(fresh: bool = True) -> TemplateStore:
    say("1. WORDING: seed drafts, AI drafts, brand check, founder approval")
    if fresh and os.path.exists(APPROVALS):
        os.remove(APPROVALS)
    store = TemplateStore(APPROVALS)
    store.seed()

    if has_claude_credentials():
        for kind in ("seat_nudge_1", "first_movie_night"):
            print(f"  Asking Claude ({config.CLAUDE_MODEL}) for {config.VARIANTS_PER_KIND} '{kind}' variants...")
            for subject, body in draft_variants_with_claude(kind):
                t = store.add(kind, subject, body, source="claude")
                print(f"    {t.template_id:<22} {t.status:<9} {t.check_notes}")
                print(f"      Subject: {t.subject}")
                print(f"      | {t.body.replace(chr(10), ' ')}")
    else:
        print("  No ANTHROPIC_API_KEY set: using the hand-written seed wording only.")
        print("  (Set the key to have Claude draft extra variants for approval.)")

    # A deliberately bad draft, to show the brand check doing its job.
    bad = store.add("seat_nudge_1", "Unlock premium engagement!!",
                    "Don't lose your person ❤ Hurry, last chance to fill your room and earn stitches!",
                    source="claude")
    print(f"\n  Off-brand draft caught automatically -> {bad.template_id}: {bad.status}")
    print(f"    why: {bad.check_notes}")

    print("\n  FOUNDER REVIEW (in the real run sheet: open approvals/templates.csv, set status):")
    for t in store.items.values():
        if t.status != "pending":
            continue
        if t.kind == "comeback":
            print(f"    - leaves {t.template_id} pending (not reviewed yet)")
            continue
        if t.source == "claude":
            print(f"    ? {t.template_id} (Claude draft) stays pending until the founder reads it")
            continue
        store.decide(t.template_id, "approved", "founder")
        print(f"    + approves {t.template_id}: \"{t.subject}\"")
    try:
        store.decide(bad.template_id, "approved", "founder")
    except ValueError as exc:
        print(f"    ! tried to approve {bad.template_id} anyway -> refused: {exc}")
    store.save()
    return store


# ---------------------------------------------------------------- 2. scenarios
def ev(event, at, place, user, tz="Asia/Kolkata", email=True, push=False, **extra):
    return {"event": event, "at": at.isoformat(timespec="seconds"), "place_id": place, "user_id": user,
            "timezone": tz, "consent": {"email": email, "push": push}, **extra}


def scenario_events():
    T = datetime(2026, 11, 27, 21, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))  # 9 PM IST
    h = lambda x: T + timedelta(hours=x)
    E = []
    # A. Classic leak recovered: invite sent, no join, reminder, partner joins, 2nd reminder cancelled.
    E += [ev("place_created", h(0), "plc_A_reminded", "usr_aanya", source="reddit"),
          ev("invite_shared", h(0.2), "plc_A_reminded", "usr_aanya", channel="whatsapp"),
          ev("partner_joined", h(30), "plc_A_reminded", "usr_rohan", tz="Europe/London", email=True),
          ev("letter_opened", h(33), "plc_A_reminded", "usr_rohan", tz="Europe/London")]
    # B. Two people one hour apart: first-week messages land at an evening that suits both.
    E += [ev("place_created", h(1), "plc_B_sametime", "usr_b1", tz="Europe/Berlin", source="direct"),
          ev("invite_shared", h(1.1), "plc_B_sametime", "usr_b1", tz="Europe/Berlin", channel="imessage"),
          ev("partner_joined", h(3), "plc_B_sametime", "usr_b2", tz="Europe/London")]
    # C. Creator gave no email/push consent: reminders only as in-app cards.
    E += [ev("place_created", h(2), "plc_C_noconsent", "usr_c1", email=False, push=False, source="search"),
          ev("invite_shared", h(2.1), "plc_C_noconsent", "usr_c1", email=False, push=False, channel="copy_link")]
    # D. Same invite event delivered twice by a flaky webhook.
    dup = ev("invite_shared", h(4.1), "plc_D_duplicate", "usr_d1", channel="whatsapp")
    E += [ev("place_created", h(4), "plc_D_duplicate", "usr_d1", source="instagram"), dup, dict(dup)]
    # E. Events arrive out of order: partner_joined before place_created.
    E += [ev("partner_joined", h(6), "plc_E_outoforder", "usr_e2", tz="America/New_York"),
          ev("place_created", h(5), "plc_E_outoforder", "usr_e1", source="search")]
    # F. Broken events: missing user, unknown timezone, creator "joining" their own room.
    E += [{"event": "place_created", "at": h(7).isoformat(), "place_id": "plc_F_broken"},
          ev("place_created", h(7), "plc_F_badtz", "usr_f1", tz="Mars/Olympus_Mons"),
          ev("place_created", h(7), "plc_F_self", "usr_f2", source="search"),
          ev("partner_joined", h(7.5), "plc_F_self", "usr_f2"),
          {"_unparseable": "{event: oops", "_line": 99}]
    # G. A couple goes quiet, but the founder hasn't approved "comeback" wording yet -> held, not sent.
    E += [ev("place_created", h(8), "plc_G_quiet", "usr_g1", source="direct"),
          ev("invite_shared", h(8.1), "plc_G_quiet", "usr_g1", channel="whatsapp"),
          ev("partner_joined", h(9), "plc_G_quiet", "usr_g2", tz="Australia/Sydney"),
          ev("limit_reached", h(9 + 24 * 5), "plc_G_quiet", "usr_g2", limit="locked_escape_room"),
          ev("went_quiet", h(9 + 24 * 8), "plc_G_quiet", "usr_g1")]
    return E


def run_scenarios(store: TemplateStore):
    say("2. SCENARIOS: the engine running on starter-pack events, including failures")
    engine = SeatEngine(store)
    events = scenario_events()
    events_sorted = sorted(events, key=lambda e: e.get("at", ""))
    # Deliver in arrival order (E deliberately out of order), ticking the clock as we go.
    order = events  # arrival order as listed
    for raw in order:
        at = raw.get("at")
        if at:
            engine.tick(datetime.fromisoformat(at) - timedelta(seconds=1))
        engine.ingest(raw)
    end = datetime.fromisoformat(events_sorted[-1]["at"]) + timedelta(days=9)
    engine.tick(end)

    for pid in sorted({e.get("place_id") for e in events if e.get("place_id")}):
        rows = [l for l in engine.log if l["place_id"] == pid]
        msgs = [m for m in engine.messages if m.place_id == pid]
        if not rows and not msgs:
            continue
        print(f"\n  {pid}")
        for l in rows:
            extra = {k: v for k, v in l.items() if k not in ("at", "place_id", "what")}
            print(f"    {l['at'] or '-':<17} {l['what']:<32} {extra if extra else ''}")
        for m in msgs:
            if m.status != "sent":
                print(f"    {'':<17} [{m.status}] {m.kind} -> {m.to_user}: {m.reason}")
    dead = [l for l in engine.log if l["what"] in ("dead_letter", "duplicate_ignored") and not l["place_id"]]
    for l in dead:
        print(f"\n  (no place) {l['what']}: {l.get('reason', '')}")

    sample = next((m for m in engine.messages if m.kind == "seat_nudge_1" and m.status == "sent"), None)
    if sample:
        print(f"\n  Example message actually sent ({sample.channel}, to the room's creator only):")
        print(f"    Subject: {sample.subject}")
        for line in sample.body.splitlines():
            print(f"    | {line}")
    movie = next((m for m in engine.messages if m.kind == "first_movie_night" and m.status == "sent"
                  and m.place_id == "plc_B_sametime"), None)
    if movie:
        print(f"\n  Time-zone aware movie-night suggestion (plc_B_sametime): {movie.body[:160]}...")

    os.makedirs(OUT, exist_ok=True)
    jdump(os.path.join(OUT, "scenario_outbox.jsonl"), [m.__dict__ for m in engine.messages])
    jdump(os.path.join(OUT, "scenario_decisions.jsonl"), engine.log)
    jdump(os.path.join(OUT, "dead_letter.jsonl"), engine.dead)
    return engine


# ---------------------------------------------------------------- 2b. starter pack
def run_starter_pack(store: TemplateStore):
    say("2b. THE STARTER PACK'S OWN events-sample.json, untouched")
    from seat_engine.events import load_events
    raw = load_events(os.path.join(HERE, "data", "events-sample.json"))
    engine = SeatEngine(store)
    for e in raw:
        engine.tick(datetime.fromisoformat(e["at"]) - timedelta(seconds=1))
        engine.ingest(e)
    engine.tick(datetime.fromisoformat(raw[-1]["at"]) + timedelta(days=1))
    for l in engine.log:
        extra = {k: v for k, v in l.items() if k not in ("at", "place_id", "what")}
        print(f"  {l['at'] or '-':<17} {str(l['place_id']):<11} {l['what']:<30} {extra if extra else ''}")
    for m in engine.messages:
        if m.status != "sent":
            print(f"  {'':<17} {m.place_id:<11} [{m.status}] {m.kind} -> {m.to_user}: {m.reason}")
    print(f"\n  Dead letters: {len(engine.dead)}  |  parked (place never seen): "
          f"{sum(len(v) for v in engine.parked.values())}")
    print("  Note: the partner (usr_9b17d2) never shared consent in the sample, so every message to them "
          "is an in-app card, never email or push.")
    return engine


# ---------------------------------------------------------------- 3. cohort
def run_cohort(store: TemplateStore):
    say("3. IMPACT: 697 mock places (case's illustrative 4 weeks), baseline vs engine")
    base = simulate.Simulator(store, with_effect=False).run()
    eng = simulate.Simulator(store, with_effect=True).run()
    rows = [
        ("Places built", "places"),
        ("Second seat within 72h", "second_seat_72h"),
        ("Second seat within 7 days (case definition)", "second_seat_7d"),
        ("Second seat 7d rate", "second_seat_7d_rate"),
        ("Both back in week 2", "week2_couples"),
        ("Plus couples expected (7.2% of week-2)", "plus_couples_expected"),
        ("Expected Plus revenue / month (INR)", "plus_monthly_revenue_inr_expected"),
        ("Partners who joined after a reminder", "joined_after_a_reminder"),
    ]
    print(f"\n  {'':<46}{'Baseline':>12}{'With engine':>14}")
    for label, key in rows:
        print(f"  {label:<46}{str(base[key]):>12}{str(eng[key]):>14}")
    print(f"\n  Messages sent (engine run): {eng['messages_sent_by_kind']}")
    print(f"  Reminders cancelled because the partner joined first: {eng['reminders_cancelled_by_join']}")
    print("\n  ASSUMPTIONS (not measured; replace with A/B results once real):")
    for k, v in simulate.assumptions().items():
        print(f"    {k}: {v}")
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "cohort_metrics.json"), "w", encoding="utf-8") as fh:
        json.dump({"baseline": base, "with_engine": eng, "assumptions": simulate.assumptions()}, fh, indent=2)
    return base, eng


def main(argv):
    what = argv[1] if len(argv) > 1 else "all"
    store = prepare_templates()
    if what in ("all", "find"):
        run_find(store)
    if what in ("all", "scenarios"):
        run_scenarios(store)
    if what in ("all", "scenarios", "sample"):
        run_starter_pack(store)
    if what in ("all", "cohort"):
        run_cohort(store)
    print(f"\nOutputs written to {OUT} and {APPROVALS}")


if __name__ == "__main__":
    main(sys.argv)
