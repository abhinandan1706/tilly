"""POST /shop/draft: the admin's test chat for the made-up store Pebble & Pine.

It runs a message through exactly what a customer's message goes through (app/handling.py):
  1. Find policies   app/policies.py     the 3 best policy sections, and how well they cover it
  2. Safety checks   app/emergency.py    emergency? plus the router's other hard rules
  3. Score           app/router.py       complexity score from feeling, frustration, stress,
                                         complexity and policy fit
  4. Decide          app/router.py       AI or person
  5. Reply           app/policy_reply.py the AI (local or cloud, app/ai.py) writes from the policy
                                         sections, then a fact check; for a person, the AI suggests
                                         a reply for the agent
  6. Delivery        app/handling.py     instant (the customer gets the AI's reply straight away)
                                         or agent (the customer sees "An agent is replying...")
and returns every step, so the test page can show why. Test messages are logged with
channel "test": they never reach the manager dashboard or the agent inbox.

Everything here runs before answering, so a test that involves the AI takes as long as
the AI does (about 13 s on this laptop). The customer chat (app/chat.py) answers
messages that go to an agent straight away and lets the AI write its suggestion after.

The route is called "local_ai" for history; the AI behind it can be local or cloud.

Also: GET /shop/status (is an AI connected?) and GET /shop/policies.
"""
from __future__ import annotations

import time
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from .cloud_llm import pretty_model
from .handling import (AGENT_WAIT_TEXT, INSTANT_LIMIT, assess, clean, delivery_for, for_customer, log_message,
                       suggestion_for_agent, write_ai_reply)
from .policies import POLICY_FLOOR, STORE_NAME
from .policy_reply import placeholders_in

router = APIRouter(prefix="/shop", tags=["Pebble & Pine (policy assistant)"])


class Turn(BaseModel):
    who: Literal["customer", "us"]
    text: str = Field(..., max_length=5000)


class ShopRequest(BaseModel):
    ticket: str = Field(..., min_length=1, max_length=5000)
    history: list[Turn] = Field(default_factory=list, max_length=40)   # the test chat's earlier messages, oldest first


class PolicyOut(BaseModel):
    id: str
    topic: str
    title: str
    text: str
    person_only: bool
    meaning: float          # 0..1, how alike in meaning
    words: float            # 0..1, shared exact words


class RuleOut(BaseModel):
    label: str
    triggered: bool         # True = this rule sends the message to a person
    result: str


class PartOut(BaseModel):
    key: str
    name: str
    value: float            # 0..1
    weight: float
    points: float           # value x weight, added up into the score
    why: str


class FactCheckOut(BaseModel):
    passed: bool
    problems: list[str]
    cited: list[str]


class LocalAIOut(BaseModel):
    connected: bool
    model: str
    where: str              # local | cloud
    used: bool              # did the AI write the suggested reply?
    note: str
    tokens: int
    seconds: float
    error: Optional[str]


class ShopResponse(BaseModel):
    id: int
    to: str                 # local_ai | person
    decided_by: str         # rule | score | fact_check
    urgent: bool            # an emergency: a person should look first
    delivery: str           # instant (AI reply sent straight away) | agent (an agent replies)
    customer_sees: str      # what the customer chat would show
    instant_limit: float
    reasons: list[str]
    rules: list[RuleOut]
    score: float
    limit: float
    parts: list[PartOut]
    coverage: float         # best meaning match over all policy sections
    policy_floor: float
    policies: list[PolicyOut]
    draft: Optional[str]
    draft_source: Optional[str]   # local_ai | policy_excerpt
    draft_note: str
    placeholders: list[str]
    fact_check: Optional[FactCheckOut]
    ai_text: Optional[str]        # the AI's reply when it failed the fact check
    local_ai: LocalAIOut
    latency_ms: float


@router.get("/status")
def status(request: Request):
    ai = request.app.state.ai
    s = ai.status()
    return {"store": STORE_NAME, "local_ai_connected": s.connected, "model": pretty_model(s.model), "where": s.where,
            "note": s.note, "instant_limit": INSTANT_LIMIT,
            "ais": [{"model": pretty_model(x.model), "where": x.where, "connected": x.connected, "note": x.note}
                    for x in ai.all_statuses()]}


@router.get("/policies")
def policies(request: Request):
    return [{"id": s.id, "topic": s.topic, "title": s.title, "text": s.text, "person_only": s.person_only}
            for s in request.app.state.policies.sections]


@router.post("/draft", response_model=ShopResponse)
def shop_draft(req: ShopRequest, request: Request) -> ShopResponse:
    started = time.perf_counter()
    state = request.app.state
    message = clean(req.ticket)
    if not message:
        raise HTTPException(422, "ticket is empty")

    a = assess(message, state, [(t.who, clean(t.text)) for t in req.history])
    d = a.decision
    to, decided_by, reasons = d.to, d.by, list(d.reasons)
    llm = state.ai
    if to == "local_ai":
        written, more = write_ai_reply(a, llm)
        if more:
            to, decided_by = "person", "fact_check"
        reasons += more
    else:
        written = suggestion_for_agent(a, llm, state.policies)
    delivery, more = delivery_for(a, written, to)
    reasons += more
    draft_id = log_message(state.store, a, written, delivery, reasons, "test", started)

    status_now = llm.status()
    used_ai = written.source == "local_ai"
    return ShopResponse(
        id=draft_id, to=to, decided_by=decided_by, urgent=bool(a.emergencies), delivery=delivery,
        customer_sees=for_customer(written.text) if delivery == "instant" else AGENT_WAIT_TEXT,
        instant_limit=INSTANT_LIMIT, reasons=reasons,
        rules=[RuleOut(**vars(r)) for r in d.rules],
        score=d.score, limit=d.limit,
        parts=[PartOut(key=p.key, name=p.name, value=round(p.value, 4), weight=p.weight,
                       points=round(p.points, 4), why=p.why) for p in d.parts],
        coverage=round(a.found.coverage, 4), policy_floor=POLICY_FLOOR,
        policies=[PolicyOut(id=m.section.id, topic=m.section.topic, title=m.section.title,
                            text=m.section.text, person_only=m.section.person_only,
                            meaning=round(max(m.meaning, 0.0), 4), words=round(m.words, 4))
                  for m in a.found.matches],
        draft=written.text, draft_source=written.source, draft_note=written.note,
        placeholders=placeholders_in(written.text or ""),
        fact_check=FactCheckOut(**vars(written.fact_check)) if written.fact_check else None,
        ai_text=written.ai_text,
        local_ai=LocalAIOut(connected=status_now.connected, model=pretty_model(written.model or status_now.model),
                            where=written.where or status_now.where, used=used_ai,
                            note=status_now.note, tokens=written.tokens,
                            seconds=round(written.seconds, 2), error=written.error),
        latency_ms=round((time.perf_counter() - started) * 1000, 2),
    )
