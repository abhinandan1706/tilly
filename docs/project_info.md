# Project info: what is where, and what it does

This project is a **helper for customer support teams**. A customer's message comes in;
the app finds the right help text, suggests a reply, and decides whether the reply can be
drafted by AI or whether a person should handle the message. A person always approves the
reply before it is sent.

This file is a map of the folder. For the full picture (purpose, users, diagrams) read
`PROJECT_OVERVIEW.md`. For why things were built the way they were, read
`understanding_the_project.md`.

## The map

```
customer-support-ai-codebase/                    the project folder
│
├── README.md                                    start here
├── PROJECT_OVERVIEW.md                          the whole project explained, with diagrams
├── project_info.md                              this file
├── understanding_the_project.md                 why each decision was made
├── PROJECT_HANDOFF.md                           work diary: what was done, where we left off
├── BUSINESS_GUIDE.md                            how real stores could use it, and how to sell it
│
├── customer-support-ai-codebase/
│   └── customer-support-ai/                     THE APP (all the working code is in here)
│       ├── app/                                 the program itself
│       ├── data/                                help texts, store policies, test messages
│       ├── scripts/                             tools that build data and measure results
│       ├── tests/                               automatic checks that the code still works
│       ├── reports/                             saved results of the measurements
│       ├── var/                                 saved work the app can rebuild (not shared)
│       ├── .venv/                               the installed Python and libraries (not shared)
│       ├── README.md                            technical guide: how to run, settings, results
│       ├── requirements.txt                     list of libraries to install
│       ├── pytest.ini                           settings for the automatic checks
│       └── .gitignore                           which folders git should never save
│
├── twitter_dataset/                             raw real-world data (large, not shared)
│   ├── twcs.csv
│   └── README.md
│
├── history/                                     old plans and an older starter project (not used)
│
└── .claude/launch.json                          lets Claude Code start the app in its preview window
```

Why the app sits two folders deep: the folder was first shared as a zip with that layout.
Renaming the folders now would break the installed Python (it remembers its full path),
so it was left as it is.

---

## Documents at the top

| File | What it is for | Who should read it |
|---|---|---|
| `README.md` | One screen: what this is, how to start it, which document to read next. | Everyone, first. |
| `PROJECT_OVERVIEW.md` | The full story: the problem, who uses it, how it works, diagrams, results, limits. | Anyone who wants to understand the project properly. |
| `project_info.md` | This map. | Anyone looking for a file. |
| `understanding_the_project.md` | Every decision and the reason behind it, even when the reason is "it was easier". | Anyone asking "why is it done this way?" |
| `PROJECT_HANDOFF.md` | The work diary: what each session did, settings, known problems, next steps. | Whoever continues the work (including Claude). |
| `BUSINESS_GUIDE.md` | Taking it to real stores: who to sell to, how it plugs in, what to build first, laws, pricing ideas, with sources. | Anyone planning to sell or deploy it. |

---

## The app: `customer-support-ai-codebase/customer-support-ai/`

### `app/`: the program

The app has three **modes** (the three tabs on its web page). The files below are grouped
by the part of the job they do.

**Starting point and web page**

| File | What it does |
|---|---|
| `main.py` | Starts the app and loads everything it needs. Handles the "General help" and "Amazon" modes, the review buttons (accept, edit, reject), the queue of messages waiting for a person, and the statistics. |
| `shop_api.py` | Handles the "Store policies" mode: runs each step for one message and returns the result. |
| `static/index.html` | The admin test chat at http://127.0.0.1:8000: a chat on the left, why the assistant answered that way on the right. Test messages never reach the agent inbox or dashboard. |
| `static/dashboard.html` | The manager's dashboard at http://127.0.0.1:8000/dashboard: what the assistant is doing, updated every 3 seconds, with Take over and Review buttons. |
| `dashboard.py` | Works out the dashboard's numbers from the customer messages in the log (counts, waiting lists, reasons, insight) and serves the page. |
| `handling.py` | What happens to one store message: checks, the AI's reply or suggestion, and whether it goes to the customer at once or to an agent. Shared by the test chat and the customer chat. |
| `chat.py` | The customer chat and the agent inbox: sending a message, reading a chat, the agents' queue, sending an agent's reply. |
| `static/chat.html` | The customer chat at /chat: a full-window chat box for the made-up store. |
| `static/agent.html` | The agent inbox at /agent: waiting questions, why each came, the AI's suggested reply, Approve and send / Edit, and Take over chat to talk to the customer live. |

**Understanding the message**

| File | What it does |
|---|---|
| `retrieval.py` | General help mode: works out what the message is about (one of 27 topics) and picks the matching help article. |
| `embeddings.py` | Turns a sentence into a list of numbers that captures its meaning, so the app can tell when two messages mean the same thing even with different words. Used by almost every mode. |
| `tone.py` | Is the customer upset? Uses an emotion-reading model plus a list of frustration phrases ("still waiting", "do something"). |
| `policies.py` | Store mode: finds the 3 store policy sections that best answer the message, and how well they cover it. |
| `emergency.py` | Store mode: spots emergencies (fire, hacked account, legal threats, a customer in danger) from lists of phrases. |

**Deciding who handles it**

| File | What it does |
|---|---|
| `escalation.py` | General help mode: the rules that send a message to a person (unsure topic, unknown topic, sensitive topic, upset customer). |
| `router.py` | Store mode: safety rules first, then a "complexity score" from five parts. High score or any rule: a person. Otherwise: the AI. |
| `escalation_model.py` | Amazon mode: a small trained model that predicts whether the customer will need more than one reply. |
| `brand.py` | Amazon mode: finds similar past tickets and picks the most typical past reply as the draft. |

**Writing the reply**

| File | What it does |
|---|---|
| `drafting.py` | General help and Amazon modes: builds the draft (from the help article, or with Gemini if a key is set) and picks the Fast or Advanced model. |
| `policy_reply.py` | Store mode: the instructions given to the AI, the backup reply made from the policy text, and the **fact check** that rejects replies with numbers or links not found in the policies. |
| `ai.py` | Store mode: decides which AI writes the reply (cloud first, this computer as backup, or just one) and switches to the backup if one fails. |
| `local_llm.py` | Talks to the AI model running on this computer (through the Ollama program). |
| `cloud_llm.py` | Talks to an AI model running on a cloud service. Off until you set it up. |

**Remembering**

| File | What it does |
|---|---|
| `store.py` | Saves every message, draft, decision and review in a small database file (`var/drafts.db`), so the statistics can be worked out. |
| `__init__.py` | Empty. Python needs it to treat `app/` as one package. |

### `data/`: what the app reads

| File or folder | What it is |
|---|---|
| `help_docs.json`, `help_docs.md` | 27 help articles, one per topic (order tracking, refunds, passwords...). Same content in two formats: `.json` for the app, `.md` for people. |
| `bitext_train.jsonl` | 24,184 example customer messages with their topic. Practice material (written by a company, not real customers). The topic-finder learns from it. |
| `bitext_heldout.jsonl` | 2,688 more examples kept aside, only for testing. |
| `twitter_eval.jsonl` | 300 real customer conversations from Twitter, for testing on real wording. |
| `twitter_eval_labels.json` | For each of those 300: which help article fits, or none. Labelled by Claude, not yet checked by a person. |
| `twitter_eval_tone_labels.json` | For each of those 300: is the customer upset? Labelled by Claude, not yet checked by a person. |
| `brands/amazonhelp/` | About 77,000 real AmazonHelp conversations (customer's first message, agent's first reply), with private details replaced. `train.jsonl` (54,008, older) is what the app learns from; `test.jsonl` (22,773, later) is for testing; `stats.json` has the counts. |
| `pebble_pine/` | A **made-up** store used to test the Store policies mode. `policies/` has 8 policy files (returns, shipping, payments, offers, orders, account, warranty, help) split into 38 sections. `test_questions.jsonl` has 80 test messages with the right answer. `README.md` explains the format. |

### `scripts/`: tools you run by hand

None of these run while the app is running.

| File | What it does |
|---|---|
| `prep_brand.py` | Builds `data/brands/<brand>/` from the raw Twitter file. Works for any company in it. Takes about 35 seconds. |
| `eval_draft.py` | Measures General help mode on the Bitext and Twitter test sets. Writes `reports/draft_eval.json`. |
| `eval_brand.py` | Measures Amazon mode on the later test period. Writes `reports/brand_eval_amazonhelp.json`. |
| `eval_tone.py` | Compares ways of detecting upset customers. Writes `reports/tone_eval.json`. |
| `eval_router_real.py` | Runs the store's router on 3,000 real AmazonHelp messages and checks its score against what really happened (did the customer write again?). Writes `reports/router_real_eval.json`. |
| `eval_shop.py` | Measures Store policies mode: policy search, emergencies, cut-off, routing. Writes `reports/shop_eval.json`. With `--with-ai` it also has the real AI write every reply the router sends to it, and writes `reports/shop_ai_eval_local.json` (or `_cloud`) with speed, fact-check results and every reply. |

### `tests/`: automatic checks

Run them after any change: `.venv\Scripts\python -m pytest -q` (118 checks, about 2 minutes).
They never call a real AI; a pretend one stands in.

| File | What it checks |
|---|---|
| `test_draft.py` | General help mode, reviews, queue, statistics. |
| `test_brand.py` | Amazon mode. |
| `test_shop.py` | Store policies mode, the local and cloud AI, and switching to the backup. |
| `test_dashboard.py` | The manager's dashboard: its counts, waiting lists, reasons, filters, and that test messages stay out. |
| `test_chat.py` | The customer chat and agent inbox: instant answers, hand-overs to an agent, approve and edit, taking over and handing back a chat, chats kept apart. |

### `reports/`: saved results

The JSON files written by the `eval_*.py` scripts. The README and `PROJECT_OVERVIEW.md` quote
these numbers. Safe to delete: running the script again recreates them.

### `var/`: saved work (rebuilt automatically)

The app saves slow work here so it doesn't redo it every start. **Everything except
`drafts.db` can be deleted safely**; it is rebuilt on the next start, which can take a while.

| File | What it is | Rebuild time |
|---|---|---|
| `intent_model.pkl` | The trained topic-finder for General help mode. | ~25 s |
| `train_emb.npy`, `train_emb.json` | The meaning-numbers for the 24,184 practice messages. | ~3 min |
| `brands/amazonhelp/tickets.*`, `replies.*` | Meaning-numbers for 54,008 past Amazon tickets and replies. | ~24 min |
| `brands/amazonhelp/test_tickets.*` | Same, for the test period (only the eval script needs it). | ~10 min |
| `brands/amazonhelp/escalation.pkl` | The trained "will they need another reply?" model. | under 1 min |
| `drafts.db` | **The log of every message checked and every review.** Not rebuilt: deleting it loses the history and statistics. | n/a |

### Other files in the app folder

| File | What it is |
|---|---|
| `.venv/` | The project's own copy of Python and its libraries (about 465 MB). Recreate with `python -m venv .venv` then `.venv\Scripts\pip install -r requirements.txt`. |
| `requirements.txt` | The libraries the app needs (FastAPI web server, scikit-learn, ONNX Runtime for the models, and so on). |
| `pytest.ini` | Settings for the automatic checks. |
| `.gitignore` | Tells git never to save `.venv/`, `var/` and Python's cache folders. |
| `__pycache__/` folders | Python creates these by itself to start faster. Ignore them; safe to delete any time. |

---

## Outside the app folder

| Folder or file | What it is |
|---|---|
| `twitter_dataset/twcs.csv` | 2.8 million real support tweets from 2017 (516 MB). Only needed to rebuild the Amazon data or add another company. Non-commercial licence. Don't share it. See its `README.md`. |
| `history/` | The first plans (21 Nov 2026), the first README, and `semantic-cache-router/`, an older starter project this app borrowed ideas from. Not used by the app. See its `README.md`. |
| `.claude/launch.json` | Tells Claude Code how to start the app in its preview window (port 8000). |

## Things that live outside this folder

- **AI models downloaded once** into your user folder (`~/.cache/huggingface`): the meaning
  model all-MiniLM-L6-v2 (~90 MB) and the emotion model roberta-base-go_emotions (~125 MB).
- **Ollama** (the program that runs AI models on this computer) and its downloaded models
  live in Ollama's own folders, not here.
- **Cloud AI keys** are never stored in any file. They are set in the terminal only.

## Never share or commit

`.venv/`, `var/` (the meaning-numbers and the review log), `twitter_dataset/` (real people's
tweets, non-commercial licence), and any API key.
