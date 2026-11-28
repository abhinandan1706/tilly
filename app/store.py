"""SQLite log of drafts and reviews (local stand-in for Postgres/Supabase).

Every /draft call is one row in `drafts` (same fields as the scaffold's
request_log plus intent, confidence, status and reasons). Reviews
(accept / edit / reject) update the row so the 4 eval numbers can be read
straight from this table: acceptance rate, time to first reply, escalation
precision (via human verdicts on escalated tickets), and tokens used.
"""
from __future__ import annotations

import json
import sqlite3
import statistics
import threading
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS drafts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at    TEXT NOT NULL,
    ticket        TEXT NOT NULL,
    brand         TEXT,
    intent        TEXT,
    confidence    REAL NOT NULL,
    status        TEXT NOT NULL,      -- pending_review | escalated | accepted | edited | rejected | auto_sent
    escalated     INTEGER NOT NULL,   -- 1 if it went to the human queue (kept after review)
    reasons       TEXT NOT NULL,      -- JSON list
    draft         TEXT,
    model         TEXT,
    mode          TEXT,
    citations     TEXT NOT NULL,      -- JSON list of intents
    latency_ms    REAL NOT NULL,
    llm_tokens    INTEGER NOT NULL DEFAULT 0,
    reviewed_at   TEXT,
    final_reply   TEXT,
    reviewer_note TEXT
);
CREATE INDEX IF NOT EXISTS drafts_status_idx ON drafts (status);
-- Live chat (session 5): an agent takes over a customer's chat and writes to them directly.
CREATE TABLE IF NOT EXISTS chat_events (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation  TEXT NOT NULL,
    created_at    TEXT NOT NULL,
    kind          TEXT NOT NULL,      -- joined | agent | left  (agent = a message the agent typed)
    text          TEXT
);
CREATE INDEX IF NOT EXISTS chat_events_conversation_idx ON chat_events (conversation);
"""

# Added in session 4 for the customer chat. Older logs get them on start-up (see _add_columns),
# and their rows count as tests: they were all typed on the testing page.
NEW_COLUMNS = {
    "channel": "TEXT NOT NULL DEFAULT 'test'",   # customer (the customer chat) | test (the admin's test chat)
    "conversation": "TEXT",                      # one customer chat window; groups its messages
    "delivery": "TEXT",                          # instant (AI reply sent straight away) | agent (an agent replies)
    "ai_text": "TEXT",                           # the AI's reply when it failed the fact check
}

OPEN_STATUSES = ("pending_review", "escalated")
# auto_sent: the AI's reply went straight to the customer (simple question, passed the fact check).
LIVE_NOTE = "answered in a live chat"   # reviewer_note on messages an agent answered after taking over
REVIEW_STATUS = {"accept": "accepted", "edit": "edited", "reject": "rejected"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Store:
    def __init__(self, path: str | Path):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        with self.lock:
            self.conn.executescript(SCHEMA)
            self._add_columns()

    def _add_columns(self) -> None:
        have = {r["name"] for r in self.conn.execute("PRAGMA table_info(drafts)")}
        for name, kind in NEW_COLUMNS.items():
            if name not in have:
                self.conn.execute(f"ALTER TABLE drafts ADD COLUMN {name} {kind}")
        self.conn.execute("CREATE INDEX IF NOT EXISTS drafts_conversation_idx ON drafts (conversation)")
        self.conn.commit()

    def update(self, draft_id: int, **fields) -> None:
        """Change some fields of one row (used when the AI's suggestion arrives after the customer got an answer)."""
        if "reasons" in fields:
            fields["reasons"] = json.dumps(fields["reasons"])
        if "citations" in fields:
            fields["citations"] = json.dumps(fields["citations"])
        sets = ", ".join(f"{k} = :{k}" for k in fields)
        with self.lock, self.conn:
            self.conn.execute(f"UPDATE drafts SET {sets} WHERE id = :_id", {**fields, "_id": draft_id})

    def set_open_status(self, draft_id: int, status: str) -> None:
        """Move between the two waiting statuses, but never undo an answer an agent already gave."""
        with self.lock, self.conn:
            self.conn.execute("UPDATE drafts SET status = ? WHERE id = ? AND status IN (?, ?)",
                              (status, draft_id, *OPEN_STATUSES))

    def conversation(self, conversation: str) -> list[dict]:
        """One customer's chat, oldest first."""
        rows = self.conn.execute("SELECT * FROM drafts WHERE conversation = ? AND channel = 'customer' ORDER BY id",
                                 (conversation,)).fetchall()
        return [self._row(r) for r in rows]

    # Live chat: an agent takes over a conversation, writes in it, hands it back to the AI.
    def add_event(self, conversation: str, kind: str, text: str | None = None) -> dict:
        with self.lock, self.conn:
            cur = self.conn.execute("INSERT INTO chat_events (conversation, created_at, kind, text) VALUES (?, ?, ?, ?)",
                                    (conversation, now(), kind, text))
        return dict(self.conn.execute("SELECT * FROM chat_events WHERE id = ?", (cur.lastrowid,)).fetchone())

    def events(self, conversation: str) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM chat_events WHERE conversation = ? ORDER BY id", (conversation,))
        return [dict(r) for r in rows]

    def live_since(self, conversation: str | None) -> str | None:
        """When an agent took this chat over, or None if no agent is in it now."""
        if not conversation:
            return None
        r = self.conn.execute("SELECT kind, created_at FROM chat_events WHERE conversation = ? AND kind IN "
                              "('joined', 'left') ORDER BY id DESC LIMIT 1", (conversation,)).fetchone()
        return r["created_at"] if r and r["kind"] == "joined" else None

    def live_conversations(self) -> list[str]:
        """Chats an agent has taken over and not handed back, oldest take-over first."""
        rows = self.conn.execute(
            "SELECT conversation FROM chat_events e WHERE kind = 'joined' AND id = (SELECT MAX(id) FROM chat_events "
            "WHERE conversation = e.conversation AND kind IN ('joined', 'left')) ORDER BY id").fetchall()
        return [r["conversation"] for r in rows]

    def answer_live(self, conversation: str, text: str) -> int:
        """An agent's live message answers every message still waiting in that chat."""
        with self.lock, self.conn:
            cur = self.conn.execute(
                "UPDATE drafts SET status = 'edited', reviewed_at = ?, final_reply = ?, reviewer_note = ? "
                "WHERE conversation = ? AND channel = 'customer' AND status IN (?, ?)",
                (now(), text, LIVE_NOTE, conversation, *OPEN_STATUSES))
        return cur.rowcount

    def add(self, **row) -> int:
        row = {**row, "reasons": json.dumps(row["reasons"]),
               "citations": json.dumps(row["citations"]), "created_at": now()}
        cols = ", ".join(row)
        marks = ", ".join(f":{k}" for k in row)
        with self.lock, self.conn:
            cur = self.conn.execute(f"INSERT INTO drafts ({cols}) VALUES ({marks})", row)
            return int(cur.lastrowid)

    def get(self, draft_id: int) -> dict | None:
        r = self.conn.execute("SELECT * FROM drafts WHERE id = ?", (draft_id,)).fetchone()
        return self._row(r) if r else None

    def review(self, draft_id: int, action: str, final_reply: str | None,
               note: str | None) -> dict | None:
        with self.lock, self.conn:
            cur = self.conn.execute(
                "UPDATE drafts SET status = ?, reviewed_at = ?, final_reply = ?, reviewer_note = ? "
                "WHERE id = ? AND status IN (?, ?)",
                (REVIEW_STATUS[action], now(), final_reply, note, draft_id, *OPEN_STATUSES))
        return self.get(draft_id) if cur.rowcount else None

    def rows(self, channel: str | None = None) -> list[dict]:
        """Every logged message, oldest first; only one channel's if given (the dashboard uses "customer")."""
        if channel is None:
            found = self.conn.execute("SELECT * FROM drafts ORDER BY id").fetchall()
        else:
            found = self.conn.execute("SELECT * FROM drafts WHERE channel = ? ORDER BY id", (channel,)).fetchall()
        return [self._row(r) for r in found]

    def queue(self, status: str, limit: int) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM drafts WHERE status = ? ORDER BY id LIMIT ?", (status, limit)).fetchall()
        return [self._row(r) for r in rows]

    def stats(self) -> dict:
        rows = [self._row(r) for r in self.conn.execute("SELECT * FROM drafts").fetchall()]
        reviewed = [r for r in rows if r["reviewed_at"]]
        by_status = {s: sum(r["status"] == s for r in rows)
                     for s in ("pending_review", "escalated", "accepted", "edited", "rejected", "auto_sent")}
        drafted_reviewed = [r for r in reviewed if not r["escalated"]]
        esc_reviewed = [r for r in reviewed if r["escalated"]]

        def secs(r):
            return (datetime.fromisoformat(r["reviewed_at"])
                    - datetime.fromisoformat(r["created_at"])).total_seconds()

        return {
            "total": len(rows),
            "by_status": by_status,
            "escalation_rate": _ratio(sum(r["escalated"] for r in rows), len(rows)),
            # Of auto-drafted tickets a human reviewed, share sent as-is.
            "draft_acceptance_rate": _ratio(
                sum(r["status"] == "accepted" for r in drafted_reviewed), len(drafted_reviewed)),
            # Of escalated tickets a human reviewed, share where the human did not
            # just accept the AI's suggestion unchanged (i.e. escalation was needed).
            "escalation_precision_proxy": _ratio(
                sum(r["status"] != "accepted" for r in esc_reviewed), len(esc_reviewed)),
            "median_seconds_to_reply": statistics.median(map(secs, reviewed)) if reviewed else None,
            "median_draft_latency_ms": statistics.median(r["latency_ms"] for r in rows) if rows else None,
            "llm_tokens_total": sum(r["llm_tokens"] for r in rows),
        }

    @staticmethod
    def _row(r: sqlite3.Row) -> dict:
        d = dict(r)
        d["reasons"] = json.loads(d["reasons"])
        d["citations"] = json.loads(d["citations"])
        d["escalated"] = bool(d["escalated"])
        return d


def _ratio(num: int, den: int) -> float | None:
    return round(num / den, 4) if den else None
