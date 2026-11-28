"""The customer chat and the agent inbox.

Customer chat (page: GET /chat):
  POST /chat/send            {conversation, text}
     A simple, routine question (see app/handling.py): the AI writes the reply while the
     customer sees "typing", and it goes straight to them if it passes the fact check.
     Anything else: the customer sees AGENT_WAIT_TEXT at once, the message goes to the
     agent inbox, and the AI writes a suggested reply for the agent in the background.
  GET  /chat/{conversation}  the chat so far, with agents' replies as they arrive
                             (the page asks every few seconds while it waits)

Agent inbox (page: GET /agent):
  GET  /agent/queue          customer messages waiting for an agent: why each came to
                             them, the suggested reply, the rest of that customer's chat
  POST /agent/{id}/send      {text} the agent's reply: the suggestion as it is (approve)
                             or changed (edit). It appears in the customer's chat.

Live chat (an agent takes over a customer's chat, for when one reply is not enough):
  POST /agent/chats/{conversation}/take-over   the customer sees "A support agent has joined
                             the chat"; from now on their messages skip the AI and go to the agent
  POST /agent/chats/{conversation}/send        {text} the agent writes to the customer; it also
                             answers every message still waiting in that chat
  POST /agent/chats/{conversation}/hand-back   the agent leaves; the AI answers new messages again

Only messages from the customer chat (channel "customer") appear here and on the
manager dashboard; the admin's test chat (channel "test") never does.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, HTTPException, Path, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .dashboard import KIND_LABEL, is_urgent, main_reason, reason_kind
from .handling import (AGENT_WAIT_TEXT, INSTANT_LIMIT, LIVE_REASON, NO_AI_REPLY, assess, clean, delivery_for,
                       for_customer, log_message, status_for, suggestion_for_agent, write_ai_reply)
from .cloud_llm import pretty_model
from .policies import STORE_NAME
from .policy_reply import Written
from .retrieval import ROOT
from .store import LIVE_NOTE, OPEN_STATUSES

router = APIRouter(tags=["Customer chat and agent inbox"])
STATIC = ROOT / "app" / "static"
NO_CACHE = {"Cache-Control": "no-cache"}
WRITING = "writing"   # mode while the AI is still writing the agent's suggestion
CONVERSATION = r"^[A-Za-z0-9-]{8,64}$"
# What the customer sees when an agent joins or leaves their chat.
NOTE_TEXT = {"joined": "A support agent has joined the chat.",
             "left": "The support agent has left the chat. Our AI assistant will answer new messages."}


class ChatMessage(BaseModel):
    conversation: str = Field(..., min_length=8, max_length=64, pattern=r"^[A-Za-z0-9-]+$")
    text: str = Field(..., min_length=1, max_length=2000)


class AgentReply(BaseModel):
    text: str = Field(..., min_length=1, max_length=10000)


@router.get("/chat", include_in_schema=False)
def chat_page():
    return FileResponse(STATIC / "chat.html", headers=NO_CACHE)


@router.get("/agent", include_in_schema=False)
def agent_page():
    return FileResponse(STATIC / "agent.html", headers=NO_CACHE)


def _bubble(row: dict) -> dict:
    """One customer message and what they see back. In a live chat the agent's messages are
    separate entries in the timeline, so a message answered there has no reply of its own."""
    if row["status"] == "auto_sent":
        reply, by = row["final_reply"], "ai"
    elif row["reviewer_note"] == LIVE_NOTE:
        reply, by = None, None
    elif row["status"] in ("accepted", "edited") and row["final_reply"]:
        reply, by = row["final_reply"], "agent"
    else:
        reply, by = None, None
    return {"id": row["id"], "text": row["ticket"], "at": row["created_at"], "delivery": row["delivery"],
            "waiting": row["status"] in OPEN_STATUSES, "reply": reply, "replied_by": by,
            "replied_at": row["reviewed_at"] or (row["created_at"] if by == "ai" else None)}


@router.post("/chat/send")
def chat_send(msg: ChatMessage, request: Request, background: BackgroundTasks):
    started = time.perf_counter()
    state = request.app.state
    text = clean(msg.text)
    if not text:
        raise HTTPException(422, "message is empty")
    a = assess(text, state, chat_history(state.store, msg.conversation))
    d = a.decision
    reasons = list(d.reasons)

    if state.store.live_since(msg.conversation):
        # An agent has taken over this chat: no AI, no wait text, the agent sees it in the live chat.
        delivery = "live"
        draft_id = log_message(state.store, a, Written(None, None, "An agent is answering this chat live.", []),
                               delivery, [LIVE_REASON] + reasons, "customer", started, msg.conversation)
    elif d.to == "local_ai" and d.score < INSTANT_LIMIT:
        # A simple question: the AI answers now, unless its reply fails a check.
        written, more = write_ai_reply(a, state.ai)
        to = "person" if more else "local_ai"
        delivery, more2 = delivery_for(a, written, to)
        draft_id = log_message(state.store, a, written, delivery, reasons + more + more2, "customer", started,
                               msg.conversation)
    else:
        # An agent replies: answer the customer now, let the AI write its suggestion afterwards.
        if d.to == "local_ai":
            reasons.append(f"Above the instant-reply limit: complexity score {d.score:.2f} is {INSTANT_LIMIT:.2f} "
                           "or more, so an agent checks the AI's reply first")
        placeholder = Written(None, WRITING, "The AI is writing a suggested reply.", [])
        delivery = "agent"
        draft_id = log_message(state.store, a, placeholder, delivery, reasons, "customer", started, msg.conversation)
        state.store.update(draft_id, model=None)
        background.add_task(write_suggestion, state, draft_id, a, reasons)

    row = state.store.get(draft_id)
    return {**_bubble(row), "wait_text": AGENT_WAIT_TEXT if delivery == "agent" else None}


def write_suggestion(state, draft_id: int, a, reasons: list[str]) -> None:
    """After the customer has their answer: the AI's suggested reply for the agent."""
    try:
        if a.decision.to == "local_ai":
            written, more = write_ai_reply(a, state.ai)
            if not more and written.source != "local_ai":
                more = [f"{NO_AI_REPLY}. {written.error or written.note}".strip()]
        else:
            written, more = suggestion_for_agent(a, state.ai, state.policies), []
            if written.source == "policy_excerpt" and written.fact_check is None:   # the AI was asked but couldn't
                more = [f"{NO_AI_REPLY} for a suggestion. {written.error or written.note.split('. ', 1)[-1]}".strip()]
    except Exception as exc:   # never leave the row "writing" for ever
        state.store.update(draft_id, mode=None, reasons=reasons + [f"{NO_AI_REPLY}: {type(exc).__name__}"])
        return
    state.store.update(
        draft_id, draft=written.text, mode=written.source, citations=written.cited, llm_tokens=written.tokens,
        model=written.model if written.source == "local_ai" else (written.source or None),
        ai_text=written.ai_text, reasons=reasons + more)
    # One click to approve, if the AI's reply passed the fact check (only while nobody has answered yet).
    state.store.set_open_status(draft_id, status_for("agent", written))


def timeline(store, conversation: str) -> list[dict]:
    """The whole chat as the customer sees it, oldest first. Types: customer, ai, agent
    (a reply or live message from a person), wait (AGENT_WAIT_TEXT), note (agent joined or left)."""
    entries = []
    for r in store.conversation(conversation):
        entries.append({"type": "customer", "text": r["ticket"], "at": r["created_at"], "row": r["id"]})
        if r["delivery"] == "agent":
            entries.append({"type": "wait", "text": AGENT_WAIT_TEXT, "at": r["created_at"]})
        b = _bubble(r)
        if b["reply"]:
            entries.append({"type": b["replied_by"], "text": b["reply"], "at": b["replied_at"]})
    for e in store.events(conversation):
        entries.append({"type": "agent" if e["kind"] == "agent" else "note",
                        "text": e["text"] or NOTE_TEXT[e["kind"]], "at": e["created_at"]})
    entries.sort(key=lambda e: e["at"])   # stable: a reply logged in the same millisecond stays after its message
    return entries


def chat_history(store, conversation: str) -> list[tuple[str, str]]:
    """What was said so far, for the AI: [("customer" | "us", text)], oldest first (no notices)."""
    return [("customer" if e["type"] == "customer" else "us", e["text"])
            for e in timeline(store, conversation) if e["type"] in ("customer", "ai", "agent")]


@router.get("/chat/{conversation}")
def chat_page_data(conversation: str, request: Request):
    store = request.app.state.store
    rows = store.conversation(conversation)
    return {"store": STORE_NAME, "wait_text": AGENT_WAIT_TEXT,
            "live": store.live_since(conversation) is not None,
            "waiting": any(r["status"] in OPEN_STATUSES for r in rows),
            "messages": [_bubble(r) for r in rows],
            "timeline": timeline(store, conversation)}


@router.get("/agent/queue")
def agent_queue(request: Request):
    store = request.app.state.store
    now = datetime.now(timezone.utc)
    live = store.live_conversations()
    # Messages in a chat an agent has taken over are answered there, not one by one.
    open_rows = [r for r in store.rows("customer") if r["status"] in OPEN_STATUSES and r["conversation"] not in live]
    open_rows.sort(key=lambda r: (not is_urgent(r), r["created_at"], r["id"]))
    items = []
    for r in open_rows:
        kind = main_reason(r)
        earlier = []
        if r["conversation"]:
            for e in timeline(store, r["conversation"]):
                if e.get("row") == r["id"]:
                    break
                if e["type"] != "wait":
                    earlier.append(e)
        items.append({
            "id": r["id"], "ticket": r["ticket"], "created_at": r["created_at"],
            "waited_seconds": max(0, round((now - datetime.fromisoformat(r["created_at"])).total_seconds())),
            "urgent": is_urgent(r), "reason": KIND_LABEL.get(kind, "Sent to an agent"),
            "why": [x for x in r["reasons"] if reason_kind(x) and "below the limit" not in x] or r["reasons"],
            "suggestion": r["draft"], "suggestion_by": _suggested_by(r), "writing": r["mode"] == WRITING,
            "ai_text": r["ai_text"], "earlier": earlier[-8:], "conversation": r["conversation"],
        })
    chats = [_live_chat(store, c, now) for c in live]
    return {"waiting": items, "count": len(items), "live": chats,
            "live_waiting": sum(c["unanswered"] > 0 for c in chats)}


def _live_chat(store, conversation: str, now: datetime) -> dict:
    """One chat an agent has taken over, for the inbox."""
    rows = store.conversation(conversation)
    waiting = [r for r in rows if r["status"] in OPEN_STATUSES]
    suggested = next((r for r in reversed(waiting) if r["draft"] and r["mode"] != WRITING), None)
    return {
        "conversation": conversation, "since": store.live_since(conversation),
        "last": rows[-1]["ticket"] if rows else "",
        "unanswered": len(waiting), "urgent": any(is_urgent(r) for r in waiting),
        "waited_seconds": max(0, round((now - datetime.fromisoformat(waiting[0]["created_at"])).total_seconds()))
        if waiting else None,
        "suggestion": for_customer(suggested["draft"]) if suggested else None,
        "timeline": timeline(store, conversation),
    }


def _suggested_by(row: dict) -> str | None:
    if row["mode"] == "local_ai":
        return f"Written by {pretty_model(row['model'])}, passed the fact check"
    if row["mode"] == "policy_excerpt":
        return "The store's policy text (the AI's reply was not usable)" if row["ai_text"] else "The store's policy text"
    return None


@router.post("/agent/{draft_id}/send")
def agent_send(draft_id: int, body: AgentReply, request: Request):
    store = request.app.state.store
    row = store.get(draft_id)
    if row is None or row.get("channel") != "customer":
        raise HTTPException(404, "message not found")
    text = body.text.strip()
    draft = (row["draft"] or "").strip()
    unchanged = bool(draft) and text in (draft, for_customer(draft).strip())
    updated = store.review(draft_id, "accept" if unchanged else "edit", for_customer(text), None)
    if updated is None:
        raise HTTPException(409, "Someone already answered this message.")
    return _bubble(updated)


ConversationId = Path(..., pattern=CONVERSATION)


@router.post("/agent/chats/{conversation}/take-over")
def take_over(request: Request, conversation: str = ConversationId):
    """The agent joins the customer's chat. Safe to call twice."""
    store = request.app.state.store
    if not store.conversation(conversation):
        raise HTTPException(404, "chat not found")
    if not store.live_since(conversation):
        store.add_event(conversation, "joined")
    return _live_chat(store, conversation, datetime.now(timezone.utc))


@router.post("/agent/chats/{conversation}/send")
def live_send(body: AgentReply, request: Request, conversation: str = ConversationId):
    store = request.app.state.store
    if not store.live_since(conversation):
        raise HTTPException(409, "Take over this chat first.")
    text = body.text.strip()
    if not text:
        raise HTTPException(422, "message is empty")
    store.add_event(conversation, "agent", text)
    store.answer_live(conversation, text)
    return _live_chat(store, conversation, datetime.now(timezone.utc))


@router.post("/agent/chats/{conversation}/hand-back")
def hand_back(request: Request, conversation: str = ConversationId):
    """The agent leaves. Any message still unanswered goes back to the inbox as a normal question."""
    store = request.app.state.store
    if not store.live_since(conversation):
        raise HTTPException(409, "No agent is in this chat.")
    store.add_event(conversation, "left")
    return {"conversation": conversation, "live": False}
