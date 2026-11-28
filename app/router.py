"""The router: does the AI (local or cloud) draft the reply, or does a person handle the message?

Stage 1: hard rules. Any one of these sends the message to a person straight away:
  - it is an emergency (app/emergency.py);
  - the best policy section is marked "(person only)": account security,
    deleting an account, product safety, talk to a person, complaints;
  - the customer asks for a person;
  - our policies don't cover it (best meaning score below POLICY_FLOOR).
Hard rules are not mixed into the score on purpose: a calm-sounding emergency
must never be outvoted by "but the message was short and polite".

Stage 2: a complexity score from 0 to 1, made of five parts. Each part is 0 to 1
and has a weight; the score is the weighted sum, capped at 1.
  frustration  0.40  signs of frustration: demands, repeat contact, long waits... (app/tone.py)
  complexity   0.40  several questions, a long message, "why", several problems at once
  feeling      0.30  how upset the emotion model thinks the customer is (app/tone.py)
  stress       0.30  time pressure, worry, pleading, an important event, money worries
  policy fit   0.20  how weakly the best policy section matches the message
Score at or above COMPLEXITY_LIMIT (0.70) -> person. Below it -> the AI. Raised from 0.40 on
28 Nov 2026 (the user's choice: a much larger AI model now writes the replies). Messages between
INSTANT_LIMIT (app/handling.py, 0.20) and this limit are drafted by the AI and checked by an agent.

How to read the weights: frustration and complexity each weigh the same as
the limit, so either one at full strength is enough on its own to send the
message to a person; weaker signals add up. Feeling, stress and a weak policy
match never decide alone:
  - the emotion model rates plain problem reports as "disappointed" ("the
    password reset link isn't working" gets full marks), so it needs a second sign;
  - "will it arrive by Saturday?" is usually a simple delivery question, but
    stress on top of anything else tips it over.
(An earlier version had weights adding up to 1. Then a long, calm message with
three problems in it could never reach the limit, so complexity alone could
never send a message to a person. That broke the main idea, so it was changed.)

The weights are a judgement call, not learned. The limit was checked against
data/pebble_pine/test_questions.jsonl with scripts/eval_shop.py.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

from .emergency import Emergency
from .policies import POLICY_FLOOR, Found
from .tone import FEELING, Tone

COMPLEXITY_LIMIT = float(os.environ.get("COMPLEXITY_LIMIT", "0.70"))
GOOD_MATCH = 0.70  # a policy match this strong or better adds nothing to the score

WEIGHTS = {"frustration": 0.40, "complexity": 0.40, "feeling": 0.30, "stress": 0.30, "policy_fit": 0.20}

ASKS_FOR_PERSON = re.compile(
    r"\b((talk|speak|chat) (to|with) (a |an |some |your )?(real |actual |live )?"
    r"(person|human|agent|manager|supervisor|someone)|(real|actual|live) (person|human)|"
    r"not a (bot|robot)|manager|supervisor)\b", re.I)

STRESS_CUES = [
    # "asap" and "right now" are left out: app/tone.py already counts them as demands.
    ("time pressure", r"\b(urgent(ly)?|as soon as possible|in time|deadline|last minute|"
                      r"running out of time|(by|before) (today|tonight|tomorrow|monday|tuesday|wednesday|"
                      r"thursday|friday|saturday|sunday|the weekend|next week))\b"),
    ("worry", r"\b(worried|stressed|anxious|panick?(ing|ed)?|desperate|scared|nervous)\b"),
    ("pleading", r"\b(please please|please help|help me|i beg)\b"),
    ("an important event", r"\b(wedding|birthday|anniversary|funeral|surgery|exam|interview|festival|diwali)\b"),
    ("money worries", r"\b(rent|bills|can'?t afford|need (that|the|my) money)\b"),
]
_STRESS = [(name, re.compile(p, re.I)) for name, p in STRESS_CUES]

REASONING = re.compile(r"\b(why|how come|explain|difference|compare)\b", re.I)
SEVERAL_ISSUES = re.compile(r"\b(also|another|as well|on top of that|plus|and then|secondly)\b", re.I)


@dataclass
class Part:
    """One part of the complexity score."""
    key: str       # feeling | frustration | stress | complexity | policy_fit
    name: str      # plain name for the UI
    value: float   # 0..1
    weight: float
    why: str       # plain explanation of the value

    @property
    def points(self) -> float:
        return self.value * self.weight


@dataclass
class Rule:
    """One hard rule and whether it fired."""
    label: str
    triggered: bool
    result: str


@dataclass
class Decision:
    to: str               # "local_ai" or "person"
    by: str               # "rule" (a hard rule fired) or "score"
    score: float          # complexity score, 0..1 (worked out even when a rule fired)
    limit: float
    parts: list[Part]
    rules: list[Rule]
    reasons: list[str]    # plain sentences: why it went where it went


def stress_cues(message: str) -> list[str]:
    return [name for name, rx in _STRESS if rx.search(message)]


def complexity_part(message: str) -> Part:
    found, value = [], 0.0
    questions = len(re.findall(r"\?+", message))
    words = len(message.split())
    if questions >= 2:
        value += 0.35
        found.append(f"asks {questions} questions")
    if words > 80:
        value += 0.4
        found.append(f"long message ({words} words)")
    elif words > 40:
        value += 0.2
        found.append(f"fairly long message ({words} words)")
    if m := REASONING.search(message):
        value += 0.25
        found.append(f'asks "{m.group(0).lower()}"')
    if m := SEVERAL_ISSUES.search(message):
        value += 0.25
        found.append(f'raises more than one problem ("{m.group(0).lower()}")')
    return Part("complexity", "Complexity", min(1.0, value), WEIGHTS["complexity"],
                ", ".join(found).capitalize() if found else f"One short question ({words} words)")


def score_parts(message: str, tone: Tone, coverage: float) -> list[Part]:
    feeling = min(1.0, tone.score / 0.5)
    stress = stress_cues(message)
    fit = max(0.0, min(1.0, (GOOD_MATCH - coverage) / (GOOD_MATCH - POLICY_FLOOR)))
    return [
        Part("feeling", "Upset feeling", feeling, WEIGHTS["feeling"],
             f"Emotion model: {tone.score:.0%} {FEELING[tone.emotion]} (full marks at 50%)"),
        Part("frustration", "Frustration signs", min(1.0, len(tone.cues) / 2), WEIGHTS["frustration"],
             ("Found: " + ", ".join(tone.cues)) if tone.cues else "None found"),
        Part("stress", "Stress and urgency", min(1.0, len(stress) / 2), WEIGHTS["stress"],
             ("Found: " + ", ".join(stress)) if stress else "None found"),
        complexity_part(message),
        Part("policy_fit", "Weak policy match", fit, WEIGHTS["policy_fit"],
             f"Best policy match is {coverage:.0%} alike (no points at {GOOD_MATCH:.0%} or more)"),
    ]


def decide(message: str, tone: Tone, emergencies: list[Emergency], found: Found,
           limit: float = COMPLEXITY_LIMIT, floor: float = POLICY_FLOOR) -> Decision:
    top = found.matches[0].section if found.matches else None
    covered = found.coverage >= floor
    person_only = covered and top is not None and top.person_only
    asks = ASKS_FOR_PERSON.search(message)

    rules = [
        Rule("Is it an emergency?", bool(emergencies),
             "Yes: " + "; ".join(f'{e.meaning} ("{e.phrase}")' for e in emergencies) if emergencies else "No"),
        Rule("Is the topic one only a person handles?", person_only,
             f"Yes: {top.title.lower()}" if person_only else "No"),
        Rule("Does the customer ask for a person?", bool(asks),
             f'Yes: "{asks.group(0)}"' if asks else "No"),
        Rule("Do our policies cover it?", not covered,
             f"{'Yes' if covered else 'No'}: best match is {found.coverage:.0%} alike "
             f"(needs {floor:.0%} or more)"),
    ]
    parts = score_parts(message, tone, found.coverage)
    score = round(min(1.0, sum(p.points for p in parts)), 4)

    fired = [r for r in rules if r.triggered]
    if fired:
        reasons = [f"{r.label.rstrip('?')}: {r.result}" for r in fired]
        return Decision("person", "rule", score, limit, parts, rules, reasons)
    if score >= limit:
        top_parts = sorted((p for p in parts if p.points > 0), key=lambda p: -p.points)[:3]
        reasons = [f"Complexity score {score:.2f} is at or above the limit of {limit:.2f}. "
                   "Biggest parts: " + ", ".join(p.name.lower() for p in top_parts)]
        return Decision("person", "score", score, limit, parts, rules, reasons)
    return Decision("local_ai", "score", score, limit, parts, rules,
                    [f"Complexity score {score:.2f} is below the limit of {limit:.2f}"])
