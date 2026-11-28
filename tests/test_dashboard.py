"""Tests for the manager's dashboard: the numbers it works out from the log, and its endpoints.

In the customer chat a simple question is answered instantly by the AI (status auto_sent,
escalated 0); everything else goes to an agent (escalated 1), waiting either to check the
AI's reply (pending_review) or to answer (escalated).

No models are loaded: rows are written straight into an in-memory log.
Run from customer-support-ai/:  .venv\\Scripts\\python -m pytest -q tests/test_dashboard.py
"""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.ai import AIChain
from app.dashboard import main_reason, period_window, summarize
from app.local_llm import Status
from app.main import app
from app.policies import STORE_NAME
from app.store import Store

NOW = datetime(2026, 11, 28, 6, 0, tzinfo=timezone.utc)


def row(id, minutes_ago, *, brand=STORE_NAME, escalated=False, reasons=(), status=None, mode="local_ai",
        draft="Hi {{Customer Name}}, ...", ticket=None, reviewed=False, latency_ms=12000.0, tokens=400):
    """One logged message, shaped like Store.rows() returns it."""
    created = NOW - timedelta(minutes=minutes_ago)
    return {"id": id, "created_at": created.isoformat(), "ticket": ticket or f"message {id}", "brand": brand,
            "intent": None, "confidence": 0.5, "escalated": escalated, "reasons": list(reasons),
            "status": status or ("escalated" if escalated else "pending_review"),
            "draft": draft, "model": "qwen3:8b" if mode == "local_ai" else mode, "mode": mode, "citations": [],
            "latency_ms": latency_ms, "llm_tokens": tokens if mode == "local_ai" else 0,
            "reviewed_at": created.isoformat() if reviewed else None, "final_reply": None, "reviewer_note": None}


EMERGENCY = 'Is it an emergency: Yes: a product may be unsafe or someone is hurt ("smoking")'
NOT_COVERED = "Do our policies cover it: No: best match is 27% alike (needs 40% or more)"
CALM = "Complexity score 0.05 is below the limit of 0.40"
ABOVE = ("Above the instant-reply limit: complexity score 0.25 is 0.20 or more, "
         "so an agent checks the AI's reply first")


@pytest.fixture
def rows():
    return [
        row(1, 30, reasons=[CALM], status="auto_sent"),                              # answered instantly by AI
        row(2, 20, escalated=True, reasons=[CALM, ABOVE], status="accepted", reviewed=True),  # agent approved AI's reply
        row(3, 10, escalated=True, reasons=[NOT_COVERED], mode=None, draft=None, ticket="do you sell tyres"),
        row(4, 5, escalated=True, reasons=[EMERGENCY], mode="policy_excerpt"),       # urgent, newest
        row(5, 60 * 24 * 3, brand=None, escalated=True, reasons=["low_confidence: best help doc scored 0.31 < 0.50"],
            mode=None, draft=None),                                                  # general mode, 3 days old
        row(6, 60 * 24 * 3, brand="AmazonHelp", mode="brand_template"),             # Amazon mode, past reply
    ]


def test_counts_and_shares_for_the_period(rows):
    s = summarize(rows, NOW, "7d")
    c = s["counts"]
    assert (c["messages"], c["by_ai"], c["to_person"], c["urgent"]) == (6, 2, 4, 1)
    assert c["ai_written"] == 2                 # the Amazon past reply is a draft, but not written by an AI
    assert s["share_by_ai"] == round(2 / 6, 4)
    assert s["approval_rate"] == 1.0 and c["ai_reviewed"] == 1
    assert s["ai"]["replies"] == 2 and s["ai"]["median_seconds"] == 12.0 and s["ai"]["tokens"] == 800


def test_today_leaves_out_older_messages_and_compares_with_the_day_before(rows):
    s = summarize(rows, NOW, "today")
    assert s["counts"]["messages"] <= 4         # the two 3-day-old messages are out
    assert s["compared_with"] == "yesterday"
    assert s["changes"]["messages"] is None     # nothing yesterday, so no change to show


def test_change_against_the_period_before():
    old = [row(i, 60 * 24 * 10, reasons=[CALM]) for i in range(1, 3)]     # 2 messages 10 days ago
    new = [row(i, 60, reasons=[CALM]) for i in range(3, 6)]                # 3 messages this week
    assert summarize(old + new, NOW, "7d")["changes"]["messages"] == 0.5


def test_urgent_messages_wait_at_the_top_whatever_the_period(rows):
    s = summarize(rows, NOW, "today")
    waiting = s["waiting_person"]
    assert [w["id"] for w in waiting] == [4, 5, 3]   # urgent first, then oldest first (5 is 3 days old)
    assert waiting[0]["urgent"] and waiting[0]["reason"] == "Emergency"
    assert s["need_person"] == 3
    assert [w["id"] for w in s["waiting_approval"]] == [6]


def test_reasons_from_every_mode_are_sorted_into_plain_kinds(rows):
    assert main_reason(rows[2]) == "not_covered"
    assert main_reason(rows[4]) == "not_covered"      # general mode's low_confidence
    assert main_reason(rows[3]) == "emergency"
    assert main_reason(rows[0]) is None               # the AI got it: "below the limit" is not a hand-over reason
    assert main_reason(rows[1]) == "check_first"      # simple, but above the instant-reply limit
    assert main_reason(row(9, 1, escalated=True, reasons=["upset_customer: sounds annoyed"])) == "complex"


def test_insight_names_the_biggest_reason_with_examples(rows):
    s = summarize(rows, NOW, "7d")
    ins = s["insight"]
    assert ins["kind"] == "not_covered" and ins["count"] == 2 and ins["of"] == 4
    assert "do you sell tyres" in ins["examples"]
    assert "Adding a policy" in ins["text"]
    assert s["reasons"][0] == {"kind": "not_covered", "label": "Not covered by our help content", "count": 2}


def test_filter_by_assistant(rows):
    s = summarize(rows, NOW, "all", "general")
    assert s["counts"]["messages"] == 1 and s["need_person"] == 1
    assert summarize(rows, NOW, "all", "amazon")["counts"]["by_ai"] == 1


def test_nothing_logged_yet():
    s = summarize([], NOW, "today")
    assert s["counts"]["messages"] == 0 and s["share_by_ai"] is None and s["insight"] is None
    assert s["oldest_wait_seconds"] is None and s["activity"] == []


def test_period_windows():
    assert period_window("all", NOW) == (None, None)
    start, before = period_window("7d", NOW)
    assert NOW - start == timedelta(days=7) and start - before == timedelta(days=7)


# Endpoints


class FakeAI:
    model, where = "fake-qwen", "local"

    def status(self):
        return Status(True, self.model, "connected", self.where)


@pytest.fixture
def client():
    app.state.store = Store(":memory:")
    app.state.ai = AIChain([FakeAI()])
    return TestClient(app)   # no "with": the slow model loading at startup is skipped


def add(store, **kw):
    base = dict(ticket="Is shipping free?", brand=STORE_NAME, intent="shipping#charges", confidence=0.6,
                status="pending_review", escalated=1, reasons=[CALM, ABOVE], draft="Hi, shipping is free over ₹999.",
                model="fake-qwen", mode="local_ai", citations=["shipping#charges"], latency_ms=9000.0, llm_tokens=300,
                channel="customer", conversation="test-conversation-1", delivery="agent")
    return store.add(**{**base, **kw})


def test_dashboard_page_is_served(client):
    res = client.get("/dashboard")
    assert res.status_code == 200 and "Manager dashboard" in res.text
    assert res.headers["cache-control"] == "no-cache"


def test_summary_updates_after_a_person_takes_over_and_a_draft_is_approved(client):
    store = app.state.store
    drafted = add(store)
    urgent = add(store, ticket="The kettle is smoking", status="escalated", escalated=1, reasons=[EMERGENCY],
                 draft=None, mode=None, model=None)

    s = client.get("/dashboard/summary", params={"period": "today"}).json()
    assert s["need_person"] == 1 and s["waiting_person"][0]["urgent"]
    assert s["waiting_approval_count"] == 1
    assert s["ai"]["models"] == [{"model": "fake-qwen", "where": "local", "connected": True, "note": "connected"}]
    assert s["latest_id"] == urgent

    # Take over: the person's own reply. Approve: the AI's draft as written.
    assert client.post(f"/draft/{urgent}/review", json={"action": "edit", "edited_reply": "We are on it."}).status_code == 200
    assert client.post(f"/draft/{drafted}/review", json={"action": "accept"}).status_code == 200

    s = client.get("/dashboard/summary").json()
    assert s["need_person"] == 0 and s["waiting_approval_count"] == 0
    assert s["approval_rate"] == 1.0
    assert [a["status_label"] for a in s["activity"]] == ["Answered by an agent", "Approved by an agent"]


def test_test_chat_messages_never_reach_the_dashboard(client):
    store = app.state.store
    add(store, channel="test")                       # typed in the admin's test chat
    add(store, ticket="A real customer question")    # typed in the customer chat
    s = client.get("/dashboard/summary", params={"period": "all"}).json()
    assert s["counts"]["messages"] == 1
    assert [a["ticket"] for a in s["activity"]] == ["A real customer question"]


def test_summary_rejects_unknown_filters(client):
    assert client.get("/dashboard/summary", params={"period": "forever"}).status_code == 422
    assert client.get("/dashboard/summary", params={"assistant": "nobody"}).status_code == 422
