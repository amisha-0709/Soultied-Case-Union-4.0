"""Message wording: seed templates, AI-drafted variants, the brand check and the approval queue.

How it fits together:
  * Every message the engine sends is built from a *template* (one wording, with
    {placeholders} for names and links).
  * A template can only be used once its status is "approved" by a person.
  * Claude drafts new variants. Each draft goes through brand_check() first; drafts that
    fail are rejected automatically, drafts that pass wait for the founder as "pending".
"""
from __future__ import annotations

import csv
import json
import os
import re
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone

from . import config

# Hand-written seed wording in Soultied's voice (page 11: "Make it feel like the same room").
# Placeholders: {creator}, {partner_word}, {link}, {show_hint}, {time_hint}
SEED_TEMPLATES = {
    "share_prompt": [
        ("Your room is ready",
         "You've built a little place for two. There's one seat left on the couch. "
         "Send {partner_word} your link when you're ready, on whatever app you two already talk on."),
    ],
    "seat_nudge_1": [
        ("{partner_word_cap}'s seat is still free",
         "Your room is waiting for {partner_word}. Links get buried in chats, so here's one "
         "you can paste again:\n\n\"I made us a little room. Come sit with me: {link}\"\n\n"
         "Today's letter stays sealed until you're both inside."),
        ("Make tonight the first night in",
         "Tip: an invite that comes with a plan gets a yes more often. Try:\n\n"
         "\"Want to watch something together tonight? Same show, same couch: {link}\"\n\n"
         "Movie nights work on the shows you already pay for."),
    ],
    "seat_nudge_2": [
        ("One last little nudge from us",
         "We won't keep reminding you. If {partner_word} hasn't had a chance yet, your room "
         "stays exactly as you left it, and the link still works: {link}"),
    ],
    "welcome_pair": [
        ("You're both here",
         "Two people on one couch. Your first letter is waiting: a few quick cards to tap "
         "through, then you get to see how the other one answered."),
    ],
    "first_letter": [
        ("Today's letter is here",
         "A few small questions, silly to deep. Open it whenever suits you; {partner_word} "
         "sees your answers once they've answered too."),
    ],
    "first_game": [
        ("Fancy a game?",
         "There are games for two in your room, live or turn by turn. Good for a ten-minute "
         "break between everything else."),
    ],
    "first_movie_night": [
        ("Plan your first movie night",
         "Pick a show you both like and a time that works for both of you. {time_hint}"
         "You'll watch in sync and can chat while it plays."),
    ],
    "first_week_fire": [
        ("One week in your room",
         "Your fire grows with every day you both show up. Here's to the first week of many."),
    ],
    "comeback": [
        ("Your room kept the fire going",
         "No pressure at all. Your room is here whenever you want it, letters and all. "
         "Pop in together when life gives you a quiet evening."),
    ],
}

# The tones we never want, checked as whole phrases/characters.
_HYPE = [p.lower() for p in config.BANNED_PHRASES]


@dataclass
class Template:
    template_id: str
    kind: str
    subject: str
    body: str
    status: str          # approved | pending | rejected
    source: str          # seed | claude
    check_notes: str = ""
    decided_by: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))


def brand_check(subject: str, body: str) -> list[str]:
    """Return a list of problems. Empty list = passes."""
    text = f"{subject}\n{body}"
    low = text.lower()
    problems = []
    for phrase in _HYPE:
        if phrase in low:
            problems.append(f"hype or pressure phrase: {phrase!r}")
    for ch in config.BANNED_CHARS:
        if ch in text:
            problems.append(f"off-brand character: {ch!r}")
    for word, must_mention in config.EXPLAIN_ON_FIRST_USE.items():
        if word in low and must_mention not in low:
            problems.append(f"uses {word!r} without explaining it")
    if len(body) > config.MAX_BODY_CHARS:
        problems.append(f"too long ({len(body)} chars > {config.MAX_BODY_CHARS})")
    if re.search(r"\b(sex|nude|explicit)\b", low):
        problems.append("explicit content")
    if re.search(r"\b(aanya|rohan)\b.*\b(love|loves|said|says)\b", low):
        problems.append("presents the demo couple as a real testimonial")
    # Placeholders must be ones the engine knows how to fill.
    allowed = {"creator", "partner_word", "partner_word_cap", "link", "show_hint", "time_hint"}
    for ph in re.findall(r"\{(\w+)\}", text):
        if ph not in allowed:
            problems.append(f"unknown placeholder {{{ph}}}")
    return problems


class TemplateStore:
    """The approval queue. Stored as a CSV the founder can open in Sheets/Excel."""

    FIELDS = list(Template.__dataclass_fields__)

    def __init__(self, path: str):
        self.path = path
        self.items: dict[str, Template] = {}
        if os.path.exists(path):
            with open(path, newline="", encoding="utf-8") as fh:
                for row in csv.DictReader(fh):
                    self.items[row["template_id"]] = Template(**row)

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(self.path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=self.FIELDS)
            w.writeheader()
            for t in self.items.values():
                w.writerow(asdict(t))

    def add(self, kind: str, subject: str, body: str, source: str) -> Template:
        n = sum(1 for t in self.items.values() if t.kind == kind) + 1
        problems = brand_check(subject, body)
        t = Template(
            template_id=f"{kind}-{n}", kind=kind, subject=subject, body=body,
            status="rejected" if problems else "pending", source=source,
            check_notes="; ".join(problems) or "passed brand check",
            decided_by="brand_check" if problems else "",
        )
        self.items[t.template_id] = t
        return t

    def seed(self) -> None:
        for kind, variants in SEED_TEMPLATES.items():
            if any(t.kind == kind for t in self.items.values()):
                continue
            for subject, body in variants:
                self.add(kind, subject, body, source="seed")

    def decide(self, template_id: str, status: str, who: str) -> Template:
        t = self.items[template_id]
        if status == "approved" and brand_check(t.subject, t.body):
            raise ValueError(f"{template_id} fails the brand check and cannot be approved as written")
        t.status, t.decided_by = status, who
        return t

    def approved(self, kind: str) -> list[Template]:
        return [t for t in self.items.values() if t.kind == kind and t.status == "approved"]


# ---- Claude: draft new variants for the founder -----------------------------

_SYSTEM = """You write short in-app and email messages for Soultied, a cosy pixel-art shared room for couples who live apart.
Voice: warm, calm, clear about what a feature does. Cosy but never syrupy. Flirty is fine, explicit never.
Never: hype ("revolutionise", "unlock premium"), pressure or guilt ("last chance", "don't lose"), hearts or emoji,
claims about other couples, fake testimonials, or relationship advice. Name streaming services in words if at all.
If you mention "stitches", explain them as Soultied's little currency for decorating the room.
These messages go ONLY to the person who built the room and asked for updates, never to their partner directly.
Use only these placeholders where useful: {partner_word} (e.g. "your person"), {partner_word_cap}, {link}, {time_hint}."""

_KIND_BRIEF = {
    "share_prompt": "In-app card shown 2 hours after someone built a room but hasn't sent the invite link yet.",
    "seat_nudge_1": "First reminder, ~20 hours after the invite link was sent and the partner hasn't joined. Give them a ready-to-paste line they can send their partner in their own chat app.",
    "seat_nudge_2": "Second and final reminder, ~52 hours after the invite. Gentle, says we won't keep reminding them.",
    "first_movie_night": "Sent to both partners on day 4 together, suggesting they plan a first movie night at a time that suits both time zones.",
    "comeback": "Sent once to a couple where neither has visited for 7 days. No guilt, no assumptions about their relationship.",
}

_SCHEMA = {
    "type": "object",
    "properties": {
        "variants": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"subject": {"type": "string"}, "body": {"type": "string"}},
                "required": ["subject", "body"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["variants"],
    "additionalProperties": False,
}


def draft_variants_with_claude(kind: str, n: int = config.VARIANTS_PER_KIND) -> list[tuple[str, str]]:
    """Ask Claude for n wording variants. Returns [] (and says why) if Claude isn't available."""
    try:
        import anthropic
    except ImportError:
        print("  [claude] SDK not installed; skipping AI drafts (pip install anthropic)")
        return []
    client = anthropic.Anthropic()
    try:
        response = client.beta.messages.create(
            model=config.CLAUDE_MODEL,
            max_tokens=4000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": _SCHEMA}},
            system=_SYSTEM,
            messages=[{
                "role": "user",
                "content": f"Write {n} different variants for this moment:\n{_KIND_BRIEF.get(kind, kind)}\n"
                           f"Subject under 45 characters. Body under 300 characters.",
            }],
        )
    except anthropic.AuthenticationError as e:
        print(f"  [claude] 401 key not accepted: {e.message}")
        return []
    except anthropic.RateLimitError as e:
        print(f"  [claude] 429 rate limited: {e.message} (retry-after: {e.response.headers.get('retry-after', '?')}s)")
        return []
    except anthropic.APIStatusError as e:
        print(f"  [claude] API error {e.status_code}: {e.message}")
        return []
    except anthropic.APIConnectionError:
        print("  [claude] network error; skipping AI drafts")
        return []
    if response.stop_reason == "refusal":
        print("  [claude] request declined; skipping")
        return []
    text = "".join(b.text for b in response.content if b.type == "text")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        print("  [claude] reply was not valid JSON; skipping")
        return []
    return [(v["subject"], v["body"]) for v in data.get("variants", [])][:n]


def has_claude_credentials() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))


def render(t: Template, fields: dict) -> tuple[str, str]:
    safe = {k: fields.get(k, "") for k in ("creator", "partner_word", "partner_word_cap", "link", "show_hint", "time_hint")}
    return t.subject.format(**safe), t.body.format(**safe)
