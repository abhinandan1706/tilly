"""Tests for POST /draft, the review loop, escalation rules and the LLM path.

Uses the real retriever (trained on Bitext train, cached in var/) and an
in-memory SQLite store. The LLM is never called: the LLM path is tested with
an injected fake `completion` function.

Run from customer-support-ai/:  .venv\\Scripts\\python -m pytest -q
"""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import drafting
from app.escalation import angry_tone, escalation_reasons
from app.main import app
from app.retrieval import Retriever
from app.store import Store


@pytest.fixture(scope="session")
def retriever():
    return Retriever.from_disk()


@pytest.fixture
def client(retriever, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app.state.retriever = retriever
    app.state.store = Store(":memory:")
    app.state.completion = None
    with TestClient(app) as c:
        yield c


def fake_completion(text, tokens=123, calls=None):
    def completion(model, messages, temperature):
        if calls is not None:
            calls.append({"model": model, "messages": messages})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))],
                               usage=SimpleNamespace(total_tokens=tokens))
    return completion


# --- /draft --------------------------------------------------------------

def test_plain_ticket_gets_grounded_draft_for_one_click_review(client):
    r = client.post("/draft", json={"ticket": "how do I reset my password?"}).json()
    assert r["status"] == "pending_review" and not r["escalated"] and r["reasons"] == []
    assert r["intent"] == "recover_password" and r["confidence"] > 0.9
    assert r["draft"] and "password" in r["draft"].lower()
    assert [c["intent"] for c in r["citations"]] == ["recover_password"]
    assert r["mode"] == "template" and r["llm_tokens"] == 0
    assert len(r["candidates"]) == 3


@pytest.mark.parametrize("ticket,intent", [
    ("I want to cancel order 12345", "cancel_order"),
    ("I want a refund", "get_refund"),
    ("let me talk to a real person", "contact_human_agent"),
    ("please delete my account", "delete_account"),
    ("I want to file a complaint about your service", "complaint"),
])
def test_risky_intents_escalate_with_suggested_draft(client, ticket, intent):
    r = client.post("/draft", json={"ticket": ticket}).json()
    assert r["intent"] == intent
    assert r["status"] == "escalated"
    assert f"risky_intent: {intent}" in r["reasons"]
    assert r["draft"]  # human still gets a suggested reply


def test_angry_tone_escalates_even_on_safe_intent(client):
    r = client.post("/draft", json={"ticket": "WHERE IS MY ORDER??? this is RIDICULOUS!!!"}).json()
    assert r["status"] == "escalated"
    assert any(x.startswith("upset_customer") for x in r["reasons"])


def test_out_of_domain_ticket_escalates_without_draft(client):
    r = client.post("/draft", json={
        "ticket": "@VirginTrains the wifi on the 9:05 to Euston is down again &amp; the coffee is cold",
        "brand": "VirginTrains"}).json()
    assert r["status"] == "escalated"
    assert r["reasons"][0].startswith("low_confidence")
    assert r["draft"] is None and r["citations"] == []


@pytest.mark.parametrize("ticket", [
    # Real Twitter tickets the classifier alone was >= 0.89 sure about, all wrong.
    "@SpotifyCares The spotify app keeps crashing on launch on my oneplus 5??",   # -> edit_account 0.89
    "@115812 Is yahoo finance api/download broken?",                              # -> get_invoice 0.94
    "rbc i wish you woulfd open my account back up https://t.co/sOdTXzNxgr",      # -> create_account 0.95
])
def test_confident_but_off_topic_ticket_is_out_of_scope(client, ticket):
    r = client.post("/draft", json={"ticket": ticket}).json()
    assert r["status"] == "escalated"
    assert any(x.startswith("out_of_scope") for x in r["reasons"])
    assert r["draft"] is None and r["similarity"] < 0.65


@pytest.mark.parametrize("ticket", [
    "Hi, could you please help me cancel my order? Thanks",
    "Where is my parcel? It was supposed to arrive yesterday",
    "Can I pay with PayPal or Apple Pay?",
])
def test_ordinary_wording_is_in_scope(client, ticket):
    r = client.post("/draft", json={"ticket": ticket}).json()
    assert not any(x.startswith("out_of_scope") for x in r["reasons"])
    assert r["similarity"] >= 0.65 and r["closest_known_ticket"]


def test_html_entities_are_unescaped_before_logging(client):
    r = client.post("/draft", json={"ticket": "track order 5 &amp; 6"}).json()
    assert client.get(f"/draft/{r['id']}").json()["ticket"] == "track order 5 & 6"


@pytest.mark.parametrize("body", [{}, {"ticket": ""}, {"ticket": "x" * 5001}])
def test_bad_requests_are_rejected(client, body):
    assert client.post("/draft", json=body).status_code == 422


def test_placeholders_are_listed_for_the_reviewer(client):
    r = client.post("/draft", json={"ticket": "I want to track my order"}).json()
    assert r["intent"] == "track_order"
    for p in r["placeholders"]:
        assert p in r["draft"] and p.startswith("{{")


# --- review loop, queue, stats --------------------------------------------

def test_review_accept_edit_reject_and_stats(client):
    a = client.post("/draft", json={"ticket": "how do I reset my password?"}).json()
    b = client.post("/draft", json={"ticket": "what payment methods do you accept"}).json()
    c = client.post("/draft", json={"ticket": "the wifi on my flight was broken"}).json()
    assert c["status"] == "escalated"

    assert len(client.get("/queue").json()) == 1
    assert len(client.get("/queue", params={"status": "pending_review"}).json()) == 2

    ok = client.post(f"/draft/{a['id']}/review", json={"action": "accept"}).json()
    assert ok["status"] == "accepted" and ok["final_reply"] == a["draft"]
    assert client.post(f"/draft/{a['id']}/review", json={"action": "reject"}).status_code == 409

    assert client.post(f"/draft/{b['id']}/review", json={"action": "reject", "note": "wrong"}).json()["status"] == "rejected"
    # No AI draft on c: accepting is refused, editing in a human reply works.
    assert client.post(f"/draft/{c['id']}/review", json={"action": "accept"}).status_code == 409
    assert client.post(f"/draft/{c['id']}/review", json={"action": "edit"}).status_code == 422
    e = client.post(f"/draft/{c['id']}/review",
                    json={"action": "edit", "edited_reply": "Sorry! Passing this to our onboard team."}).json()
    assert e["status"] == "edited" and e["escalated"] is True

    s = client.get("/stats").json()
    assert s["total"] == 3
    assert s["draft_acceptance_rate"] == 0.5          # a accepted, b rejected
    assert s["escalation_precision_proxy"] == 1.0     # c needed a human reply
    assert s["escalation_rate"] == round(1 / 3, 4)
    assert s["median_seconds_to_reply"] is not None
    assert client.get("/queue").json() == []


def test_unknown_draft_is_404(client):
    assert client.get("/draft/999").status_code == 404
    assert client.post("/draft/999/review", json={"action": "reject"}).status_code == 404


# --- LLM path (fake completion, no network) --------------------------------

def test_llm_draft_with_citation_is_grounded(client):
    calls = []
    app.state.completion = fake_completion(
        "Sorry about that! You can reset it from the login page [doc:recover_password].", calls=calls)
    r = client.post("/draft", json={"ticket": "forgot my password", "brand": "Acme"}).json()
    assert r["mode"] == "llm" and r["llm_tokens"] == 123
    assert r["model"] == drafting.CHEAP_MODEL
    assert r["status"] == "pending_review"
    prompt = calls[0]["messages"][1]["content"]
    assert "[doc:recover_password]" in prompt and "Brand: Acme" in prompt


def test_llm_draft_without_citation_escalates(client):
    app.state.completion = fake_completion("Just click the button, easy.")
    r = client.post("/draft", json={"ticket": "forgot my password"}).json()
    assert r["status"] == "escalated"
    assert any(x.startswith("ungrounded_draft") for x in r["reasons"])
    assert r["draft"] is None


def test_llm_failure_falls_back_to_template(client):
    def boom(**kwargs):
        raise RuntimeError("quota exceeded")
    app.state.completion = boom
    r = client.post("/draft", json={"ticket": "forgot my password"}).json()
    assert r["mode"] == "template_fallback" and "quota exceeded" in r["llm_error"]
    assert r["status"] == "pending_review" and r["draft"]


def test_long_or_reasoning_tickets_route_to_strong_model():
    assert drafting.pick_model("where is my order") == "cheap"
    assert drafting.pick_model("can you explain why I was charged twice") == "strong"
    assert drafting.pick_model("word " * 61) == "strong"


# --- escalation unit tests -------------------------------------------------

def test_angry_tone_signals():
    assert angry_tone("Thanks, that worked") == []
    assert "worst" in angry_tone("Worst airline ever")
    assert "!!!" in angry_tone("still waiting!!!")
    assert "caps" in angry_tone("WHY IS THIS STILL BROKEN")
    assert angry_tone("@AmericanAir @JetBlue flight AA100 from JFK") == []  # handles/codes, not shouting
    assert angry_tone("I hate waiting") == ["hate"]
    assert angry_tone("whatever") == []  # no substring false positives


def test_escalation_reasons_combine():
    doc = {"escalates_to_human": True}
    reasons = escalation_reasons("get_refund", 0.3, doc, "this is a scam", threshold=0.5)
    assert [r.split(":")[0] for r in reasons] == ["low_confidence", "risky_intent", "upset_customer"]
    assert escalation_reasons("track_order", 0.9, {"escalates_to_human": False}, "where is it") == []
    oos = escalation_reasons("edit_account", 0.9, {"escalates_to_human": False}, "app crashes",
                             similarity=0.4, floor=0.65)
    assert [r.split(":")[0] for r in oos] == ["out_of_scope"]


# --- UI and step-by-step explanation ---------------------------------------

def test_ui_page_is_served_without_em_dashes(client):
    r = client.get("/")
    assert r.status_code == 200 and "Support Reply Assistant" in r.text
    assert "—" not in r.text


@pytest.mark.parametrize("ticket", ["how do I reset my password?", "I want a refund",
                                    "the wifi on my flight was broken"])
def test_checks_explain_the_decision(client, ticket):
    r = client.post("/draft", json={"ticket": ticket}).json()
    assert [c["label"] for c in r["checks"]][:4] == [
        "How sure is the topic match?", "Have we seen a question like this before?",
        "Is it a sensitive request?", "Does the customer sound upset?"]
    assert r["escalated"] == any(c["to_human"] for c in r["checks"])
    for c in r["checks"]:
        assert "—" not in c["label"] + c["result"] + c["rule"] + (c["note"] or "")
    assert r["route"]["tier"] in ("cheap", "strong") and r["route"]["llm_used"] is False


def test_router_explanation_matches_pick_model(client):
    long = "please explain why my order was split into two parcels and charged separately"
    r = client.post("/draft", json={"ticket": long}).json()
    assert r["route"]["tier"] == drafting.pick_model(long) == "strong"
    assert "needs reasoning" in r["route"]["why"]


# --- tone model and tone-aware router ----------------------------------------

def test_user_reported_upset_message_goes_to_a_person_on_the_careful_model(client):
    msg = "My delivery was marked as delivered, but I never received my order. Do something."
    r = client.post("/draft", json={"ticket": msg}).json()
    upset = next(c for c in r["checks"] if c["label"] == "Does the customer sound upset?")
    assert upset["to_human"] and "order never arrived" in upset["result"] and "demands action" in upset["result"]
    assert r["status"] == "escalated" and any(x.startswith("upset_customer") for x in r["reasons"])
    assert r["route"]["tier"] == "strong" and "upset" in r["route"]["why"]


@pytest.mark.parametrize("msg", ["Third time asking. Nobody answers. Sort it out.",
                                 "Still waiting for my refund, two weeks now.",
                                 "Why was I charged twice? This is ridiculous!!!"])
def test_support_frustration_is_detected(client, msg):
    r = client.post("/draft", json={"ticket": msg}).json()
    assert next(c for c in r["checks"] if "upset" in c["label"])["to_human"]


@pytest.mark.parametrize("msg", ["I forgot my password and can't log in", "Do you ship to Canada?",
                                 "how soon can I expect my order?", "switch to premium account"])
def test_plain_problems_are_not_upset(client, msg):
    r = client.post("/draft", json={"ticket": msg}).json()
    assert not next(c for c in r["checks"] if "upset" in c["label"])["to_human"]


def test_sensitive_requests_use_the_careful_model(client):
    r = client.post("/draft", json={"ticket": "I want a refund"}).json()
    assert r["route"]["tier"] == "strong" and "money" in r["route"]["why"]
    calm = client.post("/draft", json={"ticket": "how do I reset my password?"}).json()
    assert calm["route"]["tier"] == "cheap"
