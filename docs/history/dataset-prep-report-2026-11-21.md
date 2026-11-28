# Customer Support AI — dataset prep report (2026-11-21)

**Decision (user, 2026-11-21 10:22 IST): train on Bitext, eval on Customer Support on Twitter.**
This supersedes the plan file's earlier eval choice (the 100-conversation set) — that set was
not downloaded and is not used.

## What was downloaded

| Dataset | Source | How obtained |
|---|---|---|
| Bitext customer support (`bitext/Bitext-customer-support-llm-chatbot-training-dataset`) | Hugging Face | `load_dataset`, not gated, no auth needed |
| Customer Support on Twitter (raw `twcs.csv`, 2,811,774 tweets, 108 brands, 2017) | Hugging Face mirror `SunidhiSriram/twcs` | Direct file download from the mirror |

**Kaggle was NOT used and is a non-blocker:** no Kaggle CLI and no `~/.kaggle/kaggle.json`
exist on this machine. Per instructions, no credentials were requested and no account
was created. The HF mirror carries the identical original file (verified: 2,811,774 rows,
1,537,843 inbound / 1,273,931 brand replies, matching the published counts), so the
eval set is the genuine Kaggle dataset, just fetched from its HF mirror.
Other HF mirrors were checked and rejected: `gorkemsevinc/Customer_Support_on_Twitter`
is a single `cleaned_text` column with no ids/threading (unusable for conversation
reconstruction); `TNE-AI/customer-support-on-twitter-conversation` is a pre-built
derivative, not the raw data.

## Files produced (goal workspace)

- `files/data/bitext_train.jsonl` — 24,184 rows (19 MB)
- `files/data/bitext_heldout.jsonl` — 2,688 rows (2.0 MB)
- `files/data/help_docs.json` — 27 help docs, one per intent (69 KB)
- `files/data/help_docs.md` — same docs as Markdown (61 KB)
- `files/data/twitter_eval.jsonl` — 300 sampled Twitter conversations (343 KB)
- `hidden_files/raw/twcs.csv` — raw Twitter source, 516,508,641 bytes, md5 `73e961b2837626de89618a3f35f7bd6c`
- `.venv/` — project venv (Python 3.12, `datasets` 5.2.0, `pandas` 3.1.1); created here
  instead of the paper-orchestra venv to keep that venv untouched

## Verified counts

- Bitext loaded: **26,872 rows** total (single `train` split upstream). Shuffled with
  seed 42 (rows are grouped by intent upstream, so shuffle-first mattered), then split
  90/10: train 24,184 / held-out 2,688.
- **All 27 intents** present in both train and held-out splits; all 11 categories covered.
- Help docs: **27 docs, one per intent**, extracted from the **train split only** (no
  held-out leakage into the pgvector corpus). Each doc has verbatim example user
  questions (5) and verbatim agent guidance (3 responses) from the dataset, with
  `{{placeholders}}` preserved. Escalation flag set on 5 intents: `cancel_order`,
  `complaint`, `contact_human_agent`, `delete_account`, `get_refund`.
- Twitter: 2,811,774 rows parsed, 0 malformed/dropped. 787,346 conversation roots
  (inbound, no parent); 351,892 threads passed the filter (>= 3 turns, >= 1 brand
  reply, root text >= 20 chars) across all **108 brands**.
- Eval sample: **300 conversations** — 150 with a complaint keyword in the root text,
  150 without; all 108 brands represented (cap 5 per brand); turns 3–39, mean 4.74;
  every conversation starts with an inbound customer turn and has >= 1 brand reply.

## Sampling method (Twitter eval)

Roots are inbound tweets with no `in_response_to_tweet_id`; threads are walked from the
root following `in_response_to_tweet_id` child links (near-linear chains; branches fall
back to file order). Complaint keywords: angry, worst, terrible, refund, cancel,
broken, horrible, disappointed, frustrated, useless, scam, fraud, charged, complaint,
sucks, awful, ridiculous, pathetic, disgusting, unacceptable. Round-robin across brands,
seed 42. Script: `/tmp/build_twitter_eval.py` (Bitext prep: `/tmp/prep_bitext.py`).

## Caveats

- **Bitext is synthetic paraphrases, not real tickets** — known and accepted for training;
  the Twitter set is the real-world eval counterweight.
- **Twitter text is raw 2017 data:** contains HTML entities (`&amp;`), @mentions, and
  tweets truncated mid-word at the old 140-char limit. Unescape entities before scoring
  drafts against it.
- Twitter threads are reconstructed from `in_response_to_tweet_id` links; a small number
  of replies point to tweets missing from the file and were dropped from their threads.
- Bitext responses are one unique paraphrase per row (no repeated templates), so the help
  docs sample representative responses rather than a single canonical template.

## Not done (out of scope for this task)

- No `/draft` endpoint, no pgvector ingest, no eval harness yet — dataset prep only.
- The 100-conversation eval set (`ai-training-datasets/customer-service`) was not
  downloaded; it is superseded by the Twitter eval set.
