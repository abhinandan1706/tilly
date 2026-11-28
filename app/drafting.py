"""Draft a reply grounded in the retrieved help docs.

Two modes:
  - template (default, no key needed): the reply is the help doc's first
    verbatim agent-guidance response. Grounded by construction; 0 LLM tokens.
  - llm: when GEMINI_API_KEY is set and `litellm` is installed, the ticket and
    the retrieved docs go to Gemini via LiteLLM. Cheap vs strong model is
    picked by `pick_model()`, adapted from the old semantic-cache-router scaffold's
    `route()`. Any LLM failure falls back to the template draft and is reported.

{{Placeholders}} from Bitext (e.g. {{Order Number}}) are kept and listed so
the human reviewer can fill them before sending.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

# Gemini 3.1 Flash Lite for both, the user's choice (28 Nov 2026); set STRONG_MODEL to a
# bigger Gemini model if the Advanced tier should differ.
CHEAP_MODEL = os.environ.get("CHEAP_MODEL", "gemini/gemini-3.1-flash-lite")
STRONG_MODEL = os.environ.get("STRONG_MODEL", "gemini/gemini-3.1-flash-lite")
_PLACEHOLDER = re.compile(r"\{\{[^}]+\}\}")
_REASONING = ("why", "how come", "explain", "calculate", "compare", "difference")


@dataclass
class Draft:
    text: str
    model: str            # template | <litellm model id>
    mode: str             # template | llm | template_fallback
    cited: list[str]      # intents of the help docs the reply relies on
    grounded: bool
    llm_tokens: int = 0
    error: str | None = None
    placeholders: list[str] = field(default_factory=list)


def pick_model(ticket: str, upset: bool = False, sensitive: bool = False) -> str:
    """Rule-based router: cheap for short, calm, simple tickets; strong otherwise.

    The scaffold's `fresh` rule (never cache personal/date-sensitive questions)
    is dropped here: /draft does not cache yet, and nearly every support
    ticket says "my order" / "my account", so it would fire on everything.
    """
    return explain_route(ticket, upset, sensitive)[0]


def explain_route(ticket: str, upset: bool = False, sensitive: bool = False) -> tuple[str, str]:
    """The router decision plus a plain-language reason for the UI.

    Strong model when the customer is upset or the request is sensitive (a
    careless reply costs the most there), when the message is long, or when it
    asks for reasoning. Otherwise the cheap model.
    """
    q = ticket.lower()
    words = len(ticket.split())
    cue = next((w for w in _REASONING if re.search(rf"\b{w}\b", q)), None)
    if upset:
        return "strong", "The customer sounds upset, so the Advanced model writes the reply."
    if sensitive:
        return "strong", "The request involves money or the customer's account, so the Advanced model writes the reply."
    if words > 60:
        return "strong", f"The message is long ({words} words), so it needs the Advanced model."
    if cue:
        return "strong", f'The message asks "{cue}", which needs reasoning, so it goes to the Advanced model.'
    return "cheap", f"The message is short ({words} words), calm and simple, so the Fast model is enough and costs less."


def llm_available() -> bool:
    """A Gemini key is enough: without litellm, app/cloud_llm.py sends the request itself."""
    return bool(os.environ.get("GEMINI_API_KEY"))


def _completion():
    try:
        from litellm import completion
    except ImportError:
        from .cloud_llm import openai_style_completion as completion
    return completion


def placeholders_in(text: str) -> list[str]:
    return sorted(set(_PLACEHOLDER.findall(text)))


_STOP = frozenset("""a an the i me my you your we our to of for in on at and or is are am be
was were it this that with have has do does did can could would will please hi hello
how what when where why there here not no so just get""".split())


def _content_words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", text.lower()) if w not in _STOP and len(w) > 2}


def best_guidance(ticket: str, doc: dict) -> str:
    """Pick the doc's guidance response sharing the most content words with the ticket.

    The 3 responses per doc are different Bitext paraphrases (e.g. one about a
    "PIN", one about a "password"); overlap picks the one that fits. Ties -> first.
    """
    words = _content_words(ticket)
    options = doc["agent_guidance"]
    return max(options, key=lambda g: len(words & _content_words(g)))


def template_draft(hits, ticket: str = "") -> Draft:
    top = hits[0]
    text = best_guidance(ticket, top.doc)
    return Draft(text=text, model="template", mode="template", cited=[top.intent],
                 grounded=True, placeholders=placeholders_in(text))


SYSTEM_PROMPT = """You draft customer-support replies for a human agent to review.
Rules:
- Use ONLY the help docs provided. Do not invent policies, prices, dates or links.
- Cite each help doc you rely on inline as [doc:<intent>].
- Keep {{placeholders}} such as {{Order Number}} exactly as written; the agent fills them.
- If the docs do not answer the ticket, reply exactly: NO_ANSWER
- Be brief, warm and concrete. No sign-off name."""


def build_prompt(ticket: str, brand: str | None, hits) -> str:
    parts = [f"Brand: {brand or 'unknown'}", f"Customer ticket:\n{ticket}", "Help docs:"]
    for h in hits:
        guidance = "\n---\n".join(h.doc["agent_guidance"])
        parts.append(f"[doc:{h.intent}] (category {h.doc['category']}, match {h.score:.2f})\n{guidance}")
    return "\n\n".join(parts)


def llm_draft(ticket: str, brand: str | None, hits, tier: str, completion=None) -> Draft:
    """Draft with an LLM. `completion` is injectable for tests (defaults to litellm)."""
    if completion is None:
        completion = _completion()
    model = CHEAP_MODEL if tier == "cheap" else STRONG_MODEL
    resp = completion(model=model, messages=[
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_prompt(ticket, brand, hits)},
    ], temperature=0.2)
    text = resp.choices[0].message.content.strip()
    usage = getattr(resp, "usage", None)
    tokens = int(getattr(usage, "total_tokens", 0) or 0)
    used = [h.intent for h in hits]
    cited = [i for i in used if f"[doc:{i}]" in text]
    grounded = bool(cited) and text != "NO_ANSWER"
    return Draft(text=text, model=model, mode="llm", cited=cited, grounded=grounded,
                 llm_tokens=tokens, placeholders=placeholders_in(text))


BRAND_SYSTEM_PROMPT = """You draft replies for {brand}'s customer-support agents to review.
You get the new ticket and similar past tickets with the replies {brand}'s agents actually sent.
Rules:
- Follow what the past replies did: same policy, same next step, same links. Do not invent anything.
- Cite each past case you rely on inline as [case:<id>].
- Keep placeholders such as {{{{Link}}}} and {{{{Customer Name}}}} exactly as written.
- Never ask the customer to post order numbers or personal details publicly.
- If none of the past replies fit the ticket, reply exactly: NO_ANSWER
- Under 280 characters, warm, no sign-off."""


def build_brand_prompt(ticket: str, cases) -> str:
    parts = [f"New ticket:\n{ticket}", "Similar past cases:"]
    for c in cases:
        parts.append(f"[case:{c.id}] (similarity {c.similarity:.2f})\nCustomer: {c.ticket}\nAgent: {c.reply}")
    return "\n\n".join(parts)


def make_brand_draft(ticket: str, brand: str, brand_draft, completion=None, n_cases: int = 5,
                     tier: str | None = None) -> Draft:
    """Brand mode: reuse the consensus past reply, or have the LLM adapt past replies."""
    chosen = str(brand_draft.chosen_case_id)
    template = Draft(text=brand_draft.text, model="past_reply", mode="brand_template",
                     cited=[chosen], grounded=True, placeholders=placeholders_in(brand_draft.text))
    if completion is None and not llm_available():
        return template
    cases = brand_draft.cases[:n_cases]
    try:
        if completion is None:
            completion = _completion()
        model = CHEAP_MODEL if (tier or pick_model(ticket)) == "cheap" else STRONG_MODEL
        resp = completion(model=model, messages=[
            {"role": "system", "content": BRAND_SYSTEM_PROMPT.format(brand=brand)},
            {"role": "user", "content": build_brand_prompt(ticket, cases)},
        ], temperature=0.2)
        text = resp.choices[0].message.content.strip()
        usage = getattr(resp, "usage", None)
        cited = [str(c.id) for c in cases if f"[case:{c.id}]" in text]
        return Draft(text=text, model=model, mode="brand_llm", cited=cited,
                     grounded=bool(cited) and text != "NO_ANSWER",
                     llm_tokens=int(getattr(usage, "total_tokens", 0) or 0),
                     placeholders=placeholders_in(text))
    except Exception as exc:  # never fail the request on an LLM problem
        template.mode = "brand_template_fallback"
        template.error = f"{type(exc).__name__}: {exc}"[:300]
        return template


def make_draft(ticket: str, brand: str | None, hits, completion=None, tier: str | None = None) -> Draft:
    """LLM draft when configured (or a completion fn is injected), else template."""
    if completion is None and not llm_available():
        return template_draft(hits, ticket)
    # Give the LLM the top doc plus any runner-up that is a plausible match.
    context = [hits[0]] + [h for h in hits[1:] if h.score >= 0.15]
    try:
        return llm_draft(ticket, brand, context, tier or pick_model(ticket), completion)
    except Exception as exc:  # network, quota, bad key: never fail the request
        fallback = template_draft(hits, ticket)
        fallback.mode = "template_fallback"
        fallback.error = f"{type(exc).__name__}: {exc}"[:300]
        return fallback
