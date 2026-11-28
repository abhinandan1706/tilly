"""Threshold experiment, ONNX backend (no torch needed).

Same design as tests/threshold_experiment.py, but embeddings come from
all-MiniLM-L6-v2 exported to ONNX (sentence-transformers repo, onnx/model.onnx),
run with onnxruntime + mean pooling + L2 normalisation — the same model
the README names, just without the 539 MB torch wheel (which kept failing
to download in this VM).

Positives: each paraphrase vs its own canonical question (98 cacheable).
Negatives: each paraphrase vs other same-tenant canonicals (3 sampled each).
Reports recall / false-positive rate at 0.88 / 0.92 / 0.95 + best-F1 threshold.

Run: /home/hatch/.st-venv/bin/python tests/threshold_experiment_onnx.py
Output: tests/threshold_results.json
"""
import json
import os
import random

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SEED = os.path.join(ROOT, "data", "faq_seed.json")
OUT = os.path.join(HERE, "threshold_results.json")
MODEL = "sentence-transformers/all-MiniLM-L6-v2"
THRESHOLDS = [0.70, 0.75, 0.80, 0.88, 0.92, 0.95]

random.seed(42)


def main():
    import onnxruntime as ort
    from huggingface_hub import snapshot_download
    from transformers import AutoTokenizer

    with open(SEED) as f:
        faqs = json.load(f)
    cacheable = [x for x in faqs if x.get("cacheable")]
    print(f"FAQs: {len(faqs)}, cacheable: {len(cacheable)}")

    local = "/home/hatch/.cache/minilm-onnx"  # direct CDN download (XET blocked here)
    tok = AutoTokenizer.from_pretrained(local)
    sess = ort.InferenceSession(os.path.join(local, "model.onnx"),
                                providers=["CPUExecutionProvider"])

    texts = [f["question"] for f in faqs]
    para_of = []  # (text_idx, canon_idx)
    for i, faq in enumerate(faqs):
        for p in faq["paraphrases"]:
            para_of.append((len(texts), i))
            texts.append(p)

    def embed(batch_texts):
        enc = tok(batch_texts, padding=True, truncation=True, max_length=128,
                  return_tensors="np")
        out = sess.run(None, {"input_ids": enc["input_ids"],
                              "attention_mask": enc["attention_mask"],
                              "token_type_ids": enc["token_type_ids"]})[0]
        mask = enc["attention_mask"][..., None].astype(np.float64)
        summed = (out * mask).sum(axis=1)
        counts = mask.sum(axis=1)
        emb = summed / np.maximum(counts, 1)
        return emb / np.linalg.norm(emb, axis=1, keepdims=True)

    emb = embed(texts)
    print(f"embedded {len(texts)} texts, dim {emb.shape[1]}")

    def cos(a, b):
        return float(np.dot(emb[a], emb[b]))

    pos = np.array([cos(idx, canon) for idx, canon in para_of
                    if faqs[canon].get("cacheable")])
    neg = []
    for idx, canon in para_of:
        others = [j for j, f in enumerate(faqs)
                  if j != canon and f.get("tenant_id") == faqs[canon].get("tenant_id")]
        random.shuffle(others)
        for j in others[:3]:
            neg.append(cos(idx, j))
    neg = np.array(neg)
    print(f"positive pairs: {len(pos)}, negative pairs: {len(neg)}")
    print(f"positive sim: mean {pos.mean():.3f} min {pos.min():.3f} "
          f"p10 {np.percentile(pos, 10):.3f} median {np.median(pos):.3f}")
    print(f"negative sim: mean {neg.mean():.3f} max {neg.max():.3f} "
          f"p90 {np.percentile(neg, 90):.3f} p99 {np.percentile(neg, 99):.3f}")

    results = {"backend": "all-MiniLM-L6-v2 via ONNX (onnxruntime, mean pooling)",
               "n_faqs": len(faqs), "n_cacheable": len(cacheable),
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

    best = None
    for t in np.arange(0.50, 0.981, 0.01):
        tp = float((pos >= t).mean())
        fp = float((neg >= t).mean())
        prec = tp * len(pos) / max(tp * len(pos) + fp * len(neg), 1)
        f1 = 2 * prec * tp / max(prec + tp, 1e-9)
        if best is None or f1 > best[1]:
            best = (round(float(t), 2), round(float(f1), 4),
                    round(float(prec), 4), round(float(tp), 4))
    results["best_f1_threshold"] = {"threshold": best[0], "f1": best[1],
                                    "precision": best[2], "recall": best[3]}
    print(f"best F1: threshold {best[0]} f1 {best[1]} precision {best[2]} recall {best[3]}")

    with open(OUT, "w") as f:
        json.dump(results, f, indent=2)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
