"""Customer Support AI: POST /draft and the human review loop.

Flow (history/draft-endpoint-plan-2026-11-21.md at the project root, steps 1-5):
  ticket -> retrieve help docs (intent classifier over the 27 docs)
         -> draft a grounded reply with citations (template, or Gemini via LiteLLM)
         -> score (retrieval confidence, grounded?, risky intent, angry tone)
         -> escalated (human queue, with reasons) or pending_review (one-click)
         -> log every request; reviews record accept / edit / reject

Brand mode (brand with a past-reply corpus, e.g. "AmazonHelp"): drafts from the
brand's own past agent replies instead of the Bitext docs; see app/brand.py.

Policy assistant (POST /shop/draft, the made-up store Pebble & Pine): finds the
store's policy sections, routes each message to the AI (local Ollama or cloud) or a person,
and fact-checks the AI's reply; see app/shop_api.py.

Run:  .venv\\Scripts\\uvicorn app.main:app --reload    (from customer-support-ai/)
"""
from __future__ import annotations

import html
import os
import threading
import time
from contextlib import asynccontextmanager
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator

from .brand import BRAND_SIMILARITY_FLOOR, BrandIndex
from .drafting import CHEAP_MODEL, STRONG_MODEL, explain_route, make_brand_draft, make_draft
from .escalation import (CONFIDENCE_THRESHOLD, SIMILARITY_FLOOR, escalation_reasons, is_out_of_scope,
                         upset_reasons)
from .ai import build_ai
from .chat import router as chat_router
from .dashboard import router as dashboard_router
from .escalation_model import ESCALATION_PROB, EscalationModel
from .policies import PolicySearch
from .embeddings import Embedder
from .retrieval import ROOT, Retriever
from .shop_api import router as shop_router
from .store import Store
from .tone import FEELING, UPSET_THRESHOLD, EmotionModel, Tone
from .tone import get_tone as tone_of

DB_PATH = os.environ.get("DRAFT_DB", str(ROOT / "var" / "drafts.db"))


def startup_note(step: str) -> None:
    """One log line per startup step with the peak memory so far, so a host's log shows where it runs out."""
    try:
        import resource   # Linux and macOS only
    except ImportError:
        return
    print(f"startup: {step}, peak memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB", flush=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    startup_note(f"code loaded, emotion model {os.environ.get('EMOTION_MODEL', 'on')}")
    # Tests pre-set these on app.state; only load from disk when missing.
    # The /draft help-doc index (app.state.retriever) loads on first use: see get_retriever.
    if getattr(app.state, "store", None) is None:
        app.state.store = Store(DB_PATH)
    if not hasattr(app.state, "completion"):
        app.state.completion = None  # None = real LiteLLM if configured, else template
    if getattr(app.state, "tone_model", None) is None and os.environ.get("EMOTION_MODEL") != "off":
        app.state.tone_model = EmotionModel()   # off: frustration cues only, saves ~140 MB (README)
        startup_note("emotion model loaded")
    if getattr(app.state, "brands", None) is None:
        app.state.brands = {}  # brand key -> (BrandIndex, EscalationModel) | None, loaded lazily
    # Pebble & Pine policy assistant (app/shop_api.py)
    if getattr(app.state, "policies", None) is None:
        r = getattr(app.state, "retriever", None)
        app.state.policies = PolicySearch.from_disk(r.embedder if r is not None else Embedder())
        startup_note("policy search loaded")
    if getattr(app.state, "ai", None) is None:
        app.state.ai = build_ai()  # local AI, cloud AI, or both in turn: see app/ai.py
    startup_note("ready")
    yield


_retriever_lock = threading.Lock()


def get_retriever(state) -> Retriever:
    """The /draft help-doc index, loaded on first use.

    The store chat never needs it, and loading it at startup (24k tickets, their vectors and the
    classifier) pushed the app over Render's 512 MB (28 Nov 2026)."""
    with _retriever_lock:
        if getattr(state, "retriever", None) is None:
            state.retriever = Retriever.from_disk(state.policies.embedder)
        return state.retriever


app = FastAPI(title="Customer Support AI: /draft", lifespan=lifespan)
app.include_router(shop_router)
app.include_router(dashboard_router)
app.include_router(chat_router)


class DraftRequest(BaseModel):
    ticket: str = Field(..., min_length=1, max_length=5000)
    brand: Optional[str] = Field(None, max_length=100)


class Citation(BaseModel):
    intent: str
    category: str
    source: str


class Candidate(BaseModel):
    intent: str
    score: float


class SimilarCase(BaseModel):
    id: int
    similarity: float
    ticket: str
    reply: str
    followed_up: bool


class Check(BaseModel):
    """One escalation check, in plain words, for the UI. Mirrors the rule applied."""
    label: str                      # the question the check answers
    result: str                     # what we found
    rule: str                       # when this check sends the message to a person
    to_human: bool                  # did this check send it to a person?
    value: Optional[float] = None   # 0..1, for a bar
    limit: Optional[float] = None   # 0..1, where the rule kicks in
    note: Optional[str] = None


class Route(BaseModel):
    """What the model router decided for this message."""
    tier: str                       # cheap | strong
    model: str                      # model id that writes (or would write) the reply
    why: str
    llm_used: bool                  # False = no AI key, reply reused from a help article / past reply
    note: str


class DraftResponse(BaseModel):
    id: int
    status: str                     # escalated | pending_review
    escalated: bool
    reasons: list[str]
    intent: Optional[str]
    confidence: float
    similarity: float               # cosine similarity to the closest training ticket
    closest_known_ticket: str
    draft: Optional[str]            # None when no help doc matched confidently
    citations: list[Citation]
    candidates: list[Candidate]
    placeholders: list[str]
    model: Optional[str]
    mode: Optional[str]             # template | llm | template_fallback | brand_template | brand_llm
    llm_tokens: int
    llm_error: Optional[str]
    latency_ms: float
    # Brand mode only (brand with a past-reply corpus, e.g. "AmazonHelp"):
    similar_cases: list[SimilarCase] = []
    escalation_probability: Optional[float] = None  # learned P(customer needs a follow-up)
    # Step-by-step explanation (what the UI at / shows):
    checks: list[Check] = []
    route: Optional[Route] = None


class ReviewRequest(BaseModel):
    action: Literal["accept", "edit", "reject"]
    edited_reply: Optional[str] = Field(None, max_length=10000)
    note: Optional[str] = Field(None, max_length=1000)

    @model_validator(mode="after")
    def edit_needs_text(self):
        if self.action == "edit" and not (self.edited_reply or "").strip():
            raise ValueError("edited_reply is required when action is 'edit'")
        return self


STATIC = ROOT / "app" / "static"


NO_CACHE = {"Cache-Control": "no-cache"}  # the browser checks for a newer page each time instead of showing an old copy


@app.get("/", include_in_schema=False)
def ui():
    return FileResponse(STATIC / "index.html", headers=NO_CACHE)


@app.get("/static/app.css", include_in_schema=False)
def app_css():
    """The design system shared by the test chat, agent inbox and dashboard."""
    return FileResponse(STATIC / "app.css", media_type="text/css", headers=NO_CACHE)


def topic_name(intent: str) -> str:
    return intent.replace("_", " ").capitalize()


def get_tone(state, ticket: str) -> Tone:
    return tone_of(getattr(state, "tone_model", None), ticket)


def upset_check(tone: Tone) -> Check:
    found = []
    if tone.score >= UPSET_THRESHOLD:
        found.append(f"sounds {FEELING[tone.emotion]}")
    found += tone.cues
    return Check(label="Does the customer sound upset?",
                 result=("Yes: " + ", ".join(found)) if tone.upset else "No",
                 rule=(f"Goes to a person if the upset score is {UPSET_THRESHOLD:.0%} or more, or the message "
                       "shows a sign of frustration such as demands, repeat contact, long waits or strong words"),
                 to_human=tone.upset, value=tone.score, limit=UPSET_THRESHOLD,
                 note=f"Upset score {tone.score:.0%} (strongest feeling: {FEELING[tone.emotion]})")


def route_for(ticket: str, d, source: str, upset: bool = False, sensitive: bool = False) -> Route:
    tier, why = explain_route(ticket, upset, sensitive)
    model = CHEAP_MODEL if tier == "cheap" else STRONG_MODEL
    used = bool(d) and d.mode in ("llm", "brand_llm")
    if used:
        note = f"{model} wrote the reply."
    elif d is not None and d.error:
        note = f"The AI model failed ({d.error[:80]}), so the reply was taken from {source} instead."
    elif d is None:
        note = "No reply was written, because a person takes over. This is the model that would write it."
    else:
        note = f"No AI key is set, so instead of calling {model} the reply was taken from {source}."
    return Route(tier=tier, model=model, why=why, llm_used=used, note=note)


@app.get("/health")
def health(request: Request):
    r = getattr(request.app.state, "retriever", None)   # don't load it just for a health check
    return {"ok": True, "help_docs": len(r.docs) if r is not None else None,
            "confidence_threshold": CONFIDENCE_THRESHOLD,
            "similarity_floor": SIMILARITY_FLOOR,
            "brand_similarity_floor": BRAND_SIMILARITY_FLOOR,
            "brand_escalation_prob": ESCALATION_PROB}


@app.post("/draft", response_model=DraftResponse)
def draft(req: DraftRequest, request: Request) -> DraftResponse:
    started = time.perf_counter()
    state = request.app.state
    ticket = html.unescape(req.ticket).strip()
    if not ticket:
        raise HTTPException(422, "ticket is empty")

    brand = get_brand(state, req.brand)
    if brand is not None:
        return brand_mode_draft(state, brand, ticket, req.brand, started)

    retriever = get_retriever(state)
    hits = retriever.retrieve(ticket, k=3)
    top = hits[0]
    similarity, closest = retriever.nearest_similarity(ticket)
    tone = get_tone(state, ticket)
    sensitive = bool(top.doc.get("escalates_to_human"))
    tier, _ = explain_route(ticket, tone.upset, sensitive)
    reasons = escalation_reasons(top.intent, top.score, top.doc, ticket, similarity=similarity, tone=tone)

    d = None
    if top.score >= CONFIDENCE_THRESHOLD and not is_out_of_scope(similarity):
        # Escalated tickets still get a suggested draft for the human agent,
        # unless the match itself is doubtful (then the doc is likely wrong).
        d = make_draft(ticket, req.brand, hits, completion=state.completion, tier=tier)
        if not d.grounded:
            reasons.append("ungrounded_draft: reply did not cite a help doc or had no answer")

    escalated = bool(reasons)
    keep_text = d is not None and d.grounded
    cited = d.cited if d else []
    citations = [Citation(intent=i, category=retriever.docs[i]["category"],
                          source=retriever.docs[i]["source"]) for i in cited]
    latency_ms = (time.perf_counter() - started) * 1000

    row = dict(
        ticket=ticket, brand=req.brand, intent=top.intent, confidence=top.score,
        status="escalated" if escalated else "pending_review", escalated=int(escalated),
        reasons=reasons, draft=d.text if keep_text else None,
        model=d.model if d else None, mode=d.mode if d else None,
        citations=cited, latency_ms=latency_ms, llm_tokens=d.llm_tokens if d else 0,
    )
    draft_id = state.store.add(**row)
    risky = bool(top.doc.get("escalates_to_human"))
    checks = [
        Check(label="How sure is the topic match?",
              result=f"{top.score:.0%} sure it is about: {topic_name(top.intent)}",
              rule=f"Below {CONFIDENCE_THRESHOLD:.0%} goes to a person",
              to_human=top.score < CONFIDENCE_THRESHOLD, value=top.score, limit=CONFIDENCE_THRESHOLD),
        Check(label="Have we seen a question like this before?",
              result=f"{similarity:.0%} alike to a known question",
              rule=f"Below {SIMILARITY_FLOOR:.0%} goes to a person, because our help articles probably don't cover it",
              to_human=is_out_of_scope(similarity), value=max(similarity, 0.0), limit=SIMILARITY_FLOOR,
              note=f'Closest known question: "{closest}"'),
        Check(label="Is it a sensitive request?",
              result=f"Yes: {topic_name(top.intent).lower()}" if risky else "No",
              rule="Refunds, cancellations, complaints, account deletion and asking for a person always go to a person",
              to_human=risky),
        upset_check(tone),
    ]
    if d is not None and d.mode == "llm":
        checks.append(Check(label="Does the reply stick to our help articles?",
                            result="Yes" if d.grounded else "No",
                            rule="A reply that doesn't point to a help article goes to a person",
                            to_human=not d.grounded))
    return DraftResponse(
        checks=checks, route=route_for(ticket, d, "the matching help article", tone.upset, sensitive),
        id=draft_id, status=row["status"], escalated=escalated, reasons=reasons,
        intent=top.intent, confidence=round(top.score, 4),
        similarity=round(similarity, 4), closest_known_ticket=closest, draft=row["draft"],
        citations=citations,
        candidates=[Candidate(intent=h.intent, score=round(h.score, 4)) for h in hits],
        placeholders=d.placeholders if keep_text else [], model=row["model"],
        mode=row["mode"], llm_tokens=row["llm_tokens"],
        llm_error=d.error if d else None, latency_ms=round(latency_ms, 2),
    )


def get_brand(state, name: Optional[str]):
    """(BrandIndex, EscalationModel) for a brand with a past-reply corpus, else None."""
    if not name:
        return None
    key = name.strip().lstrip("@").lower()
    cache = state.brands
    if key not in cache:
        embedder = get_retriever(state).embedder
        if not BrandIndex.available(key) or embedder is None:
            cache[key] = None
        else:
            index = BrandIndex.from_disk(key, embedder)
            index.brand = name.strip().lstrip("@")
            cache[key] = (index, EscalationModel.load_or_train(index))
    return cache[key]


def brand_mode_draft(state, brand, ticket: str, brand_name: str, started: float) -> DraftResponse:
    index, esc_model = brand
    query = index.embed_ticket(ticket)
    bd = index.draft(ticket, query_vec=query)
    knn = sum(c.followed_up for c in bd.cases) / len(bd.cases)
    p_follow = float(esc_model.predict_proba([ticket], [knn])[0])

    reasons = []
    in_scope = bd.nearest_similarity >= BRAND_SIMILARITY_FLOOR
    if not in_scope:
        reasons.append(f"out_of_scope: closest past {index.brand} ticket is only "
                       f"{bd.nearest_similarity:.2f} similar (< {BRAND_SIMILARITY_FLOOR:.2f})")
    if p_follow >= ESCALATION_PROB:
        reasons.append(f"likely_follow_up: {p_follow:.0%} chance one reply won't settle it "
                       f"(learned from past {index.brand} threads)")
    tone = get_tone(state, ticket)
    reasons += upset_reasons(ticket, tone)
    tier, _ = explain_route(ticket, tone.upset)

    d = (make_brand_draft(ticket, index.brand, bd, completion=state.completion, tier=tier)
         if in_scope else None)
    if d is not None and not d.grounded:
        reasons.append("ungrounded_draft: reply did not cite a past case or had no answer")
    keep_text = d is not None and d.grounded
    escalated = bool(reasons)
    latency_ms = (time.perf_counter() - started) * 1000
    row = dict(
        ticket=ticket, brand=brand_name, intent=None, confidence=bd.nearest_similarity,
        status="escalated" if escalated else "pending_review", escalated=int(escalated),
        reasons=reasons, draft=d.text if keep_text else None,
        model=d.model if d else None, mode=d.mode if d else None,
        citations=[f"case:{c}" for c in (d.cited if d else [])],
        latency_ms=latency_ms, llm_tokens=d.llm_tokens if d else 0,
    )
    draft_id = state.store.add(**row)
    checks = [
        Check(label=f"Has {index.brand} answered a question like this before?",
              result=f"{bd.nearest_similarity:.0%} alike to a past question",
              rule=f"Below {BRAND_SIMILARITY_FLOOR:.0%} goes to a person, because no past reply fits",
              to_human=not in_scope, value=max(bd.nearest_similarity, 0.0), limit=BRAND_SIMILARITY_FLOOR,
              note=f'Closest past question: "{bd.cases[0].ticket}"'),
        Check(label="Will one reply be enough?",
              result=f"{p_follow:.0%} chance the customer will need more help",
              rule=f"{ESCALATION_PROB:.0%} or more goes to a person (learned from past {index.brand} conversations)",
              to_human=p_follow >= ESCALATION_PROB, value=p_follow, limit=ESCALATION_PROB),
        upset_check(tone),
    ]
    if d is not None and d.mode == "brand_llm":
        checks.append(Check(label="Does the reply follow past replies?",
                            result="Yes" if d.grounded else "No",
                            rule="A reply that doesn't point to a past case goes to a person",
                            to_human=not d.grounded))
    return DraftResponse(
        checks=checks, route=route_for(ticket, d, f"a past {index.brand} agent reply", tone.upset),
        id=draft_id, status=row["status"], escalated=escalated, reasons=reasons, intent=None,
        confidence=round(bd.nearest_similarity, 4), similarity=round(bd.nearest_similarity, 4),
        closest_known_ticket=bd.cases[0].ticket, draft=row["draft"], citations=[], candidates=[],
        placeholders=d.placeholders if keep_text else [], model=row["model"], mode=row["mode"],
        llm_tokens=row["llm_tokens"], llm_error=d.error if d else None,
        latency_ms=round(latency_ms, 2),
        similar_cases=[SimilarCase(**vars(c)) for c in bd.cases[:5]],
        escalation_probability=round(p_follow, 4),
    )


@app.get("/draft/{draft_id}")
def get_draft(draft_id: int, request: Request):
    row = request.app.state.store.get(draft_id)
    if row is None:
        raise HTTPException(404, "draft not found")
    return row


@app.post("/draft/{draft_id}/review")
def review(draft_id: int, body: ReviewRequest, request: Request):
    store = request.app.state.store
    row = store.get(draft_id)
    if row is None:
        raise HTTPException(404, "draft not found")
    if body.action == "accept" and not row["draft"]:
        raise HTTPException(409, "no AI draft to accept; use 'edit' with your own reply")
    final = {"accept": row["draft"], "edit": body.edited_reply, "reject": None}[body.action]
    updated = store.review(draft_id, body.action, final, body.note)
    if updated is None:
        raise HTTPException(409, f"draft already reviewed (status {row['status']})")
    return updated


@app.get("/queue")
def queue(request: Request,
          status: Literal["escalated", "pending_review"] = "escalated",
          limit: int = Query(50, ge=1, le=500)):
    """Human queue: escalated tickets (default) or drafts awaiting one-click review."""
    return request.app.state.store.queue(status, limit)


@app.get("/stats")
def stats(request: Request):
    return request.app.state.store.stats()
