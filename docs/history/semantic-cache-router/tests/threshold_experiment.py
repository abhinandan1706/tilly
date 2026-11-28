"""Threshold experiment for the semantic cache (real embeddings, no LLM calls).

Positives: each paraphrase vs its own canonical question (120 pairs).
Negatives: each paraphrase vs canonical questions of *other* entries
(sampled, same-tenant first so the test is hard, not trivially easy).
Reports, at 0.88 / 0.92 / 0.95: paraphrase recall (hit rate) and
false-positive rate, plus the best-F1 threshold in [0.80, 0.98].

Run:  /home/hatch/.st-venv/bin/python tests/threshold_experiment.py
Output: tests/threshold_results.json (and stdout summary).
Model: sentence-transformers all-MiniLM-L6-v2 — the stack named in README.md.
No API keys, no LLM calls, no network beyond the first model download.
"""
import json
import os
import random
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SEED = os.path.join(ROOT, "data", "faq_seed.json")
OUT = os.path.join(HERE, "threshold_results.json")
THRESHOLDS = [0.88, 0.92, 0.95]

random.seed(42)


def cosine(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def main():
    from sentence_transformers import SentenceTransformer

    with open(SEED) as f:
        faqs = json.load(f)
    print(f"FAQs: {len(faqs)}")

    # Only cacheable entries can ever be served from cache; non-cacheable
    # (date/personal) questions are routed fresh by design, so score
    # positives on cacheable entries and report the split.
    cacheable = [x for x in faqs if x.get("cacheable")]
    print(f"cacheable: {len(cacheable)}, non-cacheable: {len(faqs) - len(cacheable)}")

    texts = []
    pairs = []  # (paraphrase_idx, canonical_idx, label 1=positive)
    for i, faq in enumerate(faqs):
        texts.append(faq["question"])
    canon_offset = 0
    para_texts = []
    for i, faq in enumerate(faqs):
        for p in faq["paraphrases"]:
            para_texts.append((len(texts) + len(para_texts), i, p))
    for idx, canon_i, p in para_texts:
        texts.append(p)

    model = SentenceTransformer("all-MiniLM-L6-v2")
    emb = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    emb = np.asarray(emb, dtype=np.float64)

    # Positives: paraphrase -> own canonical
    pos_sims = []
    for idx, canon_i, _ in para_texts:
        if faqs[canon_i].get("cacheable"):
            pos_sims.append(cosine(emb[idx], emb[canon_i]))
    # Negatives: paraphrase -> other canonicals (same tenant preferred)
    neg_sims = []
    for idx, canon_i, _ in para_texts:
        others = [j for j, f in enumerate(faqs)
                  if j != canon_i and f.get("tenant_id") == faqs[canon_i].get("tenant_id")]
        random.shuffle(others)
        for j in others[:3]:
            neg_sims.append(cosine(emb[idx], emb[j]))

    pos = np.array(pos_sims)
    neg = np.array(neg_sims)
    print(f"positive pairs: {len(pos)}, negative pairs: {len(neg)}")
    print(f"positive sim: mean {pos.mean():.3f} min {pos.min():.3f} "
          f"p10 {np.percentile(pos, 10):.3f} median {np.median(pos):.3f}")
    print(f"negative sim: mean {neg.mean():.3f} max {neg.max():.3f} "
          f"p90 {np.percentile(neg, 90):.3f} p99 {np.percentile(neg, 99):.3f}")

    results = {"n_faqs": len(faqs), "n_cacheable": len(cacheable),
               "n_positive_pairs": int(len(pos)), "n_negative_pairs": int(len(neg)),
               "positive_sim": {"mean": round(float(pos.mean()), 4),
                                "min": round(float(pos.min()), 4),
                                "median": round(float(np.median(pos)), 4)},
               "negative_sim": {"mean": round(float(neg.mean()), 4),
                                "max": round(float(neg.max()), 4),
                                "p99": round(float(np.percentile(neg, 99)), 4)},
               "thresholds": {}}
    for t in THRESHOLDS:
        recall = float((pos >= t).mean())
        fpr = float((neg >= t).mean())
        results["thresholds"][str(t)] = {"paraphrase_recall": round(recall, 4),
                                         "false_positive_rate": round(fpr, 4)}
        print(f"threshold {t}: recall {recall:.3f}  false-positive {fpr:.4f}")

    # Best F1 threshold over a sweep
    best = None
    for t in np.arange(0.80, 0.981, 0.01):
        tp = float((pos >= t).mean())
        fp = float((neg >= t).mean())
        prec = tp * len(pos) / max(tp * len(pos) + fp * len(neg), 1)
        rec = tp
        f1 = 2 * prec * rec / max(prec + rec, 1e-9)
        if best is None or f1 > best[1]:
            best = (round(float(t), 2), round(float(f1), 4),
                    round(float(prec), 4), round(float(rec), 4))
    results["best_f1_threshold"] = {"threshold": best[0], "f1": best[1],
                                    "precision": best[2], "recall": best[3]}
    print(f"best F1: threshold {best[0]} f1 {best[1]} precision {best[2]} recall {best[3]}")

    with open(OUT, "w") as f:
        json.dump(results, f, indent=2)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
