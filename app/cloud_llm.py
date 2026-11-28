"""Talking to an AI model in the cloud (Google Gemini by default).

Almost every host accepts the same "OpenAI-style" request (POST <url>/chat/completions),
Google's Gemini API included, so this one file works with any of them. Ollama accepts it
too, at http://127.0.0.1:11434/v1, a handy way to try this code without a cloud account.

Google Gemini, the normal setup: set only GEMINI_API_KEY (in the shell, never in a file;
scripts/run_with_gemini.ps1 asks for it hidden) and the cloud AI is Gemini 3.1 Flash Lite. Not
2.5 or 3.5 Flash: the user chose Gemini 3.1 Flash Lite (28 Nov 2026), fast and cheap. With a Gemini key the app uses Gemini only,
not the local AI (app/ai.py), also the user's choice.

Settings (environment variables):
    GEMINI_API_KEY    your Gemini key. Turns the cloud AI on as Gemini.
    GEMINI_MODEL      default gemini-3.1-flash-lite
    CLOUD_AI_THINKING how much the model thinks before answering: minimal | low | medium | high.
                      Default "minimal" for Gemini (see GEMINI_THINKING). Empty = model default.
    CLOUD_AI_TIMEOUT  seconds to wait for one try, default 20; a timed-out try is retried once
    Another host instead of Gemini (CLOUD_AI_URL wins over the Gemini shortcut):
    CLOUD_AI_URL      the host's address, ending in /v1   e.g. https://<host>/v1
    CLOUD_AI_MODEL    the model's name at that host        e.g. qwen/qwen3-8b
    CLOUD_AI_KEY      your API key at that host. Never put it in a file in this folder.

Speed: one connection to the host is kept open and reused (httpx), which saves the
connection set-up on every reply after the first.
"""
from __future__ import annotations

import os
import threading
from collections import deque
import time
import urllib.parse
from types import SimpleNamespace

import httpx

from .local_llm import Reply, Status, strip_thinking

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
_GEMINI_ONLY = bool(os.environ.get("GEMINI_API_KEY")) and not os.environ.get("CLOUD_AI_URL")

CLOUD_AI_URL = GEMINI_URL if _GEMINI_ONLY else os.environ.get("CLOUD_AI_URL", "").rstrip("/")
CLOUD_AI_MODEL = GEMINI_MODEL if _GEMINI_ONLY else os.environ.get("CLOUD_AI_MODEL", "")
CLOUD_AI_KEY = os.environ.get("GEMINI_API_KEY", "") if _GEMINI_ONLY else os.environ.get("CLOUD_AI_KEY", "")
CLOUD_AI_TIMEOUT = float(os.environ.get("CLOUD_AI_TIMEOUT", "20"))
CLOUD_AI_THINKING = os.environ.get("CLOUD_AI_THINKING")   # None = per-model default below
# Our replies are short and written from given policy text, so deep thinking mostly adds seconds.
# Picked by measurement: scripts/bench_gemini.py, reports/gemini_latency.json.
GEMINI_THINKING = "minimal"
STATUS_CACHE_SECONDS = 60   # checking costs a trip over the internet, so check less often
RECHECK_AFTER_FAILURE = 10  # after a failed reply, look again this soon (was 60: one slow reply
                            # switched Gemini off for a minute and 40 of 50 test replies failed)
STATUS_TIMEOUT = 5.0
MAX_REPLY_TOKENS = 600      # the prompt asks for under 120 words; this is a safety cap
MAX_TOKENS_THINKING = 4000  # a model that thinks counts its thinking in the same cap
RETRY_STATUS = {429, 500, 502, 503, 504}   # busy or briefly broken: worth one more try
MAX_RETRY_WAIT = 5.0        # on "too many requests", wait what the host asks for, at most this long
# Seen 28 Nov 2026: a free Gemini key answered 429 after ~25 quick calls; the status check then
# counted Gemini as off and every reply fell back. A 429 now means "busy", not "off".
# Our own cap, so a free key is never pushed into Google's limit: every call in this process counts.
# One under the free tier's 15 a minute: our minute and Google's may not start at the same moment.
# Raise it (or 0 = no cap) on a paid key.
CLOUD_AI_PER_MINUTE = int(os.environ.get("CLOUD_AI_PER_MINUTE", "14"))
CLOUD_AI_LIMIT_WAIT = float(os.environ.get("CLOUD_AI_LIMIT_WAIT", "5"))   # past this, give up: the message goes to an agent
_calls: deque[float] = deque()
_calls_lock = threading.Lock()


def take_slot(per_minute: int | None = None, max_wait: float | None = None) -> None:
    """Wait for room under the per-minute cap; raise if that would take longer than max_wait."""
    per_minute = CLOUD_AI_PER_MINUTE if per_minute is None else per_minute
    max_wait = CLOUD_AI_LIMIT_WAIT if max_wait is None else max_wait
    if per_minute <= 0:
        return
    while True:
        with _calls_lock:
            now = time.monotonic()
            while _calls and now - _calls[0] >= 60:
                _calls.popleft()
            if len(_calls) < per_minute:
                _calls.append(now)
                return
            wait = 60 - (now - _calls[0])
        if wait > max_wait:
            raise RuntimeError(f"our limit of {per_minute} AI calls a minute is reached (room again in {wait:.0f} s)")
        time.sleep(wait)

PRETTY = {"gemini-3.1-flash-lite": "Gemini 3.1 Flash Lite", "qwen3:8b": "Qwen3 8B (this computer)"}


def is_gemini(model: str) -> bool:
    return "gemini" in model.lower()


def pretty_model(model: str | None) -> str:
    """A model's name for people: "Gemini 3.1 Flash Lite", not "gemini-3.1-flash-lite"."""
    if not model:
        return "the AI"
    bare = model.split("/")[-1]
    return PRETTY.get(bare, bare)


class CloudLLM:
    where = "cloud"

    def __init__(self, url: str = CLOUD_AI_URL, model: str = CLOUD_AI_MODEL, key: str = CLOUD_AI_KEY,
                 timeout: float = CLOUD_AI_TIMEOUT, thinking: str | None = CLOUD_AI_THINKING):
        self.url, self.model, self.key, self.timeout = url.rstrip("/"), model, key, timeout
        self._thinking = thinking
        self.host = urllib.parse.urlparse(self.url).hostname or self.url
        self._status: Status | None = None
        self._checked_at = 0.0
        self._cache_for = STATUS_CACHE_SECONDS
        self._client: httpx.Client | None = None
        self._lock = threading.Lock()

    def configured(self) -> bool:
        return bool(self.url and self.model)

    def status(self) -> Status:
        """Can we reach the host, does it accept the key, and does it offer the model? Cached."""
        if self._status and time.monotonic() - self._checked_at < self._cache_for:
            return self._status
        if not self.configured():
            status = self._off("No cloud AI is set up (set GEMINI_API_KEY, or CLOUD_AI_URL and CLOUD_AI_MODEL).")
        else:
            try:
                # Gemini lists "models/gemini-3.1-flash-lite"; most hosts list the bare name.
                ids = {str(m.get("id", "")).removeprefix("models/") for m in self._get("/models").get("data", [])}
            except httpx.HTTPStatusError as exc:
                code = exc.response.status_code
                if code == 429:   # the key works, the host is busy or the quota is used up for now
                    status = Status(True, self.model, f"{pretty_model(self.model)} is busy (too many requests); "
                                    "replies may fall back to an agent for a moment.", "cloud")
                else:
                    why = "refused the API key" if code in (400, 401, 403) else f"answered with code {code}"
                    status = self._off(f"The cloud AI at {self.host} {why}.")
            except (httpx.HTTPError, OSError, ValueError):
                status = self._off(f"The cloud AI at {self.host} can't be reached (is the internet on?).")
            else:
                if self.model.removeprefix("models/") in ids:
                    status = Status(True, self.model, f"Connected to {pretty_model(self.model)} in the cloud.", "cloud")
                else:
                    status = self._off(f"The cloud AI at {self.host} doesn't offer a model named {self.model}.")
        self._status, self._checked_at, self._cache_for = status, time.monotonic(), STATUS_CACHE_SECONDS
        return status

    def mark_failed(self, why: str) -> None:
        """A reply just failed: count as not connected, but look again in a few seconds."""
        self._status = self._off(f"The cloud AI failed just now ({why}).")
        self._checked_at, self._cache_for = time.monotonic(), RECHECK_AFTER_FAILURE

    def thinking(self) -> str | None:
        if self._thinking is not None:
            return self._thinking.strip() or None
        return GEMINI_THINKING if is_gemini(self.model) else None

    def chat(self, system: str, user: str) -> Reply:
        """Send one conversation to the model and return its reply. Raises on failure."""
        if "qwen3" in self.model.lower():
            user += "\n\n/no_think"   # Qwen3's own switch to skip its slow "thinking" step, works on any host
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0.2,
            "max_tokens": MAX_REPLY_TOKENS,
        }
        thinking = self.thinking()
        if thinking:
            body["reasoning_effort"] = thinking
            body["max_tokens"] = MAX_TOKENS_THINKING
        started = time.perf_counter()
        data = self._post("/chat/completions", body)
        content = data["choices"][0]["message"].get("content")
        if not content:
            raise ValueError("the cloud AI sent back an empty reply")
        tokens = int((data.get("usage") or {}).get("total_tokens", 0))
        return Reply(strip_thinking(content), tokens, time.perf_counter() - started, self.model, self.where)

    def _off(self, note: str) -> Status:
        return Status(False, self.model or "(none)", note, "cloud")

    def _headers(self) -> dict:
        headers = {"Content-Type": "application/json", "User-Agent": "support-reply-assistant/1.0"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        return headers

    def _http(self) -> httpx.Client:
        """One client for this AI, kept open so each reply reuses the same connection."""
        with self._lock:
            if self._client is None:
                self._client = httpx.Client(timeout=httpx.Timeout(self.timeout, connect=5.0),
                                            limits=httpx.Limits(max_keepalive_connections=10))
            return self._client

    def _get(self, path: str) -> dict:
        r = self._http().get(f"{self.url}{path}", headers=self._headers(), timeout=STATUS_TIMEOUT)
        r.raise_for_status()
        return r.json()

    def _post(self, path: str, body: dict) -> dict:
        """POST with one retry for a timeout or a busy/briefly broken host."""
        for attempt in (1, 2):
            take_slot()   # a retry costs quota too
            try:
                r = self._http().post(f"{self.url}{path}", json=body, headers=self._headers())
                if r.status_code in RETRY_STATUS and attempt == 1:
                    time.sleep(self._retry_wait(r))
                    continue
                r.raise_for_status()
                return r.json()
            except httpx.TimeoutException:
                if attempt == 2:
                    raise TimeoutError(f"no reply within {self.timeout:.0f} s, twice") from None
        raise RuntimeError("unreachable")


    @staticmethod
    def _retry_wait(r: httpx.Response) -> float:
        """Seconds to wait before the one retry: the host's Retry-After when it gives one, capped."""
        try:
            return min(MAX_RETRY_WAIT, max(0.5, float(r.headers.get("retry-after", "")))) if r.status_code == 429 else 0.5
        except ValueError:
            return 2.0 if r.status_code == 429 else 0.5


_shared: dict[str, CloudLLM] = {}


def openai_style_completion(model: str, messages: list[dict], temperature: float = 0.2, **_):
    """Stand-in for litellm.completion for the general and Amazon modes (app/drafting.py):
    same call shape, sent to the cloud AI above (Gemini). "gemini/gemini-3.1-flash-lite" -> "gemini-3.1-flash-lite"."""
    name = model.split("/", 1)[-1] if model.startswith("gemini/") else model
    ai = _shared.setdefault(name, CloudLLM(model=name))   # reuse its open connection
    system = next((m["content"] for m in messages if m["role"] == "system"), "")
    user = next((m["content"] for m in messages if m["role"] == "user"), "")
    reply = ai.chat(system, user)
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=reply.text))],
                           usage=SimpleNamespace(total_tokens=reply.tokens))
