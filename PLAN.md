# Soultied × Case Union 4.0: plan from now to submission

Written 2 Dec 2026, 01:00 IST. **Submission deadline: 12:00 IST today, on Unstop.** Late entries aren't judged. Our own hard stop is 11:30.

---

## 0. Where we stand

| Piece | Status |
|---|---|
| Research and strategy | Done. See [docs/RESEARCH.md](docs/RESEARCH.md). Key findings are summarised below. |
| Stage 2 SEAT engine (deepest stage) | **Built and runs.** 22 rule tests pass. Processes the starter pack's `events-sample.json` with zero rejected events. Cohort simulation done. |
| Starter pack | Read. Brand rules match the engine's brand check. Art, 8 screens and the font are available for the deck. |
| Stage 1 FIND (second running stage) | **Built (02:00).** Rules path runs on 14 mock threads; 35 tests pass across both stages. The Claude step needs `ANTHROPIC_API_KEY`, and mock threads still need swapping for real ones. |
| Deck, video, run sheet, packaging | Not started. |

### Judging weights, and what each one needs from us

| Criterion | Weight | What it needs from us |
|---|---|---|
| It actually works | 25% | The video shows the machine running, **including when things go wrong** |
| Funnel thinking | 25% | The second seat as the core problem, clear metrics, impact with stated assumptions |
| Sounds and looks like Soultied | 20% | Pixelify Sans only, the page-11 palette, pack art only, cosy and clear copy |
| Cost, effort, scale | 15% | ₹ per month, founder hours per week, what breaks at 10× |
| Responsible by design | 15% | Consent, platform rules and human approval built in |

---

## 1. Strategy (locked)

- **One line:** *Don't acquire users. Complete rooms.*
- **Problem we chose:** the empty second seat. 392 of 697 rooms never get their person. This is free to fix, because these couples are already acquired.
- **Segment:** global English-speaking couples in their first months apart, which is the founder's own target.
  - Beachhead: Indian students moving abroad.
  - Indian intercity couples come after the iPhone app ships, because the extension needs a laptop.
- **Soultied's edge:**
  - Movie nights on 9 paid streaming services (including JioHotstar, Sony LIV and ZEE5), with cameras, inside the couple's own room.
  - The closest competitor (Duoloft) only has YouTube. "One pays, both get it" is **not** unique, since Paired does it too.
- **Deepest stage: 2 (SEAT).** It is free, fully in our control, and readable within 72 hours.
- **Second running stage: 1 (FIND).** It shows AI earning its place and puts human approval on public posts.
- **Stage 3 (KEEP & GROW):** mapped, not built. The handoff events are already logged.

---

## 2. Funnel map (this goes on slide 4)

| Stage | Trigger | What goes out | Who / what sends it | Number to watch |
|---|---|---|---|---|
| **1 FIND** | Public thread or URL pasted in; seasonal calendar (admissions, visas, move-in, Valentine's Day) | Helpful reply draft, pixel-art post idea, FAQ line for `/watch/<service>` pages | Claude drafts → brand check → **founder approves** → founder posts from their own account | Approved items/week; sign-ups by `utm_source`; **second seats by source** |
| **2 SEAT** | `place_created` with no invite after 2h | In-app "one seat waiting" card | Engine (in-app only) | Invite share rate |
| | `invite_shared`, no join after 20h / 52h | Reminder with a ready-to-paste line for the partner | Engine → creator only, through consented channel, local evening | **Second seat ≤ 72h**, second seat ≤ 7d |
| | `partner_joined` | Cancels all reminders; welcome card for both | Engine | Hours to second seat |
| | Days 1/3/4/7 together | First letter, game, movie night (at a time that suits both zones), one-week fire | Engine → both, skipped if already done | **Both back in week 2** |
| **3 KEEP** | `went_quiet` | One gentle "your room is here" (max once per 14 days) | Engine | Week-4 couples |
| **3 GROW** | `limit_reached` (4th movie night, locked escape room) | Plus offer in context: "one of you pays, you both get it" | *Mapped*: handed to Stage 3 | Plus starts in 30 days |
| | India Plus code close to expiry (no auto-renew) | Renewal reminder after a good shared moment | *Mapped* | Renewal rate |
| | After a `movie_night` | Couple-to-couple invite | *Mapped* | Couples referred |

---

## 3. What's left to build: Stage 1 FIND (about 2.5h, Claude + 1 teammate)

### Scope (small and solid)

1. **Input:** `stage1/inputs.csv`, with columns url, platform, community, text.
   - A teammate fills it by hand with **12–15 real public threads**: r/LongDistance, r/studyAbroad, Quora and similar.
   - Copy only the public post text. No usernames, no private data.
   - Include 2–3 deliberately bad ones: a breakup thread, a sub that bans promotion, and a duplicate.
2. **Pre-filter (rules, free):** keyword match on long-distance, watch-together, moving and visa terms, and service names. Drop the rest.
3. **Safety gate (rules):**
   - Skip distress, breakup, abuse and minors.
   - Check `stage1/community_rules.csv`, a hand-made table with a `promo_allowed` column. Where promotion isn't allowed, write a help-only draft with no link.
4. **Classify and draft (Claude, structured output):**
   - Intent, timing, fit, and a 0–100 score.
   - A reply draft that leads with help and says "I make Soultied" if it mentions the product.
   - An optional post idea.
5. **Brand check:** reuse the Stage 2 `brand_check()`.
6. **Approval queue:** `approvals/stage1_queue.csv`. The founder approves, edits or rejects, and nothing posts by itself.
7. **Tracking link** per approved item: `?utm_source=reddit&utm_content=<item_id>`. This becomes the `source` on `signed_up` and `place_created` events, so Stage 2's "second seat by source" closes the loop.
8. **Failure paths in the demo:**
   - Breakup thread: no reply.
   - No-promo sub: help-only draft.
   - Hype draft: rejected.
   - Duplicate URL: skipped.
   - Claude unavailable: item held, nothing invented.
9. **Tests:** 5–6 more unit tests.

> **Needs from you:** an `ANTHROPIC_API_KEY` (a few dollars of credit is plenty). Without it, Stage 1's AI step can't be shown running. That is a "works" risk: the code would still run, but the AI step would only hold items.

---

## 4. The deck (10 slides, PDF)

Pixelify Sans only. Palette: Ink #2B1E1C, Paper #F4E8D0, Paper light #FFF8EA, Terracotta #B8674F, Sage #8A9A72, Butter #E2B359, Cocoa #7A5A48, Starlight #1B1F3A. Square corners, chunky ink borders, hard shadow. Art and screens from the pack only. Services named in words, never logos. No hearts or pink. Aanya and Rohan appear only as characters.

| # | Slide | Content |
|---|---|---|
| 1 | **Two seats, one room** | "Don't acquire users. Complete rooms." Pixel couple on the couch. Team name. |
| 2 | **The problem as we see it** | 392 of 697 rooms never get their person; 166 couples don't return in week 2. Source table: word of mouth 55% vs Product Hunt 27%. Launch week brought volume but lower-quality rooms (39% vs ~45%). |
| 3 | **Who, when, and why Soultied** | First months apart; the moments (admission results, visa wait, airport goodbye). Edge = movie night on your own shows, in your own room. Honest competitor note. |
| 4 | **Funnel map** | Table from section 2, with the 3 stages coloured. |
| 5 | **The machine** | One diagram: public inputs and product events → rules engine plus Claude (drafts only) → human approval → consented channels → metrics. Label what's AI and what's rules. |
| 6 | **Stage 2 deep dive** | Timeline: hour 0 → 2h card → 20h reminder → 52h last → join cancels all → day 1/3/4/7. The rules list. **Product recs:** invite preview page for the partner; "watch with me tonight" as the invite; ask "when is evening for them?" |
| 7 | **What it produced** | Real outputs: a sent reminder, the time-zone movie-night line, the rejected hype draft, the starter-pack replay with 0 rejected events, a Stage 1 approved reply, the founder's queue. |
| 8 | **Expected impact** | Second seat 7d: 43.2% → 58.1%. Both back in week 2: 147 → 235. Plus: 10.6 → 16.9 per monthly cohort, adding up month on month. **Assumptions shown on the slide.** A 20% holdout A/B test gives a day-7 readout. |
| 9 | **Cost, effort, scale** | Real spend: well under ₹1,000/month of the ₹4,000 cap (Claude ≈ ₹20–400 depending on model; hosting ₹0–500; email free tier). Founder: about 3h/week. What breaks at 10×: in-memory state, email quota, approval time on Stage 1 only. |
| 10 | **Responsible by design, and risks** | Never message the partner before they join; consent re-checked at send; local-evening only; caps; nothing public without the founder; no scraping (Reddit API needs approval, so URLs are pasted by hand); "I make Soultied" disclosure; no fake testimonials. Risks: assumed effects, App Store dependency (Rave), Reddit account reputation, wording fatigue. |

---

## 5. Demo video (≤ 5 min, screen recording, opens without sign-in)

| Time | Show | Say |
|---|---|---|
| 0:00–0:20 | Slide 1 | "392 of 697 rooms never get their second person. Our machine completes rooms." |
| 0:20–1:20 | **Stage 1**: run it on the real threads; open the queue CSV in Sheets; approve one; show the breakup thread skipped and the no-promo sub getting a help-only draft | "AI reads and drafts. A person approves. Nothing posts by itself." |
| 1:20–1:40 | The approved reply's tracking link → a `signed_up` event with `source=reddit` | "This is how we count couples per source, not sign-ups." |
| 1:40–3:30 | **Stage 2**: `python run_demo.py`. Show the brand check rejecting the hype draft; the founder approving wording; scenario A (reminder sent, partner joins, last reminder cancelled); the no-consent couple getting in-app only; duplicate, out-of-order and broken events; held comeback | "Rules decide who, when and how. Every rule is checked again at send time." |
| 3:30–4:00 | `python run_demo.py sample` on the starter pack file | "Zero rejected events on Soultied's own sample." |
| 4:00–4:40 | Cohort table and assumptions | "43% → 58% second seat, *if* reminders work as assumed. Here's how we'd test it in a week." |
| 4:40–5:00 | Cost and founder hours | "Under ₹1,000 a month, about 3 hours a week." |

Record at 1080p with a large terminal font. Do two takes. Upload to YouTube (unlisted) or Drive ("anyone with the link"). **Test the link in a private window.**

---

## 6. Run sheet (one page): content

**What runs when:**

| When | What |
|---|---|
| On every product event | Stage 2 |
| Every 15 min | The send check |
| Daily, 15 min | Founder pastes or collects threads; Stage 1 runs |
| Weekly | Wording review, metrics, dead letters |

**What a person approves:** every Stage 1 reply or post, and every Stage 2 wording template (once).

**Hours per week:**

| Task | Time |
|---|---|
| Stage 1 approvals (15–20 min/day) | about 2h |
| Stage 2 review | about 1h |
| **Total** | **about 3h** |

**Monthly cost:**

| Item | Cost |
|---|---|
| Claude | ₹20 (Haiku) to ₹400 (Opus) |
| Hosting | ₹0–500 |
| Email | free tier |
| **Total** | **under ₹1,000** |

**What breaks first at 10×:**
1. Stage 1 approval time. Fix: auto-reject scores under 40, batch approvals.
2. In-memory state. Fix: SQLite.
3. Email free-tier quota.
4. Community rules going stale. Fix: monthly re-check.

---

## 7. Hour-by-hour timeline (IST, today)

Roles: **A** = builder (works with Claude), **B** = deck, **C** = research inputs and video. With two people, B takes C's work.

| Time | A (build) | B (deck) | C (inputs and video) |
|---|---|---|---|
| 01:00–01:30 | Get API key; review plan | Set up deck master (font, palette, borders) | Read r/LongDistance and r/studyAbroad rules; start `community_rules.csv` |
| 01:30–04:00 | **Build Stage 1** with Claude, plus tests | Slides 1–6 | Collect 12–15 public threads into `inputs.csv` (by 02:30); write video script |
| 04:00–04:30 | Stage 1→2 link; full run; fix bugs | Slides 7–10 (placeholders for outputs) | Write run sheet |
| 04:30–07:30 | **Sleep** (stagger: at least one person reachable) | Sleep | Sleep |
| 07:30–09:00 | Final numbers; README setup notes; tidy repo | Drop real outputs and screenshots into slides 7–8; polish | Run-sheet PDF; rehearse script |
| 09:00–10:15 | Support the recording | Final deck review against brand rules | **Record video** (2 takes), upload, test link |
| 10:15–11:00 | Package: zip or public GitHub repo with setup notes; fresh-machine test (`pip install`, `run_demo.py`) | Export deck PDF (≤ 10 slides) | Checklist pass |
| 11:00–11:30 | **Submit on Unstop** | | |
| 11:30–12:00 | Buffer only | | |

**Cut-lines if we fall behind, in this order:**
1. Drop Stage 1's post-idea output (keep replies only).
2. Drop the Stage 1→2 link demo; mention it.
3. Use mock threads instead of real ones; say so.

**Never cut:** the video, the failure paths, or the assumptions on the impact slide.

---

## 8. Submission checklist (case page 10)

- [ ] Deck is a PDF, 10 slides or fewer
- [ ] Video is 5 min or less and opens without signing in
- [ ] Automation attached or shared (zip or repo), with setup notes (`README.md`)
- [ ] Run sheet fits on one page
- [ ] Any user data is mocked or public (no usernames in `inputs.csv`)
- [ ] Nobody was contacted, and nothing was posted, without a person approving it
- [ ] No API key inside the zip or repo

---

## 9. Finale prep (12 Dec, if shortlisted)

- 10-minute talk plus 5 minutes of Q&A. Run the machine live.
- Before then, actually try soultied.app as creator and partner.
- Get real invite-flow screenshots.
- Answer these in advance:
  - "Why not acquisition?"
  - "Where do your effect sizes come from?"
  - "What if Reddit bans you?"
  - "Why Claude and not rules?"
