# Project handoff: Customer Support AI

Last updated: 28 Nov 2026 (session 4: real AI replies, dashboard, customer chat + agent inbox + test chat; see sections 11 and 12).
Purpose: if the chat is gone, read this file first, then continue from "Where we left off".

---

## 1. What the project is

An AI that drafts replies to customer-support tickets from help content and
sends tricky, risky or upset tickets to a human agent. It is a FastAPI app
with a web UI that shows, step by step, how each message is handled:
- topic match;
- checks;
- which model the router picks;
- the decision;
- the suggested reply.

Nothing is ever sent to a customer automatically. Every draft waits for a
human to accept, edit or reject it.

## 2. Folder layout (this folder = Downloads/customer-support-ai-codebase)

> **Since 28 Nov 2026 (12d):** the git repo is `customer-support-ai-codebase/customer-support-ai/`
> (github.com/abhinandan1706/tilly). All docs below moved into its `docs/` folder; the outer folder
> keeps only `twitter_dataset/`, `.agents/`, `.claude/` and `skills-lock.json`. The tree below is the
> layout before that move.

```
PROJECT_HANDOFF.md                  <- this file (WHAT was built and where it stands)
understanding_the_project.md        <- WHY each decision was made, with its basis; add new decisions there
.claude/launch.json                 <- preview config "support-ui" (starts the app on port 8000)
README.md                           <- start here: one-screen intro + which document to read
PROJECT_OVERVIEW.md                 <- the whole project: purpose, users, architecture diagrams
project_info.md                     <- every file and folder, what it does, in plain words
twitter_dataset/                    <- raw Twitter support data the user downloaded (do not commit)
  twcs.csv                          516 MB, 2,811,774 tweets, md5 73e961b2837626de89618a3f35f7bd6c
  README.md                         what the file is, source, licence (written 28 Nov; the HF card was an empty template)
history/                            <- NOT used by the app: 3 plan docs from 21 Nov, the first README (23 Nov),
                                       and semantic-cache-router/ (older scaffold; reused ideas only)
customer-support-ai-codebase/       <- only holds the app folder now (renaming it would break the venv's .exe launchers)
  customer-support-ai/              <- THE APP. Work happens here.
    README.md                       full docs: run steps, API, how it works, all eval tables
    requirements.txt, pytest.ini
    app/
      main.py            FastAPI app: POST /draft, /draft/{id}, /draft/{id}/review, /queue, /stats, /health, GET / (UI)
      retrieval.py       Bitext intent classifier (TF-IDF + logistic regression) = picks 1 of 27 help docs; scope check via embeddings
      embeddings.py      all-MiniLM-L6-v2 via ONNX (no torch); caches train embeddings
      escalation.py      escalation rules + reasons (low_confidence, out_of_scope, risky_intent, upset_customer)
      tone.py            upset detection: GoEmotions emotion model (ONNX) + support frustration cues
      drafting.py        template drafts, Gemini via LiteLLM (optional), model router (pick_model / explain_route)
      brand.py           brand mode: drafts from a brand's own past replies (AmazonHelp)
      escalation_model.py learned "will the customer need a follow-up" model for brand mode
      store.py           SQLite log of drafts and reviews (var/drafts.db)
      static/index.html  the UI (single file, no external libraries); 3 tabs, "Store policies" first
      static/dashboard.html  the manager's dashboard at /dashboard (session 4), updates every 3 s
      dashboard.py       GET /dashboard (page) and GET /dashboard/summary (its numbers, from the log)
      -- added in session 2 (store policies mode, Pebble & Pine) --
      shop_api.py        POST /shop/draft, GET /shop/status, GET /shop/policies (ties the pieces below together)
      policies.py        policy search (RAG retrieval): meaning + 0.5 x words, over sections + example questions
      emergency.py       emergency phrase lists: safety, security, legal, crisis
      router.py          hard rules + 5-part complexity score -> "local_ai" or "person"
      policy_reply.py    prompt for the local AI, policy-text fallback reply, fact check
      local_llm.py       Ollama client (plain HTTP, standard library only)
      -- added in session 3 --
      cloud_llm.py       cloud AI client, "OpenAI-style" requests (any host; also Ollama's /v1)
      ai.py              AIChain: tries AIs in AI_ORDER (default cloud,local), falls back on failure
    data/
      bitext_train.jsonl (24,184) / bitext_heldout.jsonl (2,688)   Bitext synthetic support data, 27 intents
      help_docs.json / .md        27 help docs, one per intent
      twitter_eval.jsonl          300 real Twitter conversations (sampled from twcs.csv)
      twitter_eval_labels.json    Claude's hand labels: which help doc fits each ticket, or none (NOT human-checked)
      twitter_eval_tone_labels.json Claude's hand labels: is the customer upset (192/300) (NOT human-checked)
      brands/amazonhelp/          train.jsonl (54,008), test.jsonl (22,773), stats.json (from twcs.csv)
      pebble_pine/                MADE-UP store: README.md, policies/*.md (38 sections), test_questions.jsonl (80)
    scripts/
      eval_draft.py      Bitext held-out + Twitter eval for general mode -> reports/draft_eval.json
      prep_brand.py      builds data/brands/<brand>/ from twcs.csv (~35 s)
      eval_brand.py      brand-mode eval on the test period -> reports/brand_eval_amazonhelp.json
      eval_tone.py       compares upset detectors on the tone labels -> reports/tone_eval.json
      eval_shop.py       store policies mode: search, emergency, cut-off and router -> reports/shop_eval.json
                         --with-ai: also asks the real AI for every reply the router sends to it
                         -> reports/shop_ai_eval_<local|cloud>.json (every reply saved, for reading)
    tests/test_draft.py, test_brand.py, test_shop.py, test_dashboard.py, test_chat.py   118 tests, all passing (28 Nov, session 4)
    reports/             JSON results of the evals above
    var/                 caches (git-ignored, ~237 MB): intent model, train embeddings, AmazonHelp embeddings,
                         escalation model, drafts.db. All rebuildable.
    .venv/               Python 3.14 venv (Windows)
```

## 3. How to run (Windows, PowerShell, from customer-support-ai-codebase/customer-support-ai)

```powershell
.venv\Scripts\uvicorn app.main:app                         # UI at http://127.0.0.1:8000, API docs at /docs
.venv\Scripts\python -m pytest -q                          # 118 tests (~2 min with models cached)
.venv\Scripts\python scripts\eval_shop.py                   # store policies mode (~30 s)
.venv\Scripts\python scripts\eval_shop.py --with-ai         # + 50 real AI replies (~12 min locally); --max N for a quick try
.venv\Scripts\python scripts\eval_draft.py
.venv\Scripts\python scripts\eval_tone.py
.venv\Scripts\python scripts\prep_brand.py --brand AmazonHelp --csv ..\..\twitter_dataset\twcs.csv
.venv\Scripts\python scripts\eval_brand.py --brand AmazonHelp
```

- **Rebuilding the venv:** `python -m venv .venv` then `pip install -r requirements.txt` (add `pyflakes` for linting).
  Installed versions: fastapi 0.165, uvicorn 0.54, scikit-learn 1.9.1, numpy 2.5, onnxruntime 1.32, tokenizers 0.23, pandas 3.1, pytest 9.2.
- **Models download once into ~/.cache/huggingface:** sentence-transformers/all-MiniLM-L6-v2 (~90 MB) and
  SamLowe/roberta-base-go_emotions-onnx (quantized, ~125 MB). Also downloaded during experiments but NOT used:
  Xenova/twitter-roberta-base-sentiment-latest.
- **Cache build times (first run only):**
  - Bitext classifier: ~25 s.
  - Bitext train embeddings: ~3 min.
  - AmazonHelp train ticket + reply embeddings: ~24 min.
  - AmazonHelp test embeddings: ~10 min.
- **Server startup** takes a few seconds (loads the classifier, embeddings and emotion model). The first AmazonHelp request loads its index (~2 s).
- **Preview pane:** `.claude/launch.json` at the folder root has config `support-ui`.
- **No hot reload:** the server runs without `--reload`, so restart it after editing Python files.
- **Repo state:** there is no git repo in this folder (nothing has been committed anywhere).

## 4. What was done, in order (23 Nov 2026)

1. **Understood the project.** It started as dataset prep plus plans; nothing was built yet.
   The plan docs (now in history/, e.g. draft-endpoint-plan-2026-11-21.md) refer to old paths like `files/data/...` and `~/workspace/goals/...` from another machine.
2. **Built POST /draft** (general mode, Bitext help docs):
   - **Retrieve:** the intent classifier picks a help doc. Held-out accuracy is 99.93%, but Bitext is synthetic and easy.
   - **Draft:** the template draft is the help doc's best-matching agent response. With GEMINI_API_KEY + litellm, Gemini drafts and must cite `[doc:<intent>]`.
   - **Escalate:** on low confidence, risky intent or upset tone. LLM failure falls back to the template draft.
   - **Endpoints:** review loop (accept/edit/reject), /queue, /stats; SQLite log.
3. **Fixed wrong confident matches.**
   - **Labels:** hand-labelled the 300 Twitter tickets for "which doc fits".
   - **Problem:** 28 of 32 auto-drafts were the wrong doc.
   - **Fix:** an embedding scope check. If the closest training ticket is below 0.65 similarity, the ticket is out of scope: escalate, with no draft. Wrong auto-drafts dropped to 1 of 3.
   - **Rejected alternative:** a word-overlap check, because Bitext's vocabulary is tiny (no "please"), so it flagged ordinary tickets.
   - **Finding:** the 27 generic Bitext docs cover only ~1.6% of real tickets (measured on 5,000 random real tweets).
4. **Looked at the full Twitter dataset** (twitter_dataset/twcs.csv) and proposed a brand-specific approach. The user chose **AmazonHelp**.
5. **Built brand mode for AmazonHelp.** In /draft, `brand: "AmazonHelp"` switches modes.
   - **Data:**
     - pairs of (customer's first tweet -> agent's first reply), with multi-part replies joined;
     - private details scrubbed into placeholders (`{{Link}}`, `{{Order Number}}`, `{{Customer Name}}`, phone numbers, emails, agent signatures);
     - the 300 eval conversations excluded;
     - time split: train before 20 Nov 2017, test 20 Nov to 3 Dec 2017.
   - **Draft:** the "consensus" past reply among the 10 most similar past tickets. The response returns `similar_cases`.
   - **Learned escalation:** label = the customer tweeted again after the first reply; TF-IDF + similar-ticket follow-up rate, logistic regression.
   - **Results:**
     - covers 88.5% of test tickets (Bitext docs: 1.6%);
     - draft meaning similarity to the real agent reply is 0.51, against 0.21 for the Bitext template and 0.32 for the single most common reply;
     - escalation model AUC 0.63, precision 68.8% at 0.7 (hand rules: 53.3%).
6. **Built the UI** (app/static/index.html, served at /):
   - **Data source:** `/draft` returns `checks` (plain-language checks with value/limit) and `route` (router tier, model, why, whether an LLM was used); the UI only displays them.
   - **User requirements:** NO EM DASHES anywhere in the interface; no jargon; plain words.
7. **Fixed tone and routing after user feedback.** "My delivery was marked as delivered, but I never received my order. Do something." was not flagged as upset and was routed to the Fast model.
   - **New tone check** (app/tone.py), upset if either:
     - the GoEmotions model's max of anger/annoyance/disappointment/disapproval is >= 0.15, or
     - a frustration cue matches (demands action, has contacted before, has been waiting, order never arrived, threatens to leave, strong words, "!!", shouting).
   - **Evaluation:** on Claude's tone labels (test half): precision 86%, recall 79%; the old keyword rule had recall 48%. It flags ~9% of calm Bitext tickets (mostly ones that swear).
   - **Rejected:** a plain sentiment model, because it rates "I forgot my password" as very negative.
   - **Router:** now picks the Advanced (strong) model for upset customers, sensitive requests (risky intents: refund, cancel, complaint, delete account, contact human), long messages (> 60 words) and reasoning words (why, how come, explain, calculate, compare, difference). Otherwise it uses the Fast model.
   - **Reason key renamed** from `angry_tone` to `upset_customer`.
8. **Redesigned the UI** after the user said it was too small and asked for something classy with a short loading animation:
   - wide two-column desktop layout (sticky composer on the left, results on the right) and larger type;
   - gradient background and glass cards, light and dark themes;
   - a five-stage pipeline tracker animation (~1 s) plus shimmer skeleton cards;
   - results that fade in; decision banner with reason tags; check cards with limit markers; two model cards; Copy reply button;
   - stacks to one column on phones.

## 5. Key thresholds (env vars, defaults)

| Env var | Default | What it controls |
|---|---|---|
| `CONFIDENCE_THRESHOLD` | 0.5 | Bitext topic match below this goes to a person, with no draft |
| `SIMILARITY_FLOOR` | 0.65 | General mode: closest Bitext training ticket below this means out of scope, with no draft |
| `BRAND_SIMILARITY_FLOOR` | 0.6 | Brand mode: closest past ticket below this means out of scope |
| `BRAND_ESCALATION_PROB` | 0.7 | Learned follow-up probability at or above this goes to a person |
| `UPSET_THRESHOLD` | 0.15 | Emotion model upset score at or above this counts as upset |
| `CHEAP_MODEL` / `STRONG_MODEL` | `gemini/gemini-2.5-flash` / `gemini/gemini-2.5-pro` | Fast and Advanced models; IDs may be outdated, change via env |
| `GEMINI_API_KEY` | not set | Without it, no LLM is called: drafts are templates or past replies |
| `DRAFT_DB`, `DATA_DIR`, `CACHE_DIR` | | Paths for the log database, data and caches |
| `POLICY_FLOOR` | 0.40 | Store mode: best policy meaning match below this = not covered, goes to a person |
| `COMPLEXITY_LIMIT` | 0.40 | Store mode: complexity score at or above this goes to a person |
| `INSTANT_LIMIT` | 0.20 | Customer chat: under this (and passing every check) the AI's reply is sent at once; from here to COMPLEXITY_LIMIT an agent checks it first |
| `LOCAL_MODEL` | `qwen3:8b` | Store mode: Ollama model name (check `ollama list`) |
| `OLLAMA_URL` | `http://127.0.0.1:11434` | Where Ollama listens (127.0.0.1, not localhost: faster on Windows) |
| `LOCAL_TIMEOUT` / `LOCAL_CONTEXT` | 180 s / 4096 tokens | Wait for a local reply / context window sent to Ollama |
| `CLOUD_AI_URL` / `CLOUD_AI_MODEL` | not set | Cloud host address (ending in /v1) and its model name. Cloud AI is off until both are set |
| `CLOUD_AI_KEY` | not set | Cloud API key. Shell only, never in a file |
| `CLOUD_AI_TIMEOUT` | 60 s | Wait for a cloud reply |
| `AI_ORDER` | `cloud,local` | Order to try the AIs; an unconfigured cloud AI is left out |

## 6. Known limitations and caveats (be honest about these)

- **Gemini has never been called.** There is no Gemini key; general and brand modes' LLM paths are tested only with a fake completion function.
  (The store mode's local AI HAS now run for real: section 11.)
- **Hand labels are Claude's, not a human's.** twitter_eval_labels.json and twitter_eval_tone_labels.json are lenient on borderline cases. Ask the user to spot-check them.
- **Bitext is synthetic.** Its 99.9% accuracy does not reflect real tickets. On real Twitter tickets, general mode escalates ~99%.
- **AmazonHelp brand mode:**
  - The data is from 2017, so drafts may repeat outdated policy.
  - The escalation label is weak (AUC 0.63).
  - Non-English replies keep plain agent initials like "TY": the scrub only removes the `^AB` form. Fixing it means rerunning prep_brand.py, which changes train.jsonl's mtime and triggers a ~24 min re-embed.
- **Older eval figures:** eval_draft.py and eval_brand.py call `escalation_reasons` without a `tone` argument, so they still use the OLD keyword angry_tone rule. Their escalation numbers predate the tone fix.
- **Licence:** the Twitter dataset licence is believed to be CC BY-NC-SA (non-commercial). The HF mirror's README was a blank template.
- **Rude wording in the UI:** some "closest known question" notes show real customer text with swearing.
- **Desktop UI not seen full-size:** it was only checked scaled down in Claude's small preview pane. The user should check it full-screen.
- **semantic-cache-router not wired in:** the scaffold's cache isn't connected to /draft, so the "tokens saved" metric doesn't exist yet.
- **Store policies mode (session 2):**
  - Pebble & Pine is invented; Claude wrote the policies, example questions, test questions,
    labels, and adjusted the weights after seeing mistakes. Its numbers are a sanity check only.
  - The fact check only catches numbers, links, emails and citations, not a wrong claim with
    no number in it. Measured in session 4: 5 of 48 replies that passed it were plainly wrong.
  - Known routing misses: anger shown only with CAPITALS/"!!!" ("WHERE IS MY REFUND???"),
    off-topic questions that resemble shipping ("my train is delayed"), product questions
    ("is the duvet 100% cotton?") correctly go to a person because no policy covers products.
  - tone.py's "has been waiting" cue fires on product age ("stopped working after 4 months").
  - Emergency phrases are word lists: they will miss some wordings. "smoking" will also fire
    on e.g. "I'm a smoker"-type messages (not seen in tests).

## 7. Where we left off / sensible next steps

**Last thing done (27 Nov 2026):** the store policies mode (section 8) is built, tested
(81 tests pass) and checked in the preview. The user is installing Ollama and downloading a
Qwen 8B model. Nothing is half-finished.

**Update (session 3):** the AI can now be local, cloud, or both; see section 10 first.

**Update (session 4, 28 Nov):** steps 1 to 4 below are DONE. Results and the new next steps are
in section 11; read that instead of the list below.

**Next step when the user is back with Ollama ready:**
1. `ollama list` to get the exact model name; set `LOCAL_MODEL` if it is not `qwen3:8b`.
2. Start the app; the UI pill should say "Local AI connected".
3. Run the store examples, then all 50 `local_ai` test questions through the real model:
   measure seconds per reply on this computer, how often the fact check rejects replies, and
   read the replies for quality (wrong claims the fact check can't see). Consider adding a
   script for this (e.g. extend eval_shop.py with a `--with-ai` flag).
4. Check the 2 off-topic questions that slip past the cut-off ("car tyres", "train delayed")
   get NO_ANSWER from the model.

Other candidate next steps (not started; ask the user which):
- Have the user spot-check data/pebble_pine/ (policies and test labels).
- Get a Gemini key (the user's decision) and try real LLM drafts and the router for real.
- Update eval_draft.py / eval_brand.py to use the new tone model and refresh their numbers.
- Have the user spot-check the two Claude-made label files.
- Add accept / edit / reject buttons to the UI (the API already supports it) to collect the acceptance rate.
- Fix the non-English agent-initials scrub in prep_brand.py (needs re-embedding).
- Add a semantic cache in front of /draft to measure tokens saved.
- Add more brands (prep_brand.py works for any brand in twcs.csv, e.g. AppleSupport, SpotifyCares).
- Deploy, write a demo, use Postgres/pgvector instead of SQLite.

## 8. Session 2 log (27 Nov 2026): policy RAG + local AI router

**Goal (user's words, summarised):** a made-up store with sample policies; a RAG pipeline that
puts the right policy text in front of the model; a router that scores complexity (emergency,
tone, frustration, stress) and sends each ticket either to a **local LLM** (Ollama, a Qwen 8B
model the user is downloading) or to a **person**. Build everything except actually connecting
Ollama; keep the code simple to read; log progress here.

Progress log (newest last):
- Started. Read all app code. Plan: sample policies -> policy search -> emergency check ->
  router -> draft + fact check -> new endpoint -> UI tab -> tests + eval -> docs.
- **Sample store written:** "Pebble & Pine", a made-up Indian home and kitchen shop (prices in ₹).
  `data/pebble_pine/policies/*.md`: 8 topics, 38 sections, 5 marked "(person only)" (account
  security, delete account, product safety, talk to a person, complaint). `data/pebble_pine/README.md`
  explains the format. 80 test questions in `data/pebble_pine/test_questions.jsonl` (Claude's
  labels, written BEFORE the router so they don't bend to fit it).
- **Policy search built** (`app/policies.py`). Findings on the 72 in-scope test questions:
  - Section text alone matched badly (right section first 53/72): customer wording looks
    nothing like policy prose. Fix: each section has a "Customers ask:" line of 3 to 4 example
    questions (worded differently from the test questions), searched alongside the text.
  - Compared ways to combine meaning search and word search: meaning + 0.5 x words was best
    for the top 3 (69/72; top 1: 57/72). Rank fusion (RRF) was worse for the top 3 (61/72).
  - "How well do the policies cover this?" (best meaning score): off-topic questions score
    0.19 to 0.47, in-scope ones mostly 0.45+, but a few real ones score 0.33 to 0.43. A
    single cut-off cannot separate them perfectly. To be tuned in the eval.
- **Note:** the models load slowly when the Hugging Face hub is slow to answer. With the
  models already cached, set `HF_HUB_OFFLINE=1` to skip the network check.
- **Emergency check written** (`app/emergency.py`): phrase lists for safety, security, legal
  and crisis. Narrowed phrases that misfire on normal messages ("I'm shocked at the service",
  "I reset my password and it still fails", "you sent an item I didn't order").
- **Router, local AI client, reply + fact check, endpoint built:** `app/router.py`,
  `app/local_llm.py` (Ollama over plain HTTP, no new packages; checks if Ollama is running and
  has the model), `app/policy_reply.py`, `app/shop_api.py` (POST /shop/draft, GET /shop/status,
  GET /shop/policies). Wired into `app/main.py`. `get_tone` moved into `app/tone.py` (shared).
- **The emotion model had vanished from the Hugging Face cache** (only MiniLM was left), so the
  app could not start. Re-fetched it (~125 MB, took ~100 s). If startup hangs, check the cache.
- **Tuning, with `scripts/eval_shop.py` (writes reports/shop_eval.json):**
  - Policy cut-off: 0.45 wrongly rejected 8/72 real questions; **0.40** rejects 3 and lets 2/8
    off-topic through. Off-topic ones that get through still face the AI's NO_ANSWER rule + fact
    check, so the lower cut-off was chosen.
  - Score weights, first version summed to 1 (0.25/0.25/0.15/0.20/0.15). **Design flaw found:** a
    long, calm message with 3 problems could never reach the limit, so complexity alone could
    never send to a person. Changed so frustration (0.40) and complexity (0.40) each equal the
    limit (0.40) and can decide alone; feeling (0.30), stress (0.30) and weak policy fit (0.20)
    need a second sign. Feeling was lowered because the emotion model rates plain problem reports
    ("the password reset link isn't working") as fully "disappointed". Score capped at 1.
  - **Honesty note:** these weight changes were made after looking at mistakes on all 80
    questions, so the router figures below are optimistic. The tune/test split in the script
    only protects the choice of limit.
  - Result at cut-off 0.40, limit 0.40: **72/80 routed as labelled** (test half 38/40):
    4 "cautious" (sent to a person, AI could have done it) and 4 "risky" (sent to the AI, a
    person should have): "WHERE IS MY REFUND??? ...!!!" (anger only in capitals and "!!!"), a
    triple-"why" complaint sitting right on the limit, and 2 off-topic questions ("car tyres",
    "train delayed") that look like shipping questions. Emergency check: 8/8 caught, 0 false alarms.
- **Shared tone change (affects ALL modes):** `app/tone.py` now lowercases shouted words before
  the emotion model ("this is RIDICULOUS" 8% upset -> "ridiculous" 29%). Reran eval_tone.py:
  shipped detector test precision 86% -> 87%, recall 79% -> 80%, calm Bitext flagged 9.0% -> 9.2%.
- **UI:** new first tab "Store policies" (default), with a "Local AI connected / not connected"
  pill and five steps: policies found, safety checks, complexity score (with its 5 parts), who
  handles it, suggested reply + fact check. The other two tabs are unchanged.
- **Tests:** `tests/test_shop.py`, 34 tests (local AI replaced by a fake). Full suite: 80 passed.
- **Preview check found and fixed 3 things:**
  - App startup hung on the Hugging Face network check even with models cached. Fixed in
    `app/embeddings.py`: `hub_file()` loads from the local cache first and only downloads if
    the file is missing (used by both models). Startup no longer needs the network.
  - "Is Ollama running?" took 1.5 to 3 s when it isn't: on Windows a closed port waits out the
    whole timeout, and "localhost" tries IPv6 then IPv4. Now 127.0.0.1 with a 0.5 s timeout,
    cached 10 s. Requests went from ~4.2 s to ~0.6 s.
  - For "the kettle sparked", search ranked Product recalls above Product safety, so the agent's
    starting text was about recalls. Emergencies now use the store's policy for that kind
    (safety -> warranty#safety, security -> account#security, legal -> help#complaint; crisis
    gets no canned text). +1 test: full suite **81 passed**.
- **Docs:** README has a new "Store policies mode" section (how it works, Ollama setup, results).
  Two store example chips ("Do you take UPI?", the wedding one) were swapped for "How long do
  refunds take?" and "Can I return a pillow I already opened?", because both old ones fall just
  under the policy cut-off and went to a person, so the demo never showed the local AI route.

## 10. Session 3 log (27 Nov 2026): local AI, cloud AI, or both

**Why:** the user realised Qwen3 8B is an open model, so it can also run in the cloud.
This machine (Intel Core 7 240H, 16 GB RAM, Intel integrated graphics only) runs it on
the processor alone, estimated 30 to 90 s per reply (NOT measured yet). A cloud GPU
would take about 1 to 3 s, at the cost of internet, a small fee per message, and
customer messages leaving the machine. The user chose to **support both**.

What was built:
- `app/cloud_llm.py`: CloudLLM, "OpenAI-style" POST <url>/chat/completions with a Bearer
  key; status checks GET <url>/models and that the model is listed (strict: an empty
  list counts as not offered). Adds "/no_think" for Qwen3 models (Qwen3's own switch).
  The local AI still uses Ollama's own API, because only that reliably takes num_ctx
  and think=false.
- `app/ai.py`: AIChain + build_ai(AI_ORDER). First connected AI writes; on failure the
  next one is tried and the failed one is marked not connected until its next status
  check (local 10 s, cloud 60 s). Without cloud settings it is the local AI alone, so
  default behaviour is unchanged.
- `Status` / `Reply` gained `where` ("local" | "cloud"); `Reply.problems` records a
  failed earlier AI. `app.state.local_llm` was renamed `app.state.ai`.
- API: `local_ai` gained `where`; `/shop/status` gained `where` and `ais` (every AI's
  status). The route name `local_ai` was KEPT (API, test labels, eval) for history.
- UI: "Local AI" wording became "AI"; step 4 shows "Local AI" or "Cloud AI" card; pill
  "AI connected: <model>, on this computer / in the cloud"; "Backup used." when a
  fallback happened. No em dashes (checked).
- Tests: +10 (cloud status/request format, chain order/fallback, build_ai, endpoint
  fallback). Full suite 91 passed.
- Checked against the REAL Ollama server (model not downloaded yet): both clients reach
  it and report "not downloaded" / "doesn't offer" correctly; cloud chat gets a 404.
- Bug caught in preview: a shell heredoc turned "\n" into a real newline inside a JS
  string and broke the whole page script. Fixed. Lesson: edit index.html with Edit, not
  shell heredocs.

**State when session ended:** the qwen3:8b download (`ollama pull`) looked stalled: the
partial blob (sha256-a3de86cd..., 4983 MB) had not changed since 22:58. Rerunning
`ollama pull qwen3:8b` resumes it. No real model reply has been seen yet, local or cloud.
No cloud host or key chosen yet (user's decision; keys go in the shell only).

**Next:** finish the download; measure local speed (`ollama run qwen3:8b --verbose`);
then the `--with-ai` eval (section 7 step 3), ideally run once local and once cloud on
the same 50 questions to compare speed, fact-check rejections and quality. The UI's
1 s loading animation will look stuck during a slow local reply: add a "the AI is
writing" message once real timings are known.

**28 Nov 2026:** discussed replacing the router's phrase lists with a trained model
(embedding matching, or XGBoost-style on the part scores). The user decided to KEEP
the existing weighted score ("the existing system works"); logged as ST10 in
understanding_the_project.md, with what would make it worth revisiting. The user also
asked for that decision log; it now covers 80 decisions.

**28 Nov 2026, folder clean-up and docs:**
- To the Recycle Bin (undo-able): `customer-support-ai-datasets/` (byte-identical copy of 5
  data files), the Twitter folder's empty HF dataset card + `gitattributes`, `var/brand_build.log`
  and `var/brand_eval.log` (old console output; results are in reports/), `__pycache__/`
  and `.pytest_cache/`.
- Moved to `history/` (with a README): the 3 plan docs from 21 Nov, the old zip README
  (`codebase-readme-2026-11-23.md`) and `semantic-cache-router/`. Code comments and the app
  README now point there.
- New: `README.md` (start here), `PROJECT_OVERVIEW.md` (purpose, users, architecture,
  9 Mermaid diagrams, all checked to render), `project_info.md` (file map in plain words),
  `twitter_dataset/README.md`, `history/README.md`. Decisions logged as F1 to F5.
- Kept the double-nested app folder: moving it breaks the venv's .exe launchers.
- Checked after: 91 tests pass, the running app answers.

## 11. Session 4 log (28 Nov 2026): first real AI replies

**Start state:** the qwen3:8b download had finished (5.2 GB, Q4_K_M, `ollama list`).
The handoff's "download stalled" note was out of date.

What was done:
- First two real replies through `write_reply` (refunds, opened pillow): both passed the
  fact check. 33.9 s for the very first (includes loading the model into memory), 12.9 s next.
- `scripts/eval_shop.py --with-ai [--max N]`: after the usual checks, asks the real AI
  (through `build_ai()`, so `AI_ORDER` picks local or cloud) for every question the router
  sends to the AI, and writes `reports/shop_ai_eval_<local|cloud>.json` with a summary and
  every reply. Decisions E4 to E6 in understanding_the_project.md.
- Ran it on all 50 (the 46 correctly routed + the 4 the router wrongly sends to the AI).
- Checked the app: pill says "AI connected: qwen3:8b, on this computer"; "How long do refunds
  take?" drafted in 8.6 s, fact check passed, ~9.9 s for the whole request.

**Results (local, Intel Core 7 240H, CPU only):**

| What | Result |
|---|---|
| Seconds per reply (model already loaded) | median 13.4, range 6.1 to 17.1 |
| First reply when the model is not loaded | ~34 s (Ollama unloads it after 5 min idle by default) |
| Passed the fact check | 48 of 50 |
| Rejected by the fact check | 2, both for "no policy section named"; numbers/links never caught anything |
| Used NO_ANSWER | 0 of 50, including both off-topic questions |
| Passed replies citing the section the label expects | 46 of 47 |

**Read by hand (Claude, against the policy text), the 48 that passed:**
- 38 correct.
- 2 leave out something that matters: cash on delivery's ₹49 fee; "your bank reverses a
  failed payment by itself within 7 business days" (told the customer to contact us instead).
- 3 state things about the customer's order the AI cannot know: "your refund was approved",
  "the item was cancelled because it went out of stock" (twice).
- 5 plainly wrong: "no recalls on our electric kettle" (it can't know); "we do not assemble
  bed frames" (free assembly exists in metros over ₹15,000); "we deliver to Shimla" (the policy
  says check your PIN); a month-old missing refund "may take up to 7 business days" (it is
  overdue and should be chased); "my train is delayed" answered with the late-parcel policy.
- Off-topic: "car tyres" was stopped only because the reply named no policy section (the model
  wrote "we don't sell car tyres", not NO_ANSWER). "Train delayed" got through.
- Cosmetic: the sign-off is sometimes on the same line as the last sentence.

**What this means:** speed on this laptop is fine for a human-reviewed draft (about 13 s, not
30 to 90 s). The risk is wrong claims with no number in them, which the fact check can't see,
and a model that never says NO_ANSWER. All judgements above are Claude's; worth a spot-check.

**Next (not started; the user's choice):**
1. Make replies safer: prompt changes (never state facts about the customer's order; when a
   policy says "check", don't confirm), and/or a second "does every sentence follow from the
   sections?" check, then rerun `--with-ai` and compare with this run.
2. UI: a "the AI is writing" message during the ~13 s wait; consider `OLLAMA_KEEP_ALIVE` to
   avoid the 34 s first reply.
3. The same 50 questions through a cloud host, once one is chosen.

**Later in session 4 (user's request, with a reference image of a sales-chat dashboard):**
- **Store result order changed** (`index.html`, `renderShop`): 1. "Who answers" (decision,
  reasons, Local AI / Person cards), 2. Suggested reply + fact check, then under "How the
  assistant decided": complexity score, safety checks, policies found.
- **Manager dashboard** at http://127.0.0.1:8000/dashboard (link top right of the main page):
  - greeting and "N messages need a person";
  - 6 tiles with change against the period before;
  - "Who handles messages" bar with reasons and an insight;
  - "Waiting for a person" (Take over) and "Drafts waiting for approval" (Review);
  - "Your AI" card and a live activity table.
  Filters: assistant (all / store / general / Amazon) and period (today / 7 / 30 days / all).
  Updates every 3 s. Take over / Review use `POST /draft/{id}/review`. Decisions U7 to U15.
- `Store.rows()` added; `app/dashboard.py` does all the counting (`summarize`, pure, tested).
- Bug found by a test and fixed: two messages logged in the same millisecond listed in the
  wrong order (sort now by time, then id).
- Both pages send `Cache-Control: no-cache` (the preview kept an old copy of the page).
- Checked in the preview, light and dark: a message sent in the background appeared on the
  dashboard within 4 s; Take over and Approve both saved and the numbers updated.
- **Test data written to var/drafts.db while checking** (Claude's own messages, not the
  user's): #26 "I want to speak to a manager about my broken lamp" (taken over, status
  edited), #25 "Can I return a pillow I already opened?" (approved), plus #22 to #28
  from trying examples. The older open messages (#1 to #21) were left untouched.
- Tests: `tests/test_dashboard.py`, 12 tests. Full suite 103 passed.
- **Layout fix after the user's screenshot (1920 px screen):** the dashboard was capped at
  1360 px and centred, and its tiles were stretched into empty boxes. Now full width, one
  card grid: 4 columns from 1500 px, 2 below, 1 on phones (decision U8a). Lists show 6
  rows, the activity table 8, so the bottom row comes out even.
- **Second layout fix (user: "should be scroll-able and the text font should be larger"):**
  all sizes now in rem from a root that grows with the screen (16px at 1280, 18.6px at 1920,
  20.6px at 2400; decision U8b). 3 columns from 1400 px, page scrolls, live activity full
  width with 10 rows, list messages wrap to 2 lines. Checked at 2400 / 1920 / 1280 / phone:
  no sideways scrolling, nothing cut off in tiles, the reply panel fits a phone.

## 12. Session 4, part 2 (28 Nov 2026): customer chat, agent inbox, test chat

**User's request:** a normal chat for customers; simple questions answered by the AI at
once, complex ones show "An agent is replying to your query, please wait 2-5 minutes" and go
to an agent; an agent page with the question, why it came, the AI's suggested reply, Approve /
Edit; the old assistant page becomes an admin test chat whose messages never reach the
dashboard. Decisions C1 to C10 in understanding_the_project.md.

**Pages** (all full width, rem sizes, shared top bar except the customer chat):
| Page | Path | File |
|---|---|---|
| Customer chat (Pebble & Pine) | /chat | app/static/chat.html |
| Admin test chat + analysis | / | app/static/index.html (rebuilt as a chat) |
| Agent inbox | /agent | app/static/agent.html |
| Manager dashboard (customer messages only) | /dashboard | app/static/dashboard.html |

**Code:**
- `app/handling.py` (new): the shared steps: assess, write_ai_reply, suggestion_for_agent,
  delivery_for (instant | agent), log_message. `INSTANT_LIMIT` env var, default 0.20.
- `app/chat.py` (new): POST /chat/send, GET /chat/{conversation}, GET /agent/queue,
  POST /agent/{id}/send, the /chat and /agent pages. Agent messages answer the customer at
  once and write the AI suggestion as a background task.
- `app/shop_api.py`: /shop/draft now uses handling.py; returns delivery, customer_sees,
  instant_limit; logs channel "test".
- `app/store.py`: 4 new columns added in place (channel, conversation, delivery, ai_text);
  status `auto_sent`; rows(channel), update(), set_open_status(), conversation().
- `app/dashboard.py`: customer rows only; new reason kinds (check_first, needs_details, no_ai);
  "approved" now means an agent sent the AI's suggestion unchanged.
- `app/local_llm.py`: status check timeout 0.5 s -> 2 s (C9, a real failure seen in testing).
- Tests: `tests/test_chat.py` (12), test_shop and test_dashboard updated. **115 passed.**

**Checked end to end with the real qwen3:8b:** simple question answered instantly in the
customer chat (41.6 s the first time: the model was loading; about 10 to 22 s after); complex
message: wait text in 1.0 s, AI suggestion in the inbox 12 s later, agent approved, reply
appeared in the customer's chat within 3 s; dashboard counted only the 3 customer messages;
a test-chat message stayed out of both. Customer messages #29 to #31 in var/drafts.db are
Claude's test conversation; #30 ("My order still hasn't arrived...") is still waiting.

**Real data (user asked "can we train on more than 50 real replies"):**
`scripts/eval_router_real.py` -> `reports/router_real_eval.json`, 3,000 real AmazonHelp
tickets (decisions E7, E8). The score has a weak real link to "customer wrote again"
(AUC 0.53; 48% below 0.10 to 60% above 0.40); under 0.20, 52.8% vs 58.2%. It can't grade our
AI's replies (Amazon's policies, not ours). Found: real "simple" messages often ask about one
specific order or aren't questions; these shouldn't be answered instantly.

**Next (not started; the user's choice):**
1. Stop instant replies for requests about one specific order or that aren't questions.
2. Train an "is one reply likely to settle it?" model on the 54,008 real tickets (as brand mode
   does, AUC 0.63) and use it with the score for the instant decision (E8).
3. Prompt changes for the wrong-but-confident replies (recall, bed frame, Shimla), then rerun
   `eval_shop.py --with-ai`.

### 12b. Agent take-over and the business guide (28 Nov 2026)

**Agent take-over (decisions C11 to C14):** in the agent inbox, "Take over chat" on a question
joins the customer's chat. The customer sees "A support agent has joined the chat"; their new
messages skip the AI and go straight to the agent ("Your live chats" at the top of the inbox,
with "N new"). The agent types freely (Enter sends); each message answers all waiting messages
in that chat. "Hand back to AI" leaves; anything unanswered goes back to the inbox.
- `app/store.py`: new table `chat_events` (joined | agent | left), live_since(),
  live_conversations(), answer_live(), LIVE_NOTE.
- `app/chat.py`: timeline() (the whole chat as the customer sees it, used by both pages);
  POST /agent/chats/{conversation}/take-over | send | hand-back; GET /chat/{conversation} now
  returns timeline, live, waiting; /agent/queue returns live chats separately.
- `app/handling.py`: LIVE_REASON; delivery "live". `app/dashboard.py`: reason kind "live".
- Pages: agent.html (live chat view, Take over / Hand back / Use the AI's suggestion);
  chat.html draws the server's timeline and keeps listening while an agent is in the chat.
- Tests: 3 new in test_chat.py. **118 passed.**
- Checked in the browser with Claude's conversation `claude-check-live-01` (messages #38, #39 in
  var/drafts.db; they show on the dashboard as customer messages).

**BUSINESS_GUIDE.md (new, top folder):** who to sell to, how stores plug it in (chat bubble,
WhatsApp, helpdesk app, email, Shopify order lookup), what to build before a pilot, Indian data
law and AI disclosure, onboarding in "suggest only" mode, pricing guesses, risks, sources.
Decisions B1 to B3.

## 9. User preferences noticed

- **UI:** no em dashes; plain language with no jargon; clean, classy, large-enough desktop layout; a short loading animation.
- **Process:** wants to be asked before big direction changes ("first check and suggest"). Picked AmazonHelp when offered a choice.
- **Honesty:** values measured, honest results (what improved and what it cost).


### 12c. Gemini, the new look, chat context (28 Nov 2026)

- **AI:** Gemini 3.1 Flash Lite only (`GEMINI_API_KEY`, typed hidden by `scripts/run_with_gemini.ps1`).
  Lowest thinking level: median 2.5 s a reply (12/12 passed the fact check, reports/gemini_latency.json).
  The 50-question test hit the free tier's limit and did not run; rerun with the cap in place.
- **Cap:** 14 calls a minute (G9). **Limit:** COMPLEXITY_LIMIT 0.70 (G7). **Context:** last 8 chat
  messages in the prompt, one greeting per chat (G8).
- **Look:** shared `app/static/app.css`, sidebar, three-pane inbox (D1 to D7), built with the skills
  in `.agents/skills`.
- **Local AI:** qwen3:8b is no longer downloaded in Ollama (`ollama pull qwen3:8b` to bring it back);
  not needed with a Gemini key.
- Tests: **126 passed.**

### 12d. GitHub repo and deploy files (28 Nov 2026)

- **Repo:** the app folder is now a git repo, pushed to github.com/abhinandan1706/tilly (branch `main`).
  Docs live in `docs/`. Not committed (`.gitignore`): `.venv/`, `var/` (caches, rebuilt on start),
  databases, `.env`, and the Twitter-derived data (`data/brands/`, `data/twitter_eval*`).
- **Deploy:** `Dockerfile` (Python 3.12, builds the model caches at build time, listens on `$PORT`).
  `GEMINI_API_KEY` is set as a host secret. `DRAFT_DB` should point at a persistent disk (decision F6, F7).
- **Render (F8, F9):** `render.yaml` Blueprint, free plan, health check `/health`, `GEMINI_API_KEY`
  asked for in Render. Memory cut from ~900 MB to ~494 MB (Windows measure) to fit the 512 MB plans;
  if Render reports out of memory, move to the standard plan (2 GB). F10: /draft index lazy, ~445 MB.
- **Emotion model off on Render (F11):** `EMOTION_MODEL=off` in `render.yaml`, explained at the top of
  the README. Turn it back on with a plan of 1 GB or more.
- **F12:** `EMOTION_MODEL=off` now lives in the Dockerfile (render.yaml is read only for Blueprint services); startup logs `startup: <step>, peak memory N MB` on Linux.
- **F13:** the Docker build only downloads the search model (the /draft index embedding made a Render build run 90+ min).
- **F14: not deployed.** The user chose to keep it on GitHub only. Open options if this comes back:
  find what goes over 512 MB on Render (the `startup:` log lines), run locally behind a Cloudflare
  quick tunnel, or a paid plan. `/agent` and `/dashboard` have no login: add one before any public link.
