"""Evaluate brand mode on the brand's test period (tickets after the split date).

No hand labels needed: the agent's real first reply is the reference.

Drafting (random sample of test tickets, default 3,000):
  - reply_similarity: cosine (MiniLM) between our draft and the real reply
  - same_reply (>= 0.9 cosine): we picked essentially the reply the agent sent
  - same_action: draft and real reply agree on sending a support link or not
  Strategies compared: consensus (shipped), nearest past reply, the single
  most common reply, a random past reply, and the old Bitext template draft.
  Also broken down by how similar the nearest past ticket is (coverage curve)
  and English vs non-English.

Escalation (all test tickets): label = customer tweeted again after the first
reply. Learned model vs the hand-written rules (angry tone or a risky Bitext
intent) and vs the follow-up rate of similar past tickets alone.

Run from customer-support-ai/:  .venv\\Scripts\\python scripts\\eval_brand.py --brand AmazonHelp
Writes reports/brand_eval_<brand>.json.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.brand import BRANDS_DIR, BrandIndex, _cached_embed  # noqa: E402
from app.drafting import best_guidance  # noqa: E402
from app.escalation import escalation_reasons  # noqa: E402
from app.escalation_model import ESCALATION_PROB, EscalationModel, knn_followup_rate  # noqa: E402
from app.retrieval import CACHE_DIR, Retriever, clean_for_matching, load_jsonl  # noqa: E402

LINK_WORDS = ("{{link}}", "contact us", "reach out", "report this", "report it", "support team",
              "customer service", "call me", "call us", "get in touch")


def sends_link(reply: str) -> bool:
    r = reply.lower()
    return any(w in r for w in LINK_WORDS)


def r4(x):
    return None if x is None else round(float(x), 4)


def summarize(sims, draft_texts, actual_texts):
    sims = np.asarray(sims)
    return {
        "reply_similarity_mean": r4(sims.mean()),
        "reply_similarity_median": r4(np.median(sims)),
        "same_reply_pct": round(100 * float((sims >= 0.9).mean()), 2),
        "same_action_pct": round(100 * np.mean([sends_link(d) == sends_link(a)
                                                for d, a in zip(draft_texts, actual_texts)]), 2),
    }


def prf(pred, y):
    pred, y = np.asarray(pred, bool), np.asarray(y, bool)
    tp = int((pred & y).sum())
    return {"flagged_pct": round(100 * pred.mean(), 1),
            "precision_pct": round(100 * tp / max(pred.sum(), 1), 1),
            "recall_pct": round(100 * tp / max(y.sum(), 1), 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand", default="AmazonHelp")
    ap.add_argument("--sample", type=int, default=3000)
    args = ap.parse_args()
    random.seed(42)

    retriever = Retriever.from_disk()                      # Bitext model + embedder
    index = BrandIndex.from_disk(args.brand, retriever.embedder)
    emb = retriever.embedder
    test = load_jsonl(BRANDS_DIR / args.brand.lower() / "test.jsonl")
    st = (BRANDS_DIR / args.brand.lower() / "test.jsonl").stat()
    key = f"{st.st_size}-{int(st.st_mtime)}-{emb.repo}-n{len(test)}"
    cache = CACHE_DIR / "brands" / args.brand.lower()
    test_vecs = _cached_embed(emb, [clean_for_matching(r["ticket"]) or r["ticket"] for r in test],
                              cache / "test_tickets.npy", key)

    # ---------------- drafting ----------------
    sample_idx = sorted(random.sample(range(len(test)), min(args.sample, len(test))))
    sample = [test[i] for i in sample_idx]
    actual_vecs = emb.embed([r["reply"] for r in sample])
    counts = Counter(r["reply"] for r in index.rows)
    most_common_reply, most_common_n = counts.most_common(1)[0]
    mc_vec = emb.embed([most_common_reply])[0]
    rand_rows = [random.randrange(len(index.rows)) for _ in sample]
    # old system: Bitext help-doc template for the predicted intent
    guidance = sorted({g for d in retriever.docs.values() for g in d["agent_guidance"]})
    g_vecs = dict(zip(guidance, emb.embed(guidance)))

    per = {s: {"sims": [], "texts": []} for s in ("consensus", "nearest", "most_common", "random", "bitext_template")}
    nearest_sim, examples = [], []
    for j, (r, qi) in enumerate(zip(sample, sample_idx)):
        q = test_vecs[qi]
        idx, sims = index.neighbours(q, 10)
        nearest_sim.append(float(sims[0]))
        for strat in ("consensus", "nearest"):
            c = index.choose(idx, sims, strat)
            per[strat]["sims"].append(float(index.reply_vecs[c] @ actual_vecs[j]))
            per[strat]["texts"].append(index.rows[c]["reply"])
        per["most_common"]["sims"].append(float(mc_vec @ actual_vecs[j]))
        per["most_common"]["texts"].append(most_common_reply)
        rr = rand_rows[j]
        per["random"]["sims"].append(float(index.reply_vecs[rr] @ actual_vecs[j]))
        per["random"]["texts"].append(index.rows[rr]["reply"])
        hit = retriever.retrieve(r["ticket"], 1)[0]
        g = best_guidance(r["ticket"], hit.doc)
        per["bitext_template"]["sims"].append(float(g_vecs[g] @ actual_vecs[j]))
        per["bitext_template"]["texts"].append(g)
        if j < 10:
            examples.append({"ticket": r["ticket"], "nearest_similarity": round(float(sims[0]), 3),
                             "draft": per["consensus"]["texts"][-1], "actual_reply": r["reply"],
                             "reply_similarity": round(per["consensus"]["sims"][-1], 3)})

    actual_texts = [r["reply"] for r in sample]
    drafting = {s: summarize(v["sims"], v["texts"], actual_texts) for s, v in per.items()}
    nearest_sim = np.array(nearest_sim)
    cons = np.array(per["consensus"]["sims"])
    buckets = {}
    for lo, hi in ((0, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.01)):
        m = (nearest_sim >= lo) & (nearest_sim < hi)
        buckets[f"{lo:.1f}-{min(hi, 1):.1f}"] = {
            "tickets_pct": round(100 * m.mean(), 1),
            "reply_similarity_mean": r4(cons[m].mean()) if m.any() else None,
            "same_reply_pct": round(100 * float((cons[m] >= 0.9).mean()), 1) if m.any() else None}
    eng = np.array([r["mostly_ascii"] for r in sample])
    by_language = {name: {"n": int(m.sum()), "reply_similarity_mean": r4(cons[m].mean())}
                   for name, m in (("english", eng), ("non_english", ~eng))}

    # ---------------- escalation ----------------
    model = EscalationModel.load_or_train(index)
    y = np.array([r["followed_up"] for r in test])
    knn = knn_followup_rate(index, test_vecs)
    prob = model.predict_proba([r["ticket"] for r in test], knn)
    # Same rules /draft applies, batched: risky Bitext intent or angry tone.
    P = retriever.model.predict_proba([clean_for_matching(r["ticket"]) or r["ticket"] for r in test])
    intents = retriever.model.classes_[P.argmax(1)]
    rules = []
    for r, intent, score in zip(test, intents, P.max(1)):
        reasons = escalation_reasons(intent, score, retriever.docs[intent], r["ticket"])
        rules.append(any(x.split(":")[0] in ("risky_intent", "angry_tone") for x in reasons))
    escalation = {
        "label": "customer tweeted again after the first reply",
        "n": len(test), "base_rate_pct": round(100 * y.mean(), 1),
        "auc": {"learned_model": r4(roc_auc_score(y, prob)),
                "similar_past_tickets_only": r4(roc_auc_score(y, knn))},
        f"learned_model_at_{ESCALATION_PROB}": prf(prob >= ESCALATION_PROB, y),
        "learned_model_top_20pct": prf(prob >= np.quantile(prob, 0.8), y),
        "hand_rules (angry or risky Bitext intent)": prf(rules, y),
        "escalate_everything": prf(np.ones_like(y), y),
    }

    report = {
        "brand": args.brand, "train_pairs": len(index.rows), "test_pairs": len(test),
        "draft_sample": len(sample),
        "most_common_train_reply": {"text": most_common_reply, "count": most_common_n},
        "drafting": drafting, "consensus_by_nearest_similarity": buckets,
        "consensus_by_language": by_language, "escalation": escalation, "examples": examples,
    }
    out = ROOT / "reports" / f"brand_eval_{args.brand.lower()}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("drafting", "consensus_by_nearest_similarity",
                                              "consensus_by_language", "escalation")}, indent=1))
    print(f"Wrote {out}")


if __name__ == "__main__":
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    main()
