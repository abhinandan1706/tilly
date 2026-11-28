"""Retrieval: map a ticket to the help doc(s) that answer it.

The 27 help docs are one per Bitext intent, so retrieval = intent
classification. A TF-IDF (word 1-2 grams + char 3-5 grams) logistic
regression is trained on the 24,184-row Bitext train split; its top
class probability doubles as the retrieval confidence used for escalation.

The classifier must always pick one of 27 intents, so on off-topic tickets
(train delays, app crashes) it can still be very sure. A second, semantic
check guards that: `nearest_similarity()` is the cosine similarity between
the ticket's MiniLM embedding and the closest of the 24,184 training tickets.
Real off-topic tickets sit far from all of them (see escalation.py).

Why a classifier rather than embedding search for picking the doc: the docs
have 5 example questions each, the train split ~900 per intent, and the
classifier scores 99.9% on held-out vs 99.3% for embedding kNN.

Training takes ~20 s and embedding the train set ~3 min, so both are
cached in var/ and reused until the train file or library version changes.
"""
from __future__ import annotations

import json
import os
import pickle
import re
from dataclasses import dataclass
from pathlib import Path

import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline, make_union

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT / "data"))
CACHE_DIR = Path(os.environ.get("CACHE_DIR", ROOT / "var"))
HELP_DOCS = DATA_DIR / "help_docs.json"
TRAIN = DATA_DIR / "bitext_train.jsonl"


@dataclass(frozen=True)
class Hit:
    intent: str
    score: float
    doc: dict


def load_jsonl(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_help_docs(path: Path = HELP_DOCS) -> dict[str, dict]:
    with open(path, encoding="utf-8") as f:
        return {d["intent"]: d for d in json.load(f)}


def build_classifier():
    features = make_union(
        TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2),
        TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=3),
    )
    return make_pipeline(features, LogisticRegression(C=10, max_iter=2000))


def _cache_key(train_path: Path) -> str:
    st = train_path.stat()
    return f"{train_path.name}-{st.st_size}-{int(st.st_mtime)}-sk{sklearn.__version__}"


def load_or_train(train_path: Path = TRAIN, cache_dir: Path = CACHE_DIR):
    key = _cache_key(train_path)
    cache = cache_dir / "intent_model.pkl"
    if cache.exists():
        with open(cache, "rb") as f:
            saved = pickle.load(f)
        if saved.get("key") == key:
            return saved["model"]
    rows = load_jsonl(train_path)
    model = build_classifier()
    model.fit([r["instruction"] for r in rows], [r["intent"] for r in rows])
    cache_dir.mkdir(parents=True, exist_ok=True)
    tmp = cache.with_suffix(".tmp")
    with open(tmp, "wb") as f:
        pickle.dump({"key": key, "model": model}, f)
    os.replace(tmp, cache)
    return model


_NOISE = re.compile(r"@\w+|https?://\S+|#")


def clean_for_matching(ticket: str) -> str:
    """Drop @handles, URLs and '#' (Bitext has none; they are noise to the model)."""
    return re.sub(r"\s+", " ", _NOISE.sub(" ", ticket)).strip()


class Retriever:
    def __init__(self, docs: dict[str, dict], model, embedder=None,
                 train_vectors=None, train_texts: list[str] | None = None):
        missing = set(model.classes_) - set(docs)
        if missing:
            raise ValueError(f"classifier intents with no help doc: {sorted(missing)}")
        self.docs = docs
        self.model = model
        self.embedder = embedder
        self.train_vectors = train_vectors
        self.train_texts = train_texts or []

    @classmethod
    def from_disk(cls, embedder=None) -> "Retriever":
        from .embeddings import Embedder, load_or_embed
        with open(TRAIN, encoding="utf-8") as f:   # one row at a time: the full rows would stay in memory
            texts = [json.loads(line)["instruction"] for line in f if line.strip()]
        embedder = embedder or Embedder()
        vectors = load_or_embed(embedder, texts, _cache_key(TRAIN), CACHE_DIR)
        return cls(load_help_docs(), load_or_train(), embedder, vectors, texts)

    def nearest_similarity(self, ticket: str) -> tuple[float, str]:
        """Cosine similarity to the closest training ticket, and that ticket."""
        if self.embedder is None:
            return 1.0, ""  # scope check disabled
        q = self.embedder.embed([clean_for_matching(ticket) or ticket])[0]
        sims = self.train_vectors @ q
        i = int(sims.argmax())
        return float(sims[i]), self.train_texts[i]

    def retrieve(self, ticket: str, k: int = 3) -> list[Hit]:
        probs = self.model.predict_proba([clean_for_matching(ticket) or ticket])[0]
        order = probs.argsort()[::-1][:k]
        return [Hit(intent=str(self.model.classes_[i]), score=float(probs[i]),
                    doc=self.docs[str(self.model.classes_[i])]) for i in order]
