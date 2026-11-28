"""Offline eval of POST /draft on Bitext held-out and the Twitter eval set.

Runs every ticket through the real endpoint (FastAPI TestClient, in-memory
store, template drafts, no LLM) and reports:

Bitext held-out (2,688, labelled):
  - intent accuracy (= right help doc retrieved)
  - escalation precision / recall, taking "should escalate" = the gold intent
    is one of the 5 escalates_to_human intents
  - share auto-drafted vs escalated, and why

Twitter eval (300 real 2017 tickets, hand-labelled in data/twitter_eval_labels.json):
  - escalation rate overall and for complaint-keyword vs plain tickets
  - reason breakdown and confidence spread
  - auto-drafted tickets whose help doc is wrong (the main safety number)

Run from customer-support-ai/:  .venv\\Scripts\\python scripts\\eval_draft.py
Writes reports/draft_eval.json.
"""
from __future__ import annotations

import json
import os
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.pop("GEMINI_API_KEY", None)  # template mode: deterministic, free

from fastapi.testclient import TestClient  # noqa: E402

from app.escalation import CONFIDENCE_THRESHOLD, SIMILARITY_FLOOR  # noqa: E402
from app.main import app  # noqa: E402
from app.retrieval import DATA_DIR, Retriever, load_jsonl  # noqa: E402
from app.store import Store  # noqa: E402


def pct(x: float) -> float:
    return round(100 * x, 2)


def reason_kinds(reasons: list[str]) -> list[str]:
    return [r.split(":")[0] for r in reasons]


def run(client, tickets: list[dict]) -> list[dict]:
    out = []
    for t in tickets:
        r = client.post("/draft", json={"ticket": t["ticket"], "brand": t.get("brand")})
        r.raise_for_status()
        out.append({**t, **r.json()})
    return out


def eval_bitext(client, retriever) -> dict:
    rows = load_jsonl(DATA_DIR / "bitext_heldout.jsonl")
    risky = {i for i, d in retriever.docs.items() if d.get("escalates_to_human")}
    res = run(client, [{"ticket": r["instruction"], "gold": r["intent"]} for r in rows])
    n = len(res)
    correct = sum(r["intent"] == r["gold"] for r in res)
    should = [r["gold"] in risky for r in res]
    did = [r["escalated"] for r in res]
    tp = sum(s and d for s, d in zip(should, did))
    fp = sum(d and not s for s, d in zip(should, did))
    fn = sum(s and not d for s, d in zip(should, did))
    kinds = Counter(k for r in res for k in set(reason_kinds(r["reasons"])))
    fp_kinds = Counter(k for r, s in zip(res, should) if r["escalated"] and not s
                       for k in set(reason_kinds(r["reasons"])))
    return {
        "n": n,
        "intent_accuracy_pct": pct(correct / n),
        "misrouted_examples": [
            {"ticket": r["ticket"], "gold": r["gold"], "predicted": r["intent"],
             "confidence": r["confidence"]} for r in res if r["intent"] != r["gold"]][:10],
        "auto_drafted_pct": pct(sum(not d for d in did) / n),
        "escalated_pct": pct(sum(did) / n),
        "escalation_precision_pct": pct(tp / (tp + fp)) if tp + fp else None,
        "escalation_recall_pct": pct(tp / (tp + fn)) if tp + fn else None,
        "escalation_confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": n - tp - fp - fn},
        "escalation_reasons": dict(kinds),
        "false_positive_reasons": dict(fp_kinds),
        "false_positive_examples": [
            {"ticket": r["ticket"], "gold": r["gold"], "reasons": r["reasons"]}
            for r, s in zip(res, should) if r["escalated"] and not s][:10],
        "median_latency_ms": round(statistics.median(r["latency_ms"] for r in res), 2),
    }


def eval_twitter(client) -> dict:
    convs = load_jsonl(DATA_DIR / "twitter_eval.jsonl")
    tickets = [{"ticket": c["turns"][0]["text"], "brand": c["brand"],
                "complaint_kw": c["has_complaint_keyword"]} for c in convs]
    res = run(client, tickets)
    n = len(res)

    def esc_rate(sub):
        return pct(sum(r["escalated"] for r in sub) / len(sub)) if sub else None

    conf = sorted(r["confidence"] for r in res)
    q = statistics.quantiles(conf, n=10)
    drafted = [r for r in res if not r["escalated"]]

    # Hand labels (data/twitter_eval_labels.json): which help docs, if any, fit.
    labels = {x["conversation_id"]: x for x in json.loads(
        (DATA_DIR / "twitter_eval_labels.json").read_text(encoding="utf-8"))["labels"]}
    for r, c in zip(res, convs):
        r["acceptable"] = labels[c["conversation_id"]]["acceptable"]
        r["split"] = labels[c["conversation_id"]]["split"]
    wrong = [r for r in drafted if r["intent"] not in r["acceptable"]]
    in_scope = [r for r in res if r["acceptable"]]
    labelled = {
        "in_scope_tickets": len(in_scope),
        "out_of_scope_tickets": n - len(in_scope),
        "auto_drafted": len(drafted),
        "auto_drafted_wrong_doc": len(wrong),
        "auto_drafted_wrong_by_split": {s: sum(r["split"] == s for r in wrong) for s in ("dev", "test")},
        "out_of_scope_tickets_auto_drafted": sum(not r["acceptable"] for r in drafted),
        "wrong_auto_drafts": [{"ticket": r["ticket"], "intent": r["intent"],
                               "confidence": r["confidence"], "similarity": r["similarity"]}
                              for r in wrong],
    }
    sims = sorted(r["similarity"] for r in res)
    return {
        "n": n,
        "escalated_pct": esc_rate(res),
        "escalated_pct_complaint_keyword": esc_rate([r for r in res if r["complaint_kw"]]),
        "escalated_pct_plain": esc_rate([r for r in res if not r["complaint_kw"]]),
        "auto_drafted": len(drafted),
        "escalation_reasons": dict(Counter(k for r in res for k in set(reason_kinds(r["reasons"])))),
        "confidence_p10_p50_p90": [round(q[0], 3), round(statistics.median(conf), 3), round(q[-1], 3)],
        "pct_above_threshold": pct(sum(c >= CONFIDENCE_THRESHOLD for c in conf) / n),
        "similarity_p10_p50_p90": [round(statistics.quantiles(sims, n=10)[0], 3),
                                   round(statistics.median(sims), 3),
                                   round(statistics.quantiles(sims, n=10)[-1], 3)],
        "pct_above_similarity_floor": pct(sum(s >= SIMILARITY_FLOOR for s in sims) / n),
        "labelled": labelled,
        "top_intents": dict(Counter(r["intent"] for r in res).most_common(8)),
        "auto_drafted_sample": [
            {"brand": r["brand"], "ticket": r["ticket"], "intent": r["intent"],
             "confidence": r["confidence"], "draft_start": (r["draft"] or "")[:160]}
            for r in drafted[:12]],
    }


def main():
    retriever = Retriever.from_disk()
    app.state.retriever = retriever
    app.state.store = Store(":memory:")
    app.state.completion = None
    with TestClient(app) as client:
        report = {
            "confidence_threshold": CONFIDENCE_THRESHOLD,
            "similarity_floor": SIMILARITY_FLOOR,
            "draft_mode": "template (no LLM)",
            "bitext_heldout": eval_bitext(client, retriever),
            "twitter_eval": eval_twitter(client),
        }
    out = ROOT / "reports" / "draft_eval.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    b, t = report["bitext_heldout"], report["twitter_eval"]
    print(f"Bitext held-out n={b['n']}: intent acc {b['intent_accuracy_pct']}%, "
          f"escalation P {b['escalation_precision_pct']}% R {b['escalation_recall_pct']}%, "
          f"auto-drafted {b['auto_drafted_pct']}%")
    print(f"  escalation reasons {b['escalation_reasons']}; false-positive reasons {b['false_positive_reasons']}")
    print(f"Twitter n={t['n']}: escalated {t['escalated_pct']}% "
          f"(complaint-kw {t['escalated_pct_complaint_keyword']}%, plain {t['escalated_pct_plain']}%), "
          f"auto-drafted {t['auto_drafted']}; conf p10/p50/p90 {t['confidence_p10_p50_p90']}")
    print(f"  reasons {t['escalation_reasons']}")
    lab = t["labelled"]
    print(f"  labelled: auto-drafted {lab['auto_drafted']}, wrong doc {lab['auto_drafted_wrong_doc']} "
          f"(dev {lab['auto_drafted_wrong_by_split']['dev']}, test {lab['auto_drafted_wrong_by_split']['test']}); "
          f"in-scope {lab['in_scope_tickets']}/{t['n']}")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
