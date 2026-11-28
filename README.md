# Tilly: a support assistant for online stores

Tilly answers simple customer questions from the store's own policies and hands everything risky,
upset or unclear to a person. The other documents are in [docs/](docs/README.md).

> [!WARNING]
> **Tilly is not deployed anywhere.** It runs on your own computer (see Run below).
> **The Docker image runs with the emotion model turned off.** It was set up for Render's free plan
> (512 MB of memory), and the app with the emotion model needs more. Even with it off, Render's free
> plan still ran out of memory, so the Render deploy was dropped (28 Nov 2026).
> The `Dockerfile` sets `EMOTION_MODEL=off`, which saves about 140 MB, so any host built from it
> runs without the model.
>
> **What changes:** the emotion model reads how upset a customer sounds and adds up to 0.30 to
> the message's complexity score, which pushes upset customers to a person. Without it, only
> frustration cues in their words count (demands like "fix this now", "this is the second time",
> "still waiting", "never arrived", "worst service", threats to leave), so **more upset customers
> get an AI reply instead of a person.**
>
> Measured on the store's 80 test questions: **3 more upset customers reach the AI (10 instead of 7)**,
> for example *"This is the third time I'm writing. My order is 2 weeks late and nobody replies."*
> On 300 real support tweets, the cues alone spot **69%** of upset messages against **80%** with the model.
>
> **To turn it back on:** use a plan with at least 1 GB of memory and add the setting
> `EMOTION_MODEL` = `on` in the host's environment settings (on Render: the service's Environment
> tab). Running the app on your own computer without Docker keeps the model on.

## Deploy

The repo has a `Dockerfile`. Any host that builds one works (Render, Railway, Fly.io, Google Cloud Run):

1. Point the host at this repo; it finds the `Dockerfile`. The build downloads the search model
   (a few minutes). The old `/draft` page builds its index on first use, which takes several minutes
   and more memory than the free plan has; the store chat (`/chat`, `/agent`) doesn't use it.
2. Set the secret `GEMINI_API_KEY` in the host's settings (never in a file). Without it the AI
   replies are off and every message goes to an agent.
3. The host sets `PORT`; the app listens on it. Pages: `/chat`, `/agent`, `/dashboard`.
4. Chats and drafts are saved in `var/drafts.db`, which is wiped on every redeploy on most hosts.
   To keep them, attach a disk and set `DRAFT_DB` to a path on it, e.g. `/data/drafts.db`.

**On Render:** Dashboard > New > Blueprint > this repo. `render.yaml` sets it up and asks for the
Gemini key once. It starts on the free plan: that plan sleeps after 15 minutes without visitors (the
next visit waits about a minute), has no disk (step 4), and its 512 MB of memory only fits with the
emotion model off (see the warning at the top). For real customers use a paid plan with a disk.

The Amazon mode needs Twitter-derived data that is not in the repo (see `.gitignore`).

To try the image locally: `docker build -t tilly .` then `docker run -p 8000:8000 -e GEMINI_API_KEY tilly`.

## The `/draft` endpoint (built 23 Nov 2026)

Steps 1–3 of the original plan (`docs/history/draft-endpoint-plan-2026-11-21.md`): a ticket comes in, the right
help doc is retrieved, a grounded reply is drafted with citations, and risky,
angry or unclear tickets go to a human queue with reasons. Every request and
every human review (accept / edit / reject) is logged.

## Run

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\uvicorn app.main:app --reload      # UI at http://127.0.0.1:8000, API docs at /docs
.venv\Scripts\python -m pytest -q                # 91 tests (5 brand tests skip if the corpus isn't built)
.venv\Scripts\python scripts\eval_draft.py       # writes reports/draft_eval.json
.venv\Scripts\python scripts\eval_shop.py        # store policies mode, writes reports/shop_eval.json
.venv\Scripts\python scripts\eval_shop.py --with-ai   # + real AI replies, writes reports/shop_ai_eval_local.json (~12 min)

# Brand mode (AmazonHelp) from the raw Twitter file, once:
.venv\Scripts\python scripts\prep_brand.py --brand AmazonHelp --csv <path to>\twcs.csv   # ~35 s
.venv\Scripts\python scripts\eval_brand.py --brand AmazonHelp     # ~40 min first time (embeddings), writes reports/brand_eval_amazonhelp.json
```

The first start downloads the MiniLM embedding model (~90 MB, once), trains
the classifier (~25 s) and embeds the 24,184 training tickets (~3 min). Both
are cached in `var/`, so later starts take about 3 seconds. The first
AmazonHelp request loads that brand's index (~2 s); after that, requests take ~30 ms.

## Store policies mode: policy RAG + local AI router (built 27 Nov 2026)

The first tab in the UI, and `POST /shop/draft` (`app/shop_api.py`). It answers for
**Pebble & Pine, a made-up store** whose sample policies were written by Claude for
testing (`data/pebble_pine/`, see its README). Each message goes through five steps:

1. **Find policies** (`app/policies.py`): picks the 3 best of 38 policy sections.
   Score = meaning match (MiniLM, over the section text and its "Customers ask:"
   example questions) + 0.5 x shared-word match (TF-IDF).
2. **Safety checks** (`app/emergency.py`, `app/router.py`): any of these sends the
   message straight to a person: an emergency (safety, security, legal, crisis),
   a "person only" topic (account security, account deletion, product safety,
   asking for a person, complaints), the customer asking for a person, or no
   policy matching well enough (best meaning match below `POLICY_FLOOR` = 0.40).
   For an emergency, the agent's starting text is the store's policy for that kind
   of emergency.
3. **Complexity score** (`app/router.py`): five parts, each 0 to 1, weighted and
   added, capped at 1: frustration 0.40, complexity 0.40, upset feeling 0.30,
   stress 0.30, weak policy match 0.20. Frustration or complexity at full
   strength is enough on its own. The others need a second sign.
4. **Decide:** a score at or above `COMPLEXITY_LIMIT` (0.70, raised from 0.40 on 28 Nov 2026) goes to a person; below it, to the local AI.
5. **Reply** (`app/policy_reply.py`, `app/ai.py`): the AI (local or cloud) gets the 3 policy
   sections and must cite them as `[policy:<id>]`. A **fact check** then rejects the
   reply if it cites nothing, cites a section it wasn't given, or contains a number,
   link or email address that isn't in those sections or the customer's message.
   A rejected reply sends the message to a person. If no AI is connected,
   the reply is the best policy section itself (no AI), and the UI says so.

A person still approves every reply (`POST /draft/{id}/review` works for these too).

### Connecting the local AI (Ollama)

Nothing else to install in Python: the app talks to Ollama over plain HTTP.

```powershell
ollama pull qwen3:8b          # or the model you want
ollama list                   # shows its exact name
$env:LOCAL_MODEL = "qwen3:8b" # only needed if the name is different
.venv\Scripts\uvicorn app.main:app
```

The "AI" pill in the UI turns green when Ollama is running and has the model.
Other settings: `OLLAMA_URL` (default `http://127.0.0.1:11434`), `LOCAL_TIMEOUT`
(seconds, default 180), `LOCAL_CONTEXT` (tokens, default 4096). Qwen3's slow
"thinking" mode is switched off for drafting.

### Running the AI in the cloud instead (or as well)

Qwen3 is an open model, so cloud hosts run it on fast GPUs: about 1 to 3 s per
reply instead of up to a minute on a laptop processor. The trade-offs: it needs
internet, costs a little per message, and **the customer's message is sent to
that host**. `app/cloud_llm.py` speaks the "OpenAI-style" request most hosts accept.

```powershell
$env:CLOUD_AI_URL   = "https://<host>/v1"   # the host's address, ending in /v1
$env:CLOUD_AI_MODEL = "<model name>"        # names differ by host, e.g. qwen/qwen3-8b
$env:CLOUD_AI_KEY   = "<your key>"          # set in the shell only, never in a file here
$env:AI_ORDER       = "cloud,local"         # the default: cloud first, local as backup
.venv\Scripts\uvicorn app.main:app
```

`app/ai.py` tries the AIs in `AI_ORDER`: the first connected one writes the reply;
if it fails (no internet, timeout), the next one is tried and the failed one is
skipped for a while. Other orders: `local,cloud` (cloud only as a backup), `local`,
`cloud`. With no cloud settings, nothing changes: the local AI works on its own.
The UI and `GET /shop/status` say which AI wrote each reply and where it runs, and
when a backup was used. To try the cloud code without an account, point it at
Ollama's OpenAI-style door: `CLOUD_AI_URL=http://127.0.0.1:11434/v1`, `CLOUD_AI_MODEL=qwen3:8b`.
The route is still called `local_ai` in the API and test labels, for history.

### Results (`reports/shop_eval.json`, 80 test questions, no AI model involved)

| What | Result |
|---|---|
| Right policy section in the top 3 (what the AI reads) | 69 of 72 |
| Right policy section first | 57 of 72 |
| Emergencies caught / false alarms | 8 of 8 / 0 |
| Routed where the label says (local AI or person) | 72 of 80 |
| Sent to the AI when a person should handle it | 4 |
| Sent to a person when the AI could have handled it | 4 |

The 4 "should have gone to a person" cases: "WHERE IS MY REFUND??? ...!!!" (anger only
in capitals and "!!!", which the emotion model misses), a triple-"why" complaint right
on the limit, and 2 off-topic questions that look like shipping questions ("car tyres",
"train delayed"). For those last two, the AI is told to answer NO_ANSWER when the
policies don't cover a question, which the fact check turns into "send to a person".
With the real model it never did (see below).

**Read these numbers with care:** Claude wrote the policies, the example questions,
the test questions and their labels, and adjusted the weights after seeing the
mistakes. They show the pieces work as intended, not how well this does on real
customers. The fact check also can't catch a wrong claim that has no number in it.

### Real AI replies (`reports/shop_ai_eval_local.json`, 28 Nov 2026)

qwen3:8b (Q4_K_M) through Ollama on this laptop's processor (Intel Core 7 240H, 16 GB), on
the 50 questions the router sends to the AI. Every reply is saved in the report.

| What | Result |
|---|---|
| Seconds per reply, model already loaded | median 13.4 (6.1 to 17.1) |
| First reply when the model has to load | ~34 s |
| Passed the fact check | 48 of 50 (the 2 rejected named no policy section) |
| Said NO_ANSWER | 0 of 50, off-topic questions included |
| Passed replies citing the expected section | 46 of 47 |
| Passed replies read as correct (Claude, against the policies) | 38 of 48 |
| Passed replies with a plainly wrong claim | 5 of 48 |
| Passed replies stating facts about the customer's order it can't know | 3 of 48 |
| Passed replies leaving out something that matters | 2 of 48 |

The wrong ones: "no recalls on our electric kettle", "we do not assemble bed frames" (free
assembly exists over ₹15,000 in metros), "we deliver to Shimla" (policy: check your PIN),
a month-old missing refund "may take up to 7 business days", and "my train is delayed"
answered with the late-parcel policy. None has a number in it, so the fact check passed
them all. "Car tyres" was stopped only because that reply named no section. A person reads
every draft anyway (P1), but these show what the reviewer has to watch for.

## Brand mode: drafting from a brand's own past replies

Send `{"ticket": ..., "brand": "AmazonHelp"}` and `/draft` stops using the 27
generic Bitext docs. Instead it uses 54,008 real AmazonHelp conversations
from Twitter (customer's first tweet → agent's first reply, before 20 Nov 2017):

1. **Prep** (`scripts/prep_brand.py`): pairs from `twcs.csv`. Multi-part
   replies are joined. @handles, links, phone numbers, order IDs, emails, agent
   signatures and customer names in greetings are replaced with placeholders
   like `{{Link}}`. The 300 eval conversations are excluded. Train is before
   20 Nov 2017; test (22,773) is 20 Nov–3 Dec, which includes Black Friday.
2. **Draft** (`app/brand.py`): find the 10 most similar past tickets
   (embeddings) and reuse the **consensus** reply: the one most like the other
   neighbours' replies, weighted by closeness. With a Gemini key, the LLM
   adapts the top 5 past cases instead and must cite them as `[case:<id>]`.
   The response lists the 5 most similar past cases.
3. **Escalate**:
   - `out_of_scope`: the closest past ticket is below 0.6 (`BRAND_SIMILARITY_FLOOR`).
   - `likely_follow_up`: the learned model (`app/escalation_model.py`) gives a
     probability of 0.7 or more (`BRAND_ESCALATION_PROB`) that the customer
     will need another reply. It was trained on whether the customer tweeted
     again after the first reply, using the ticket text plus the follow-up rate
     of similar past tickets.
   - `upset_customer`: same tone check as general mode (see below).

### Results on the test period (`reports/brand_eval_amazonhelp.json`)

Drafting, 3,000 random test tickets, compared with the reply the agent actually sent:

| Strategy | Meaning similarity to real reply | Same action (link or not) |
|---|---|---|
| **Consensus past reply (shipped)** | **0.51** | **64.7%** |
| Nearest past reply | 0.45 | 63.1% |
| Most common reply ("report this here: {{Link}}") | 0.32 | 51.6% |
| Random past reply | 0.22 | 51.3% |
| Old Bitext help-doc template | 0.21 | 47.6% |

- **Coverage:** 88.5% of test tickets have a past ticket at 0.6 or above and get a draft. With the generic Bitext docs it was 1.6% of real tickets.
- **Where quality drops:** below 0.6, reply similarity falls to 0.41.
- **Rarely word-for-word:** only 0.8% of drafts are near-identical to what the agent wrote. Amazon agents personalise most replies, so drafts are a starting point for the reviewer.

Escalation, all 22,773 test tickets (55.5% of customers followed up):

| | Flagged | Precision | Recall |
|---|---|---|---|
| **Learned model at 0.7** | 20.9% | **68.8%** | 26.0% |
| Hand rules (angry tone or risky Bitext intent) | 38.0% | 53.3% | 36.5% |
| Escalate everything | 100% | 55.5% | 100% |

The learned model's AUC is 0.63. The similar-tickets follow-up rate alone gets 0.60.

**Read these with care:**
- **The escalation label is weak.** "Customer tweeted again" includes customers answering the agent's question, and 4.5% of follow-ups are just thanks. The model beats the hand rules (whose precision is below the 55.5% base rate on this label), but 0.63 AUC is modest.
- **Meaning similarity is an automatic proxy,** not a human judgement of reply quality. The real test is reviewers accepting drafts (`/stats`).
- **Non-English replies keep agent initials.** They end in plain initials like "TY" or "HM", which the signature scrub misses; the English `^AB` form is removed.
- **The data is 2017 Amazon content.** Drafts may cite outdated policies. The source dataset is (to my knowledge) CC BY-NC-SA, so this is for non-commercial use.

## Pages

| Page | Address | Who uses it |
|---|---|---|
| Customer chat | http://127.0.0.1:8000/chat | Customers of the made-up store. Just a chat box. |
| Test chat | http://127.0.0.1:8000/ | The admin: ask test questions, see what the customer would get and why. |
| Agent inbox | http://127.0.0.1:8000/agent | Agents: questions handed to a person, why, the AI's suggested reply, Approve and send / Edit, Take over chat. |
| Manager dashboard | http://127.0.0.1:8000/dashboard | The manager: what the assistant is doing, live. Customer messages only. |

**Customer chat flow** (`app/handling.py`, `app/chat.py`):
- A simple question (the router chose the AI, complexity score under `INSTANT_LIMIT` = 0.20, the
  fact check passed, no blank only an agent can fill): the AI's reply goes straight to the customer.
- Anything else: the customer sees "An agent is replying to your query, please wait 2-5 minutes."
  at once; the message goes to the agent inbox; the AI writes a suggested reply for the agent in
  the background (not for a crisis or a message no policy covers). Scores from 0.20 to 0.70 mean
  the AI's reply is fine to draft but an agent checks it first.
- The agent approves or edits; the reply appears in the customer's chat within a few seconds.
- Or the agent clicks **Take over chat**: the customer sees "A support agent has joined the chat",
  their new messages go straight to the agent (no AI), and the agent writes freely until they
  click **Hand back to AI**.
- Test-chat messages are logged as tests: they never reach the agent inbox or the dashboard.

Measured with the real qwen3:8b on this laptop: an instant answer takes 10 to 20 s (about 40 s
if the model has to load first); a message for an agent is answered with the wait text in about
1 s and its AI suggestion reaches the inbox about 12 s later.

## UI (test chat)

Open http://127.0.0.1:8000, type a customer message and choose "General help
articles" or "Amazon's past replies". The page shows each step the real
pipeline took:
1. what the message is about;
2. every check, with its limit;
3. which model the router picked, and why;
4. the decision and the suggested reply.

The page (`app/static/index.html`) draws everything from the `checks` and
`route` fields that `/draft` returns, so it always shows the rules the server
actually applied. Each message you check is saved like any other request, so
it also appears in `/queue` and `/stats`.

In "Store policies" mode the result starts with **who answers** (the AI or a person,
and why), then the **suggested reply**, then "How the assistant decided": the
complexity score, the safety checks and the policies found.

### Manager dashboard (`/dashboard`)

http://127.0.0.1:8000/dashboard (or "Manager dashboard" at the top right of the main page)
shows what the assistant is doing, updated every 3 seconds:
- how many messages need a person;
- tiles: messages received, drafted by the assistant, sent to a person, urgent, waiting,
  drafts approved, each compared with the period before;
- who handles messages (assistant or person), why messages went to a person, and an insight;
- **Waiting for a person** (urgent first) with **Take over**: write and save your own reply;
- **Drafts waiting for approval** with **Review**: approve as written, edit, or reject;
- the AI's status, typical reply time and share of replies, and a live activity table.

Filter by assistant and period. The numbers come from the same log as `/stats`
(`app/dashboard.py`); Take over and Review use `POST /draft/{id}/review`. The demo is not
connected to a real inbox, so saving a reply never reaches a customer.

## API

| Method | Path | What it does |
|---|---|---|
| POST | `/draft` | `{ticket, brand?}` → draft, citations, confidence, `status` (`pending_review` or `escalated`), `reasons`. With `brand: "AmazonHelp"`: also `similar_cases` and `escalation_probability` |
| POST | `/draft/{id}/review` | `{action: accept \| edit \| reject, edited_reply?, note?}` |
| GET | `/draft/{id}` | the logged row |
| GET | `/queue?status=escalated` | human queue (or `pending_review` for one-click approvals) |
| GET | `/stats` | escalation rate, draft acceptance rate, median time to reply, median latency, LLM tokens |
| GET | `/health` | doc count and thresholds |
| GET | `/dashboard` | the manager's dashboard page |
| GET | `/chat`, `/agent` | the customer chat page and the agent inbox page |
| POST | `/chat/send` | `{conversation, text}` → the customer's message and what they see back (`delivery`: instant or agent) |
| GET | `/chat/{conversation}` | one customer's chat, with agents' replies as they arrive |
| GET | `/agent/queue` | customer messages waiting for an agent: why, the suggested reply, the earlier chat |
| POST | `/agent/{id}/send` | `{text}` the agent's reply (the suggestion unchanged = approved, otherwise edited) |
| POST | `/agent/chats/{conversation}/take-over` | the agent joins the chat; the AI stops answering it |
| POST | `/agent/chats/{conversation}/send` | `{text}` a live message; answers every waiting message in that chat |
| POST | `/agent/chats/{conversation}/hand-back` | the agent leaves; unanswered messages return to the inbox |
| GET | `/dashboard/summary?period=today\|7d\|30d\|all&assistant=all\|shop\|general\|amazon` | everything the dashboard shows: counts and changes, waiting lists, reasons, insight, AI status, latest activity |

## How it works

- **Retrieve** (`app/retrieval.py`): the 27 help docs are one per intent, so
  retrieval is intent classification. TF-IDF (words + character n-grams) and
  logistic regression, trained on the 24,184 train rows. The top probability
  is the confidence score.
- **Scope check** (`app/embeddings.py`): the classifier always picks one of
  the 27 docs, so it can be very sure on tickets the docs don't cover at all.
  Each ticket is therefore embedded (all-MiniLM-L6-v2 via ONNX, no torch) and
  compared to all 24,184 training tickets. If the closest one is below
  `SIMILARITY_FLOOR` (env var, default 0.65), the ticket is out of scope.
  The response includes `similarity` and `closest_known_ticket`.
- **Draft** (`app/drafting.py`): with no `GEMINI_API_KEY`, the draft is the
  doc's verbatim agent response that best matches the ticket's words
  (`mode: template`, 0 tokens). With a key and `pip install litellm`, Gemini
  drafts from the top docs and must cite them as `[doc:<intent>]`. Short
  calm, simple tickets use `CHEAP_MODEL` (the Fast model). `STRONG_MODEL` (the
  Advanced model) handles upset customers, sensitive requests (refunds,
  cancellations, account changes), long tickets and "why/explain" tickets.
  Both are env vars; both default to `gemini/gemini-3.1-flash-lite`. If the LLM
  call fails, the template draft is used and the error is returned.
  `{{Placeholders}}` are kept and listed for the reviewer.
- **Escalate** (`app/escalation.py`): any of
  - `low_confidence`: below `CONFIDENCE_THRESHOLD` (env var, default 0.5). No draft is returned.
  - `out_of_scope`: no training ticket is close in meaning (see Scope check). No draft is returned.
  - `risky_intent`: cancel_order, complaint, contact_human_agent, delete_account, get_refund. A suggested draft is still returned.
  - `upset_customer` (`app/tone.py`): either the emotion model
    (roberta-base-go_emotions, ONNX) scores anger, annoyance, disappointment
    or disapproval at 15% (`UPSET_THRESHOLD`) or more, or the message shows a
    support frustration cue: demands ("do something"), repeat contact ("third
    time", "nobody answers"), long waits, "never received" or "marked as
    delivered", threats to leave, strong words, `!!` or shouting.
  - `ungrounded_draft`: the LLM reply cited no doc or said NO_ANSWER.
- **Log** (`app/store.py`): SQLite at `var/drafts.db` (`DRAFT_DB` env var),
  standing in for Postgres/Supabase.

Nothing is ever sent to a customer automatically. Every draft waits for a
human to accept, edit or reject it.

## Upset-customer check (`reports/tone_eval.json`)

I (Claude) hand-labelled the 300 real Twitter tickets for "is the customer
upset" (`data/twitter_eval_tone_labels.json`; 192 are upset). A person hasn't
checked these labels yet. The threshold was picked on the dev half, and the
results below are on the test half:

| Detector | Precision | Recall | Calm Bitext tickets flagged |
|---|---|---|---|
| Old keyword rule | 96% | 48% | 0.1% |
| Frustration cues only | 92% | 69% | 2.2% |
| Emotion model only | 88% | 58% | 8.2% |
| **Emotion model or cues (shipped)** | **87%** | **80%** | 9.2% |

(Updated 27 Nov 2026: shouted words are now lowercased before the emotion model,
because it reads capitals poorly. Before: emotion model only 87% / 58% / 8.0%,
shipped 86% / 79% / 9.0%.)

A plain sentiment model (twitter-roberta) was tried first and rejected: it
rated "I forgot my password" as more negative than real complaints. Most of
the flagged Bitext tickets contain swearing, so they are genuinely rude. The
other eval scripts (`eval_draft.py`, `eval_brand.py`) still use the old keyword
rule, so their escalation numbers predate this change.

## Eval results — 23 Nov 2026 (`reports/draft_eval.json`, template mode)

| | Bitext held-out (2,688) | Twitter eval (300 real tickets) |
|---|---|---|
| Right help doc retrieved | 99.93% | see labelled rows below |
| Escalation precision / recall | 98.6% / 100% | |
| Escalated | 18.8% | 99.0% |
| Auto-drafted for one-click review | 81.2% | 3 tickets |
| Auto-drafted with the **wrong** help doc | 2 of 2,182 | **1 of 3** (was 28 of 32 before the scope check) |
| Median latency | ~76 ms | |

Precision and recall treat "should escalate" as "the true intent is one of the 5 risky intents".

**Twitter labels** (`data/twitter_eval_labels.json`): Claude hand-labelled all 300 tickets with the help docs that would be a fair reply, or none. 101 tickets have no fitting doc. A human hasn't checked these labels yet. Labelling was lenient, so every counted error is a clear one. The rows alternate between dev and test, and the similarity cut-off was set from Bitext held-out only, not from these labels.

**Scope check, before → after:**
- **Twitter:** auto-drafts went from 32 (28 wrong) to 3 (1 wrong: "How can you call this good service?", which is sarcastic, matched to contact_customer_service). 2 tickets that were drafted correctly before now escalate.
- **Bitext held-out:** 6 extra tickets now escalate unnecessarily. They are all heavily misspelled ("information aboutforgotten pass", "how can i purchasse a product").
- **Rejected alternative:** I tried a word-based check first (share of words never seen in Bitext). Bitext's vocabulary is so small (about 1,100 words; "please" never appears) that it also flagged plain tickets like "Where is my parcel?" (6 of 20 hand-written plain tickets, against 2 of 20 for the embedding check).

**Read these numbers with care:**
- **Bitext is easy for this model.** Its rows are synthetic paraphrases of the same templates, so 99.9% here does not mean 99.9% on real tickets.
- **On real Twitter tickets the system now escalates nearly everything** (99%). The 27 Bitext docs cover generic e-commerce questions, while the tweets are about trains, airlines, telecoms and apps. That's correct, safe behaviour, but it means the tool saves little human time until the help docs come from the brand's own support content.
- **Some correct matches still escalate.** "I need a refund for my last purchase" scored 0.47 (correct intent, just under 0.5). It still escalates, as a risky intent, but without a suggested draft.

## Not done yet

- Store policies mode: make the AI's replies safer (wrong claims with no number in them get
  past the fact check, and the model never says NO_ANSWER), then rerun `--with-ai`. Also run
  the same 50 questions through a cloud host.
- Real LLM drafts: needs `GEMINI_API_KEY`. The code path is tested with a fake LLM, never against Gemini.
- Semantic cache in front of `/draft`, so tokens saved can be measured (the 4th eval number).
- Human spot-check of the Twitter labels.
- Real help docs for the target brand(s); until then, real tickets mostly escalate.
- Human-review eval on 30 tickets for acceptance rate and time to first reply (step 4); `/stats` already computes both from review logs.
- Deploy, demo, Postgres/pgvector.
