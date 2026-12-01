"""Run a four-week mock cohort twice: without the engine's effect (baseline) and with it.

The engine itself is identical in both runs. What differs is whether a sent reminder can
change what a couple does. That effect is an ASSUMPTION (below), not a measurement:
the real number comes from an A/B test once Soultied sends real events.
"""
from __future__ import annotations

import heapq
import random
from datetime import timedelta

from . import config
from .copywriter import TemplateStore
from .engine import SeatEngine
from .events import parse_time
from . import mock

# ---- Assumptions (change these; the report prints them) --------------------
NUDGE_EFFECT = {"email": 0.20, "push": 0.15, "in_app": 0.08}  # chance a reminder leads to the partner joining
SHARE_PROMPT_EFFECT = 0.25     # chance the in-app card gets a non-inviter to send the link
FIRST_WEEK_LIFT = 0.15         # relative lift in week-2 return from the first-week plan
WEEK2_BASE = 0.456             # case: both came back in week 2 / second seat
PLUS_RATE = 0.072              # case: Plus within 30 days / week-2 couples (held constant)
PRICE_INR = {"IN": 149}        # monthly; outside India $3.99
USD_INR = 88
PRICE_OTHER_INR = round(3.99 * USD_INR)


class Simulator:
    def __init__(self, store: TemplateStore, with_effect: bool, seed: int = 7, n_places: int = 697):
        self.events, self.hidden = mock.generate(n_places=n_places, seed=seed)
        self.rng = random.Random(seed + (1000 if with_effect else 0))
        self.with_effect = with_effect
        self.engine = SeatEngine(store, approval_mode="template", on_send=self._on_send)
        self.heap = []
        self._seq = 0
        self.joined_via_engine = set()
        self.week2 = {}
        for ev in self.events:
            self._push(ev)
        for h in self.hidden.values():
            if h.baseline_join_at:
                [self._push(e) for e in mock.partner_joined_events(h, h.baseline_join_at)]

    def _push(self, ev):
        self._seq += 1
        heapq.heappush(self.heap, (parse_time(ev["at"]), self._seq, ev))

    def _on_send(self, m):
        place = self.engine.places[m.place_id]
        h = self.hidden[m.place_id]
        if not self.with_effect or place.joined_at:
            return
        if m.kind.startswith("seat_nudge") and h.invites:
            if self.rng.random() < NUDGE_EFFECT[m.channel]:
                at = m.sent_at + timedelta(hours=self.rng.uniform(0.3, 5))
                if not h.baseline_join_at or at < h.baseline_join_at:
                    self.joined_via_engine.add(m.place_id)
                    [self._push(e) for e in mock.partner_joined_events(h, at)]
        elif m.kind == "share_prompt" and not h.invites:
            if self.rng.random() < SHARE_PROMPT_EFFECT:
                inv = m.sent_at + timedelta(minutes=self.rng.uniform(5, 120))
                self._push({"event": "invite_shared", "at": mock.iso(inv), "place_id": h.place_id,
                            "user_id": place.creator.user_id, "timezone": place.creator.tz,
                            "consent": self.engine.consent.get(place.creator.user_id), "channel": "whatsapp"})
                p_join = mock.SOURCES[place.source][1] / mock.INVITE_SHARE_RATE
                if self.rng.random() < p_join:
                    self.joined_via_engine.add(m.place_id)
                    [self._push(e) for e in mock.partner_joined_events(h, inv + mock._join_delay(self.rng))]

    def run(self):
        e = self.engine
        while self.heap or e.next_due():
            t_msg = e.next_due()
            if t_msg and (not self.heap or t_msg < self.heap[0][0]):
                e.tick(t_msg)
                continue
            at, _, ev = heapq.heappop(self.heap)
            was_joined = ev["event"] == "partner_joined" and e.places.get(ev["place_id"]) and \
                e.places[ev["place_id"]].joined_at
            e.ingest(ev)
            if ev["event"] == "partner_joined" and not was_joined:
                place = e.places[ev["place_id"]]
                if place.joined_at == at:
                    p = WEEK2_BASE * (1 + FIRST_WEEK_LIFT if self.with_effect else 1)
                    back = self.rng.random() < p
                    self.week2[place.place_id] = back
                    for follow in mock.after_join_events(self.rng, self.hidden[place.place_id], at, back):
                        self._push(follow)
        return self.report()

    def report(self) -> dict:
        m = self.engine.metrics()
        in7d = [p for p in self.engine.places.values()
                if p.joined_at and p.joined_at - p.created_at <= config.SEAT_WINDOW_APPENDIX]
        week2 = [p for p in in7d if self.week2.get(p.place_id)]
        plus_expected = len(week2) * PLUS_RATE
        blended = sum(PRICE_INR.get(self.hidden[p.place_id].creator_country, PRICE_OTHER_INR) for p in week2)
        m.update({
            "week2_couples": len(week2),
            "week2_rate_of_second_seats": round(len(week2) / len(in7d), 3) if in7d else 0,
            "plus_couples_expected": round(plus_expected, 1),
            "plus_monthly_revenue_inr_expected": round(blended * PLUS_RATE),
            "joined_after_a_reminder": len(self.joined_via_engine),
        })
        return m


def assumptions() -> dict:
    return {
        "nudge_effect_by_channel": NUDGE_EFFECT,
        "share_prompt_effect": SHARE_PROMPT_EFFECT,
        "first_week_relative_lift": FIRST_WEEK_LIFT,
        "week2_base": WEEK2_BASE,
        "plus_rate_of_week2": PLUS_RATE,
        "price_inr": {"India": 149, "elsewhere": PRICE_OTHER_INR},
        "invite_share_rate": mock.INVITE_SHARE_RATE,
        "consent_email": mock.CONSENT_EMAIL,
        "consent_push": mock.CONSENT_PUSH,
    }
