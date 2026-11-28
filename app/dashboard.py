"""The manager's dashboard: what the support assistant is doing, updated live.

  GET /dashboard           the page (app/static/dashboard.html)
  GET /dashboard/summary   its data, worked out from the SQLite log (app/store.py)

Only messages from the customer chat (channel "customer") are counted; the admin's
test chat (channel "test") never shows here. The page asks for /dashboard/summary
every few seconds, so new messages show up without reloading. Agents answer in the
agent inbox (app/chat.py, /agent); the dashboard links there.

Nothing here changes how messages are handled; it only reads the log.
"""
from __future__ import annotations

import statistics
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from .cloud_llm import pretty_model
from .policies import STORE_NAME
from .retrieval import ROOT

router = APIRouter(tags=["Manager dashboard"])
PAGE = ROOT / "app" / "static" / "dashboard.html"
Period = Literal["today", "7d", "30d", "all"]
Assistant = Literal["all", "shop", "general", "amazon"]

ASSISTANT_NAMES = {"shop": "Store policies", "general": "General help", "amazon": "Amazon replies"}
PERIOD_NAMES = {"today": "Today", "7d": "Last 7 days", "30d": "Last 30 days", "all": "All time"}
AI_MODES = ("local_ai", "llm", "brand_llm")   # draft modes where an AI model wrote the reply
COMPARED_WITH = {"today": "yesterday", "7d": "the 7 days before", "30d": "the 30 days before"}

# Why a message went to a person, sorted into a few plain kinds. The store mode writes
# sentences, the other two modes write "key: details"; both are matched by how they start.
REASON_KINDS = [
    ("emergency", "Emergency", ("Is it an emergency",)),
    ("person_only", "Topic only a person handles", ("Is the topic one only a person handles", "risky_intent")),
    ("asked_person", "Asked for a person", ("Does the customer ask for a person",)),
    ("not_covered", "Not covered by our help content", ("Do our policies cover it", "low_confidence", "out_of_scope")),
    ("complex", "Too complex or upset for the AI", ("Complexity score", "upset_customer", "angry_tone")),
    ("fact_check", "AI reply failed the fact check", ("The AI's reply failed the fact check", "ungrounded_draft")),
    ("follow_up", "Likely to need more than one reply", ("likely_follow_up",)),
    # Customer chat (app/handling.py): simple enough for the AI, but an agent checks or answers.
    ("check_first", "AI reply checked by an agent first", ("Above the instant-reply limit",)),
    ("needs_details", "Needs details only an agent has", ("The reply needs details only an agent has",)),
    ("no_ai", "The AI could not write a reply", ("The AI could not write a reply",)),
    ("live", "In a chat an agent took over", ("An agent has taken over this chat",)),
]
KIND_LABEL = {k: label for k, label, _ in REASON_KINDS}

INSIGHT = {
    "not_covered": "were about something our help content doesn't cover. Adding a policy for these "
                   "would let the AI draft them.",
    "complex": "were too complex or too upset for the AI. These need a person by design.",
    "emergency": "were emergencies (safety, account security, legal or a crisis). They always go to a person first.",
    "person_only": "were about topics only a person handles, such as account security, deleting an account or complaints.",
    "asked_person": "came from customers who asked for a person.",
    "fact_check": "had an AI reply that failed the fact check. Check the policies those questions use.",
    "follow_up": "looked likely to need more than one reply.",
    "check_first": "were simple enough for the AI but above the instant-reply limit, so an agent checked the "
                   "AI's reply first. If agents mostly approve these unchanged, the limit could go up.",
    "needs_details": "needed details only an agent has, such as an order number.",
    "no_ai": "went to an agent because the AI could not write a reply. Check that the AI is running.",
    "live": "were sent in chats an agent had taken over, so the agent answered them directly.",
}

STATUS_LABEL = {"pending_review": "Waiting for approval", "escalated": "Waiting for an agent",
                "accepted": "Approved by an agent", "edited": "Answered by an agent", "rejected": "Rejected",
                "auto_sent": "Answered instantly by AI"}


def assistant_of(row: dict) -> str:
    if row["brand"] == STORE_NAME:
        return "shop"
    return "general" if not row["brand"] else "amazon"


def reason_kind(reason: str) -> str | None:
    for kind, _, starts in REASON_KINDS:
        if reason.startswith(starts):
            return kind
    return None


def main_reason(row: dict) -> str | None:
    """The first reason that explains a hand-over (the store mode also logs why the AI got it)."""
    for reason in row["reasons"]:
        kind = reason_kind(reason)
        if kind and not (kind == "complex" and "below the limit" in reason):
            return kind
    return None


def is_urgent(row: dict) -> bool:
    return any(reason_kind(r) == "emergency" for r in row["reasons"])


def period_window(period: str, now: datetime) -> tuple[datetime | None, datetime | None]:
    """(start of this period, start of the period before it), in UTC. None = no limit."""
    if period == "all":
        return None, None
    if period == "today":
        local = now.astimezone()
        start = local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        return start, start - timedelta(days=1)
    days = 7 if period == "7d" else 30
    return now - timedelta(days=days), now - timedelta(days=2 * days)


def _when(row: dict) -> datetime:
    return datetime.fromisoformat(row["created_at"])


def _order(row: dict) -> tuple[datetime, int]:
    """Sort key: time, then id, so two messages logged in the same millisecond keep their order."""
    return _when(row), row["id"]


def _change(cur: int, prev: int | None) -> float | None:
    """Change against the period before, as a fraction; None when there is nothing to compare with."""
    return round((cur - prev) / prev, 4) if prev else None


def _counts(rows: list[dict]) -> dict:
    to_person = [r for r in rows if r["escalated"]]    # an agent replies
    # Agents' answers to messages where the AI had suggested a reply: sent as it was, or changed.
    ai_reviewed = [r for r in to_person if r["reviewed_at"] and r["mode"] in AI_MODES]
    return {
        "messages": len(rows),
        "by_ai": len(rows) - len(to_person),            # answered instantly by the AI
        "ai_written": sum(r["mode"] in AI_MODES for r in rows),   # replies or suggestions the AI wrote
        "to_person": len(to_person),
        "urgent": sum(is_urgent(r) for r in rows),
        "ai_reviewed": len(ai_reviewed),
        "ai_approved": sum(r["status"] == "accepted" for r in ai_reviewed),
        "ai_edited": sum(r["status"] == "edited" for r in ai_reviewed),
        "ai_rejected": sum(r["status"] == "rejected" for r in ai_reviewed),
    }


def _item(row: dict, now: datetime) -> dict:
    kind = main_reason(row)
    return {
        "id": row["id"], "ticket": row["ticket"], "assistant": ASSISTANT_NAMES[assistant_of(row)],
        "waited_seconds": max(0, round((now - _when(row)).total_seconds())),
        "urgent": is_urgent(row), "reason": KIND_LABEL.get(kind, "") if row["escalated"] else "",
        "draft": row["draft"], "written_by_ai": row["mode"] in AI_MODES,
        "model": pretty_model(row["model"]) if row["mode"] in AI_MODES else row["model"], "status": row["status"], "status_label": STATUS_LABEL.get(row["status"], row["status"]),
        "went_to": "urgent" if is_urgent(row) else ("person" if row["escalated"] else "ai"),
        "created_at": row["created_at"],
    }


def summarize(rows: list[dict], now: datetime, period: str = "today", assistant: str = "all",
              ais: list[dict] | None = None) -> dict:
    """Everything the dashboard shows, from the logged rows."""
    if assistant != "all":
        rows = [r for r in rows if assistant_of(r) == assistant]
    start, prev_start = period_window(period, now)
    cur = [r for r in rows if start is None or _when(r) >= start]
    prev = [r for r in rows if prev_start is not None and prev_start <= _when(r) < start] if start else None

    counts = _counts(cur)
    before = _counts(prev) if prev is not None else None
    changes = {k: _change(v, before[k] if before else None) for k, v in counts.items()}

    # Waiting lists are everything still open, whatever the period: old work doesn't stop needing doing.
    waiting_person = sorted((r for r in rows if r["status"] == "escalated"),
                            key=lambda r: (not is_urgent(r), _order(r)))
    waiting_approval = sorted((r for r in rows if r["status"] == "pending_review"), key=_order)

    kinds: dict[str, list[dict]] = {}
    for r in cur:
        if r["escalated"] and (k := main_reason(r)):
            kinds.setdefault(k, []).append(r)
    insight = None
    if kinds:
        top, top_rows = max(kinds.items(), key=lambda kv: len(kv[1]))
        n, total = len(top_rows), counts["to_person"]
        examples = list(dict.fromkeys(r["ticket"][:80] for r in reversed(top_rows)))[:2]
        insight = {"kind": top, "count": n, "of": total,
                   "text": f"{n} of {total} messages sent to an agent ({n / total:.0%}) {INSIGHT[top]}",
                   "examples": examples if top == "not_covered" else []}

    ai_rows = [r for r in cur if r["mode"] == "local_ai"]
    # Time the customer waits for an instant AI answer (agent messages are answered with the wait text at once).
    ai_seconds = [r["latency_ms"] / 1000 for r in cur if r["status"] == "auto_sent"] or \
        [r["latency_ms"] / 1000 for r in ai_rows]
    return {
        "now": now.isoformat(timespec="seconds"),
        "period": period, "period_name": PERIOD_NAMES[period],
        "assistant": assistant, "assistant_name": ASSISTANT_NAMES.get(assistant, "All assistants"),
        "counts": counts, "changes": changes, "compared_with": COMPARED_WITH.get(period),
        "share_by_ai": round(counts["by_ai"] / counts["messages"], 4) if counts["messages"] else None,
        "approval_rate": round(counts["ai_approved"] / counts["ai_reviewed"], 4) if counts["ai_reviewed"] else None,
        "need_person": len(waiting_person),
        "waiting_person": [_item(r, now) for r in waiting_person[:20]],
        "waiting_approval": [_item(r, now) for r in waiting_approval[:20]],
        "waiting_approval_count": len(waiting_approval),
        "oldest_wait_seconds": round((now - min(map(_when, waiting_person))).total_seconds())
        if waiting_person else None,
        "reasons": [{"kind": k, "label": KIND_LABEL[k], "count": len(v)}
                    for k, v in sorted(kinds.items(), key=lambda kv: -len(kv[1]))],
        "insight": insight,
        "activity": [_item(r, now) for r in sorted(rows, key=_order, reverse=True)[:12]],
        "ai": {"replies": len(ai_rows),
               "median_seconds": round(statistics.median(ai_seconds), 1) if ai_seconds else None,
               "tokens": sum(r["llm_tokens"] for r in cur),
               "models": ais or []},
        "latest_id": max((r["id"] for r in rows), default=0),
    }


@router.get("/dashboard", include_in_schema=False)
def page():
    return FileResponse(PAGE, headers={"Cache-Control": "no-cache"})


@router.get("/dashboard/summary")
def summary(request: Request, period: Period = "today", assistant: Assistant = "all"):
    state = request.app.state
    ai = getattr(state, "ai", None)
    ais = [{"model": pretty_model(s.model), "where": s.where, "connected": s.connected, "note": s.note}
           for s in ai.all_statuses()] if ai else []
    # Customer chat messages only: the admin's test chat must not show up here.
    return summarize(state.store.rows("customer"), datetime.now(timezone.utc), period, assistant, ais)
