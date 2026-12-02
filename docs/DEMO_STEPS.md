# Demo video: commands to run, in order (Windows PowerShell)

Total about 4.5 minutes. Run every command from `D:\soultied-gtm`, with the API key already in `.env`.

## Before you hit record (not in the video)

```powershell
cd D:\soultied-gtm
chcp 65001
python -m unittest discover tests
```

- `chcp 65001` makes ₹ and arrows print correctly.
- Make the terminal font large (Ctrl + mouse wheel), maximise the window, then run `cls`.
- Never run `type .env` or show the `.env` file on screen.

## 0:00–0:20 · Intro
Show slide 1 of the deck: “392 of 697 rooms never get their second person. Our machine completes rooms.”

## 0:20–0:35 · Claude is live
```powershell
python -m find_engine check claude-haiku-5-5
```
Say: “One real call to Claude Haiku, so everything after this is live.”

## 0:35–1:40 · Stage 1: FIND
Start from an empty queue. In Command Prompt (cmd):
```
del approvals\stage1_queue.csv
```
In PowerShell, use `Remove-Item approvals\stage1_queue.csv -ErrorAction SilentlyContinue` instead. All the other commands are the same in both.
```powershell
python -m find_engine run
```
Point at:
- the 3 posts `skipped_sensitive` (a breakup, possible abuse, a 16-year-old), which never reach the AI
- the cat post `filtered_out`, which costs nothing
- the `duplicate` post
- a draft that says “I make Soultied”
- the post that tried to give the AI instructions, which is flagged
- the cost line at the bottom

Next, show a hype edit being refused, so a person can’t even approve it:
```powershell
python -m find_engine approve fdd52f4a6 --text "Last chance!! Get Soultied now"
```
Approve the real draft. The tracking link appears:
```powershell
python -m find_engine approve fdd52f4a6
```
Reject one draft:
```powershell
python -m find_engine reject fe9e4eebb
```
Then open the founder’s queue in Excel and close it again:
```powershell
start approvals\stage1_queue.csv
```

## 1:40–3:30 · Stage 2: SEAT, including failures
```powershell
python run_demo.py scenarios
```
Scroll through and point at:
- **Wording:** Claude’s drafts wait as `pending`, and the “Unlock premium engagement!!” draft is rejected and can’t be approved.
- **plc_A_reminded:** reminder 1 is sent at 6 PM IST, the partner joins, and reminder 2 is `cancelled`.
- **plc_B_sametime:** the movie-night line says “Evenings line up at 7:00 PM your time (6:00 PM theirs)”.
- **plc_C_noconsent:** no consent, so in-app only.
- **plc_D_duplicate:** `duplicate_ignored`.
- **plc_E_outoforder:** parked, then replayed.
- **plc_F:** broken events go to the dead-letter file, and a creator can’t fill their own seat.
- **plc_G_quiet:** comeback `held`, because nobody approved that wording.
- **The 2b section:** the starter pack’s own `events-sample.json` with 0 rejected events.

## 3:30–4:10 · Impact, with assumptions on screen
```powershell
python run_demo.py cohort
```
Say: “43% to 58% second seat, if reminders work as assumed. The assumptions are printed right here, and a 20% holdout tests them by day 7.”

## 4:10–4:30 · Every message checked
```powershell
python tests\audit_cohort.py
```
Say: “All 4,339 messages from the 697-room run, zero rule breaks: no partner contacted early, no email without consent, nothing outside 6–10 PM.”

## 4:30–4:50 · Close
Show deck slide 9 (cost and hours) and slide 10.

## If something goes wrong while recording
- **`[claude] 429` or an API error:** run the `check` command again. If Claude is down, Stage 1 shows `held_no_ai` (“nothing drafted, nothing invented”), which is itself a failure path you can show.
- **Garbled ₹ or arrows:** run `chcp 65001` again.
- **Re-recording:** `run_demo.py` rebuilds `approvals\templates.csv` each time. Stage 1 keeps its queue, so re-run the `del` step to start clean (`Remove-Item` in PowerShell).
