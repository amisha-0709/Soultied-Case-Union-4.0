"""Realistic mock events in the starter-pack format, calibrated to the case's illustrative data.

Calibration (case page 6 and 13, ILLUSTRATIVE numbers):
  * 697 places in a typical four weeks
  * second seat within 7 days, by source: search 38%, instagram 41%, reddit 49%,
    product hunt/directories 27%, direct/word of mouth 55% (all sources 43%)
  * source mix of sign-ups: 28 / 21 / 17 / 14 / 20 %
Our own assumptions (stated, adjustable):
  * 88% of creators share the invite link at all
  * join delays: most partners who join do it within a few hours; a tail runs to 7 days
  * time zones and consent mix below
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

SOURCES = {  # share of sign-ups, 7-day second-seat rate of places
    "search": (0.28, 0.38),
    "instagram": (0.21, 0.41),
    "reddit": (0.17, 0.49),
    "product_hunt": (0.14, 0.27),
    "direct": (0.20, 0.55),
}
INVITE_SHARE_RATE = 0.88  # assumption
COUNTRIES = [  # (country, tz, weight)
    ("IN", "Asia/Kolkata", 0.30), ("US", "America/New_York", 0.13), ("US", "America/Los_Angeles", 0.12),
    ("GB", "Europe/London", 0.15), ("DE", "Europe/Berlin", 0.10), ("AU", "Australia/Sydney", 0.08),
    ("CA", "America/Toronto", 0.07), ("SG", "Asia/Singapore", 0.05),
]
SAME_TZ_SHARE = 0.40       # assumption: intercity couples in the same time zone
CONSENT_EMAIL = 0.65       # assumption
CONSENT_PUSH = 0.25        # assumption
INVITE_CHANNELS = ["whatsapp", "instagram_dm", "imessage", "telegram", "copy_link"]


@dataclass
class Hidden:
    """What the simulator knows about each couple that the engine does not."""
    place_id: str
    partner_id: str
    partner_tz: str
    partner_country: str
    partner_consent: dict
    invites: bool
    baseline_join_at: datetime | None
    creator_country: str


def _pick(rng, items, weights):
    return rng.choices(items, weights=weights, k=1)[0]


def _join_delay(rng) -> timedelta:
    r = rng.random()
    if r < 0.55:
        return timedelta(minutes=rng.uniform(5, 360))
    if r < 0.82:
        return timedelta(hours=rng.uniform(6, 48))
    return timedelta(hours=rng.uniform(48, 168))


def iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def generate(n_places: int = 697, seed: int = 7, start: datetime | None = None):
    """Return (events, hidden) for a four-week cohort of places."""
    rng = random.Random(seed)
    start = start or datetime(2026, 11, 2, tzinfo=timezone.utc)
    events, hidden = [], {}
    src_names = list(SOURCES)
    src_w = [SOURCES[s][0] for s in src_names]
    for i in range(n_places):
        pid, uid = f"plc_{i:05x}", f"usr_{i:05x}a"
        source = _pick(rng, src_names, src_w)
        country, tz = _pick(rng, [(c, t) for c, t, _ in COUNTRIES], [w for *_, w in COUNTRIES])
        if rng.random() < SAME_TZ_SHARE:
            p_country, p_tz = country, tz
        else:
            p_country, p_tz = _pick(rng, [(c, t) for c, t, _ in COUNTRIES if t != tz],
                                    [w for c, t, w in COUNTRIES if t != tz])
        consent = {"email": rng.random() < CONSENT_EMAIL, "push": rng.random() < CONSENT_PUSH}
        created = start + timedelta(minutes=rng.uniform(0, 28 * 24 * 60))
        # Same shape as the starter pack's events-sample.json: consent rides on signed_up and
        # invite_shared; signed_up has no place_id.
        base = {"place_id": pid, "user_id": uid, "country": country, "timezone": tz, "source": source}
        events.append({"event": "signed_up", "at": iso(created - timedelta(minutes=rng.uniform(2, 20))),
                       "user_id": uid, "country": country, "timezone": tz, "source": source, "consent": consent})
        events.append({"event": "place_created", "at": iso(created), **base})
        invites = rng.random() < INVITE_SHARE_RATE
        join_at = None
        if invites:
            inv_at = created + timedelta(minutes=rng.uniform(1, 90))
            events.append({"event": "invite_shared", "at": iso(inv_at), **base,
                           "channel": rng.choice(INVITE_CHANNELS), "consent": consent})
            p_join = SOURCES[source][1] / INVITE_SHARE_RATE
            if rng.random() < p_join:
                join_at = inv_at + _join_delay(rng)
        hidden[pid] = Hidden(pid, f"usr_{i:05x}b", p_tz, p_country,
                             {"email": rng.random() < 0.5, "push": rng.random() < 0.3},
                             invites, join_at, country)
    return events, hidden


def partner_joined_events(h: Hidden, at: datetime) -> list[dict]:
    """The partner signs up (with their own consent choices), then takes the seat."""
    who = {"user_id": h.partner_id, "country": h.partner_country, "timezone": h.partner_tz}
    return [
        {"event": "signed_up", "at": iso(at - timedelta(minutes=2)), **who, "source": "invite",
         "consent": h.partner_consent},
        {"event": "partner_joined", "at": iso(at), "place_id": h.place_id, **who, "source": "invite"},
    ]


def after_join_events(rng, h: Hidden, joined: datetime, returns_week2: bool) -> list[dict]:
    """Shared activity after both are in. Couples who don't come back in week 2 go quiet.
    Shaped like the starter pack: these events carry place_id but no user_id."""
    base = {"place_id": h.place_id}
    out = []
    if rng.random() < 0.6:
        out.append({"event": "letter_opened", "at": iso(joined + timedelta(hours=rng.uniform(2, 30))), **base})
    if rng.random() < 0.35:
        out.append({"event": "movie_night", "at": iso(joined + timedelta(days=rng.uniform(1, 5))), **base})
        if rng.random() < 0.25:
            out.append({"event": "limit_reached", "limit": "4th_movie_night",
                        "at": iso(joined + timedelta(days=rng.uniform(5, 13))), **base})
    if not returns_week2:
        out.append({"event": "went_quiet", "at": iso(joined + timedelta(days=rng.uniform(8, 10))), **base})
    return out
