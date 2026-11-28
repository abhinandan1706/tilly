"""Evaluate the Pebble & Pine policy assistant on data/pebble_pine/test_questions.jsonl.

Measures, without calling any AI model:
  1. Policy search: is the right section first, or in the top 3 (what the AI reads)?
  2. Emergency check: does it fire on the emergency questions, and only on them?
  3. Policy cut-off (POLICY_FLOOR): how many real questions it wrongly rejects as
     "not covered", and how many off-topic ones it lets through, at each cut-off.
  4. Router: does each question go where the label says (local AI or person)?
     COMPLEXITY_LIMIT is chosen on half the questions (even rows) and reported on
     the other half (odd rows), so the reported number isn't graded on its own homework.
     A "risky" mistake = sent to the AI when a person should handle it.
     A "cautious" mistake = sent to a person when the AI could have handled it.
     Risky mistakes count double when choosing the limit.

With --with-ai it also asks the real AI (app/ai.py, so AI_ORDER decides local or
cloud) to write a reply for every question the router sends to the AI, and measures:
  5. seconds per reply (the first reply is reported apart: it includes loading the model),
     how often the fact check rejects a reply and why, whether the AI cited the section
     the label expects, and whether off-topic questions get NO_ANSWER.
  The fact check can't see a wrong claim with no number in it, so read the replies too:
  they are all saved in the report.

The labels are Claude's judgement (not checked by a person), and the policies,
example questions and test questions were all written by Claude, so these
numbers are a sanity check, not proof.

Run from customer-support-ai/:  .venv\\Scripts\\python scripts\\eval_shop.py [--with-ai] [--max N]
Writes reports/shop_eval.json, and with --with-ai also reports/shop_ai_eval_<local|cloud>.json.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.embeddings import Embedder  # noqa: E402
from app.emergency import find_emergencies  # noqa: E402
from app.policies import POLICY_FLOOR, PolicySearch  # noqa: E402
from app.router import COMPLEXITY_LIMIT, decide  # noqa: E402
from app.tone import EmotionModel  # noqa: E402

QUESTIONS = ROOT / "data" / "pebble_pine" / "test_questions.jsonl"
REPORT = ROOT / "reports" / "shop_eval.json"
FLOORS = [round(0.30 + 0.025 * i, 3) for i in range(9)]     # 0.30 .. 0.50
LIMITS = [round(0.20 + 0.025 * i, 3) for i in range(25)]    # 0.20 .. 0.80


def route_errors(rows, floor, limit):
    risky = cautious = 0
    for r in rows:
        to = decide(r["q"], r["tone"], r["emergencies"], r["found"], limit=limit, floor=floor).to
        risky += to == "local_ai" and r["route"] == "person"
        cautious += to == "person" and r["route"] == "local_ai"
    return risky, cautious


def eval_ai(rows, max_questions=None):
    """5. Ask the real AI for a reply to every question the router sends to it."""
    from app.ai import build_ai
    from app.policy_reply import write_reply

    ai = build_ai()
    status = ai.status()
    if not status.connected:
        sys.exit(f"\nNo AI is connected, so --with-ai can't run: {status.note}")
    to_ai = [r for r in rows if r["decision"].to == "local_ai"][:max_questions]
    print(f"\nAsking {status.model} {status.where} for {len(to_ai)} replies "
          "(the questions the router sends to the AI)...")

    results = []
    for i, r in enumerate(to_ai, 1):
        w = write_reply(r["q"], [m.section for m in r["found"].matches], ai)
        check = w.fact_check
        if check is None:   # the AI failed or dropped out: the reply is the policy text
            outcome = "error"
        elif check.passed:
            outcome = "passed"
        elif check.problems[0].startswith("The AI said"):
            outcome = "no_answer"
        else:
            outcome = "failed_check"
        results.append({
            "q": r["q"], "kind": r["kind"], "expected_route": r["route"], "expected_sections": r["sections"],
            "outcome": outcome, "seconds": round(w.seconds, 2), "tokens": w.tokens,
            "cited": check.cited if check else [],
            "cited_expected": bool(set(check.cited) & set(r["sections"])) if check and r["sections"] else None,
            "problems": check.problems if check else [], "error": w.error,
            "reply": w.text if w.source == "local_ai" else w.ai_text,
            "words": len((w.text if w.source == "local_ai" else w.ai_text or "").split()),
        })
        print(f"  {i:2d}/{len(to_ai)}  {w.seconds:5.1f} s  {outcome:12s}  {r['q'][:60]}", flush=True)

    secs = [x["seconds"] for x in results if x["outcome"] != "error"]
    warm = secs[1:] or secs
    outcomes = {k: sum(x["outcome"] == k for x in results) for k in ("passed", "failed_check", "no_answer", "error")}
    problems = {}
    for x in results:
        for p in x["problems"]:
            kind = p.split(":")[0].split('"')[0].strip()
            problems[kind] = problems.get(kind, 0) + 1
    in_scope = [x for x in results if x["expected_sections"] and x["outcome"] == "passed"]
    off_topic = [x for x in results if not x["expected_sections"]]
    summary = {
        "model": status.model, "where": status.where, "replies": len(results), "outcomes": outcomes,
        "first_reply_seconds": secs[0] if secs else None,
        "seconds_after_first": {"median": round(statistics.median(warm), 1), "mean": round(statistics.mean(warm), 1),
                                "max": max(warm), "min": min(warm)} if warm else None,
        "fact_check_problems": problems,
        "passed_in_scope_citing_expected_section": f"{sum(x['cited_expected'] for x in in_scope)}/{len(in_scope)}",
        "off_topic_reaching_ai": [{"q": x["q"], "outcome": x["outcome"]} for x in off_topic],
        "mean_words_passed": round(statistics.mean(x["words"] for x in results if x["outcome"] == "passed"), 1)
        if outcomes["passed"] else None,
    }
    path = ROOT / "reports" / f"shop_ai_eval_{status.where}.json"
    path.write_text(json.dumps({"summary": summary, "per_question": results}, indent=2, ensure_ascii=False),
                    encoding="utf-8")
    print(f"\nAI replies: {outcomes}")
    print(f"First reply {summary['first_reply_seconds']} s; after that {summary['seconds_after_first']}")
    print(f"Fact check problems: {problems}")
    print(f"Passed replies citing the expected section: {summary['passed_in_scope_citing_expected_section']}")
    print(f"Off-topic questions that reached the AI: {summary['off_topic_reaching_ai']}")
    print(f"Wrote {path.relative_to(ROOT)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-ai", action="store_true", help="also ask the real AI for replies (slow)")
    ap.add_argument("--max", type=int, default=None, help="with --with-ai: only the first N questions")
    args = ap.parse_args()
    rows =[json.loads(line) for line in QUESTIONS.read_text(encoding="utf-8").splitlines() if line.strip()]
    search, emotion = PolicySearch.from_disk(Embedder()), EmotionModel()
    for r in rows:
        r["found"] = search.search(r["q"], k=3)
        r["emergencies"] = find_emergencies(r["q"])
        r["tone"] = emotion.tone(r["q"])
    report = {"questions": len(rows)}

    # 1. Policy search
    inscope = [r for r in rows if r["sections"]]
    top1 = sum(r["found"].matches[0].section.id in r["sections"] for r in inscope)
    top3 = sum(any(m.section.id in r["sections"] for m in r["found"].matches) for r in inscope)
    report["search"] = {"in_scope_questions": len(inscope), "right_section_first": top1,
                        "right_section_in_top_3": top3,
                        "misses": [{"q": r["q"], "expected": r["sections"],
                                    "got": [m.section.id for m in r["found"].matches]}
                                   for r in inscope if r["found"].matches[0].section.id not in r["sections"]]}
    print(f"Policy search: right section first {top1}/{len(inscope)}, in top 3 {top3}/{len(inscope)}")

    # 2. Emergency check
    is_em = [r for r in rows if r["kind"] == "emergency"]
    caught = sum(bool(r["emergencies"]) for r in is_em)
    false_alarms = [r["q"] for r in rows if r["kind"] != "emergency" and r["emergencies"]]
    report["emergency"] = {"emergency_questions": len(is_em), "caught": caught,
                           "missed": [r["q"] for r in is_em if not r["emergencies"]],
                           "false_alarms": false_alarms}
    print(f"Emergency check: caught {caught}/{len(is_em)}, false alarms {len(false_alarms)}")

    # 3. Policy cut-off
    offtopic = [r for r in rows if not r["sections"]]
    report["floor_sweep"] = []
    print("\nPolicy cut-off   real questions rejected   off-topic let through")
    for f in FLOORS:
        rejected = sum(r["found"].coverage < f for r in inscope)
        through = sum(r["found"].coverage >= f for r in offtopic)
        report["floor_sweep"].append({"floor": f, "in_scope_rejected": rejected, "off_topic_through": through})
        print(f"  {f:.3f}{'  <- current' if f == POLICY_FLOOR else '':12s}  {rejected:3d}/{len(inscope)}"
              f"                    {through}/{len(offtopic)}")

    # 4. Router: choose the limit on even rows, report on odd rows
    tune, test = rows[0::2], rows[1::2]
    sweep = []
    for lim in LIMITS:
        risky, cautious = route_errors(tune, POLICY_FLOOR, lim)
        sweep.append({"limit": lim, "risky": risky, "cautious": cautious, "cost": 2 * risky + cautious})
    best = min(sweep, key=lambda s: (s["cost"], s["risky"]))
    report["limit_sweep_on_tune_half"] = sweep
    print(f"\nComplexity limit (chosen on {len(tune)} tune questions, risky mistakes count double):")
    for s in sweep:
        mark = "  <- best" if s is best else ("  <- current" if s["limit"] == COMPLEXITY_LIMIT else "")
        print(f"  {s['limit']:.3f}  risky {s['risky']:2d}  cautious {s['cautious']:2d}{mark}")

    def score(subset, limit):
        risky, cautious = route_errors(subset, POLICY_FLOOR, limit)
        return {"questions": len(subset), "right": len(subset) - risky - cautious,
                "risky_mistakes": risky, "cautious_mistakes": cautious}

    report["router"] = {"policy_floor": POLICY_FLOOR, "current_limit": COMPLEXITY_LIMIT,
                        "best_limit_on_tune_half": best["limit"],
                        "test_half_at_current_limit": score(test, COMPLEXITY_LIMIT),
                        "all_at_current_limit": score(rows, COMPLEXITY_LIMIT)}
    t = report["router"]["test_half_at_current_limit"]
    a = report["router"]["all_at_current_limit"]
    print(f"\nRouter at limit {COMPLEXITY_LIMIT}: test half {t['right']}/{t['questions']} right "
          f"({t['risky_mistakes']} risky, {t['cautious_mistakes']} cautious); "
          f"all {a['right']}/{a['questions']} ({a['risky_mistakes']} risky, {a['cautious_mistakes']} cautious)")

    # Every question, for reading through
    report["per_question"] = []
    print("\nMistakes at the current settings:")
    for r in rows:
        d = r["decision"] = decide(r["q"], r["tone"], r["emergencies"], r["found"])
        report["per_question"].append({
            "q": r["q"], "kind": r["kind"], "expected": r["route"], "got": d.to, "by": d.by,
            "score": d.score, "coverage": round(r["found"].coverage, 3),
            "top_section": r["found"].matches[0].section.id,
            "parts": {p.key: round(p.points, 3) for p in d.parts},
            "rules": [x.label for x in d.rules if x.triggered]})
        if d.to != r["route"]:
            why = ", ".join(x.label for x in d.rules if x.triggered) or f"score {d.score:.2f}"
            print(f"  [{r['kind']:9s}] expected {r['route']:8s} got {d.to:8s} ({why}): {r['q'][:70]}")

    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote {REPORT.relative_to(ROOT)}")

    if args.with_ai:
        eval_ai(rows, args.max)


if __name__ == "__main__":
    main()
