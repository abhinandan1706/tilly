"""How fast is Gemini, and which thinking level should the app use?

Asks Gemini for real store replies (the same prompt and policy sections the app sends) at
each thinking level, and times every call. Also times a tiny "say OK" call, which is
roughly the network and queue time alone, so you can see how much is the model thinking.

Needs GEMINI_API_KEY in the shell (scripts/run_with_gemini.ps1 -Bench asks for it hidden).
Run from customer-support-ai/:  .venv\\Scripts\\python scripts\\bench_gemini.py [--n 12]
Writes reports/gemini_latency.json.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.cloud_llm import CloudLLM, GEMINI_MODEL  # noqa: E402
from app.policies import PolicySearch  # noqa: E402
from app.policy_reply import SYSTEM_PROMPT, build_prompt, fact_check  # noqa: E402
from app.retrieval import Retriever  # noqa: E402

LEVELS = ["minimal", "low"]


def pct(xs, p):
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))], 2) if xs else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=12, help="questions per thinking level")
    args = ap.parse_args()

    questions = [json.loads(line) for line in open(ROOT / "data/pebble_pine/test_questions.jsonl", encoding="utf-8")]
    questions = [q for q in questions if q.get("route", q.get("expected_route")) in ("local_ai", None)][:args.n]
    search = PolicySearch.from_disk(Retriever.from_disk().embedder)
    prepared = []
    for q in questions:
        text = q.get("question") or q.get("q") or q.get("text")
        found = search.search(text, k=3)
        prepared.append((text, [m.section for m in found.matches]))

    probe = CloudLLM(model=GEMINI_MODEL, thinking="minimal")
    s = probe.status()
    if not s.connected:
        sys.exit(f"Gemini is not connected: {s.note}")

    ping = []
    for _ in range(3):
        t = time.perf_counter()
        probe.chat("Reply with the single word OK.", "Say OK.")
        ping.append(time.perf_counter() - t)
    print(f"Tiny call (network + queue, connection reused): median {statistics.median(ping):.2f} s")

    results = {"model": GEMINI_MODEL, "tiny_call_seconds": [round(x, 2) for x in ping], "levels": {}}
    for level in LEVELS:
        ai = CloudLLM(model=GEMINI_MODEL, thinking=level)
        ai.chat("Reply with the single word OK.", "Say OK.")   # open the connection first
        times, tokens, passed, errors = [], [], 0, 0
        for text, sections in prepared:
            t = time.perf_counter()
            try:
                reply = ai.chat(SYSTEM_PROMPT, build_prompt(text, sections))
            except Exception as exc:
                errors += 1
                print(f"  [{level}] error: {type(exc).__name__}: {exc}"[:200])
                continue
            times.append(time.perf_counter() - t)
            tokens.append(reply.tokens)
            passed += fact_check(reply.text, sections, text).passed
        row = {"replies": len(times), "errors": errors, "passed_fact_check": passed,
               "median_s": round(statistics.median(times), 2) if times else None,
               "p90_s": pct(times, 0.9), "max_s": round(max(times), 2) if times else None,
               "median_tokens": statistics.median(tokens) if tokens else None}
        results["levels"][level] = row
        print(f"{level:8s} median {row['median_s']} s, p90 {row['p90_s']} s, max {row['max_s']} s, "
              f"fact check passed {passed}/{len(times)}, errors {errors}, median tokens {row['median_tokens']}")

    out = ROOT / "reports" / "gemini_latency.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
