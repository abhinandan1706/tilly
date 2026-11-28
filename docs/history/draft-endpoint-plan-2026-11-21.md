# Customer Support AI — `/draft` endpoint build plan (2026-11-21)

Prepared 2026-11-21 ~12:15 IST, for the Saturday 2–3 PM independent coding block.
Nothing built yet — this is the plan so the build can start in one step when Abhi says go.

## Decisions already made (do not re-ask)

- 2026-11-20: build it — ticket in, AI pulls help docs, drafts a reply, escalates
  tricky tickets to a human. Build order agreed: (1) data model + seed tickets,
  (2) RAG `/draft` endpoint, (3) escalation rules + human review queue,
  (4) eval on 30 tickets measuring 4 numbers, (5) deploy + README + demo video.
- 2026-11-21 10:22 IST (user): **train on Bitext, eval on Twitter.** This supersedes
  the earlier plan to eval on the 100-conversation set — that set was not downloaded.

## Data — already prepped and verified (see `files/dataset-prep-report-2026-11-21.md`)

- `files/data/bitext_train.jsonl` — 24,184 rows (90% split, seed 42)
- `files/data/bitext_heldout.jsonl` — 2,688 rows (10%); all 27 intents, 11 categories
- `files/data/help_docs.json` + `help_docs.md` — 27 help docs, one per intent,
  extracted from the **train split only** (no held-out leakage into the corpus)
- `files/data/twitter_eval.jsonl` — 300 sampled Twitter conversations
  (150 complaint-keyword, 150 plain; all 108 brands; 3–39 turns)
- `hidden_files/raw/twcs.csv` — raw Twitter source (516 MB)
- Bitext caveat, accepted: synthetic paraphrases, not real tickets. Twitter is the
  real-world eval counterweight. Twitter text is raw 2017 data — unescape HTML
  entities and expect 140-char truncations before scoring.

## Reuse — do not rebuild

- Semantic-cache router scaffold:
  `~/workspace/goals/semantic-cache-smart-model-router-for-support-q-a/files/semantic-cache-router/`
  - `app/main.py` — FastAPI `/ask` endpoint: normalise → exact cache → semantic
    cache → router → LLM stub. Copy this shape for `/draft`; the LLM call is a
    marked TODO stub, so the endpoint can be built and tested with no key.
  - `app/schema.sql` — Postgres + pgvector tables (cache + request log).
  - `tests/threshold_experiment_onnx.py` + `threshold_results.json` — measured
    2026-11-09 on the 60-entry FAQ seed (all-MiniLM-L6-v2 via ONNX):
    threshold 0.70 → recall 0.602, false-positive 0.0028; best F1 0.964 at 0.52.
    The old 0.92 default caught only 5% of paraphrases — do not restore it.
  - Open choice for the build: keep 0.70 (conservative) for the first `/draft`
    pass, or re-tune on Bitext held-out. Default: 0.70, re-tune only if the
    held-out eval shows misses.
- RAG chatbot gig pattern: docs in, grounded answer out, with citations.

## `/draft` endpoint — spec for step 2

`POST /draft` — body: `{ "ticket": "<customer message>", "brand": "<optional>" }`

1. Retrieve: top docs from `help_docs.json` (27 docs) by intent match / embedding
   search. Start in-memory over the 27 docs; pgvector ingest comes only if the
   in-memory pass proves the flow — do not assume Supabase is available
   (the ApplyOnce Supabase project paused 6 Nov).
2. Draft: grounded reply citing the retrieved doc(s), via LiteLLM.
   Cheap model for straightforward intents, strong model for long/reasoning ones;
   reuse the router rules in the scaffold's `route()`.
3. Score the draft: confidence, does it answer the ticket, any risky intent.
4. Escalate to the human queue with a reason when: score low, or intent is one
   of the 5 flagged escalation intents — `cancel_order`, `complaint`,
   `contact_human_agent`, `delete_account`, `get_refund` — or angry tone.
   Otherwise return the draft for one-click human approval; log accept/edit/reject.
5. Log every request (question, hit/miss, model, latency, tokens) — the same
   request-log shape as the router scaffold.

## Blocker to flag before real drafts: Gemini API key

- No `GEMINI_API_KEY` is set (PaperOrchestra still needs one; toolbox review
  19 Nov proposed a free Gemini key, awaiting Abhi's go-ahead). The endpoint
  can be built and tested end-to-end with the LLM stub, but real drafts need
  the key. Do not invent one, do not create an account on his behalf.

## Eval — the 4 numbers (step 4)

Draft acceptance rate, median time to first reply (before vs after),
escalation precision (did we escalate the right ones), tokens saved via
cache + Flash routing. Eval sets: Bitext held-out (2,688) for draft quality
against agent replies, Twitter eval (300) for real-world messiness.

## Next step

Say go and build step 1 + 2 in the 2–3 PM coding block: scaffold `/draft` from
`app/main.py`, wire `help_docs.json` as the retrieval corpus, keep the LLM as
a stub until the Gemini key decision lands.
