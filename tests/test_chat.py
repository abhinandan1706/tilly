"""Tests for the customer chat (POST /chat/send, GET /chat/{conversation}) and the agent
inbox (GET /agent/queue, POST /agent/{id}/send).

No real AI is called: FakeLLM stands in for it. TestClient runs background tasks right
after the response, so the AI's suggestion for the agent is already there when we look.
Run from customer-support-ai/:  .venv\\Scripts\\python -m pytest -q tests/test_chat.py
"""
import pytest
from fastapi.testclient import TestClient

from app.ai import AIChain
from app.handling import INSTANT_LIMIT
from app.local_llm import Reply, Status
from app.main import app
from app.policies import PolicySearch
from app.retrieval import Retriever
from app.store import Store

PROMO = ("Hi {{Customer Name}}, you can use one promo code per order [policy:offers#promo-codes]. "
         "A code can't be added once the order is placed [policy:offers#promo-codes]. Pebble & Pine Support")
NOT_RECEIVED = ("Hi {{Customer Name}}, sorry it hasn't turned up. Please check with your neighbours and building "
                "security, then contact us within 7 days of the delivery date [policy:shipping#not-received]. "
                "Pebble & Pine Support")
CONV = "conversation-0001"


class FakeLLM:
    model, where = "fake-qwen", "local"

    def __init__(self, reply="", connected=True):
        self.reply, self.connected, self.calls = reply, connected, []

    def status(self):
        return Status(self.connected, self.model, "connected" if self.connected else "not running", self.where)

    def mark_failed(self, why):
        self.connected = False

    def chat(self, system, user):
        self.calls.append(user)
        return Reply(self.reply, tokens=50, seconds=0.1, model=self.model, where=self.where)


@pytest.fixture(scope="module")
def search():
    return PolicySearch.from_disk(Retriever.from_disk().embedder)


@pytest.fixture
def client(search):
    def make(llm):
        app.state.store = Store(":memory:")
        app.state.policies = search
        app.state.ai = AIChain([llm])
        return TestClient(app)   # no "with": skips loading the other modes' models
    return make


def send(c, text, conv=CONV):
    res = c.post("/chat/send", json={"conversation": conv, "text": text})
    assert res.status_code == 200, res.text
    return res.json()


def test_simple_question_is_answered_instantly(client):
    c = client(FakeLLM(PROMO))
    b = send(c, "Can I use two promo codes?")
    assert b["delivery"] == "instant" and not b["waiting"] and b["replied_by"] == "ai"
    assert b["reply"].startswith("Hi there,") and "[policy:" not in b["reply"] and b["wait_text"] is None
    assert c.get("/agent/queue").json()["count"] == 0                  # no agent needed
    chat = c.get(f"/chat/{CONV}").json()["messages"]
    assert [m["reply"] for m in chat] == [b["reply"]]


def test_complex_message_goes_to_an_agent_who_approves_the_ai_suggestion(client):
    llm = FakeLLM(NOT_RECEIVED)
    c = client(llm)
    msg = "My delivery was marked as delivered, but I never received my order. Do something."
    b = send(c, msg)
    # The customer is told at once; the AI writes its suggestion after the answer.
    assert b["delivery"] == "agent" and b["waiting"] and b["wait_text"].startswith("An agent is replying")
    q = c.get("/agent/queue").json()
    assert q["count"] == 1
    item = q["waiting"][0]
    assert item["ticket"] == msg and not item["writing"] and item["suggestion"] == NOT_RECEIVED.replace(
        " [policy:shipping#not-received]", "")
    assert "passed the fact check" in item["suggestion_by"]
    assert item["why"] and all("below the limit" not in w for w in item["why"])
    # Approve: send the suggestion as it is (the page shows it with the name filled in).
    sent = c.post(f"/agent/{item['id']}/send", json={"text": item["suggestion"].replace("{{Customer Name}}", "there")})
    assert sent.status_code == 200
    assert c.get(f"/draft/{item['id']}").json()["status"] == "accepted"
    chat = c.get(f"/chat/{CONV}").json()["messages"]
    assert chat[0]["replied_by"] == "agent" and chat[0]["reply"].startswith("Hi there,") and not chat[0]["waiting"]
    assert c.get("/agent/queue").json()["count"] == 0
    # Answering twice is refused.
    assert c.post(f"/agent/{item['id']}/send", json={"text": "again"}).status_code == 409


def test_agent_can_edit_before_sending(client):
    c = client(FakeLLM(NOT_RECEIVED))
    send(c, "My delivery was marked as delivered, but I never received my order. Do something.")
    item = c.get("/agent/queue").json()["waiting"][0]
    c.post(f"/agent/{item['id']}/send", json={"text": "Hi, I've asked the courier and will update you today."})
    row = c.get(f"/draft/{item['id']}").json()
    assert row["status"] == "edited" and row["final_reply"].startswith("Hi, I've asked the courier")


def test_simple_but_above_the_instant_limit_is_checked_by_an_agent_first(client):
    c = client(FakeLLM(PROMO))
    b = send(c, "Why can I only use one promo code? Can I use two codes on one order?")
    assert b["delivery"] == "agent"
    item = c.get("/agent/queue").json()["waiting"][0]
    row = c.get(f"/draft/{item['id']}").json()
    assert INSTANT_LIMIT <= next(float(w.split("score ")[1].split()[0]) for w in row["reasons"] if w.startswith("Above"))
    assert row["status"] == "pending_review" and item["reason"] == "AI reply checked by an agent first"


def test_off_topic_message_gets_no_suggestion(client):
    llm = FakeLLM(PROMO)
    c = client(llm)
    send(c, "Can you recommend a good recipe for paneer?")
    item = c.get("/agent/queue").json()["waiting"][0]
    assert item["suggestion"] is None and not item["writing"] and llm.calls == []


def test_failed_fact_check_goes_to_an_agent_instead_of_the_customer(client):
    c = client(FakeLLM("One code per order, and 20% off today [policy:offers#promo-codes]."))
    b = send(c, "Can I use two promo codes?")
    assert b["delivery"] == "agent" and b["waiting"]
    item = c.get("/agent/queue").json()["waiting"][0]
    assert item["ai_text"] and "policy text" in item["suggestion_by"]
    assert any("fact check" in w for w in item["why"])


def test_without_an_ai_everything_goes_to_an_agent(client):
    c = client(FakeLLM(PROMO, connected=False))
    b = send(c, "Can I use two promo codes?")
    assert b["delivery"] == "agent"
    item = c.get("/agent/queue").json()["waiting"][0]
    assert item["reason"] == "The AI could not write a reply" and item["suggestion"]   # the policy text


def test_test_chat_messages_stay_out_of_the_agent_inbox(client):
    c = client(FakeLLM(NOT_RECEIVED))
    r = c.post("/shop/draft", json={"ticket": "My parcel says delivered but it never came. Sort it out!"}).json()
    assert r["delivery"] == "agent"
    assert c.get("/agent/queue").json()["count"] == 0
    assert c.post(f"/agent/{r['id']}/send", json={"text": "hi"}).status_code == 404


def test_chats_are_kept_apart(client):
    c = client(FakeLLM(PROMO))
    send(c, "Can I use two promo codes?", conv="conversation-aaaa")
    send(c, "Can I use two promo codes?", conv="conversation-bbbb")
    assert len(c.get("/chat/conversation-aaaa").json()["messages"]) == 1
    assert c.get("/chat/conversation-cccc").json()["messages"] == []


def test_bad_input_is_refused(client):
    c = client(FakeLLM(PROMO))
    assert c.post("/chat/send", json={"conversation": "short", "text": "hi"}).status_code == 422
    assert c.post("/chat/send", json={"conversation": "has spaces in it", "text": "hi"}).status_code == 422
    assert c.post("/chat/send", json={"conversation": CONV, "text": ""}).status_code == 422


def test_pages_are_served(client):
    c = client(FakeLLM(PROMO))
    for path, words in [("/chat", "Pebble &amp; Pine Support"), ("/agent", "Agent inbox"), ("/", "Test chat")]:
        res = c.get(path)
        assert res.status_code == 200 and words in res.text and res.headers["cache-control"] == "no-cache"


# Live chat: an agent takes over the customer's chat.

def test_agent_takes_over_a_chat_and_talks_to_the_customer(client):
    llm = FakeLLM(NOT_RECEIVED)
    c = client(llm)
    send(c, "My delivery was marked as delivered, but I never received my order. Do something.")
    send(c, "I want to talk to a human agent.")
    q = c.get("/agent/queue").json()
    assert q["count"] == 2 and q["live"] == []
    assert q["waiting"][1]["conversation"] == CONV and q["waiting"][1]["earlier"][0]["type"] == "customer"

    joined = c.post(f"/agent/chats/{CONV}/take-over")
    assert joined.status_code == 200 and joined.json()["unanswered"] == 2
    assert c.post(f"/agent/chats/{CONV}/take-over").status_code == 200        # twice is harmless
    q = c.get("/agent/queue").json()
    assert q["count"] == 0 and len(q["live"]) == 1 and q["live_waiting"] == 1  # the questions moved into the chat
    chat = c.get(f"/chat/{CONV}").json()
    assert chat["live"] and chat["waiting"]
    assert [e["type"] for e in chat["timeline"]][-1] == "note"

    # The agent's message answers both waiting questions and shows in the customer's chat.
    live = c.post(f"/agent/chats/{CONV}/send", json={"text": "Hi, I'm Priya. I'll sort out your refund now."}).json()
    assert live["unanswered"] == 0
    chat = c.get(f"/chat/{CONV}").json()
    assert not chat["waiting"] and chat["timeline"][-1] == {**chat["timeline"][-1], "type": "agent",
                                                            "text": "Hi, I'm Priya. I'll sort out your refund now."}
    assert all(m["reply"] is None and not m["waiting"] for m in chat["messages"])   # no reply shown twice
    rows = [c.get(f"/draft/{m['id']}").json() for m in chat["messages"]]
    assert {r["status"] for r in rows} == {"edited"}

    # While the agent is in the chat, new messages skip the AI and the wait text.
    calls = len(llm.calls)
    b = send(c, "Thanks. How long will it take?")
    assert b["delivery"] == "live" and b["wait_text"] is None and b["waiting"] and len(llm.calls) == calls
    assert c.get("/agent/queue").json()["live"][0]["unanswered"] == 1
    summary = c.get("/dashboard/summary").json()
    assert {"kind": "live", "label": "In a chat an agent took over", "count": 1} in summary["reasons"]


def test_hand_back_returns_the_chat_to_the_ai(client):
    c = client(FakeLLM(PROMO))
    send(c, "I want to talk to a human agent.")
    c.post(f"/agent/chats/{CONV}/take-over")
    send(c, "Are you there?")                                           # unanswered when the agent leaves
    assert c.post(f"/agent/chats/{CONV}/hand-back").status_code == 200
    assert c.post(f"/agent/chats/{CONV}/hand-back").status_code == 409  # already gone
    q = c.get("/agent/queue").json()
    assert q["live"] == [] and q["count"] == 2                          # unanswered messages back in the inbox
    chat = c.get(f"/chat/{CONV}").json()
    assert not chat["live"] and chat["timeline"][-1]["type"] == "note" and "left" in chat["timeline"][-1]["text"]
    assert send(c, "Can I use two promo codes?")["delivery"] == "instant"   # the AI answers again


def test_live_chat_rules(client):
    c = client(FakeLLM(PROMO))
    assert c.post("/agent/chats/conversation-none/take-over").status_code == 404      # no such chat
    assert c.post("/agent/chats/bad id/take-over").status_code in (404, 422)
    send(c, "I want to talk to a human agent.")
    assert c.post(f"/agent/chats/{CONV}/send", json={"text": "hi"}).status_code == 409   # not taken over yet
    c.post(f"/agent/chats/{CONV}/take-over")
    assert c.post(f"/agent/chats/{CONV}/send", json={"text": "   "}).status_code == 422
    # A test-chat message has no conversation, so it can never be taken over.
    r = c.post("/shop/draft", json={"ticket": "I want to talk to a human agent."}).json()
    assert "conversation" not in r or r.get("conversation") is None


def test_staff_pages_share_one_stylesheet(client):
    c = client(FakeLLM(PROMO))
    css = c.get("/static/app.css")
    assert css.status_code == 200 and "text/css" in css.headers["content-type"] and "--accent: #1f6b3a" in css.text
    for path in ("/", "/agent", "/dashboard"):
        assert '<link rel="stylesheet" href="/static/app.css">' in c.get(path).text


# A chat is one conversation: the AI sees what was said before, and greets only once.

def test_follow_up_gets_the_earlier_messages_and_no_second_greeting(client):
    llm = FakeLLM(PROMO)
    c = client(llm)
    send(c, "Can I use two promo codes?")
    assert "first reply in this chat" in llm.calls[0] and "Earlier in this chat" not in llm.calls[0]
    llm.reply = "No, one code per order [policy:offers#promo-codes]."
    b = send(c, "And can I use a promo code on a sale item?")
    prompt = llm.calls[-1]
    assert "Earlier in this chat" in prompt and "Customer: Can I use two promo codes?" in prompt
    assert "Pebble & Pine: Hi there, you can use one promo code per order" in prompt   # what the customer saw
    assert "do not greet the customer again" in prompt
    assert b["reply"] == "No, one code per order." and not b["reply"].startswith("Hi")


def test_policy_text_fallback_mid_chat_has_no_greeting():
    from app.policies import Section
    from app.policy_reply import excerpt_reply
    s = Section(id="returns#window", topic="returns", title="Returns window", text="Returns within 30 days.",
                person_only=False, questions=[])
    assert excerpt_reply(s).startswith("Hi {{Customer Name}}")
    assert not excerpt_reply(s, first=False).startswith("Hi") and "Support" not in excerpt_reply(s, first=False)


def test_test_chat_sends_its_history_too(client):
    llm = FakeLLM(PROMO)
    c = client(llm)
    r = c.post("/shop/draft", json={"ticket": "And on a sale item?", "history": [
        {"who": "customer", "text": "Can I use two promo codes?"}, {"who": "us", "text": "One code per order."}]})
    assert r.status_code == 200 and "Customer: Can I use two promo codes?" in llm.calls[-1]
