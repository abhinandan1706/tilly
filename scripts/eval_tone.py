"""Compare upset-customer detectors on 300 hand-labelled real tweets.

Labels: data/twitter_eval_tone_labels.json (dev rows used to pick the
threshold, test rows reported). Also reports how many Bitext held-out tickets
(mostly calm, synthetic) each detector flags, as a cost of over-escalating.

Run from customer-support-ai/:  .venv\\Scripts\\python scripts\\eval_tone.py
Writes reports/tone_eval.json.
"""
from __future__ import annotations

import html
import json
import random
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.escalation import angry_tone  # noqa: E402
from app.retrieval import DATA_DIR, load_jsonl  # noqa: E402
from app.tone import UPSET_THRESHOLD, EmotionModel, frustration_cues  # noqa: E402


def scores(pred, y):
    tp = int((pred & y).sum())
    p, r = tp / max(pred.sum(), 1), tp / max(y.sum(), 1)
    return {"precision": round(p, 3), "recall": round(r, 3), "f1": round(2 * p * r / max(p + r, 1e-9), 3)}


def main():
    model = EmotionModel()
    tweets = load_jsonl(DATA_DIR / "twitter_eval.jsonl")
    labels = json.loads((DATA_DIR / "twitter_eval_tone_labels.json").read_text(encoding="utf-8"))["labels"]
    texts = [html.unescape(c["turns"][0]["text"]) for c in tweets]
    y = np.array([x["upset"] for x in labels])
    split = np.array([x["split"] for x in labels])
    random.seed(1)
    calm = random.sample([r["instruction"] for r in load_jsonl(DATA_DIR / "bitext_heldout.jsonl")], 800)

    def detectors(ts):
        emo = model.upset_scores(ts).max(1)
        cues = np.array([bool(frustration_cues(t)) for t in ts])
        return {"old keyword rule": np.array([bool(angry_tone(t)) for t in ts]),
                "frustration cues only": cues,
                f"emotion model >= {UPSET_THRESHOLD}": emo >= UPSET_THRESHOLD,
                f"emotion model >= {UPSET_THRESHOLD} or cues (shipped)": (emo >= UPSET_THRESHOLD) | cues}

    tw, bx = detectors(texts), detectors(calm)
    report = {"upset_tweets": int(y.sum()), "tweets": len(y), "detectors": {
        name: {"dev": scores(pred[split == "dev"], y[split == "dev"]),
               "test": scores(pred[split == "test"], y[split == "test"]),
               "bitext_calm_sample_flagged_pct": round(100 * bx[name].mean(), 1)}
        for name, pred in tw.items()}}
    out = ROOT / "reports" / "tone_eval.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    for name, d in report["detectors"].items():
        print(f"{name:45s} test P {d['test']['precision']:.2f} R {d['test']['recall']:.2f} "
              f"F1 {d['test']['f1']:.2f} | Bitext flagged {d['bitext_calm_sample_flagged_pct']}%")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
