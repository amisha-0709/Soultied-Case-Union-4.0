"""Scenario tests for the rules that must never break. Run: python -m unittest discover tests"""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from seat_engine.copywriter import TemplateStore, brand_check  # noqa: E402
from seat_engine.engine import SeatEngine, next_send_time, shared_evening  # noqa: E402

T0 = datetime(2026, 11, 27, 21, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))


def ev(kind, hours, place="plc_1", user="usr_a", tz="Asia/Kolkata", email=True, push=False, **extra):
    return {"event": kind, "at": (T0 + timedelta(hours=hours)).isoformat(), "place_id": place,
            "user_id": user, "timezone": tz, "consent": {"email": email, "push": push}, **extra}


def store(approve_all=True, skip=()):
    s = TemplateStore(os.path.join(tempfile.mkdtemp(), "t.csv"))
    s.seed()
    if approve_all:
        for t in list(s.items.values()):
            if t.status == "pending" and t.kind not in skip:
                s.decide(t.template_id, "approved", "test")
    return s


def run(events, end_hours=24 * 10, **kw):
    e = SeatEngine(store(**kw))
    for raw in events:
        e.ingest(raw)
    e.tick(T0 + timedelta(hours=end_hours))
    return e


class SeatRules(unittest.TestCase):
    def test_partner_join_cancels_pending_reminders(self):
        e = run([ev("place_created", 0), ev("invite_shared", 0.1, channel="whatsapp"),
                 ev("partner_joined", 3, user="usr_b", tz="Europe/London")])
        nudges = [m for m in e.messages if m.kind.startswith("seat_nudge")]
        self.assertTrue(nudges)
        self.assertTrue(all(m.status == "cancelled" for m in nudges))

    def test_partner_is_never_contacted_before_joining(self):
        e = run([ev("place_created", 0), ev("invite_shared", 0.1)])
        self.assertTrue(all(m.to_user == "usr_a" for m in e.messages))

    def test_at_most_two_reminders_even_if_link_reshared(self):
        e = run([ev("place_created", 0), ev("invite_shared", 0.1), ev("invite_shared", 5),
                 ev("invite_shared", 30)])
        sent = [m for m in e.messages if m.kind.startswith("seat_nudge") and m.status == "sent"]
        self.assertEqual(len(sent), 2)

    def test_no_consent_means_in_app_only(self):
        e = run([ev("place_created", 0, email=False, push=False), ev("invite_shared", 0.1, email=False)])
        sent = [m for m in e.messages if m.status == "sent"]
        self.assertTrue(sent)
        self.assertTrue(all(m.channel == "in_app" for m in sent))

    def test_notifications_land_in_local_evening(self):
        e = run([ev("place_created", 0), ev("invite_shared", 0.1)])
        for m in e.messages:
            if m.status == "sent" and m.channel != "in_app":
                local = m.sent_at.astimezone(timezone(timedelta(hours=5, minutes=30)))
                self.assertTrue(18 <= local.hour < 22, m)

    def test_duplicate_event_ignored(self):
        dup = ev("invite_shared", 0.1)
        e = run([ev("place_created", 0), dup, dict(dup)])
        self.assertEqual(sum(1 for m in e.messages if m.kind == "seat_nudge_1"), 1)

    def test_out_of_order_event_parked_and_replayed(self):
        e = run([ev("partner_joined", 2, user="usr_b"), ev("place_created", 0)])
        self.assertIsNotNone(e.places["plc_1"].joined_at)

    def test_bad_events_go_to_dead_letter(self):
        e = run([{"event": "place_created", "place_id": "x"},
                 ev("place_created", 0, tz="Mars/Base"),
                 ev("teleported", 0),
                 {"_unparseable": "{", "_line": 1}])
        self.assertEqual(len(e.dead), 4)
        self.assertFalse(e.places)

    def test_creator_cannot_fill_own_seat(self):
        e = run([ev("place_created", 0), ev("partner_joined", 1, user="usr_a")])
        self.assertIsNone(e.places["plc_1"].joined_at)

    def test_unapproved_wording_is_held_not_sent(self):
        e = run([ev("place_created", 0), ev("invite_shared", 0.1), ev("partner_joined", 1, user="usr_b"),
                 ev("went_quiet", 24 * 8)], skip=("comeback",))
        comebacks = [m for m in e.messages if m.kind == "comeback"]
        self.assertTrue(comebacks)
        self.assertTrue(all(m.status == "held" for m in comebacks))

    def test_done_ritual_skips_its_reminder(self):
        e = run([ev("place_created", 0), ev("invite_shared", 0.1), ev("partner_joined", 1, user="usr_b"),
                 ev("letter_opened", 5, user="usr_b")])
        letters = [m for m in e.messages if m.kind == "first_letter"]
        self.assertTrue(all(m.status == "cancelled" for m in letters))

    def test_every_message_mode_waits_for_a_person(self):
        e = SeatEngine(store(), approval_mode="every_message")
        for raw in [ev("place_created", 0), ev("invite_shared", 0.1)]:
            e.ingest(raw)
        e.tick(T0 + timedelta(days=4))
        self.assertTrue(any(m.status == "awaiting_approval" for m in e.messages))
        self.assertFalse(any(m.status == "sent" and m.channel != "in_app" for m in e.messages))

    def test_daily_cap(self):
        e = run([ev("place_created", 0), ev("invite_shared", 0.1), ev("partner_joined", 50, user="usr_b")])
        per_day = {}
        for m in e.messages:
            if m.status == "sent" and m.channel != "in_app":
                d = (m.to_user, m.sent_at.astimezone(timezone(timedelta(hours=5, minutes=30))).date())
                per_day[d] = per_day.get(d, 0) + 1
        self.assertTrue(all(v <= 1 for k, v in per_day.items() if k[0] == "usr_a"))


class StarterPack(unittest.TestCase):
    def test_official_sample_runs_clean(self):
        from seat_engine.events import load_events
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        raw = load_events(os.path.join(here, "data", "events-sample.json"))
        e = SeatEngine(store())
        for r in raw:
            e.ingest(r)
        e.tick(datetime(2027, 2, 1, tzinfo=timezone.utc))
        self.assertEqual(e.dead, [])
        p = e.places["plc_7f3a91"]
        self.assertIsNotNone(p.joined_at)
        self.assertTrue(p.plus)
        # Creator consented to email on signed_up; the partner never gave consent -> in-app only.
        partner_msgs = [m for m in e.messages if m.to_user == "usr_9b17d2" and m.status == "sent"]
        self.assertTrue(partner_msgs)
        self.assertTrue(all(m.channel == "in_app" for m in partner_msgs))
        self.assertIn("plc_c01d55", e.parked)  # went_quiet for a place we never saw: parked, not acted on

    def test_consent_withdrawal_applies_at_send_time(self):
        e = SeatEngine(store())
        e.ingest(ev("place_created", 0))
        e.ingest(ev("invite_shared", 0.1, email=True))
        e.ingest(ev("signed_up", 5, email=False, push=False))  # changes their mind
        e.tick(T0 + timedelta(days=4))
        sent = [m for m in e.messages if m.kind.startswith("seat_nudge") and m.status == "sent"]
        self.assertTrue(sent)
        self.assertTrue(all(m.channel == "in_app" for m in sent))


class Timing(unittest.TestCase):
    def test_shared_evening_found_for_close_zones(self):
        self.assertIsNotNone(shared_evening(T0, "Europe/Berlin", "Europe/London"))

    def test_no_shared_evening_for_india_and_us_west(self):
        self.assertIsNone(shared_evening(T0, "Asia/Kolkata", "America/Los_Angeles"))

    def test_next_send_time_moves_3am_to_evening(self):
        three_am = datetime(2026, 11, 28, 3, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
        out = next_send_time(three_am, "Asia/Kolkata").astimezone(three_am.tzinfo)
        self.assertEqual(out.hour, 18)


class Brand(unittest.TestCase):
    def test_seed_wording_passes(self):
        s = store(approve_all=False)
        self.assertTrue(all(t.status == "pending" for t in s.items.values()))

    def test_hype_rejected(self):
        self.assertTrue(brand_check("Unlock premium now!!", "Hurry ❤"))

    def test_stitches_must_be_explained(self):
        self.assertTrue(brand_check("Hi", "Earn stitches today"))
        self.assertFalse(brand_check("Hi", "Earn stitches, Soultied's little currency for decorating"))

    def test_rejected_template_cannot_be_approved(self):
        s = store(approve_all=False)
        t = s.add("seat_nudge_1", "Last chance!!", "Hurry", source="claude")
        with self.assertRaises(ValueError):
            s.decide(t.template_id, "approved", "founder")


if __name__ == "__main__":
    unittest.main()
