"""Learned escalation for brand mode: will this ticket need more than one reply?

Label (from real AmazonHelp threads, scripts/prep_brand.py): `followed_up`, the
customer tweeted again after the agent's first reply. That is a weak proxy for
"one templated answer was not enough, a human should own this". It is noisy:
about 4.5% of follow-ups are just "thanks", and some are the customer answering
a question the agent asked. Base rate ~54% on the train split.

Model: TF-IDF (words + char n-grams) on the ticket, plus the follow-up rate of
its 10 most similar past tickets (from the brand index), into a logistic
regression. Trained only on the train split (before the split date); cached
in var/brands/<brand>/escalation.pkl.
"""
from __future__ import annotations

import os
import pickle

import numpy as np
import scipy.sparse as sp
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_union

from .retrieval import CACHE_DIR, clean_for_matching

ESCALATION_PROB = float(os.environ.get("BRAND_ESCALATION_PROB", "0.7"))


def knn_followup_rate(index, query_vecs: np.ndarray, k: int = 10, exclude_self: bool = False) -> np.ndarray:
    """Share of the k most similar past tickets whose customer followed up."""
    labels = np.array([r["followed_up"] for r in index.rows], dtype=float)
    out = np.empty(len(query_vecs))
    for start in range(0, len(query_vecs), 2048):
        sims = query_vecs[start:start + 2048] @ index.ticket_vecs.T
        kk = k + 1 if exclude_self else k
        idx = np.argpartition(-sims, kk, axis=1)[:, :kk]
        if exclude_self:  # drop the ticket itself (its own most similar match)
            top = np.take_along_axis(sims, idx, 1)
            idx = np.take_along_axis(idx, np.argsort(-top, 1)[:, 1:], 1)
        out[start:start + 2048] = labels[idx].mean(1)
    return out


class EscalationModel:
    def __init__(self, vectorizer, clf):
        self.vectorizer = vectorizer
        self.clf = clf

    @staticmethod
    def _features(vectorizer, texts, knn_rate):
        x = vectorizer.transform([clean_for_matching(t) or t for t in texts])
        return sp.hstack([x, sp.csr_matrix(np.asarray(knn_rate).reshape(-1, 1))]).tocsr()

    @classmethod
    def fit(cls, texts: list[str], labels, knn_rate) -> "EscalationModel":
        vec = make_union(
            TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=3, max_features=200_000),
            TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=5,
                            max_features=200_000),
        )
        vec.fit([clean_for_matching(t) or t for t in texts])
        clf = LogisticRegression(C=1.0, max_iter=3000)
        clf.fit(cls._features(vec, texts, knn_rate), np.asarray(labels, dtype=int))
        return cls(vec, clf)

    def predict_proba(self, texts: list[str], knn_rate) -> np.ndarray:
        return self.clf.predict_proba(self._features(self.vectorizer, texts, knn_rate))[:, 1]

    @classmethod
    def load_or_train(cls, index) -> "EscalationModel":
        path = CACHE_DIR / "brands" / index.brand.lower() / "escalation.pkl"
        key = f"{len(index.rows)}-{index.ticket_vecs.shape}-sk{sklearn.__version__}"
        if path.exists():
            with open(path, "rb") as f:
                saved = pickle.load(f)
            if saved.get("key") == key:
                return saved["model"]
        knn = knn_followup_rate(index, index.ticket_vecs, exclude_self=True)
        model = cls.fit([r["ticket"] for r in index.rows], [r["followed_up"] for r in index.rows], knn)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path.with_suffix(".tmp"), "wb") as f:
            pickle.dump({"key": key, "model": model}, f)
        os.replace(path.with_suffix(".tmp"), path)
        return model
