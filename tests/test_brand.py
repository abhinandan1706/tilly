"""Brand mode tests (AmazonHelp past-reply corpus).

Needs data/brands/amazonhelp/train.jsonl (scripts/prep_brand.py) and its
cached embeddings in var/brands/amazonhelp/; skipped when they are missing.
"""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.brand import BRAND_SIMILARITY_FLOOR, BrandIndex
from app.main import app
from app.retrieval import CACHE_DIR, Retriever
from app.store import Store

pytestmark = pytest.mark.skipif(
    not (BrandIndex.available("amazonhelp") and (CACHE_DIR / "brands" / "amazonhelp" / "replies.npy").exists()),
    reason="AmazonHelp corpus not built (run scripts/prep_brand.py and scripts/eval_brand.py)")


@pytest.fixture(scope="module")
def loaded():
    retriever = Retriever.from_disk()
    app.state.retriever = retriever
    app.state.brands = {}
    app.state.store = Store(":memory:")
    app.state.completion = None
    with TestClient(app) as c:
        c.post("/draft", json={"ticket": "warm up", "brand": "AmazonHelp"})  # load index once
        yield retriever, dict(app.state.brands)


@pytest.fixture
def client(loaded, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    retriever, brands = loaded
    app.state.retriever, app.state.brands = retriever, dict(brands)
    app.state.store = Store(":memory:")
    app.state.completion = None
    with TestClient(app) as c:
        yield c


def fake(text):
    def completion(model, messages, temperature):
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))],
                               usage=SimpleNamespace(total_tokens=99))
    return completion


def test_brand_ticket_reuses_a_past_reply(client):
    r = client.post("/draft", json={
        "ticket": "My package was supposed to arrive yesterday and the tracking hasn't updated",
        "brand": "AmazonHelp"}).json()
    assert r["mode"] == "brand_template" and r["model"] == "past_reply"
    assert r["draft"] and r["similarity"] >= BRAND_SIMILARITY_FLOOR
    assert len(r["similar_cases"]) == 5
    assert all(c["similarity"] <= r["similarity"] + 1e-6 for c in r["similar_cases"])
    assert 0.0 <= r["escalation_probability"] <= 1.0
    assert r["intent"] is None and r["citations"] == []
    logged = client.get(f"/draft/{r['id']}").json()
    assert logged["citations"][0].startswith("case:") and logged["brand"] == "AmazonHelp"


def test_brand_handle_and_case_are_accepted(client):
    r = client.post("/draft", json={"ticket": "where is my order", "brand": "@amazonhelp"}).json()
    assert r["mode"].startswith("brand")


def test_unknown_brand_uses_bitext_help_docs(client):
    r = client.post("/draft", json={"ticket": "how do I reset my password?", "brand": "SomeShop"}).json()
    assert r["mode"] == "template" and r["intent"] == "recover_password" and r["similar_cases"] == []


def test_angry_brand_ticket_escalates(client):
    r = client.post("/draft", json={"ticket": "WORST delivery service ever, my parcel is lost AGAIN!!!",
                                    "brand": "AmazonHelp"}).json()
    assert r["status"] == "escalated" and any(x.startswith("upset_customer") for x in r["reasons"])


def test_brand_llm_draft_must_cite_a_case(client):
    first = client.post("/draft", json={"ticket": "where is my order", "brand": "AmazonHelp"}).json()
    case_id = first["similar_cases"][0]["id"]
    app.state.completion = fake(f"Sorry for the wait! You can check the latest status here: {{{{Link}}}} [case:{case_id}]")
    ok = client.post("/draft", json={"ticket": "where is my order", "brand": "AmazonHelp"}).json()
    assert ok["mode"] == "brand_llm" and ok["llm_tokens"] == 99 and ok["draft"]
    app.state.completion = fake("Just wait a bit.")
    bad = client.post("/draft", json={"ticket": "where is my order", "brand": "AmazonHelp"}).json()
    assert bad["status"] == "escalated" and bad["draft"] is None
    assert any(x.startswith("ungrounded_draft") for x in bad["reasons"])
