"""Which AI writes the reply: the cloud one, the local one, or both in turn.

AI_ORDER lists them in the order to try. Default: "cloud" when a cloud AI is set up (a
Gemini key: Gemini answers everything, the user's choice of 28 Nov 2026), else "local".
With more than one listed:
  - the first one that is connected writes the reply;
  - if it fails (no internet, timeout, error), the next connected one is tried,
    and the failed one is skipped until its next status check;
  - if none can, the reply is the policy text itself (see app/policy_reply.py).

A cloud AI that isn't set up is left out. Other orders: "cloud,local" (the local AI as
a backup), "local,cloud", "local".
"""
from __future__ import annotations

import os

from .cloud_llm import CloudLLM
from .local_llm import WHERE_TEXT, LocalLLM, Reply, Status

AI_ORDER = os.environ.get("AI_ORDER") or ("cloud" if CloudLLM().configured() else "local")
MAKERS = {"local": LocalLLM, "cloud": CloudLLM}


class AIChain:
    def __init__(self, ais: list):
        self.ais = ais

    def status(self) -> Status:
        """The first connected AI, or, if none is, every AI's reason in one note."""
        notes = []
        for ai in self.ais:
            s = ai.status()
            if s.connected:
                return s
            notes.append(s.note)
        first = self.ais[0].status()
        return Status(False, first.model, " ".join(notes), first.where)

    def all_statuses(self) -> list[Status]:
        return [ai.status() for ai in self.ais]

    def chat(self, system: str, user: str) -> Reply:
        problems = []
        for ai in self.ais:
            if not ai.status().connected:
                continue
            try:
                reply = ai.chat(system, user)
            except Exception as exc:  # try the next one
                why = f"{type(exc).__name__}: {exc}"[:200]
                problems.append(f"{ai.model} {WHERE_TEXT[ai.where]} failed ({why})")
                ai.mark_failed(why)
                continue
            reply.problems = "; ".join(problems) or None
            return reply
        raise RuntimeError("; ".join(problems) or "No AI is connected.")


def build_ai(order: str = AI_ORDER) -> AIChain:
    names = [n.strip().lower() for n in order.split(",") if n.strip()]
    unknown = [n for n in names if n not in MAKERS]
    if unknown or not names:
        raise ValueError(f"AI_ORDER must list 'cloud' and/or 'local', got {order!r}")
    ais = [MAKERS[n]() for n in names]
    set_up = [ai for ai in ais if not (isinstance(ai, CloudLLM) and not ai.configured())]
    return AIChain(set_up or ais)   # keep an unconfigured cloud AI only if it's the only one, so the UI can say why
