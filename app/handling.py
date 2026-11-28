"""How one store message is handled, shared by the admin's test chat and the customer chat.

  1. assess()         find policies, safety checks, complexity score, decide: AI or person
                      (app/policies.py, app/emergency.py, app/tone.py, app/router.py)
  2. the reply        the AI writes one from the policy sections (write_reply), or, for a
                      message that goes to a person, writes a SUGGESTION for the agent
                      (suggestion_for_agent)
  3. delivery_for()   "instant": the AI's reply goes straight to the customer, or
                      "agent": the customer sees AGENT_WAIT_TEXT and an agent replies
  4. log_message()    one row in the SQLite log (app/store.py)

A reply goes out instantly only when ALL of these hold:
  - the router sent the message to the AI (no emergency, not a person-only topic, the
    customer didn't ask for a person, our policies cover it, score under COMPLEXITY_LIMIT, 0.70);
  - the complexity score is under INSTANT_LIMIT (default 0.20), lower than the router's
    limit: between the two, the AI still drafts, but an agent checks it first;
  - the AI's reply passed the fact check;
  - the reply needs no detail only an agent has (an order number, say).
Why 0.20: on the 50 questions with real AI replies (reports/shop_ai_eval_local.json, read
by Claude), 38 of the 48 that passed the fact check scored under 0.20 and 33 of those were
right. The 3 replies that state facts about the customer's order the AI can't know, and 2
of the 5 wrong ones ("my train is delayed", the shouted month-old refund), scored 0.20 or
more. The other 3 wrong ones scored 0.10 or less: no threshold catches those. Picked on the
same 50 questions it is judged on, so expect it to do a little worse on new ones.
"""
from __future__ import annotations

import html
import os
import time
from dataclasses import dataclass, field

from .emergency import Emergency, find_emergencies
from .policies import POLICY_FLOOR, STORE_NAME, Found, Section
from .policy_reply import Written, placeholders_in, write_reply
from .router import Decision, decide
from .tone import Tone, get_tone

INSTANT_LIMIT = float(os.environ.get("INSTANT_LIMIT", "0.20"))
AGENT_WAIT_TEXT = "An agent is replying to your query, please wait 2-5 minutes."
SECTIONS_FOR_AI = 3
CUSTOMER_FILLS = {"{{Customer Name}}"}   # blanks the chat can fill itself; any other needs an agent
# For an emergency, the agent's starting point is the store's policy for that kind of
# emergency, not whatever the search ranked first ("kettle sparked" ranks Product
# recalls above Product safety). Crisis has no policy: the person writes from scratch.
EMERGENCY_SECTION = {"safety": "warranty#safety", "security": "account#security", "legal": "help#complaint"}

# Reasons are plain sentences; app/dashboard.py sorts them into kinds by how they start.
ABOVE_INSTANT = "Above the instant-reply limit"
NEEDS_DETAILS = "The reply needs details only an agent has"
NO_AI_REPLY = "The AI could not write a reply"
LIVE_REASON = "An agent has taken over this chat, so the agent answers it directly"


@dataclass
class Assessed:
    message: str
    found: Found
    emergencies: list[Emergency]
    tone: Tone
    decision: Decision
    history: list = field(default_factory=list)   # the chat's earlier messages: [(who, text)], oldest first

    @property
    def sections(self) -> list[Section]:
        return [m.section for m in self.found.matches]

    @property
    def covered(self) -> bool:
        return self.found.coverage >= POLICY_FLOOR


def clean(text: str) -> str:
    return html.unescape(text).strip()


def assess(message: str, state, history: list | None = None) -> Assessed:
    """Steps 1 to 4: no AI involved, takes well under a second.

    Everything here reads the new message alone. Searching it together with the previous message
    was tried and dropped: the previous topic drowned out the new one ("Do you take UPI?" after a
    refund question found the refund policies, and off-topic messages looked covered). The earlier
    messages go to the AI in its prompt instead (history)."""
    found = state.policies.search(message, k=SECTIONS_FOR_AI)
    emergencies = find_emergencies(message)
    tone = get_tone(getattr(state, "tone_model", None), message)
    return Assessed(message, found, emergencies, tone, decide(message, tone, emergencies, found), list(history or []))


def write_ai_reply(a: Assessed, llm) -> tuple[Written, list[str]]:
    """The router chose the AI: it writes the reply. A failed fact check is a reason for an agent."""
    written = write_reply(a.message, a.sections, llm, a.history)
    reasons = []
    if written.fact_check is not None and not written.fact_check.passed:
        reasons.append("The AI's reply failed the fact check: " + " ".join(written.fact_check.problems))
    return written, reasons


def suggestion_for_agent(a: Assessed, llm, policies) -> Written:
    """The router chose a person: the AI still suggests a reply for the agent to start from.

    Not for a crisis (a person writes that from scratch) or a message our policies don't
    cover (the AI would have nothing true to say). Emergencies start from the store's policy
    for that kind of emergency."""
    kind = a.emergencies[0].kind if a.emergencies else None
    if kind == "crisis":
        return Written(None, None, "Urgent. A person writes this reply; the AI was not asked.", [])
    if kind:
        first = policies.by_id.get(EMERGENCY_SECTION.get(kind, ""))
        sections = ([first] if first else []) + [s for s in a.sections if not first or s.id != first.id]
        sections = sections[:SECTIONS_FOR_AI]
    elif a.covered:
        sections = a.sections
    else:
        return Written(None, None, "None of our policies fit this message well enough to suggest a reply.", [])
    w = write_reply(a.message, sections, llm, a.history)
    w.note = ("Urgent. " if kind else "") + "Suggested reply for the agent. " + w.note
    return w


def delivery_for(a: Assessed, written: Written, to: str) -> tuple[str, list[str]]:
    """'instant' or 'agent', plus any reason to add for going to an agent."""
    if to != "local_ai":
        return "agent", []
    if written.source != "local_ai":
        if written.fact_check is None:   # the AI wasn't connected or failed; a failed fact check has its reason already
            return "agent", [f"{NO_AI_REPLY}, so an agent answers. {written.error or written.note}".strip()]
        return "agent", []
    if a.decision.score >= INSTANT_LIMIT:
        return "agent", [f"{ABOVE_INSTANT}: complexity score {a.decision.score:.2f} is {INSTANT_LIMIT:.2f} or more, "
                         "so an agent checks the AI's reply first"]
    blanks = [p for p in placeholders_in(written.text or "") if p not in CUSTOMER_FILLS]
    if blanks:
        return "agent", [f"{NEEDS_DETAILS}: " + ", ".join(blanks)]
    return "instant", []


def for_customer(text: str) -> str:
    """The AI's reply as the customer sees it: the name blank filled in."""
    return text.replace("{{Customer Name}}", "there")


def status_for(delivery: str, written: Written) -> str:
    """delivery: instant | agent | live (an agent has taken over the chat)."""
    if delivery == "instant":
        return "auto_sent"
    # An AI draft that passed the fact check: the agent can approve it with one click.
    return "pending_review" if written.source == "local_ai" else "escalated"


def log_message(store, a: Assessed, written: Written, delivery: str, reasons: list[str], channel: str,
                started: float, conversation: str | None = None) -> int:
    instant = delivery == "instant"
    return store.add(
        ticket=a.message, brand=STORE_NAME, intent=a.sections[0].id if a.sections else None,
        confidence=a.found.coverage, status=status_for(delivery, written), escalated=int(not instant),
        reasons=reasons, draft=written.text,
        model=written.model if written.source == "local_ai" else (written.source or None), mode=written.source,
        citations=written.cited, latency_ms=(time.perf_counter() - started) * 1000, llm_tokens=written.tokens,
        channel=channel, conversation=conversation, delivery=delivery, ai_text=written.ai_text,
        final_reply=for_customer(written.text) if instant else None,
    )
