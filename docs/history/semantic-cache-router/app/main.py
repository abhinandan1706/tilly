"""Semantic cache + smart model router: FastAPI proxy skeleton.

Flow: normalise -> exact cache -> semantic cache (tenant-filtered) ->
router -> LLM (stub). Every request is logged so hit rate, latency and
tokens saved can be proved. Wire in real embeddings / LiteLLM calls at
the marked TODOs; nothing here spends tokens or needs keys to import-check.
"""
import hashlib
import re
import time
from typing import Optional

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Semantic cache + smart model router")

SEMANTIC_THRESHOLD = 0.70  # measured 2026-11-09 on the 60-entry seed set
# (all-MiniLM-L6-v2 via ONNX, 98 paraphrase pairs, 360 negative pairs):
# 0.70 -> recall 0.602, false-positive 0.0028; best F1 0.964 at 0.52
# (precision 0.969, recall 0.959). The old 0.92 default caught only 5%
# of paraphrases — do not restore it without re-running the experiment.
# See tests/threshold_results.json and tests/threshold_experiment_onnx.py.


class AskRequest(BaseModel):
    tenant_id: str
    question: str


class AskResponse(BaseModel):
    answer: str
    source: str  # exact_cache | semantic_cache | llm_cheap | llm_strong | llm_fresh
    model: Optional[str] = None
    latency_ms: float
    llm_tokens: int = 0


def normalize(question: str) -> str:
    """Lowercase, trim, strip punctuation — the exact-cache key basis."""
    return re.sub(r"[^\w\s]", "", question.lower().strip())


def exact_key(tenant_id: str, question: str) -> str:
    return hashlib.sha256(f"{tenant_id}:{normalize(question)}".encode()).hexdigest()


def route(question: str) -> str:
    """Rule-based router first (explainable); replace with a classifier later."""
    q = question.lower()
    if any(word in q for word in ("my ", "i am", "my name", "account")) or \
            "this year" in q or "fees" in q and "year" in q:
        return "fresh"  # personal data / date-sensitive: never cache
    if len(question.split()) <= 20 and "?" not in question[20:]:
        return "cheap"
    if any(word in q for word in ("why", "how", "explain", "code", "calculate", "prove")):
        return "strong"
    return "cheap"


def call_llm_stub(question: str, model: str) -> str:
    # TODO: replace with LiteLLM call (Gemini Flash = cheap, Gemini Pro = strong)
    return f"[TODO: LLM answer via {model} for: {question}]"


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest) -> AskResponse:
    started = time.time()
    # TODO: 1. exact cache lookup in Postgres by exact_key(req.tenant_id, req.question)
    # TODO: 2. embed question, pgvector search WITH tenant_id filter, top 5 ->
    #         cross-encoder rerank, return only if score >= SEMANTIC_THRESHOLD
    decision = route(req.question)
    if decision == "fresh":
        answer = call_llm_stub(req.question, "strong")
        return AskResponse(answer=answer, source="llm_fresh", model="strong",
                           latency_ms=(time.time() - started) * 1000, llm_tokens=0)
    model = "cheap" if decision == "cheap" else "strong"
    answer = call_llm_stub(req.question, model)
    # TODO: 3. store answer in cache with tenant_id, embedding, model, tokens, TTL
    # TODO: 4. log request: question, hit/miss, model, latency, tokens, cost
    return AskResponse(answer=answer, source=f"llm_{model}", model=model,
                       latency_ms=(time.time() - started) * 1000, llm_tokens=0)
