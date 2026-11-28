"""Escalation rules: decide whether a ticket goes to the human queue.

A ticket escalates when any rule fires; every fired rule is returned as a
reason so the human sees why. Rules (from history/draft-endpoint-plan-2026-11-21.md at the project root):
  - low_confidence: retrieval confidence below CONFIDENCE_THRESHOLD
  - out_of_scope:   the ticket is not close in meaning to any training ticket
                    (embedding similarity < SIMILARITY_FLOOR); catches off-topic
                    tickets the classifier is wrongly sure about
  - risky_intent:   intent flagged escalates_to_human in help_docs.json
                    (cancel_order, complaint, contact_human_agent,
                    delete_account, get_refund)
  - angry_tone:     anger words, "!!!", or shouting in caps
"""
from __future__ import annotations

import os
import re

CONFIDENCE_THRESHOLD = float(os.environ.get("CONFIDENCE_THRESHOLD", "0.5"))
# 0.5 on Bitext held-out: 99.9% of tickets pass, 99.93% intent accuracy above it.
# On the 300 real Twitter tickets most fall below it (median top score ~0.26),
# which is the point: out-of-domain tickets go to a human. See scripts/eval_draft.py.

SIMILARITY_FLOOR = float(os.environ.get("SIMILARITY_FLOOR", "0.65"))
# Set from Bitext held-out alone: 99.5% of held-out tickets have a training
# ticket at cosine >= 0.66 (median 0.97); real Twitter tickets have median 0.43.
# On the hand-labelled Twitter set this cut wrong auto-drafts from 28 to 1
# (data/twitter_eval_labels.json, scripts/eval_draft.py). A word-overlap check
# was tried first and rejected: Bitext's vocabulary is so small (~1,100 words,
# no "please") that it also flagged ordinary tickets like "Where is my parcel?".

# Tone words only. The prep report's complaint list also has refund/cancel/
# charged, but those are topics, not anger, and are covered by risky_intent.
ANGER_WORDS = (
    "angry", "furious", "worst", "terrible", "horrible", "disappointed",
    "frustrated", "frustrating", "useless", "scam", "fraud", "sucks", "awful",
    "ridiculous", "pathetic", "disgusting", "unacceptable", "hate", "joke",
    "rip off", "ripoff", "wtf", "never again", "fed up",
)
_ANGER_RE = re.compile(r"\b(" + "|".join(re.escape(w) for w in ANGER_WORDS) + r")\b", re.I)
_CAPS_WORD = re.compile(r"\b[A-Z]{3,}\b")
_MENTION_OR_URL = re.compile(r"@\w+|https?://\S+")


def angry_tone(ticket: str) -> list[str]:
    """Return the tone signals found (empty list = calm)."""
    signals = [m.lower() for m in _ANGER_RE.findall(ticket)]
    if "!!!" in ticket:
        signals.append("!!!")
    text = _MENTION_OR_URL.sub(" ", ticket)
    words = re.findall(r"[A-Za-z]+", text)
    caps = _CAPS_WORD.findall(text)
    if len(words) >= 4 and len(caps) >= 3 and len(caps) / len(words) >= 0.3:
        signals.append("caps")
    return sorted(set(signals))


from .tone import FEELING, UPSET_THRESHOLD  # noqa: E402


def is_out_of_scope(similarity: float, floor: float = SIMILARITY_FLOOR) -> bool:
    return similarity < floor


def escalation_reasons(intent: str | None, confidence: float, doc: dict | None,
                       ticket: str, threshold: float = CONFIDENCE_THRESHOLD,
                       similarity: float = 1.0, floor: float = SIMILARITY_FLOOR,
                       tone=None) -> list[str]:
    """`tone` is an app.tone.Tone (emotion model + frustration cues). Without it
    (offline evals), the older keyword-only angry_tone() rule is used."""
    reasons = []
    if confidence < threshold:
        reasons.append(f"low_confidence: best help doc scored {confidence:.2f} < {threshold:.2f}")
    if is_out_of_scope(similarity, floor):
        reasons.append(f"out_of_scope: closest known ticket is only {similarity:.2f} similar "
                       f"(< {floor:.2f}); the help docs likely don't cover this")
    if doc is not None and doc.get("escalates_to_human"):
        reasons.append(f"risky_intent: {intent}")
    reasons += upset_reasons(ticket, tone)
    return reasons


def upset_reasons(ticket: str, tone=None) -> list[str]:
    if tone is None:
        signals = angry_tone(ticket)
        return ["upset_customer: " + ", ".join(signals)] if signals else []
    if not tone.upset:
        return []
    parts = [f"sounds {FEELING[tone.emotion]} ({tone.score:.0%})"] if tone.score >= UPSET_THRESHOLD else []
    return ["upset_customer: " + ", ".join(parts + tone.cues)]
