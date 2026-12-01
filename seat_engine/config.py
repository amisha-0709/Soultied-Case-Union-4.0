"""Every number the founder might want to change lives here, in one place."""
from datetime import timedelta
import os

# ---- Timing (Stage 2: SEAT) -------------------------------------------------
# If a place is built but no invite goes out, show an in-app "share your room" card.
SHARE_PROMPT_AFTER = timedelta(hours=2)
# Reminders to the creator (never to the partner) while the second seat is empty.
NUDGE_1_AFTER_INVITE = timedelta(hours=20)
NUDGE_2_AFTER_INVITE = timedelta(hours=52)
# The case's headline metric: both seats filled within 72 hours.
SEAT_WINDOW = timedelta(hours=72)
# The appendix definition of "second seat": partner joined within 7 days.
SEAT_WINDOW_APPENDIX = timedelta(days=7)

# Messages only go out inside a person's local evening.
SEND_WINDOW_LOCAL = (18, 22)  # 6 PM to 10 PM, in the recipient's own time zone

# ---- Caps and stop rules -----------------------------------------------------
MAX_SEAT_NUDGES = 2              # reminders per place before the partner joins
MAX_MESSAGES_PER_USER_PER_DAY = 1
COMEBACK_COOLDOWN = timedelta(days=14)  # at most one "we miss you" per couple per 14 days

# ---- First week together (starts when partner_joined arrives) ---------------
# (day offset, kind, the event that means "already done, skip it")
FIRST_WEEK_PLAN = [
    (1, "first_letter", "letter_opened"),
    (3, "first_game", None),
    (4, "first_movie_night", "movie_night"),
    (7, "first_week_fire", None),
]

# ---- Human approval ----------------------------------------------------------
# "template": the founder approves each message *wording* once; the engine only
#             fills in names/links. Nothing unapproved can ever be sent.
# "every_message": every single outgoing message waits in the queue for a person.
APPROVAL_MODE = os.environ.get("SOULTIED_APPROVAL_MODE", "template")

# ---- AI ----------------------------------------------------------------------
# Used only to draft new wording variants for the founder to approve.
CLAUDE_MODEL = os.environ.get("SOULTIED_MODEL", "claude-haiku-5-5")
VARIANTS_PER_KIND = 3

# ---- Brand rules from the case (page 9 and 11) -------------------------------
BANNED_PHRASES = [
    "revolutionise", "revolutionize", "unlock premium", "premium engagement",
    "engagement features", "boost engagement",
    "game-changer", "game changer", "act now", "hurry", "last chance",
    "don't miss out", "limited time", "guaranteed", "best app",
    "thousands of couples", "couples love", "your relationship needs",
    "save your relationship", "fix your relationship", "don't lose",
    "100%", "!!",
]
BANNED_CHARS = ["❤", "💕", "💖", "💗", "😍", "🔥", "💯"]  # hearts and hype emoji are off-brand
EXPLAIN_ON_FIRST_USE = {
    "stitches": "currency",   # if "stitches" appears, the text must say what they are
    "after dark": "question",  # if "After dark" appears, the text must say it's a set of questions
}
MAX_BODY_CHARS = 420
