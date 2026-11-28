"""Policy search: the "find the right text" half of RAG, for the made-up store Pebble & Pine.

How it works:
  1. Load. Every `## heading` in data/pebble_pine/policies/*.md is one section.
     A section has its policy text and a few example customer questions
     (the "Customers ask:" line). Only the policy text is shown to the AI.
  2. Meaning search. The section text, each example question and the customer's
     message are turned into vectors by the same small embedding model the rest
     of the app uses (all-MiniLM-L6-v2). Vectors that point the same way mean
     similar things; the score is their cosine similarity (about 0 = unrelated,
     1 = same). A section's meaning score is its best score over its text and
     its example questions. The questions matter: "Do you take UPI?" looks
     nothing like policy prose, but it looks a lot like "Can I pay with Google Pay?".
  3. Word search. TF-IDF scores sections that share exact words with the
     message ("UPI", "invoice", "Pine Points"), which meaning search can miss.
  4. Combine. points = meaning + WORD_WEIGHT x words. Meaning does most of the
     work; shared exact words break ties. On the 72 in-scope test questions this
     puts the right section in the top 3 for 69 (top 1 for 57). Meaning alone:
     68 and 54; words alone: 58 and 55; rank fusion (RRF): 61 and 58.
     (scripts/eval_shop.py; a small set written by the same author as the
     policies, so treat these as rough.)

The best meaning score is also "how well do our policies cover this message?".
Below POLICY_FLOOR the router treats the message as not covered.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from .retrieval import DATA_DIR, clean_for_matching

POLICY_DIR = DATA_DIR / "pebble_pine" / "policies"
STORE_NAME = "Pebble & Pine"

# Best meaning score below this = our policies don't cover the message.
# Set from data/pebble_pine/test_questions.jsonl, see scripts/eval_shop.py.
POLICY_FLOOR = float(os.environ.get("POLICY_FLOOR", "0.40"))
WORD_WEIGHT = 0.5

PERSON_ONLY = "(person only)"
QUESTIONS = "Customers ask:"
_HEADING = re.compile(r"^## (?P<title>.+?)\s*(?:\{#(?P<id>[\w-]+)\})?\s*$")


@dataclass
class Section:
    id: str            # "<file>#<short id>", for example "returns#window"
    topic: str         # the file's "# heading", for example "Returns"
    title: str         # the section's heading, without the markers
    text: str          # the policy itself (what the AI sees)
    person_only: bool  # sensitive: a person always handles it
    questions: list[str] = field(default_factory=list)  # example customer questions (search only)


@dataclass
class Match:
    section: Section
    meaning: float     # best cosine similarity to the section text or its example questions
    words: float       # TF-IDF word overlap, 0..1
    points: float      # meaning + WORD_WEIGHT x words (higher = better)


@dataclass
class Found:
    matches: list[Match]   # best sections first
    coverage: float        # best meaning score over all sections


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def load_sections(folder: Path = POLICY_DIR) -> list[Section]:
    sections: list[Section] = []
    topic = ""
    for path in sorted(folder.glob("*.md")):
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            heading = _HEADING.match(line)
            if line.startswith("# "):
                topic = line[2:].strip()
            elif heading:
                title = heading["title"]
                person_only = title.lower().endswith(PERSON_ONLY)
                if person_only:
                    title = title[: -len(PERSON_ONLY)].strip()
                sections.append(Section(id=f"{path.stem}#{heading['id'] or slug(title)}",
                                        topic=topic, title=title, text="", person_only=person_only))
            elif line.startswith(QUESTIONS) and sections:
                sections[-1].questions = [q.strip() for q in line[len(QUESTIONS):].split("|") if q.strip()]
            elif line and sections:
                sections[-1].text = (sections[-1].text + " " + line).strip()

    ids = [s.id for s in sections]
    if len(ids) != len(set(ids)):
        raise ValueError(f"duplicate policy section ids in {folder}")
    return sections


class PolicySearch:
    def __init__(self, sections: list[Section], embedder=None):
        self.sections = sections
        self.by_id = {s.id: s for s in sections}

        # Word search: one TF-IDF document per section (title, text and example questions).
        docs = [" ".join([s.topic, s.title, s.text, *s.questions]) for s in sections]
        self.tfidf = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")
        self.word_matrix = self.tfidf.fit_transform(docs)

        # Meaning search: one vector per section text and one per example question.
        # `owner[i]` says which section vector i belongs to.
        self.embedder = embedder
        self.vectors, self.owner = None, None
        if embedder is not None:
            texts, owner = [], []
            for i, s in enumerate(sections):
                for t in [f"{s.title}. {s.text}", *s.questions]:
                    texts.append(t)
                    owner.append(i)
            self.vectors = embedder.embed(texts)
            self.owner = np.array(owner)

    @classmethod
    def from_disk(cls, embedder=None) -> "PolicySearch":
        return cls(load_sections(), embedder)

    def meaning_scores(self, text: str) -> np.ndarray:
        """Best cosine similarity per section (over its text and example questions)."""
        sims = self.vectors @ self.embedder.embed([text])[0]
        best = np.full(len(self.sections), -1.0)
        np.maximum.at(best, self.owner, sims)
        return best

    def search(self, message: str, k: int = 3) -> Found:
        """The k best sections for the message, plus how well the policies cover it."""
        text = clean_for_matching(message) or message
        words = (self.word_matrix @ self.tfidf.transform([text]).T).toarray().ravel()
        if self.vectors is not None:
            meaning = self.meaning_scores(text)
        else:  # no embedding model (some tests): word search only
            meaning = words.copy()

        points = meaning + WORD_WEIGHT * words

        best = np.argsort(-points, kind="stable")[:k]
        matches = [Match(self.sections[i], float(meaning[i]), float(words[i]), float(points[i]))
                   for i in best]
        return Found(matches, float(meaning.max()))
