# Semantic cache + smart model router — starter scaffold

Chosen 2026-11-04 (build 1 of the 5 AI engineering ideas): a FastAPI proxy
in front of an LLM that answers repeated support questions from cache and
routes easy questions to a cheaper model. Nothing here calls a real LLM or
touches a real database yet — the LLM call and the embedding call are
clearly marked TODO stubs, so you can wire in Gemini via LiteLLM and
sentence-transformers without restructuring.

## Run order (from the plan you were given)

1. Seed data: `data/faq_seed.json` — 50–100 FAQs, each with 2–3 paraphrases.
   That paraphrase set is the threshold-tuning test set.
2. Exact cache: normalise (lowercase, trim, strip punctuation), hash, check
   Postgres. Hit = return instantly, log 0 LLM tokens.
3. Semantic cache: embed, search pgvector **with a tenant filter, always**
   (never search globally across tenants). Start threshold 0.92–0.95, run
   the top 5 through the cross-encoder, return only on a confident rerank.
4. Router (rule-based first, explainable in interviews):
   - short, factual, FAQ-like -> cheap model
   - long, reasoning, code, math, multi-step -> strong model
   - personal data, or a date like "fees this year" -> never cache, always fresh
5. Dashboard: log every request (question, hit/miss, model, latency,
   input/output tokens, estimated cost) and show hit rate, cached vs
   uncached latency, tokens saved, dollars saved.

## Files

- `app/main.py` — one `/ask` endpoint: exact -> semantic -> router -> LLM stub.
- `app/schema.sql` — Postgres + pgvector tables (cache + request log).
- `data/faq_seed.json` — seed format: 3 example FAQs, expand to 50–100.
- `tests/test_threshold.py` — placeholder for the paraphrase test set runner
  (tune 0.88 / 0.92 / 0.95 and record hit rate vs false-positive rate).

## Stack

FastAPI + Uvicorn, Pydantic, sentence-transformers
(`all-MiniLM-L6-v2`, cross-encoder `ms-marco-MiniLM-L-6-v2`),
Postgres + pgvector via Supabase, LiteLLM (Gemini Flash cheap /
Gemini Pro or GPT-4o-mini strong), Streamlit dashboard, pytest.
No LangChain — the cache, router and logging logic stay visible.

## Measured — threshold experiment, 2026-11-09 (real numbers, use these in decks)

Run: `tests/threshold_experiment_onnx.py` (all-MiniLM-L6-v2 via ONNX,
mean pooling; torch wheel would not download in this VM, so the ONNX
export of the same model was used). Test set: the 60-entry FAQ seed,
98 paraphrase pairs on cacheable entries as positives, 360 same-tenant
other-question pairs as negatives. Results in `tests/threshold_results.json`.

| threshold | paraphrase recall | false-positive rate |
|---|---|---|
| 0.52 (best F1 0.964, precision 0.969) | 0.959 | ~0.01 |
| 0.70 (conservative, precision-first) | 0.602 | 0.0028 |
| 0.88 | 0.153 | 0.0000 |
| 0.92 (old default) | 0.051 | 0.0000 |
| 0.95 | 0.000 | 0.0000 |

Finding: the scaffold's assumed 0.92–0.95 range would have returned
almost nothing from cache. Positive similarities average 0.737 (median
0.754); negatives average 0.180. Caveats: seed paraphrases are written
test data, not real user queries; embedding-only, no cross-encoder
rerank yet; no latency or cost numbers yet (no LLM calls, no pgvector).

## Proof points to collect for the README

- Threshold experiment: hit rate and false-positive rate at 0.88, 0.92, 0.95
- Tenant isolation test: same question from tenant A and B returns only
  their own data
- Kill test: cache miss still works; LLM down returns a degraded cached
  answer or a clear fallback
- Cost math: e.g. "200 test queries, 38% hit rate, latency 1.8s -> 0.08s
  on hits, $X saved"
