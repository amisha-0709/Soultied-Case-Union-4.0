"""Reading and checking events in the starter-pack shape (case page 11)."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

EVENT_TYPES = {
    "signed_up", "place_created", "invite_shared", "partner_joined",
    "letter_opened", "movie_night", "limit_reached", "plus_started", "went_quiet",
}
# Fields each event must carry, matching the starter pack's data/events-sample.json:
# signed_up has no place_id; letters, movie nights, limits and went_quiet have no user_id.
REQUIRED = {
    "signed_up": ("event", "at", "user_id"),
    "place_created": ("event", "at", "place_id", "user_id"),
    "invite_shared": ("event", "at", "place_id", "user_id"),
    "partner_joined": ("event", "at", "place_id", "user_id"),
    "plus_started": ("event", "at", "place_id"),
}
DEFAULT_REQUIRED = ("event", "at", "place_id")


class BadEvent(ValueError):
    """An event we refuse to act on. It goes to the dead-letter file with the reason."""


def parse_time(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise BadEvent(f"timestamp has no timezone offset: {value!r}")
    return dt


def validate(raw: dict) -> dict:
    """Return a cleaned event or raise BadEvent. Never guesses missing data."""
    if not isinstance(raw, dict):
        raise BadEvent("event is not a JSON object")
    if raw.get("event") not in EVENT_TYPES:
        raise BadEvent(f"unknown event type: {raw.get('event')!r}")
    missing = [k for k in REQUIRED.get(raw["event"], DEFAULT_REQUIRED) if not raw.get(k)]
    if missing:
        raise BadEvent(f"missing fields: {', '.join(missing)}")
    ev = dict(raw)
    try:
        ev["at"] = parse_time(raw["at"])
    except (TypeError, ValueError) as exc:
        raise BadEvent(f"bad timestamp: {raw.get('at')!r}") from exc
    tz = raw.get("timezone")
    if tz:
        try:
            ZoneInfo(tz)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise BadEvent(f"unknown timezone: {tz!r}") from exc
    # Consent travels only on some events (signed_up, invite_shared). None = "this event says nothing".
    # When present it must be explicit: anything other than literal true counts as "no".
    if isinstance(raw.get("consent"), dict):
        ev["consent"] = {"email": raw["consent"].get("email") is True,
                         "push": raw["consent"].get("push") is True}
    else:
        ev["consent"] = None
    return ev


def event_key(raw: dict) -> str:
    """Same event delivered twice -> same key, so it is only acted on once."""
    basis = "|".join(str(raw.get(k, "")) for k in ("event", "at", "place_id", "user_id"))
    return hashlib.sha1(basis.encode()).hexdigest()[:16]


def load_events(path: str) -> list[dict]:
    """Read a JSON array file (like the starter pack's events-sample.json) or a .jsonl file."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read().strip()
    if text.startswith("["):
        return json.loads(text)
    return load_jsonl(path)


def load_jsonl(path: str) -> list[dict]:
    out = []
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                out.append({"_unparseable": line, "_line": n})
    return out
