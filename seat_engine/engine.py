"""The Stage 2 engine: reacts to Soultied events, schedules messages, and enforces the rules.

Rules it enforces (all of them are checked again at send time, not just when scheduled):
  * Before the partner joins, messages go ONLY to the creator (the person who consented).
    The partner is never contacted by us until they have joined and given their own consent.
  * partner_joined cancels every pending reminder, immediately.
  * At most MAX_SEAT_NUDGES reminders per place; at most one message per person per day.
  * Messages land in the recipient's local evening, never at 3 AM.
  * Channel follows consent: email only if consent.email, push only if consent.push,
    otherwise an in-app card (seen on their next visit; no notification).
  * Only approved wording can be sent. No approved wording -> message is held, not sent.
  * Duplicate events are ignored; malformed events go to a dead-letter list with the reason;
    events that arrive before their place exists are parked and replayed in order.
"""
from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import config
from .copywriter import TemplateStore, render
from .events import BadEvent, event_key, validate

PRE_JOIN_KINDS = {"share_prompt", "seat_nudge_1", "seat_nudge_2"}


@dataclass
class Person:
    user_id: str
    tz: str


@dataclass
class Place:
    place_id: str
    created_at: datetime
    creator: Person
    source: str = "unknown"
    invite_shared_at: datetime | None = None
    invite_channel: str | None = None
    partner: Person | None = None
    joined_at: datetime | None = None
    done: set = field(default_factory=set)          # event types seen after joining
    last_comeback: datetime | None = None
    plus: bool = False


@dataclass
class Message:
    msg_id: str
    place_id: str
    to_user: str
    kind: str
    due_at: datetime
    status: str = "scheduled"   # scheduled | sent | cancelled | held | awaiting_approval
    channel: str = ""
    reason: str = ""
    template_id: str = ""
    subject: str = ""
    body: str = ""
    skip_if: str | None = None
    sent_at: datetime | None = None
    fields: dict = field(default_factory=dict)


def _utc(dt: datetime) -> datetime:
    return dt.astimezone(timezone.utc)


def next_send_time(dt: datetime, tz: str) -> datetime:
    """Earliest moment >= dt that falls inside the recipient's local evening window."""
    start, end = config.SEND_WINDOW_LOCAL
    local = dt.astimezone(ZoneInfo(tz))
    if start <= local.hour < end:
        return _utc(local)
    target = local.replace(hour=start, minute=0, second=0, microsecond=0)
    if local.hour >= end:
        target += timedelta(days=1)
    return _utc(target)


def shared_evening(day_utc: datetime, tz_a: str, tz_b: str) -> datetime | None:
    """First hour in the 24h from day_utc that is evening for BOTH people, or None."""
    start, end = config.SEND_WINDOW_LOCAL
    t = _utc(day_utc).replace(minute=0, second=0, microsecond=0)
    for _ in range(24):
        la, lb = t.astimezone(ZoneInfo(tz_a)), t.astimezone(ZoneInfo(tz_b))
        if start <= la.hour < end and start <= lb.hour < end:
            return t
        t += timedelta(hours=1)
    return None


def _clock(dt: datetime, tz: str) -> str:
    return dt.astimezone(ZoneInfo(tz)).strftime("%I:%M %p").lstrip("0")


class SeatEngine:
    def __init__(self, store: TemplateStore, approval_mode: str = config.APPROVAL_MODE, on_send=None):
        self.store = store
        self.approval_mode = approval_mode
        self.on_send = on_send
        self.places: dict[str, Place] = {}
        self.messages: list[Message] = []
        self.seen: set[str] = set()
        self.parked: dict[str, list[dict]] = defaultdict(list)
        self.dead: list[dict] = []
        self.log: list[dict] = []
        self.sent_per_day: Counter = Counter()
        # Latest explicit consent per person. Consent arrives on signed_up / invite_shared,
        # not on every event, and is read again at send time (so a withdrawal applies at once).
        self.consent: dict[str, dict] = {}
        self._n = 0

    # ---------------------------------------------------------------- logging
    def _note(self, at, place_id, what, **detail):
        self.log.append({"at": _utc(at).isoformat(timespec="minutes") if at else None,
                         "place_id": place_id, "what": what, **detail})

    # ---------------------------------------------------------------- intake
    def ingest(self, raw: dict) -> None:
        if "_unparseable" in raw:
            self.dead.append({"event": raw, "reason": f"line {raw.get('_line')} is not valid JSON"})
            self._note(None, None, "dead_letter", reason="not valid JSON")
            return
        key = event_key(raw)
        if key in self.seen:
            self._note(None, raw.get("place_id"), "duplicate_ignored", event=raw.get("event"))
            return
        try:
            ev = validate(raw)
        except BadEvent as exc:
            self.dead.append({"event": raw, "reason": str(exc)})
            self._note(None, raw.get("place_id"), "dead_letter", reason=str(exc))
            return
        self.seen.add(key)
        if ev["consent"] is not None and ev.get("user_id"):
            self.consent[ev["user_id"]] = ev["consent"]
        if ev["event"] == "signed_up":
            self._on_signed_up(ev, None)
            return
        place = self.places.get(ev["place_id"])
        if place is None and ev["event"] != "place_created":
            self.parked[ev["place_id"]].append(ev)
            self._note(ev["at"], ev["place_id"], "parked_until_place_exists", event=ev["event"])
            return
        getattr(self, f"_on_{ev['event']}")(ev, place)

    # ---------------------------------------------------------------- handlers
    def _on_signed_up(self, ev, place):
        self._note(ev["at"], ev.get("place_id"), "signed_up", user=ev["user_id"],
                   consent=self.consent.get(ev["user_id"]))

    def _on_place_created(self, ev, place):
        if place is not None:
            return
        creator = Person(ev["user_id"], ev.get("timezone") or "UTC")
        place = Place(ev["place_id"], ev["at"], creator, source=ev.get("source") or "unknown")
        self.places[place.place_id] = place
        self._note(ev["at"], place.place_id, "place_created", source=place.source)
        self._schedule(place, creator.user_id, "share_prompt", ev["at"] + config.SHARE_PROMPT_AFTER,
                       channel="in_app")
        for parked in sorted(self.parked.pop(place.place_id, []), key=lambda e: e["at"]):
            self._note(parked["at"], place.place_id, "replaying_parked_event", event=parked["event"])
            getattr(self, f"_on_{parked['event']}")(parked, place)

    def _on_invite_shared(self, ev, place):
        if place.joined_at:
            self._note(ev["at"], place.place_id, "invite_after_join_ignored")
            return
        if place.invite_shared_at is None:
            place.invite_shared_at = ev["at"]
            place.invite_channel = ev.get("channel")
        self._cancel(place, {"share_prompt"}, "invite already sent")
        self._note(ev["at"], place.place_id, "invite_shared", channel=ev.get("channel"))
        already = sum(1 for m in self.messages if m.place_id == place.place_id and m.kind.startswith("seat_nudge"))
        if already:
            return  # re-shared link: keep the original reminder clock, don't stack reminders
        for kind, after in (("seat_nudge_1", config.NUDGE_1_AFTER_INVITE),
                            ("seat_nudge_2", config.NUDGE_2_AFTER_INVITE))[: config.MAX_SEAT_NUDGES]:
            self._schedule(place, place.creator.user_id, kind, ev["at"] + after)

    def _on_partner_joined(self, ev, place):
        if place.joined_at:
            return
        if ev["user_id"] == place.creator.user_id:
            self.dead.append({"event": {**ev, "at": ev["at"].isoformat()},
                              "reason": "partner_joined from the creator's own account"})
            self._note(ev["at"], place.place_id, "dead_letter", reason="creator cannot fill their own second seat")
            return
        place.partner = Person(ev["user_id"], ev.get("timezone") or place.creator.tz)
        place.joined_at = ev["at"]
        hours = (ev["at"] - place.created_at).total_seconds() / 3600
        n = self._cancel(place, PRE_JOIN_KINDS, "partner joined")
        self._note(ev["at"], place.place_id, "partner_joined", hours_to_second_seat=round(hours, 1),
                   reminders_cancelled=n)
        for who in (place.creator, place.partner):
            self._schedule(place, who.user_id, "welcome_pair", ev["at"], channel="in_app")
        self._plan_first_week(place)

    def _on_letter_opened(self, ev, place):
        self._mark_done(place, ev)

    def _on_movie_night(self, ev, place):
        self._mark_done(place, ev)

    def _on_limit_reached(self, ev, place):
        # Stage 3 (KEEP & GROW) is mapped, not built: we hand the moment over with context.
        self._note(ev["at"], place.place_id, "stage3_handoff_plus_moment",
                   limit=ev.get("limit", "unspecified"), both_seats=bool(place.joined_at))

    def _on_plus_started(self, ev, place):
        place.plus = True
        self._note(ev["at"], place.place_id, "plus_started")

    def _on_went_quiet(self, ev, place):
        if not place.joined_at:
            self._note(ev["at"], place.place_id, "quiet_before_join_no_message")
            return
        if place.last_comeback and ev["at"] - place.last_comeback < config.COMEBACK_COOLDOWN:
            self._note(ev["at"], place.place_id, "comeback_suppressed_cooldown")
            return
        place.last_comeback = ev["at"]
        for who in (place.creator, place.partner):
            self._schedule(place, who.user_id, "comeback", ev["at"])

    # ---------------------------------------------------------------- helpers
    def _mark_done(self, place, ev):
        place.done.add(ev["event"])
        for m in self.messages:
            if m.place_id == place.place_id and m.status == "scheduled" and m.skip_if == ev["event"]:
                m.status, m.reason = "cancelled", f"they already did it ({ev['event']})"
        self._note(ev["at"], place.place_id, ev["event"])

    def _plan_first_week(self, place):
        a, b = place.creator, place.partner
        for offset, kind, skip_if in config.FIRST_WEEK_PLAN:
            day = place.joined_at + timedelta(days=offset) - timedelta(hours=12)
            slot = shared_evening(day, a.tz, b.tz)
            for who, other in ((a, b), (b, a)):
                # No shared evening: each person gets it in their own evening of the SAME plan day.
                due = slot or next_send_time(day, who.tz)
                fields = {}
                if kind == "first_movie_night":
                    if slot:
                        fields["time_hint"] = (f"Evenings line up at {_clock(slot, who.tz)} your time "
                                               f"({_clock(slot, other.tz)} theirs). ")
                    else:
                        fields["time_hint"] = ("Your evenings don't overlap, so a weekend morning for one "
                                               "of you might be the easiest night in. ")
                self._schedule(place, who.user_id, kind, due, skip_if=skip_if, fields=fields,
                               exact_time=bool(slot))

    def _schedule(self, place, user_id, kind, due, channel="", skip_if=None, fields=None, exact_time=False):
        self._n += 1
        m = Message(f"m{self._n:05d}", place.place_id, user_id, kind, _utc(due), channel=channel,
                    skip_if=skip_if, fields=fields or {})
        m.fields["_exact"] = exact_time
        self.messages.append(m)
        return m

    def _cancel(self, place, kinds, reason) -> int:
        n = 0
        for m in self.messages:
            if m.place_id == place.place_id and m.kind in kinds and m.status in ("scheduled", "held", "awaiting_approval"):
                m.status, m.reason = "cancelled", reason
                n += 1
        return n

    def _person(self, place, user_id) -> Person:
        if user_id == place.creator.user_id:
            return place.creator
        return place.partner

    def next_due(self) -> datetime | None:
        due = [m.due_at for m in self.messages if m.status == "scheduled"]
        return min(due) if due else None

    # ---------------------------------------------------------------- sending
    def tick(self, now: datetime) -> list[Message]:
        """Send everything due by `now`. Every rule is re-checked here."""
        sent = []
        while True:
            due = sorted((m for m in self.messages if m.status == "scheduled" and m.due_at <= _utc(now)),
                         key=lambda m: m.due_at)
            if not due:
                return sent
            before = [(m.msg_id, m.status, m.due_at) for m in due]
            self._process(due, sent)
            if before == [(m.msg_id, m.status, m.due_at) for m in due]:
                return sent  # nothing changed; avoid spinning

    def _process(self, due: list[Message], sent: list[Message]) -> None:
        for m in due:
            place = self.places[m.place_id]
            person = self._person(place, m.to_user)
            # Hard stop rules
            if m.kind in PRE_JOIN_KINDS and place.joined_at:
                m.status, m.reason = "cancelled", "partner joined"
                continue
            if person is None or (place.partner is None and m.to_user != place.creator.user_id):
                m.status, m.reason = "cancelled", "recipient has not joined; we never contact them"
                continue
            if m.skip_if and m.skip_if in place.done:
                m.status, m.reason = "cancelled", f"they already did it ({m.skip_if})"
                continue
            # Channel from consent, read now (no record of consent = in-app only)
            consent = self.consent.get(m.to_user, {})
            if m.channel != "in_app":
                m.channel = "email" if consent.get("email") else "push" if consent.get("push") else "in_app"
            # Timing: local evening (in-app cards wait silently, no need to time them)
            if m.channel != "in_app" and not m.fields.get("_exact"):
                ok_time = next_send_time(m.due_at, person.tz)
                if ok_time > m.due_at:
                    m.due_at, m.reason = ok_time, "moved into their local evening"
                    continue
            # Frequency cap (notifications only)
            if m.channel != "in_app":
                day = m.due_at.astimezone(ZoneInfo(person.tz)).date()
                if self.sent_per_day[(m.to_user, day)] >= config.MAX_MESSAGES_PER_USER_PER_DAY:
                    m.due_at = next_send_time(m.due_at + timedelta(days=1) - timedelta(hours=4), person.tz)
                    m.reason = "daily cap reached; moved to tomorrow evening"
                    continue
            # Wording must be approved by a person
            options = self.store.approved(m.kind)
            if not options:
                m.status, m.reason = "held", "no approved wording for this message yet"
                self._note(m.due_at, m.place_id, "held_no_approved_wording", kind=m.kind)
                continue
            idx = int(hashlib.sha1(m.place_id.encode()).hexdigest(), 16) % len(options)  # stable A/B split
            t = options[idx]
            fields = {"partner_word": "your person", "partner_word_cap": "Your person",
                      "link": f"https://soultied.app/p/{m.place_id}?utm_source=seat_engine&utm_content={t.template_id}",
                      **{k: v for k, v in m.fields.items() if not k.startswith("_")}}
            m.template_id = t.template_id
            m.subject, m.body = render(t, fields)
            if self.approval_mode == "every_message" and m.channel != "in_app":
                m.status, m.reason = "awaiting_approval", "approval mode: a person approves each message"
                continue
            m.status, m.sent_at = "sent", m.due_at
            if m.channel != "in_app":
                self.sent_per_day[(m.to_user, m.due_at.astimezone(ZoneInfo(person.tz)).date())] += 1
            self._note(m.due_at, m.place_id, "sent", kind=m.kind, channel=m.channel, to=m.to_user,
                       template=t.template_id)
            sent.append(m)
            if self.on_send:
                self.on_send(m)

    def approve_message(self, msg_id: str) -> Message:
        """every_message mode: a person approves one queued message."""
        m = next(x for x in self.messages if x.msg_id == msg_id)
        place = self.places[m.place_id]
        if m.kind in PRE_JOIN_KINDS and place.joined_at:
            m.status, m.reason = "cancelled", "partner joined before approval"
            return m
        m.status, m.sent_at, m.reason = "sent", m.due_at, "approved by a person"
        self._note(m.due_at, m.place_id, "sent_after_approval", kind=m.kind)
        if self.on_send:
            self.on_send(m)
        return m

    # ---------------------------------------------------------------- numbers
    def metrics(self) -> dict:
        places = list(self.places.values())
        n = len(places)
        invited = sum(1 for p in places if p.invite_shared_at)
        joined = [p for p in places if p.joined_at]
        in72 = sum(1 for p in joined if p.joined_at - p.created_at <= config.SEAT_WINDOW)
        in7d = sum(1 for p in joined if p.joined_at - p.created_at <= config.SEAT_WINDOW_APPENDIX)
        hrs = sorted((p.joined_at - p.created_at).total_seconds() / 3600 for p in joined)
        status = Counter(m.status for m in self.messages)
        sent_kind = Counter(m.kind for m in self.messages if m.status == "sent")
        by_source = defaultdict(lambda: [0, 0])
        for p in places:
            by_source[p.source][0] += 1
            if p.joined_at and p.joined_at - p.created_at <= config.SEAT_WINDOW_APPENDIX:
                by_source[p.source][1] += 1
        return {
            "places": n,
            "invites_shared": invited,
            "second_seat_72h": in72,
            "second_seat_72h_rate": round(in72 / n, 3) if n else 0,
            "second_seat_7d": in7d,
            "second_seat_7d_rate": round(in7d / n, 3) if n else 0,
            "median_hours_to_second_seat": round(hrs[len(hrs) // 2], 1) if hrs else None,
            "messages_by_status": dict(status),
            "messages_sent_by_kind": dict(sent_kind),
            "reminders_cancelled_by_join": sum(1 for m in self.messages if m.reason == "partner joined"),
            "dead_letters": len(self.dead),
            "duplicates_ignored": sum(1 for l in self.log if l["what"] == "duplicate_ignored"),
            "second_seat_7d_by_source": {s: {"places": a, "rate": round(b / a, 3)} for s, (a, b) in sorted(by_source.items())},
        }
