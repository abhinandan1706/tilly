"""Emergency check: messages a person must handle straight away.

An emergency always goes to a person, whatever the other scores say. Mixing it
into a score could let a calm-sounding emergency ("my kettle sparked") slip
through to the AI, so it is a hard rule instead.

Four kinds, each a list of phrases (matched case-insensitively):
  - safety:   fire, smoke, sparks, electric shock, injury
  - security: hacked account, orders or charges the customer didn't make,
              someone asking for passwords or card details
  - legal:    lawyers, court, police, legal action
  - crisis:   the customer may be in danger themselves

These are word lists, so they miss emergencies phrased in other ways and can
fire on harmless uses. They are checked against data/pebble_pine/test_questions.jsonl
(scripts/eval_shop.py), but that is a small set: add phrases as real cases turn up.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

KINDS = {
    "safety": "a product may be unsafe or someone is hurt",
    "security": "the customer's account or money may be at risk",
    "legal": "the customer mentions legal action",
    "crisis": "the customer may be in danger",
}

PHRASES = {
    "safety": [
        r"caught fire", r"on fire", r"fire", r"smok(e|ed|es|ing)", r"spark(s|ed|ing)?",
        r"electric(al)? shock", r"(got|gave|giving) (me |him |her |them |us )?a shock",
        r"shocked (me|him|her|them|us)",
        r"explod(e|ed|es|ing)", r"exploded", r"melt(ed|ing)", r"burn(t|ed|s|ing)? (my|his|her|their)",
        r"(got|was|were|been|is|am|are) hurt", r"injur(ed|y|ies)", r"cut (my|his|her|their) (hand|finger|arm|leg|foot)",
        r"stitches", r"hospital", r"bleeding", r"chok(e|ed|ing)", r"allergic reaction", r"poison(ed|ing)?",
        r"gas leak", r"overheat(s|ed|ing)?",
    ],
    "security": [
        r"hack(ed|er|ers|ing)?", r"didn'?t (place|make|authori[sz]e)", r"did not (place|make|authori[sz]e)",
        r"never (placed|made|authori[sz]ed)", r"unauthori[sz]ed",
        r"someone (else )?(used|is using|logged|accessed|changed|ordered|got into)",
        r"my (password|email|phone number) (was|has been|got) changed", r"changed without (me|my)",
        r"stolen (card|account|identity)", r"(card|identity|account) (was |got )?stolen",
        r"fraud(ulent)? (charge|order|transaction|payment)", r"phishing",
        r"ask(ed|ing)? (me )?for my (card|pin|password|otp|cvv|bank)",
    ],
    "legal": [
        r"lawyer", r"solicitor", r"attorney", r"sue|suing", r"legal action", r"legal notice",
        r"(consumer )?court", r"police (complaint|report|case)", r"\bfir\b",
    ],
    "crisis": [
        r"kill (myself|me)", r"suicid(e|al)", r"end it all", r"end my life", r"self[- ]harm", r"want to die",
        r"hurt myself",
    ],
}
_PATTERNS = {kind: [re.compile(rf"\b(?:{p})\b", re.I) for p in plist] for kind, plist in PHRASES.items()}


@dataclass
class Emergency:
    kind: str     # safety | security | legal | crisis
    phrase: str   # the words in the message that matched
    meaning: str  # plain explanation of the kind


def find_emergencies(message: str) -> list[Emergency]:
    """Every emergency kind found in the message (empty list = none), with the matching words."""
    found = []
    for kind, patterns in _PATTERNS.items():
        for rx in patterns:
            m = rx.search(message)
            if m:
                found.append(Emergency(kind, m.group(0), KINDS[kind]))
                break  # one phrase per kind is enough
    return found
