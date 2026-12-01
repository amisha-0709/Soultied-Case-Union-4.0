"""Founder commands for Stage 1.

    python -m find_engine run                      # process stage1/inputs.csv into the queue
    python -m find_engine list                     # what's waiting for you
    python -m find_engine approve f1a2b3c4         # approve the draft as written
    python -m find_engine approve f1a2b3c4 --text "edited reply..."
    python -m find_engine reject f1a2b3c4
    python -m find_engine posted f1a2b3c4 https://www.reddit.com/...   # after YOU post it
    python -m find_engine report                   # counts, cost, what to post

The queue is approvals/stage1_queue.csv; you can also edit its `status` column in Sheets/Excel.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
import textwrap
from collections import Counter

from . import config
from .pipeline import Queue, cost_usd, load_rules, process

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INPUTS = os.path.join(HERE, "stage1", "inputs.csv")
RULES = os.path.join(HERE, "stage1", "community_rules.csv")
QUEUE = os.path.join(HERE, "approvals", "stage1_queue.csv")


def show(it, full=False):
    print(f"  {it.item_id}  [{it.status}]  score {it.score:>3}  {it.community:<24} mode={it.mode or '-'}")
    if it.reason:
        print(f"      why: {it.reason}")
    if it.check_notes:
        print(f"      checks: {it.check_notes}")
    if full and it.draft:
        for line in textwrap.wrap(it.draft, 90):
            print(f"      | {line}")
    if it.tracking_link:
        print(f"      link to add when posting: {it.tracking_link}")


def run(inputs=INPUTS, rules=RULES, queue_path=QUEUE, ai=None, quiet=False):
    with open(inputs, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    q = Queue(queue_path)
    kwargs = {"ai": ai} if ai else {}
    # Items held because Claude was unavailable are retried; everything else counts as already done.
    known = {k for k, v in q.items.items() if v.status != "held_no_ai"}
    items = process(rows, load_rules(rules), known, **kwargs)
    q.add(items)
    q.save()
    if not quiet:
        print(f"Processed {len(rows)} inputs:")
        for status, n in Counter(i.status for i in items).most_common():
            print(f"  {status:<26} {n}")
        print()
        for it in items:
            show(it, full=it.status in ("pending", "auto_rejected_check"))
        spent = cost_usd(items)
        print(f"\nAI cost this run: ${spent:.4f} ({sum(i.input_tokens for i in items)} in / "
              f"{sum(i.output_tokens for i in items)} out tokens, model {config.CLAUDE_MODEL})")
    return q, items


def check(models):
    """One tiny Claude call per model, no retries, printing the API's own answer and rate-limit headers."""
    import anthropic
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set in this window.")
        return
    client = anthropic.Anthropic(max_retries=0)
    for model in models:
        print(f"\n{model}:")
        try:
            raw = client.messages.with_raw_response.create(
                model=model, max_tokens=16, messages=[{"role": "user", "content": "Reply with: ok"}])
            msg = raw.parse()
            text = "".join(b.text for b in msg.content if b.type == "text")
            print(f"  OK -> {text!r}  ({msg.usage.input_tokens} in / {msg.usage.output_tokens} out tokens)")
            headers = raw.headers
        except anthropic.APIStatusError as e:
            print(f"  HTTP {e.status_code}: {e.message}")
            headers = e.response.headers
        except anthropic.APIConnectionError as e:
            print(f"  network error: {e}")
            continue
        for k, v in headers.items():
            if k.lower().startswith("anthropic-ratelimit") or k.lower() == "retry-after":
                print(f"  {k}: {v}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="find_engine")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run")
    sub.add_parser("list")
    a = sub.add_parser("approve"); a.add_argument("item_id"); a.add_argument("--text")
    r = sub.add_parser("reject"); r.add_argument("item_id")
    po = sub.add_parser("posted"); po.add_argument("item_id"); po.add_argument("url")
    sub.add_parser("report")
    c = sub.add_parser("check"); c.add_argument("models", nargs="*")
    args = p.parse_args(argv)

    if args.cmd == "check":
        check(args.models or [config.CLAUDE_MODEL, "claude-sonnet-5-5", "claude-haiku-5-5"])
        return
    if args.cmd == "run":
        run()
        return
    q = Queue(QUEUE)
    item_id = getattr(args, "item_id", None)
    if item_id is not None and item_id not in q.items:
        print(f"No item {item_id!r} in the queue. Run `python -m find_engine list` to see ids.")
        return
    if args.cmd == "list":
        waiting = [i for i in q.items.values() if i.status == "pending"]
        print(f"{len(waiting)} waiting for you:")
        for it in waiting:
            show(it, full=True)
    elif args.cmd == "approve":
        try:
            it = q.approve(args.item_id, "founder", args.text)
        except ValueError as exc:
            print(f"Not approved: {exc}")
            return
        q.save()
        print("Approved. Post it yourself, from your own account:")
        show(it, full=True)
    elif args.cmd == "reject":
        q.reject(args.item_id, "founder"); q.save(); print("Rejected.")
    elif args.cmd == "posted":
        try:
            q.mark_posted(args.item_id, args.url)
        except ValueError as exc:
            print(f"Not marked: {exc}")
            return
        q.save()
        print("Marked as posted.")
    elif args.cmd == "report":
        items = list(q.items.values())
        print("Stage 1 queue:")
        for status, n in Counter(i.status for i in items).most_common():
            print(f"  {status:<26} {n}")
        print(f"AI spend so far: ${cost_usd(items):.4f}")


if __name__ == "__main__":
    main()
