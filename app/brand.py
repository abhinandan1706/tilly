"""Brand mode: draft from the brand's own past replies (case-based retrieval).

The corpus is data/brands/<brand>/train.jsonl from scripts/prep_brand.py:
real (customer ticket -> agent's first reply) pairs from before the split date.
For a new ticket:
  1. embed it (MiniLM) and find the k most similar past tickets;
  2. pick the draft from those tickets' replies: the "consensus" reply, i.e. the
     one most similar to the other neighbours' replies, weighted by how close
     each neighbour ticket is. This prefers the brand's standard answer over a
     one-off reply that happened to sit nearest.
  3. return the neighbours as citations ("similar past cases"), so a reviewer
     can see what agents actually said before.

Ticket and reply embeddings of the train split (~54k each for AmazonHelp)
take ~15 min on CPU, so they are cached in var/brands/<brand>/.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .retrieval import CACHE_DIR, DATA_DIR, clean_for_matching, load_jsonl

BRANDS_DIR = DATA_DIR / "brands"
# Below this, no past ticket is close enough to reuse its reply; set from the
# reply-quality-by-similarity curve in reports/brand_eval_<brand>.json.
BRAND_SIMILARITY_FLOOR = float(os.environ.get("BRAND_SIMILARITY_FLOOR", "0.6"))


@dataclass
class Case:
    id: int
    ticket: str
    reply: str
    similarity: float
    followed_up: bool


@dataclass
class BrandDraft:
    text: str
    nearest_similarity: float
    cases: list[Case]
    chosen_case_id: int
    strategy: str


def _cached_embed(embedder, texts: list[str], path: Path, key: str) -> np.ndarray:
    meta = path.with_suffix(".json")
    if path.exists() and meta.exists() and json.loads(meta.read_text()).get("key") == key:
        return np.load(path)
    vectors = embedder.embed(texts)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.stem + ".tmp.npy")
    np.save(tmp, vectors)
    os.replace(tmp, path)
    meta.write_text(json.dumps({"key": key}))
    return vectors


class BrandIndex:
    def __init__(self, brand: str, rows: list[dict], embedder,
                 ticket_vecs: np.ndarray, reply_vecs: np.ndarray):
        self.brand = brand
        self.rows = rows
        self.embedder = embedder
        self.ticket_vecs = ticket_vecs
        self.reply_vecs = reply_vecs

    @staticmethod
    def available(brand: str) -> bool:
        return (BRANDS_DIR / brand.lower() / "train.jsonl").exists()

    @classmethod
    def from_disk(cls, brand: str, embedder) -> "BrandIndex":
        path = BRANDS_DIR / brand.lower() / "train.jsonl"
        rows = load_jsonl(path)
        st = path.stat()
        key = f"{st.st_size}-{int(st.st_mtime)}-{embedder.repo}-n{len(rows)}"
        cache = CACHE_DIR / "brands" / brand.lower()
        tickets = _cached_embed(embedder, [clean_for_matching(r["ticket"]) or r["ticket"] for r in rows],
                                cache / "tickets.npy", key)
        replies = _cached_embed(embedder, [r["reply"] for r in rows], cache / "replies.npy", key)
        return cls(brand, rows, embedder, tickets, replies)

    def embed_ticket(self, ticket: str) -> np.ndarray:
        return self.embedder.embed([clean_for_matching(ticket) or ticket])[0]

    def neighbours(self, query_vec: np.ndarray, k: int = 10) -> tuple[np.ndarray, np.ndarray]:
        sims = self.ticket_vecs @ query_vec
        idx = np.argpartition(-sims, k)[:k]
        idx = idx[np.argsort(-sims[idx])]
        return idx, sims[idx]

    def choose(self, idx: np.ndarray, sims: np.ndarray, strategy: str = "consensus") -> int:
        """Index (into rows) of the reply to use as the draft."""
        if strategy == "nearest":
            return int(idx[0])
        r = self.reply_vecs[idx]
        weights = np.exp((sims - sims.max()) / 0.05)   # closer tickets count more
        agreement = (r @ r.T) @ weights                # how typical each reply is
        return int(idx[int(np.argmax(agreement))])

    def draft(self, ticket: str, k: int = 10, strategy: str = "consensus",
              query_vec: np.ndarray | None = None) -> BrandDraft:
        q = self.embed_ticket(ticket) if query_vec is None else query_vec
        idx, sims = self.neighbours(q, k)
        chosen = self.choose(idx, sims, strategy)
        cases = [Case(id=self.rows[i]["id"], ticket=self.rows[i]["ticket"], reply=self.rows[i]["reply"],
                      similarity=round(float(s), 4), followed_up=self.rows[i]["followed_up"])
                 for i, s in zip(idx, sims)]
        return BrandDraft(text=self.rows[chosen]["reply"], nearest_similarity=float(sims[0]),
                          cases=cases, chosen_case_id=self.rows[chosen]["id"], strategy=strategy)
