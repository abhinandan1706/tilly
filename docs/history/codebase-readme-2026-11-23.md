# Customer Support AI — codebase so far (23 Nov 2026)

An AI that drafts replies from your help docs and sends tricky tickets to a human.

## What is in this zip

- `customer-support-ai/data/`
  - `bitext_train.jsonl` — 24,184 rows (Bitext, 90% split, seed 42)
  - `bitext_heldout.jsonl` — 2,688 rows (10% held-out)
  - `help_docs.json` / `help_docs.md` — 27 help docs, one per intent, from train only
  - `twitter_eval.jsonl` — 300 real Twitter conversations (150 complaint / 150 plain, all 108 brands)
  - `twitter_eval_labels.json` — hand labels (by Claude, 23 Nov 2026): which help doc fits each ticket, or none
- `customer-support-ai/dataset-plan-bitext.md` — dataset decision and plan
- `customer-support-ai/dataset-prep-report-2026-11-21.md` — verified counts, sampling method, caveats
- `customer-support-ai/draft-endpoint-plan-2026-11-21.md` — spec for the next step, POST /draft
- `semantic-cache-router/` — reusable FastAPI scaffold to build /draft from
  - `app/main.py` — FastAPI /ask endpoint (cache → router → LLM stub)
  - `app/schema.sql` — Postgres + pgvector tables
  - `data/faq_seed.json`, `tests/` — threshold experiment and results

## What is NOT in this zip (and why)

- `hidden_files/raw/twcs.csv` (493 MB) — raw Twitter source. The 300-conversation eval sample in `data/twitter_eval.jsonl` is included. Re-download the raw file from the Hugging Face mirror `SunidhiSriram/twcs` if you need it.
- `.venv/` (374 MB) — Python virtualenv. Recreate it: `python3.12 -m venv .venv && .venv/bin/pip install datasets pandas fastapi`
- No Gemini API key is included or set. The scaffold uses an LLM stub; real drafts need `GEMINI_API_KEY`.

## Status

- Dataset prep done and verified 21 Nov 2026.
- 23 Nov 2026: `POST /draft` built in `customer-support-ai/app/` (retrieve → draft with citations → escalate → log, plus review, queue and stats endpoints). 27 tests pass. An embedding-based scope check stops off-topic tickets from getting confident wrong drafts (on 300 hand-labelled Twitter tickets: 1 wrong auto-draft, down from 28). Offline eval in `customer-support-ai/reports/draft_eval.json`. See `customer-support-ai/README.md`. Real LLM drafts still need `GEMINI_API_KEY`.
- 23 Nov 2026: brand mode for AmazonHelp, built from the full Twitter dataset (`../twitter_dataset/twcs.csv`, not in this zip). `/draft` with `brand: "AmazonHelp"` reuses the most typical past agent reply among the 10 most similar past tickets. It covers 88.5% of real test tickets (Bitext docs: 1.6%), and its drafts are closer to what agents actually sent (0.51 vs 0.21 meaning similarity). A learned escalation model (precision 68.8% vs 53.3% for the hand rules) is included. Data in `customer-support-ai/data/brands/amazonhelp/`, results in `customer-support-ai/reports/brand_eval_amazonhelp.json`.
