"""Stage 1 settings. Everything a founder might tune is here."""
import os
import re

# A thread must mention at least one of these to be worth an AI call (rules are free; AI isn't).
RELEVANT = re.compile(
    r"long[\s-]?distance|\bldr\b|moving (abroad|away|to)|move[sd]? (abroad|away|to)|study(ing)? abroad|"
    r"\bvisa\b|\badmit\b|masters|relocat|apart|time difference|km apart|"
    r"watch (netflix|movies?|shows?|together)|watch party|teleparty|screen ?shar|"
    r"netflix|prime video|hotstar|sony ?liv|zee5|crunchyroll|"
    r"virtual date|date night|couples? apps?|far apart",
    re.I,
)

# Never reply, never pass to AI: grief, breakups, crisis, control/abuse, minors.
SENSITIVE = {
    "breakup or grief": re.compile(r"\bbroke up\b|\bbreak ?up\b|\bdivorce|\bpassed away\b|\bgrief\b", re.I),
    "possible control or abuse": re.compile(r"checks my (location|phone)|gets angry if|\bcontrolling\b|\babus|\bthreaten", re.I),
    "crisis": re.compile(r"\bsuicid|\bself[- ]?harm|\bkill myself\b|\bwant to die\b", re.I),
    "possible minor": re.compile(r"\bi'?m 1[0-7]\b|\bi am 1[0-7]\b|\b1[0-7] ?(yo|y/o|years old)\b|high school", re.I),
}

# Remove anything that identifies a person before storing or sending text to AI.
REDACT = [
    (re.compile(r"\bu/[A-Za-z0-9_-]+"), "[user]"),
    (re.compile(r"@[A-Za-z0-9_.]{2,}"), "[handle]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[email]"),
    (re.compile(r"\+?\d[\d\s-]{8,}\d"), "[phone]"),
]

MIN_SCORE_FOR_QUEUE = 40          # below this, auto-rejected (saves founder time)
CLAUDE_MODEL = os.environ.get("SOULTIED_MODEL", "claude-haiku-5-5")
LANDING = "https://soultied.app/"
DISCLOSURE_MARKERS = ("i make soultied", "i'm building soultied", "i work on soultied", "(i make it)")
