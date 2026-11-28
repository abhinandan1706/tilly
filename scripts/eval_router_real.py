"""Does the store router's complexity score mean anything on REAL customer messages?

The instant-reply threshold (INSTANT_LIMIT) was first picked on 50 questions Claude wrote.
This checks it on real ones: the AmazonHelp tickets from the Twitter dataset
(data/brands/amazonhelp/test.jsonl, built by prep_brand.py from twcs.csv).

Each real ticket has one real outcome: did the customer write again after the
first reply ("followed_up")? If the score measures difficulty, messages with a low
score should need a second message less often. The label is weak (a "thanks!"
counts as writing again), so look at the differences between bands, not the levels.

What this can NOT tell: whether our AI's replies are right. Those customers asked
Amazon about Amazon's policies, not Pebble & Pine's, so their real replies can't
grade ours. Only English tickets are used (the store's policies are English).

No AI model is called. Run from customer-support-ai/:
    .venv\\Scripts\\python scripts\\eval_router_real.py [--n 3000]
Writes reports/router_real_eval.json.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.embeddings import Embedder  # noqa: E402
from app.emergency import find_emergencies  # noqa: E402
from app.policies import PolicySearch  # noqa: E402
from app.router import decide  # noqa: E402
from app.tone import EmotionModel  # noqa: E402

TICKETS = ROOT / "data" / "brands" / "amazonhelp" / "test.jsonl"
REPORT = ROOT / "reports" / "router_real_eval.json"
BANDS = [(0.0, 0.10), (0.10, 0.20), (0.20, 0.30), (0.30, 0.40), (0.40, 1.01)]
INSTANT_CANDIDATES = [0.10, 0.15, 0.20, 0.25, 0.30, 0.40]


def auc(pos: list[float], neg: list[float]) -> float:
    """Chance a random followed-up message scores higher than a random settled one (0.5 = no signal)."""
    ranked = sorted([(s, 1) for s in pos] + [(s, 0) for s in neg])
    rank_sum, i = 0.0, 0
    while i < len(ranked):          # average ranks for ties
        j = i
        while j < len(ranked) and ranked[j][0] == ranked[i][0]:
            j += 1
        avg = (i + j + 1) / 2
        rank_sum += avg * sum(1 for k in range(i, j) if ranked[k][1])
        i = j
    return (rank_sum - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=3000, help="how many real tickets to sample")
    args = ap.parse_args()

    rows = [json.loads(line) for line in TICKETS.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = [r for r in rows if r["mostly_ascii"] and len(r["ticket"].split()) >= 3]
    random.Random(7).shuffle(rows)
    rows = rows[:args.n]
    print(f"{len(rows)} real English AmazonHelp tickets (seed 7)")

    search, emotion = PolicySearch.from_disk(Embedder()), EmotionModel()
    out = []
    for i, r in enumerate(rows, 1):
        found = search.search(r["ticket"], k=3)
        d = decide(r["ticket"], emotion.tone(r["ticket"]), find_emergencies(r["ticket"]), found)
        out.append({"score": d.score, "to": d.to, "by": d.by, "rules": [x.label for x in d.rules if x.triggered],
                    "coverage": round(found.coverage, 3), "followed_up": r["followed_up"], "ticket": r["ticket"]})
        if i % 500 == 0:
            print(f"  {i}/{len(rows)}", flush=True)

    n = len(out)
    base = sum(x["followed_up"] for x in out) / n
    print(f"\nWrote again after the first reply: {base:.1%} of all")

    to_ai = [x for x in out if x["to"] == "local_ai"]
    rules = {}
    for x in out:
        for label in x["rules"]:
            rules[label] = rules.get(label, 0) + 1
    print(f"Router: {len(to_ai)} to the AI ({len(to_ai) / n:.1%}), {n - len(to_ai)} to a person")
    for label, c in sorted(rules.items(), key=lambda kv: -kv[1]):
        print(f"  person by rule {label!r}: {c} ({c / n:.1%})")

    bands = []
    print("\nScore band   messages   wrote again   (all messages, whatever the route)")
    for lo, hi in BANDS:
        b = [x for x in out if lo <= x["score"] < hi]
        rate = sum(x["followed_up"] for x in b) / len(b) if b else None
        bands.append({"band": f"{lo:.2f}-{min(hi, 1):.2f}", "messages": len(b), "followed_up_rate": rate})
        print(f"  {lo:.2f}-{min(hi, 1):.2f}    {len(b):6d}     {rate:.1%}" if b else f"  {lo:.2f}-{hi:.2f}  0")

    signal = auc([x["score"] for x in out if x["followed_up"]], [x["score"] for x in out if not x["followed_up"]])
    print(f"\nScore vs wrote again, AUC {signal:.3f} (0.5 = no link)")

    print("\nInstant limit   instant share of ALL messages   wrote again: instant vs AI-but-checked")
    sweep = []
    for lim in INSTANT_CANDIDATES:
        inst = [x for x in to_ai if x["score"] < lim]
        rest = [x for x in to_ai if x["score"] >= lim]
        ri = sum(x["followed_up"] for x in inst) / len(inst) if inst else None
        rr = sum(x["followed_up"] for x in rest) / len(rest) if rest else None
        sweep.append({"limit": lim, "instant": len(inst), "instant_share": len(inst) / n,
                      "followed_up_instant": ri, "followed_up_checked": rr})
        print(f"  {lim:.2f}          {len(inst):5d} ({len(inst) / n:5.1%})"
              f"                  {ri:.1%} vs {rr:.1%}" if ri is not None and rr is not None
              else f"  {lim:.2f}          {len(inst):5d}")

    REPORT.write_text(json.dumps({
        "tickets": n, "source": str(TICKETS.relative_to(ROOT)), "followed_up_rate": base,
        "to_ai": len(to_ai), "person_rules": rules, "bands": bands, "auc_score_vs_followed_up": signal,
        "instant_sweep": sweep,
        "sample_instant": [x["ticket"] for x in to_ai if x["score"] < 0.20][:25],
        "sample_checked": [x["ticket"] for x in to_ai if 0.20 <= x["score"]][:25],
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
