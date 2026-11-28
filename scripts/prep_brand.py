"""Build (customer ticket -> brand's first reply) pairs for one brand from twcs.csv.

For every conversation a customer started (inbound tweet, not a reply) that
the brand answered directly:
  - ticket          the customer's opening tweet
  - reply           the brand's first reply; multi-part replies ("1/2", "2/2")
                    posted within 10 minutes are joined into one
  - followed_up     did the customer tweet again after that reply?  This is
                    the weak "first answer was not enough" label used to train
                    the escalation model
  - customer_turns  customer tweets after the first reply, anywhere in the thread

Privacy scrub (applied to both sides): @handles, URLs -> {{Link}}, phone-like
numbers, Amazon-style order ids and emails -> placeholders, and the agent
signature (^AB). Customer first names in greetings ("Hi Barb,") become
{{Customer Name}}. Customer ids are dropped. The 300 conversations in
data/twitter_eval.jsonl are excluded.

Split by time (no future leakage): train = tickets before SPLIT_DATE, test = on/after.

Run from customer-support-ai/:
  .venv\\Scripts\\python scripts\\prep_brand.py --brand AmazonHelp ^
      --csv ..\\..\\twitter_dataset\\twcs.csv
Writes data/brands/<brand>/{train,test}.jsonl and stats.json.
"""
from __future__ import annotations

import argparse
import html
import json
import re
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SPLIT_DATE = "2017-11-20"
MULTIPART_WINDOW_S = 600

_URL = re.compile(r"https?://\S+")
_HANDLE = re.compile(r"@\w+")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_ORDER = re.compile(r"\b\d{3}-\d{7}-\d{7}\b")
_PHONE = re.compile(r"(?<!\w)\+?\d[\d\s().-]{8,}\d(?!\w)")
_SIGNATURE = re.compile(r"(?:\s*[\^*~-]\s?[A-Z]{1,3}\d?)+\s*$")
_PART = re.compile(r"\(?\b\d/\d\)?\s*$|^\s*\(?\d/\d\)?\s*")
_GREETING_NAME = re.compile(
    r"\b(Hi|Hello|Hey|Hola|Dear|Thanks|Thank you|Sorry|concern|understand)(,?\s+)([A-Z][a-z]{1,15})\b(?=[,.!?])")


def scrub(text: str, is_reply: bool = False) -> str:
    t = html.unescape(str(text))
    t = _EMAIL.sub("{{Email}}", t)
    t = _URL.sub("{{Link}}", t)
    t = _HANDLE.sub(" ", t)
    t = _ORDER.sub("{{Order Number}}", t)
    t = _PHONE.sub("{{Phone Number}}", t)
    if is_reply:
        t = _SIGNATURE.sub("", t)
        t = _PART.sub("", t)
        t = _GREETING_NAME.sub(lambda m: f"{m.group(1)}{m.group(2)}{{{{Customer Name}}}}", t)
    return re.sub(r"\s+", " ", t).strip()


def ascii_share(text: str) -> float:
    return sum(c.isascii() for c in text) / max(len(text), 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand", required=True)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--split-date", default=SPLIT_DATE)
    args = ap.parse_args()

    df = pd.read_csv(args.csv, dtype={"author_id": str, "text": str, "response_tweet_id": str})
    df["ts"] = pd.to_datetime(df.created_at, format="%a %b %d %H:%M:%S %z %Y")
    print(f"loaded {len(df):,} tweets")

    children = defaultdict(list)  # parent tweet id -> child rows
    for tid, parent, author, inbound, ts, text in df[df.in_response_to_tweet_id.notna()][
            ["tweet_id", "in_response_to_tweet_id", "author_id", "inbound", "ts", "text"]].itertuples(index=False):
        children[int(parent)].append((tid, author, inbound, ts, text))

    roots = df[df.inbound & df.in_response_to_tweet_id.isna()]
    eval_ids = {int(json.loads(line)["conversation_id"])
                for line in open(ROOT / "data" / "twitter_eval.jsonl", encoding="utf-8")}

    rows, skipped_eval = [], 0
    for tid, ts, text in roots[["tweet_id", "ts", "text"]].itertuples(index=False):
        replies = sorted((c for c in children.get(tid, ()) if c[1] == args.brand), key=lambda c: c[3])
        if not replies:
            continue
        if tid in eval_ids:
            skipped_eval += 1
            continue
        first_ts = replies[0][3]
        parts = [c for c in replies if (c[3] - first_ts).total_seconds() <= MULTIPART_WINDOW_S]
        # follow the brand replying to itself ("2/2" posted as a reply to "1/2")
        while True:
            nxt = [c for c in children.get(parts[-1][0], ())
                   if c[1] == args.brand and (c[3] - parts[-1][3]).total_seconds() <= MULTIPART_WINDOW_S]
            if not nxt:
                break
            parts.append(min(nxt, key=lambda c: c[3]))
        part_ids = {p[0] for p in parts}

        # customer activity after the first reply, anywhere below the root
        followups, stack, seen = 0, [tid], set()
        while stack:
            node = stack.pop()
            for c in children.get(node, ()):
                if c[0] in seen:
                    continue
                seen.add(c[0])
                stack.append(c[0])
                if c[2] and c[3] > first_ts:
                    followups += 1
        direct_followup = any(c[2] for pid in part_ids for c in children.get(pid, ()))

        reply = " ".join(scrub(p[4], is_reply=True) for p in parts)
        ticket = scrub(text)
        if not ticket or not reply:
            continue
        rows.append({
            "id": int(tid), "created_at": ts.isoformat(), "ticket": ticket, "reply": reply,
            "reply_parts": len(parts), "followed_up": bool(direct_followup or followups),
            "customer_turns": followups, "mostly_ascii": ascii_share(ticket) >= 0.9,
            "reply_minutes": round((first_ts - ts).total_seconds() / 60, 1),
        })

    out_dir = ROOT / "data" / "brands" / args.brand.lower()
    out_dir.mkdir(parents=True, exist_ok=True)
    cut = pd.Timestamp(args.split_date, tz="UTC")
    rows.sort(key=lambda r: r["created_at"])
    split = {"train": [r for r in rows if pd.Timestamp(r["created_at"]) < cut],
             "test": [r for r in rows if pd.Timestamp(r["created_at"]) >= cut]}
    for name, part in split.items():
        with open(out_dir / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for r in part:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    stats = {
        "brand": args.brand, "split_date": args.split_date, "pairs": len(rows),
        "excluded_eval_conversations": skipped_eval,
        **{f"{n}_pairs": len(p) for n, p in split.items()},
        **{f"{n}_followed_up_pct": round(100 * sum(r["followed_up"] for r in p) / max(len(p), 1), 1)
           for n, p in split.items()},
        **{f"{n}_non_english_pct": round(100 * sum(not r["mostly_ascii"] for r in p) / max(len(p), 1), 1)
           for n, p in split.items()},
        "multi_part_replies_pct": round(100 * sum(r["reply_parts"] > 1 for r in rows) / len(rows), 1),
        "reply_with_link_pct": round(100 * sum("{{Link}}" in r["reply"] for r in rows) / len(rows), 1),
    }
    (out_dir / "stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
