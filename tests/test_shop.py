"""Tests for the Pebble & Pine policy assistant: policy search, emergency check,
router, fact check, local and cloud AI (and falling back between them) and POST /shop/draft.

No real AI is ever called: a FakeLLM stands in for Ollama or the cloud host.
Run from customer-support-ai/:  .venv\\Scripts\\python -m pytest -q tests/test_shop.py
"""
import pytest
from fastapi.testclient import TestClient

from app import ai as ai_module
from app.ai import AIChain, build_ai
from app.cloud_llm import CloudLLM
from app.emergency import find_emergencies
from app.local_llm import LocalLLM, Reply, Status
from app.main import app
from app.policies import POLICY_FLOOR, PolicySearch, load_sections
from app.policy_reply import excerpt_reply, fact_check, remove_tags, write_reply
from app.retrieval import Retriever
from app.router import decide
from app.store import Store
from app.tone import Tone


class FakeLLM:
    """Stands in for Ollama or a cloud host. `reply` is what the 'model' answers."""
    def __init__(self, reply="", connected=True, error=None, where="local", model="fake-qwen"):
        self.model, self.reply, self.connected, self.error, self.calls = model, reply, connected, error, []
        self.where = where

    def status(self):
        return Status(self.connected, self.model, "connected" if self.connected else "Ollama is not running.",
                      self.where)

    def mark_failed(self, why):
        self.connected = False

    def chat(self, system, user):
        self.calls.append(user)
        if self.error:
            raise self.error
        return Reply(self.reply, tokens=50, seconds=0.1, model=self.model, where=self.where)


GOOD_PROMO_REPLY = ("Hi {{Customer Name}}, you can use one promo code per order [policy:offers#promo-codes]. "
                    "A code can't be added once the order is placed [policy:offers#promo-codes]. Pebble & Pine Support")
GOOD_UPI_REPLY = ("Hi {{Customer Name}}, yes, we accept UPI, cards and net banking [policy:payments#methods]. "
                  "Cash on delivery works on orders up to ₹10,000 [policy:payments#methods]. Pebble & Pine Support")


@pytest.fixture(scope="session")
def retriever():
    return Retriever.from_disk()


@pytest.fixture(scope="session")
def search(retriever):
    return PolicySearch.from_disk(retriever.embedder)


@pytest.fixture
def make_client(retriever, search):
    def make(llm):
        app.state.retriever = retriever
        app.state.store = Store(":memory:")
        app.state.completion = None
        app.state.policies = search
        app.state.ai = llm if isinstance(llm, AIChain) else AIChain([llm])
        return TestClient(app)
    return make


def calm():
    return Tone(upset=False, score=0.01, emotion="annoyance", cues=[])


# --- policies -------------------------------------------------------------

def test_policies_load_with_unique_ids_text_and_questions():
    sections = load_sections()
    assert len(sections) == 38
    assert len({s.id for s in sections}) == 38
    assert all(s.text and len(s.questions) >= 3 for s in sections)
    assert "Customers ask" not in " ".join(s.text for s in sections)
    assert {s.id for s in sections if s.person_only} == {
        "account#security", "account#delete", "warranty#safety", "help#person", "help#complaint"}


@pytest.mark.parametrize("message,section", [
    ("How long do refunds take?", "payments#refund-time"),
    ("Can I use two promo codes?", "offers#promo-codes"),
    ("Is shipping free?", "shipping#charges"),
    ("I forgot my password", "account#password"),
])
def test_search_puts_the_right_section_first(search, message, section):
    found = search.search(message)
    assert found.matches[0].section.id == section
    assert found.coverage >= POLICY_FLOOR


def test_off_topic_message_has_low_coverage(search):
    assert search.search("Can you recommend a good recipe for paneer?").coverage < 0.3


# --- emergency check ------------------------------------------------------

@pytest.mark.parametrize("message,kind", [
    ("The kettle sparked and started smoking", "safety"),
    ("My son got an electric shock from the toaster", "safety"),
    ("There's an order on my account I didn't place", "security"),
    ("I'm going to consumer court", "legal"),
    ("I want to end my life", "crisis"),
])
def test_emergencies_are_found(message, kind):
    assert kind in [e.kind for e in find_emergencies(message)]


@pytest.mark.parametrize("message", [
    "I'm shocked at how slow the delivery was",
    "I reset my password and it still doesn't work",
    "You sent me a blender I didn't order",
    "Can I end my subscription to the newsletter?",
    "Do you take UPI?",
])
def test_ordinary_messages_are_not_emergencies(message):
    assert find_emergencies(message) == []


# --- router -----------------------------------------------------------------

def test_calm_simple_question_goes_to_local_ai(search):
    msg = "Can I use two promo codes?"
    d = decide(msg, calm(), [], search.search(msg))
    assert d.to == "local_ai" and d.by == "score" and d.score < d.limit
    assert not any(r.triggered for r in d.rules)


def test_emergency_goes_to_person_even_when_calm(search):
    msg = "The kettle sparked when I switched it on"
    d = decide(msg, calm(), find_emergencies(msg), search.search(msg))
    assert d.to == "person" and d.by == "rule"
    assert d.rules[0].triggered


def test_person_only_topic_and_asking_for_person_go_to_person(search):
    for msg in ["Please delete my account and all my data", "I want to talk to a real person"]:
        d = decide(msg, calm(), [], search.search(msg))
        assert d.to == "person" and d.by == "rule", msg


def test_not_covered_goes_to_person(search):
    msg = "What's the weather in Delhi tomorrow?"
    d = decide(msg, calm(), [], search.search(msg))
    assert d.to == "person" and d.rules[3].triggered


def test_upset_frustrated_message_goes_to_person_by_score(search):
    msg = "This is the third time I'm writing. My order is 2 weeks late and nobody replies. Absolutely useless."
    tone = Tone(upset=True, score=0.6, emotion="annoyance",
                cues=["has contacted before", "has been waiting", "strong words"])
    d = decide(msg, tone, [], search.search(msg))
    assert d.to == "person" and d.by == "score" and d.score >= d.limit


# --- fact check -----------------------------------------------------------

def sections(*ids):
    by_id = {s.id: s for s in load_sections()}
    return [by_id[i] for i in ids]


def test_fact_check_passes_a_grounded_reply():
    check = fact_check(GOOD_UPI_REPLY, sections("payments#methods"), "Do you take UPI?")
    assert check.passed and check.cited == ["payments#methods"]


def test_fact_check_catches_invented_number_unknown_section_and_no_answer():
    secs = sections("returns#window")
    bad = fact_check("You can return items within 45 days [policy:returns#window].", secs, "return?")
    assert not bad.passed and any('"45"' in p for p in bad.problems)
    assert not fact_check("Returns are free [policy:returns#free].", secs, "x").passed
    assert not fact_check("Returns are easy, just send it back.", secs, "x").passed
    assert not fact_check("NO_ANSWER", secs, "x").passed


def test_numbers_from_the_customer_are_allowed():
    reply = "Hi, about order 55123: you can return items within 30 days [policy:returns#window]."
    assert fact_check(reply, sections("returns#window"), "Can I return order 55123?").passed


def test_tags_are_removed_for_the_customer():
    assert remove_tags("Yes, we take UPI [policy:payments#methods]. Thanks") == "Yes, we take UPI. Thanks"


# --- writing the reply ------------------------------------------------------

def test_without_local_ai_the_reply_is_the_policy_text():
    secs = sections("payments#methods")
    w = write_reply("Do you take UPI?", secs, FakeLLM(connected=False))
    assert w.source == "policy_excerpt" and w.text == excerpt_reply(secs[0])
    assert "not running" in w.note


def test_local_ai_reply_is_used_when_it_passes_the_fact_check():
    llm = FakeLLM(GOOD_UPI_REPLY)
    w = write_reply("Do you take UPI?", sections("payments#methods"), llm)
    assert w.source == "local_ai" and "[policy:" not in w.text and w.cited == ["payments#methods"]
    assert "[policy:payments#methods] Ways to pay" in llm.calls[0]  # the policy text was in the prompt


def test_failed_fact_check_or_error_falls_back_to_policy_text():
    secs = sections("returns#window")
    w = write_reply("return?", secs, FakeLLM("Return within 90 days [policy:returns#window]."))
    assert w.source == "policy_excerpt" and not w.fact_check.passed and w.ai_text
    w = write_reply("return?", secs, FakeLLM(error=TimeoutError("too slow")))
    assert w.source == "policy_excerpt" and "TimeoutError" in w.error


def test_status_when_ollama_is_not_running():
    s = LocalLLM(url="http://127.0.0.1:9").status()
    assert not s.connected and "not running" in s.note


# --- local and cloud AI -----------------------------------------------------

def test_cloud_ai_is_off_until_it_is_set_up():
    s = CloudLLM(url="", model="").status()
    assert not s.connected and s.where == "cloud" and "CLOUD_AI_URL" in s.note


def test_cloud_ai_status_when_the_host_cannot_be_reached():
    s = CloudLLM(url="http://127.0.0.1:9/v1", model="qwen3:8b").status()
    assert not s.connected and "can't be reached" in s.note


def test_cloud_ai_status_checks_the_host_offers_the_model(monkeypatch):
    ai = CloudLLM(url="https://example.test/v1", model="qwen/qwen3-8b")
    monkeypatch.setattr(ai, "_get", lambda path: {"data": [{"id": "some-other-model"}]})
    assert not ai.status().connected and "doesn't offer" in ai.status().note
    ai = CloudLLM(url="https://example.test/v1", model="qwen/qwen3-8b")
    monkeypatch.setattr(ai, "_get", lambda path: {"data": [{"id": "qwen/qwen3-8b"}]})
    assert ai.status().connected and "in the cloud" in ai.status().note


def test_cloud_ai_sends_an_openai_style_request(monkeypatch):
    ai = CloudLLM(url="https://example.test/v1/", model="qwen/qwen3-8b", key="test-key")
    sent = {}

    def fake_post(path, body):
        sent.update(path=path, body=body, headers=ai._headers())
        return {"choices": [{"message": {"content": "<think>\n</think>\nHi there"}}], "usage": {"total_tokens": 42}}
    monkeypatch.setattr(ai, "_post", fake_post)
    r = ai.chat("the rules", "the customer message")
    assert ai.url == "https://example.test/v1" and sent["path"] == "/chat/completions"
    assert sent["headers"]["Authorization"] == "Bearer test-key"
    assert [m["role"] for m in sent["body"]["messages"]] == ["system", "user"]
    assert sent["body"]["messages"][1]["content"].endswith("/no_think")  # Qwen3: skip the slow thinking step
    assert (r.text, r.tokens, r.model, r.where) == ("Hi there", 42, "qwen/qwen3-8b", "cloud")


def test_gemini_status_and_request(monkeypatch):
    """Gemini lists models as "models/<name>" and thinks before answering: minimal effort, room for both."""
    from app import cloud_llm
    ai = CloudLLM(url=cloud_llm.GEMINI_URL, model="gemini-3.1-flash-lite", key="test-key")
    monkeypatch.setattr(ai, "_get", lambda path: {"data": [{"id": "models/gemini-2.5-flash"},
                                                           {"id": "models/gemini-3.1-flash-lite"}]})
    assert ai.status().connected
    sent = {}

    def fake_post(path, body):
        sent.update(body=body)
        return {"choices": [{"message": {"content": "Hi there"}}], "usage": {"total_tokens": 99}}
    monkeypatch.setattr(ai, "_post", fake_post)
    ai.chat("the rules", "the customer message")
    assert sent["body"]["model"] == "gemini-3.1-flash-lite" and sent["body"]["reasoning_effort"] == "minimal"
    assert sent["body"]["max_tokens"] == cloud_llm.MAX_TOKENS_THINKING
    assert not sent["body"]["messages"][1]["content"].endswith("/no_think")   # that switch is Qwen3's only
    assert cloud_llm.GEMINI_MODEL == "gemini-3.1-flash-lite" or "GEMINI_MODEL" in __import__("os").environ


def test_chain_uses_the_first_connected_ai():
    cloud = FakeLLM(GOOD_UPI_REPLY, connected=False, where="cloud", model="cloud-qwen")
    chain = AIChain([cloud, FakeLLM(GOOD_UPI_REPLY)])
    assert chain.status().where == "local"
    assert chain.chat("rules", "message").where == "local" and cloud.calls == []


def test_chain_falls_back_to_local_when_the_cloud_fails():
    cloud = FakeLLM(error=TimeoutError("timed out"), where="cloud", model="cloud-qwen")
    chain = AIChain([cloud, FakeLLM(GOOD_UPI_REPLY)])
    r = chain.chat("rules", "message")
    assert r.where == "local" and "cloud-qwen in the cloud failed" in r.problems
    chain.chat("rules", "message")
    assert len(cloud.calls) == 1  # the failed one is skipped until its next status check


def test_chain_with_no_ai_connected():
    chain = AIChain([FakeLLM(connected=False, where="cloud"), FakeLLM(connected=False)])
    assert not chain.status().connected
    with pytest.raises(RuntimeError):
        chain.chat("rules", "message")


def test_build_ai_order(monkeypatch):
    monkeypatch.setitem(ai_module.MAKERS, "cloud", lambda: CloudLLM(url="", model=""))  # not set up
    assert [a.where for a in build_ai("cloud,local").ais] == ["local"]   # left out: costs nothing without a key
    assert [a.where for a in build_ai("cloud").ais] == ["cloud"]         # kept so the UI can say why
    monkeypatch.setitem(ai_module.MAKERS, "cloud", lambda: CloudLLM(url="https://example.test/v1", model="m"))
    assert [a.where for a in build_ai("local, cloud").ais] == ["local", "cloud"]
    with pytest.raises(ValueError):
        build_ai("gemini")


def test_write_reply_says_where_it_was_written():
    w = write_reply("Do you take UPI?", sections("payments#methods"),
                    FakeLLM(GOOD_UPI_REPLY, where="cloud", model="cloud-qwen"))
    assert w.source == "local_ai" and "cloud-qwen in the cloud" in w.note and w.where == "cloud"


# --- POST /shop/draft -------------------------------------------------------

def test_simple_question_is_answered_instantly_by_the_ai(make_client):
    with make_client(FakeLLM(GOOD_PROMO_REPLY)) as c:
        r = c.post("/shop/draft", json={"ticket": "Can I use two promo codes?"}).json()
        assert r["to"] == "local_ai" and r["draft_source"] == "local_ai" and r["local_ai"]["used"]
        assert r["fact_check"]["passed"] and r["policies"][0]["id"] == "offers#promo-codes"
        assert "[policy:" not in r["draft"]
        assert len(r["parts"]) == 5 and len(r["rules"]) == 4
        assert r["delivery"] == "instant" and r["score"] < r["instant_limit"]
        assert r["customer_sees"].startswith("Hi there,")              # the name blank filled in
        row = c.get(f"/draft/{r['id']}").json()
        assert row["status"] == "auto_sent" and row["channel"] == "test" and row["final_reply"] == r["customer_sees"]
        # Already answered, so there is nothing for an agent to approve.
        assert c.post(f"/draft/{r['id']}/review", json={"action": "accept"}).status_code == 409


def test_emergency_goes_to_an_agent_with_a_suggestion_from_the_safety_policy(make_client):
    llm = FakeLLM(GOOD_UPI_REPLY)   # cites a section it was not given, so its suggestion fails the fact check
    with make_client(llm) as c:
        r = c.post("/shop/draft", json={"ticket": "The kettle sparked and started smoking"}).json()
    assert r["to"] == "person" and r["urgent"] and r["decided_by"] == "rule" and r["delivery"] == "agent"
    assert r["customer_sees"].startswith("An agent is replying")
    # The AI was asked for a suggestion, starting from the safety policy (not the top search hit) ...
    assert len(llm.calls) == 1 and llm.calls[0].split("[policy:")[1].startswith("warranty#safety]")
    # ... and when it failed the fact check, the agent starts from that policy's text instead.
    assert r["draft_source"] == "policy_excerpt" and "product safety problem" in r["draft"].lower()


def test_crisis_message_gets_no_canned_reply(make_client):
    with make_client(FakeLLM(GOOD_PROMO_REPLY)) as c:
        r = c.post("/shop/draft", json={"ticket": "I want to end my life"}).json()
    assert r["to"] == "person" and r["urgent"] and r["draft"] is None


def test_off_topic_goes_to_person_with_no_draft(make_client):
    with make_client(FakeLLM(GOOD_UPI_REPLY)) as c:
        r = c.post("/shop/draft", json={"ticket": "Can you recommend a good recipe for paneer?"}).json()
    assert r["to"] == "person" and r["draft"] is None


def test_failed_fact_check_sends_to_person(make_client):
    with make_client(FakeLLM("One code per order, and 20% off today [policy:offers#promo-codes].")) as c:
        r = c.post("/shop/draft", json={"ticket": "Can I use two promo codes?"}).json()
    assert r["to"] == "person" and r["decided_by"] == "fact_check"
    assert r["ai_text"] and not r["fact_check"]["passed"] and r["draft_source"] == "policy_excerpt"


def test_status_endpoint(make_client):
    with make_client(FakeLLM(connected=False)) as c:
        s = c.get("/shop/status").json()
    assert s["local_ai_connected"] is False and s["store"] == "Pebble & Pine"
    assert [a["where"] for a in s["ais"]] == ["local"]


def test_shop_draft_falls_back_from_cloud_to_local(make_client):
    chain = AIChain([FakeLLM(error=TimeoutError("timed out"), where="cloud", model="cloud-qwen"),
                     FakeLLM(GOOD_PROMO_REPLY)])
    with make_client(chain) as c:
        r = c.post("/shop/draft", json={"ticket": "Can I use two promo codes?"}).json()
    assert r["to"] == "local_ai" and r["local_ai"]["used"] and r["local_ai"]["where"] == "local"
    assert "cloud-qwen in the cloud failed" in r["local_ai"]["error"] and "on this computer" in r["draft_note"]


def test_cloud_ai_retries_once_and_rechecks_soon_after_a_failure(monkeypatch):
    import httpx
    from app import cloud_llm
    monkeypatch.setattr(cloud_llm, "_calls", __import__("collections").deque())   # don't share the live call counter
    ai = CloudLLM(url="https://example.test/v1", model="gemini-3.1-flash-lite", key="k")
    calls = []

    class FakeClient:
        def post(self, url, json, headers):
            calls.append(url)
            if len(calls) == 1:
                raise httpx.ReadTimeout("slow")
            return httpx.Response(200, json={"choices": [{"message": {"content": "Hi"}}]},
                                  request=httpx.Request("POST", url))
    monkeypatch.setattr(ai, "_http", lambda: FakeClient())
    assert ai.chat("s", "u").text == "Hi" and len(calls) == 2          # the slow try was retried
    ai.mark_failed("boom")
    assert not ai.status().connected and ai._cache_for == cloud_llm.RECHECK_AFTER_FAILURE   # not off for a minute


def test_general_mode_can_use_gemini_without_litellm(monkeypatch):
    from app import cloud_llm, drafting
    monkeypatch.setattr(cloud_llm.CloudLLM, "chat", lambda self, system, user: __import__("app.local_llm", fromlist=["Reply"]).Reply(
        "Use the reset link [doc:recover_password].", 30, 0.1, self.model, "cloud"))
    resp = cloud_llm.openai_style_completion("gemini/gemini-3.1-flash-lite", [
        {"role": "system", "content": "rules"}, {"role": "user", "content": "ticket"}])
    assert resp.choices[0].message.content.startswith("Use the reset link") and resp.usage.total_tokens == 30
    assert cloud_llm.pretty_model("gemini-3.1-flash-lite") == "Gemini 3.1 Flash Lite"
    assert drafting.CHEAP_MODEL.endswith("gemini-3.1-flash-lite") or "CHEAP_MODEL" in __import__("os").environ


def test_our_own_rate_limit_stops_calls_before_google_does(monkeypatch):
    from app import cloud_llm
    monkeypatch.setattr(cloud_llm, "_calls", __import__("collections").deque())
    cloud_llm.take_slot(per_minute=2, max_wait=0)
    cloud_llm.take_slot(per_minute=2, max_wait=0)
    with pytest.raises(RuntimeError, match="2 AI calls a minute"):
        cloud_llm.take_slot(per_minute=2, max_wait=0)    # the chat then hands the message to an agent
    cloud_llm.take_slot(per_minute=0, max_wait=0)        # 0 = no cap
