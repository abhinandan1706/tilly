# Customer Support AI — dataset plan (Bitext core)

Prepared 2026-11-21, for Abhi's Saturday project block. **Status: DECIDED and PREPPED 2026-11-21.**
User decision (2026-11-21 10:22 IST): **train on Bitext, eval on Customer Support on Twitter.**
This supersedes the eval choice below (the 100-conversation set) — that set was not
downloaded and is not used. Full prep report: `files/dataset-prep-report-2026-11-21.md`.

## Decision (final)
- Train: `bitext/Bitext-customer-support-llm-chatbot-training-dataset` — 27 intents, 11 categories, 26,872 instruction + response pairs, not gated. Shuffled (seed 42), split 90/10: train 24,184 / held-out 2,688. Files: `files/data/bitext_train.jsonl`, `files/data/bitext_heldout.jsonl`.
- Help docs (pgvector corpus): 27 docs, one per intent, extracted verbatim from the train split only. Files: `files/data/help_docs.json`, `files/data/help_docs.md`.
- Eval: Customer Support on Twitter — raw `twcs.csv` (2,811,774 tweets, 108 brands, 2017) fetched from HF mirror `SunidhiSriram/twcs` (Kaggle has no credentials/CLI on this machine; the mirror file is verified identical by row counts). 300 sampled conversations, 150 complaint-keyword / 150 plain, all 108 brands. File: `files/data/twitter_eval.jsonl`. Raw source cached at `hidden_files/raw/twcs.csv`.
- Venv: goal-local `.venv/` (Python 3.12, `datasets` 5.2.0, `pandas` 3.1.1); paper-orchestra venv left untouched.

## Original shortlist (for reference)
- Core: `bitext/Bitext-customer-support-llm-chatbot-training-dataset` — 27 intents, 11 categories, ~27,000 instruction + response pairs, not gated, loads with `load_dataset`.
- Eval (SUPERSEDED): `ai-training-datasets/customer-service` — 100 conversations, 11 turns each, MIT licence. Not used.
- Twitter was the demo-only add-on; user promoted it to the eval set.

## Honest caveat to keep in front of him
Bitext is public, but its rows are synthetic paraphrases, not real tickets — that is why he asked for "a real public support dataset". It still fits this build best because the responses already contain step-by-step help content (one help doc per intent) and the intents map straight to escalation (`cancel_order`, `get_refund`, `complaint`, `contact_human_agent`, `delete_account`). Twitter is the genuinely real set; it is heavy and has no help docs, so it is the eval set, not the training set.

## Steps — status 2026-11-21
1. ~~`pip install datasets`~~ — DONE. Goal-local `.venv/` (Python 3.12, `datasets` 5.2.0, `pandas` 3.1.1). Paper-orchestra venv untouched.
2. ~~Load Bitext, shuffle, split; eval from the 100-conversation set~~ — DONE, with the user's change: train/held-out split from Bitext, eval from Twitter (300 sampled conversations). See the prep report.
3. ~~Extract one help doc per intent from the response text~~ — DONE: `files/data/help_docs.json` + `.md`, 27 docs from the train split only.
4. Next (not started): build the `/draft` endpoint — ticket in → retrieve top docs → draft reply with citations → score confidence / risky intent → low score or risky intent goes to the human queue with a reason; high score goes to one-click approve/edit/reject, logging accept/edit/reject. Reuse the semantic-cache + router scaffold at `~/workspace/goals/semantic-cache-smart-model-router-for-support-q-a/files/semantic-cache-router/` (FastAPI, pgvector, Gemini Flash/Pro via LiteLLM, `data/faq_seed.json`).
5. Measure the 4 numbers from the 2026-11-20 plan: draft acceptance rate, median time to first reply before vs after, escalation precision, tokens saved via cache + Flash routing. Eval on `files/data/twitter_eval.jsonl` (300 real Twitter conversations).

## Sources
- Live dataset check, 2026-11-20 18:16 IST, side chat "Remind me to build image": Bitext recommended as core, Twitter for realism, 100-conversation set for eval.
- Build plan, 2026-11-20 18:15 IST: flow, reuse list, build order, and the 4 metrics.
- User instruction, 2026-11-20 18:15 IST: "Use a real public support dataset". No specific dataset picked or downloaded yet as of 2026-11-20.
