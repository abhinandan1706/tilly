"""Writing the suggested reply from policy sections, and checking it.

  1. build_prompt(): the instructions plus the policy sections the AI gets, and the
     earlier messages of the same chat, so a follow-up reads as the next message in
     one conversation (no new "Hi" every time; "it" and "that" make sense).
     This is the "put the right text in front of the model" half of RAG.
  2. excerpt_reply(): a reply built straight from the best policy section, with
     no AI involved. Used when no AI is connected or it fails, and as a
     starting point for a person.
  3. fact_check(): checks an AI reply before anyone sees it:
       - it is not the "I can't answer this" signal (NO_ANSWER);
       - it names at least one policy section it used, and only sections it was given;
       - every number in it (prices, days, hours, percentages) appears in those
         sections or in the customer's own message;
       - every link or email address in it appears in those sections.
     What it can't catch: a wrong claim with no number in it ("returns are
     free" when they aren't), or numbers written as words ("thirty days").
  4. write_reply(): runs the above for one message.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .local_llm import WHERE_TEXT
from .policies import STORE_NAME, Section

MAX_WORDS = 120
HISTORY_TURNS = 8           # earlier messages of the chat given to the AI (oldest dropped first)
HISTORY_CHARS = 600         # each one cut to this length

SYSTEM_PROMPT = f"""You write draft replies for {STORE_NAME} customer support. A person reads every draft before it is sent.

Rules:
1. Use ONLY the policy sections you are given. Never make up prices, time limits, dates, links, phone numbers or promises.
2. After each sentence that uses a policy, add that section's tag, for example [policy:returns#window].
3. If the sections do not answer the customer's question, reply with exactly: NO_ANSWER
4. Do not invent order details. Write {{{{Order Number}}}} wherever an order number is needed.
5. Be warm, clear and short: under {MAX_WORDS} words. Follow the greeting instruction that comes with the message."""

# The greeting depends on where the chat is (user's feedback, 28 Nov 2026: "Hi there" in every reply).
FIRST_REPLY = f'This is the first reply in this chat: start with "Hi {{{{Customer Name}}}}," and end with "{STORE_NAME} Support".'
FOLLOW_UP = ("This chat is already going: do not greet the customer again and do not sign off. Answer the new message "
             "directly, as the next message in the same chat, without repeating what was already said. Use the earlier "
             "messages to understand what the customer means, but take every fact only from the policy sections.")
History = list[tuple[str, str]]   # (who, text), oldest first; who is "customer" or "us"

_TAG = re.compile(r"\[policy:([\w#-]+)\]")
_PLACEHOLDER = re.compile(r"\{\{[^}]+\}\}")
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_LINK = re.compile(r"https?://\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.]+")


def trim_history(history: History | None) -> History:
    return [(who, text[:HISTORY_CHARS]) for who, text in (history or []) if text][-HISTORY_TURNS:]


def build_prompt(message: str, sections: list[Section], history: History | None = None) -> str:
    history = trim_history(history)
    parts = []
    if history:
        lines = [("Customer: " if who == "customer" else f"{STORE_NAME}: ") + text for who, text in history]
        parts += ["Earlier in this chat, oldest first:\n" + "\n".join(lines), f"The customer's new message:\n{message}", FOLLOW_UP]
    else:
        parts += [f"Customer message:\n{message}", FIRST_REPLY]
    parts.append("Policy sections:")
    for s in sections:
        parts.append(f"[policy:{s.id}] {s.title}\n{s.text}")
    return "\n\n".join(parts)


def excerpt_reply(section: Section, first: bool = True) -> str:
    if not first:   # mid-chat: no second greeting or sign-off
        return f"Here is what our policy says about {section.title.lower()}:\n\n{section.text}"
    return (f"Hi {{{{Customer Name}}}},\n\n"
            f"Thanks for getting in touch. Here is what our policy says about {section.title.lower()}:\n\n"
            f"{section.text}\n\n"
            f"If anything is unclear, just reply to this message and we will help.\n\n"
            f"{STORE_NAME} Support")


def remove_tags(text: str) -> str:
    """The customer shouldn't see [policy:...] tags; the reviewer sees the sources separately."""
    text = _TAG.sub("", text)
    text = re.sub(r"[ \t]+([.,;:!?])", r"\1", text)
    return re.sub(r"[ \t]{2,}", " ", text).strip()


def placeholders_in(text: str) -> list[str]:
    return sorted(set(_PLACEHOLDER.findall(text)))


@dataclass
class FactCheck:
    passed: bool
    problems: list[str] = field(default_factory=list)
    cited: list[str] = field(default_factory=list)   # section ids the reply named


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in _NUMBER.findall(text)}


def fact_check(reply: str, sections: list[Section], message: str, history: History | None = None) -> FactCheck:
    """history: the earlier messages; numbers the customer gave or we already told them count as known."""
    if reply.strip().upper().startswith("NO_ANSWER"):
        return FactCheck(False, ["The AI said the policies don't answer this question."])

    given = {s.id for s in sections}
    tags = list(dict.fromkeys(_TAG.findall(reply)))  # in order, no repeats
    problems = []
    if not tags:
        problems.append("It doesn't say which policy section it used.")
    problems += [f"It names a policy section it was not given: {t}." for t in tags if t not in given]

    body = _PLACEHOLDER.sub(" ", _TAG.sub(" ", reply))
    source = " ".join(s.text for s in sections)
    allowed = _numbers(source) | _numbers(message) | _numbers(" ".join(t for _, t in history or []))
    problems += [f'It mentions "{n}", which is not in the policy sections.'
                 for n in sorted(_numbers(body) - allowed)]
    problems += [f'It mentions "{link}", which is not in the policy sections.'
                 for link in _LINK.findall(body) if link.rstrip(".,)") not in source]
    if len(remove_tags(reply).split()) > MAX_WORDS * 1.5:
        problems.append(f"It is too long (asked for under {MAX_WORDS} words).")
    return FactCheck(not problems, problems, [t for t in tags if t in given])


@dataclass
class Written:
    text: str | None          # the reply to show (tags removed), None = no suggestion
    source: str | None        # "local_ai" (written by an AI, local or cloud) | "policy_excerpt" | None
    note: str                 # plain explanation for the UI
    cited: list[str]          # section ids the reply is based on
    fact_check: FactCheck | None = None
    ai_text: str | None = None    # the AI's reply when it failed the fact check
    tokens: int = 0
    seconds: float = 0.0
    error: str | None = None
    model: str | None = None      # which AI wrote it
    where: str | None = None      # "local" | "cloud"


def write_reply(message: str, sections: list[Section], llm, history: History | None = None) -> Written:
    """Ask the AI (local or cloud, see app/ai.py) for a reply from these sections; fall back to the policy text itself.
    history: the chat's earlier messages, so the reply continues the conversation."""
    history = trim_history(history)
    top = sections[0]
    fallback = Written(excerpt_reply(top, first=not history), "policy_excerpt", "", [top.id])

    status = llm.status()
    if not status.connected:
        fallback.note = status.note + " So the reply below is the policy text itself, not written by AI."
        return fallback
    try:
        reply = llm.chat(SYSTEM_PROMPT, build_prompt(message, sections, history))
    except Exception as exc:  # timeout, no internet, Ollama stopped, bad answer: never fail the request
        fallback.error = f"{type(exc).__name__}: {exc}"[:300]
        fallback.note = "The AI failed, so the reply below is the policy text itself."
        return fallback

    check = fact_check(reply.text, sections, message, history)
    if not check.passed:
        fallback.fact_check, fallback.ai_text = check, reply.text
        fallback.tokens, fallback.seconds = reply.tokens, reply.seconds
        fallback.model, fallback.where, fallback.error = reply.model, reply.where, reply.problems
        fallback.note = ("The AI's reply failed the fact check, so it is not suggested. "
                         "The policy text is shown instead.")
        return fallback
    return Written(remove_tags(reply.text), "local_ai",
                   f"Written by {reply.model} {WHERE_TEXT.get(reply.where, '')} in {reply.seconds:.1f} s, "
                   "using only the policy sections shown.",
                   check.cited, check, tokens=reply.tokens, seconds=reply.seconds,
                   error=reply.problems, model=reply.model, where=reply.where)
