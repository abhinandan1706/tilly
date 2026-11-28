"""Talking to the local AI model through Ollama (https://ollama.com).

Ollama runs the model on this computer and answers on http://127.0.0.1:11434,
so no message leaves the machine and there is no per-message cost. This file
uses only Python's standard library (urllib), so nothing extra to install.

To switch it on, once Ollama is installed:
    ollama pull qwen3:8b             (or whichever model you want)
    ollama list                      (shows the exact name to use)
If the name is not "qwen3:8b", set LOCAL_MODEL to it before starting the app.

The app checks whether Ollama is running and has the model. If not, replies are
built straight from the policy text instead, and the UI says so.

The same model can also run in the cloud: see app/cloud_llm.py, and app/ai.py
for the order the two are tried in.

Settings (environment variables):
    OLLAMA_URL      where Ollama listens          default http://127.0.0.1:11434
                    (127.0.0.1, not "localhost": on Windows "localhost" tries IPv6
                    first, which doubles the wait when Ollama isn't running)
    LOCAL_MODEL     model name in Ollama          default qwen3:8b
    LOCAL_TIMEOUT   seconds to wait for a reply   default 180 (a CPU can be slow)
    LOCAL_CONTEXT   context window in tokens      default 4096. Ollama's own default
                    can be smaller and then silently cuts the policy text off.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
LOCAL_MODEL = os.environ.get("LOCAL_MODEL", "qwen3:8b")
LOCAL_TIMEOUT = float(os.environ.get("LOCAL_TIMEOUT", "180"))
LOCAL_CONTEXT = int(os.environ.get("LOCAL_CONTEXT", "4096"))
STATUS_CACHE_SECONDS = 10
# A local Ollama answers in about 0.1 s, but while this laptop's processor is busy running the
# model it once took over 0.5 s, and the agent's suggestion silently fell back to the policy
# text (28 Nov 2026). 2 s is the compromise: Windows waits out the full timeout when Ollama is
# off, so a switched-off Ollama costs up to 2 s once per STATUS_CACHE_SECONDS.
STATUS_TIMEOUT = 2.0

_THINKING = re.compile(r"<think>.*?</think>", re.S)
WHERE_TEXT = {"local": "on this computer", "cloud": "in the cloud"}


def strip_thinking(text: str) -> str:
    """Qwen3 may add a <think>...</think> block (empty when thinking is off); the customer never sees it."""
    return _THINKING.sub("", text).strip()


@dataclass
class Status:
    connected: bool
    model: str
    note: str              # plain explanation for the UI
    where: str = "local"   # "local" (this computer) or "cloud"


@dataclass
class Reply:
    text: str
    tokens: int            # prompt + answer tokens, as counted by the model's server
    seconds: float
    model: str = ""
    where: str = "local"
    problems: str | None = None   # set when an earlier AI in the chain failed (see app/ai.py)


class LocalLLM:
    where = "local"

    def __init__(self, url: str = OLLAMA_URL, model: str = LOCAL_MODEL, timeout: float = LOCAL_TIMEOUT):
        self.url, self.model, self.timeout = url, model, timeout
        self._status: Status | None = None
        self._checked_at = 0.0

    def status(self) -> Status:
        """Is Ollama running, and does it have the model? Cached for a few seconds."""
        if self._status and time.monotonic() - self._checked_at < STATUS_CACHE_SECONDS:
            return self._status
        try:
            with urllib.request.urlopen(f"{self.url}/api/tags", timeout=STATUS_TIMEOUT) as resp:
                names = [m.get("name", "") for m in json.load(resp).get("models", [])]
        except (OSError, ValueError):
            status = Status(False, self.model, f"The local AI is not connected: Ollama is not running at {self.url}.")
        else:
            if any(self._same_model(n) for n in names):
                status = Status(True, self.model, f"Connected to {self.model} through Ollama.")
            else:
                status = Status(False, self.model,
                                f"Ollama is running, but the model {self.model} is not downloaded "
                                f"(run: ollama pull {self.model}, or set LOCAL_MODEL).")
        self._status, self._checked_at = status, time.monotonic()
        return status

    def mark_failed(self, why: str) -> None:
        """A reply just failed: count as not connected until the next status check."""
        self._status = Status(False, self.model, f"The local AI failed just now ({why}).")
        self._checked_at = time.monotonic()

    def _same_model(self, name: str) -> bool:
        return name == self.model or name == f"{self.model}:latest"

    def chat(self, system: str, user: str) -> Reply:
        """Send one conversation to the model and return its reply. Raises on failure."""
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "stream": False,
            "think": False,  # Qwen3 "thinking" mode makes replies much slower; drafting doesn't need it
            "options": {"temperature": 0.2, "num_ctx": LOCAL_CONTEXT},
        }
        started = time.perf_counter()
        try:
            data = self._post("/api/chat", body)
        except urllib.error.HTTPError as exc:
            if exc.code != 400:
                raise
            body.pop("think")  # some models refuse the "think" setting: try again without it
            data = self._post("/api/chat", body)
        text = strip_thinking(data["message"]["content"])
        tokens = int(data.get("prompt_eval_count", 0)) + int(data.get("eval_count", 0))
        return Reply(text, tokens, time.perf_counter() - started, self.model, self.where)

    def _post(self, path: str, body: dict) -> dict:
        req = urllib.request.Request(f"{self.url}{path}", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.load(resp)
