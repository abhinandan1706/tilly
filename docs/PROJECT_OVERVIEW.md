# Support Reply Assistant: project overview

An AI assistant for customer support teams. It reads a customer's message, finds the help
text that answers it, suggests a reply, and decides whether that reply can be drafted by AI
or whether a person should handle the message. **A person approves every reply. Nothing is
ever sent to a customer automatically.**

Status (28 Nov 2026): a working prototype that runs on one computer. It has been
measured on test data, but has **not been used by a real support team yet**, and its
AI writer has not yet produced a real reply (see [Limits](#11-limits-and-honest-caveats)).

Other documents: `project_info.md` (what each file is), `understanding_the_project.md`
(why each decision was made), `PROJECT_HANDOFF.md` (work diary),
`customer-support-ai-codebase/customer-support-ai/README.md` (technical guide).

---

## Contents

1. [The problem](#1-the-problem)
2. [Who it is for](#2-who-it-is-for)
3. [What it does: three modes](#3-what-it-does-three-modes)
4. [Architecture](#4-architecture)
5. [How one message is handled (Store policies mode)](#5-how-one-message-is-handled-store-policies-mode)
6. [The other two modes](#6-the-other-two-modes)
7. [The human review loop](#7-the-human-review-loop)
8. [Where the data comes from](#8-where-the-data-comes-from)
9. [Technology](#9-technology)
10. [Results so far](#10-results-so-far)
11. [Limits and honest caveats](#11-limits-and-honest-caveats)
12. [Running it](#12-running-it)
13. [What could come next](#13-what-could-come-next)
14. [Plain-word glossary](#14-plain-word-glossary)

---

## 1. The problem

Support teams answer the same questions all day ("where is my order?", "how long do
refunds take?"). Writing each reply by hand is slow. But handing everything to an AI is
risky:

- **AI can make things up**: a wrong refund window or a made-up link reaches a real customer.
- **Some messages must never be automated**: a product that caught fire, a hacked account,
  a legal threat, or a customer in distress.
- **Upset customers need a human**: a polite template sent to someone furious makes things worse.

The project's answer: let the AI do the easy, repetitive drafting, **send the risky and
emotional messages straight to a person**, check the AI's facts, and keep a person in
charge of every reply that goes out.

## 2. Who it is for

| Who | What they do with it |
|---|---|
| **Support agents** (main users) | Open a message, read the suggested reply and the reasons behind the decision, then accept, edit or reject it. Handle the messages sent to a person, using the suggested policy text as a starting point. |
| **Support team leads** | Watch the numbers: how many messages go to a person, how often agents accept drafts unchanged, how long replies take. Adjust the cut-offs (settings) if the AI takes too much or too little. |
| **Whoever writes the help content** | Keeps the help articles or store policies up to date. In Store policies mode these are plain text files a non-programmer can edit. |
| **Customers** (indirectly) | Get faster, consistent replies. They never talk to the AI directly: every reply comes through an agent. |
| **Developers** | Run it, change rules and settings, add a company or a store, re-run the measurements. |

Today the "users" are a demo audience: the store is made up and the real data is from 2017.

## 3. What it does: three modes

The web page has three tabs, one per mode. They share the same building blocks but get
their answers from different places.

| Mode (tab) | Where the answer comes from | Who writes the draft | Decides "person or AI" with |
|---|---|---|---|
| **Store policies** (newest, main) | The written policies of a made-up store, Pebble & Pine (38 sections) | An AI model (Qwen3 8B) on this computer or in the cloud, then a fact check | Safety rules + a complexity score |
| **General help articles** | 27 generic help articles (orders, refunds, passwords...) | The best-matching help text, or Gemini if a key is set | Rules: unsure topic, unknown topic, sensitive topic, upset customer |
| **Amazon's past replies** | 54,008 real past AmazonHelp conversations from 2017 | The most typical past reply to similar messages | A small trained model + an upset-customer check |

Why three: they were built in order, each fixing the previous one's weakness. Generic help
articles covered only about 1.6% of real tweets, so Amazon mode used a company's own past
replies instead (88.5% covered). Past replies can be out of date and can't be controlled, so
Store policies mode uses written policies plus an AI writer with a fact check.

## 4. Architecture

### 4.1 The big picture

```mermaid
flowchart TB
    agent([Support agent<br/>in a web browser])

    subgraph app["The app (FastAPI, runs on this computer, port 8000)"]
        direction TB
        page["Web page<br/>static/index.html"]
        api["Request handlers<br/>main.py, shop_api.py"]

        subgraph understand["Understand the message"]
            direction LR
            topic["Topic finder<br/>retrieval.py"]
            meaning["Meaning model<br/>embeddings.py"]
            tone["Upset check<br/>tone.py"]
            psearch["Policy search<br/>policies.py"]
            emerg["Emergency check<br/>emergency.py"]
        end

        subgraph decide["Decide who handles it"]
            direction LR
            esc["Rules<br/>escalation.py"]
            router["Safety rules + score<br/>router.py"]
            escm["Follow-up model<br/>escalation_model.py"]
        end

        subgraph write["Write the reply"]
            direction LR
            draft["Help text / Gemini<br/>drafting.py"]
            brand["Past replies<br/>brand.py"]
            preply["AI prompt + fact check<br/>policy_reply.py"]
            chain["Which AI<br/>ai.py"]
        end

        log[("Review log<br/>SQLite: var/drafts.db")]
    end

    subgraph ais["AI writers (optional)"]
        direction LR
        ollama["Ollama on this computer<br/>Qwen3 8B"]
        cloud["Cloud AI host<br/>e.g. Qwen3 on a GPU"]
        gemini["Gemini<br/>needs a key, never used yet"]
    end

    agent <--> page
    page <--> api
    api --> understand --> decide --> write
    chain --> cloud
    chain --> ollama
    draft -.-> gemini
    api --> log
```

Everything inside the "app" box runs on one computer, from one Python program. The AI
writers on the right are optional: with none of them, every mode still works and suggests
the policy text, help text or past reply instead.

### 4.2 Building blocks shared by the modes

| Block | What it does | How |
|---|---|---|
| **Meaning model** | Turns a sentence into 384 numbers so "Do you take UPI?" and "Can I pay with Google Pay?" come out close together. | all-MiniLM-L6-v2, a small ready-made model, run through ONNX on the CPU. |
| **Upset check** | Decides if the customer is upset. | A ready-made emotion model (GoEmotions) **or** a frustration phrase ("still waiting", "do something", "!!", shouting). |
| **Review log** | Saves every message, decision, draft and review. | One SQLite database file. |
| **Fallbacks** | A missing or failed AI never breaks a request. | Each mode has a non-AI reply to fall back on, and the page says when it was used. |

### 4.3 What happens on the computer

```mermaid
flowchart TB
    subgraph start["When the app starts (a few seconds)"]
        s1["Load topic finder<br/>(or train it, ~25 s, first time only)"]
        s2["Load meaning-numbers of 24,184 practice messages<br/>(or compute them, ~3 min, first time only)"]
        s3["Load emotion model and store policies"]
        s4["Set up the AI writers<br/>(checked on first use, then every 10 to 60 s)"]
    end
    subgraph first["First Amazon-mode message"]
        a1["Load 54,008 past tickets and replies<br/>(~2 s, or ~24 min the very first time)"]
    end
    start --> ready(["Ready at http://127.0.0.1:8000"]) --> first
```

Slow work is saved in `var/` and reused, so normal starts take seconds.

## 5. How one message is handled (Store policies mode)

### 5.1 The whole journey

```mermaid
flowchart TD
    msg(["Customer message"]) --> search["1. Find policies<br/>3 closest policy sections + how well they cover it"]
    search --> safety{"2. Safety rules<br/>Emergency? Person-only topic?<br/>Asks for a person? Not covered?"}
    safety -- "any rule fires" --> person["Send to a PERSON<br/>(urgent first if emergency)"]
    safety -- "none fire" --> score{"3. Complexity score<br/>0.40 or more?"}
    score -- "yes" --> person
    score -- "no" --> ai["4. AI writes a reply<br/>from the 3 policy sections only"]
    ai --> check{"5. Fact check<br/>numbers, links, sources<br/>all from the policies?"}
    check -- "passes" --> review["Suggested AI reply<br/>waits for an agent"]
    check -- "fails" --> person
    person --> start["Agent gets the matching policy text<br/>as a starting point (none in a crisis)"]
    review --> agent(["Agent accepts, edits or rejects"])
    start --> agent
```

### 5.2 Step by step

**1. Find policies** (`policies.py`). The store's policies are Markdown files; each heading
is a section. Each section lists a few example customer questions, because customers word
things nothing like policy text. The search scores every section by **meaning** (the
meaning model) plus half a point for **shared exact words** ("UPI", "invoice"), and keeps
the top 3. The best meaning score also says how well the policies cover the message at all.

**2. Safety rules** (`router.py`, `emergency.py`). Any one of these sends the message to a
person, whatever else is true:

| Rule | Example |
|---|---|
| Emergency (safety, security, legal, crisis) | "The kettle sparked", "someone ordered on my account", "my lawyer", a customer in danger |
| A person-only topic | account security, deleting an account, product safety, complaints |
| The customer asks for a person | "let me talk to a real person" |
| The policies don't cover it | best match under 40% alike ("recommend a paneer recipe?") |

These are rules, not scores, on purpose: a calm-sounding emergency must never be outvoted.

**3. Complexity score** (`router.py`). Five parts, each from 0 to 1, multiplied by a
weight and added up:

```mermaid
flowchart LR
    f["Frustration signs<br/>x 0.40"] --> sum
    c["Complexity<br/>x 0.40"] --> sum
    e["Upset feeling<br/>(emotion model) x 0.30"] --> sum
    s["Stress and urgency<br/>x 0.30"] --> sum
    p["Weak policy match<br/>x 0.20"] --> sum
    sum(("Score<br/>0 to 1")) --> d{"0.40 or more?"}
    d -- yes --> P["Person"]
    d -- no --> A["AI"]
```

- *Frustration* and *stress* are lists of phrases: one sign found gives half marks, two give full marks.
- *Complexity* counts things: several questions, a long message, "why", "also".
- Frustration or complexity at full strength is enough on its own. The other three need a second sign.

Worked example: "My order still has not arrived and I have been waiting 2 weeks. Do
something!! Also, why was I charged twice?"

| Part | Found | Points |
|---|---|---|
| Frustration | "do something", "been waiting 2 weeks", "!!" | 1.00 × 0.40 = **0.40** |
| Complexity | "why", "also" | 0.50 × 0.40 = **0.20** |
| Upset feeling | emotion model: 16% disappointed | 0.32 × 0.30 = **0.10** |
| Stress | none | **0** |
| Weak policy match | best match 67% alike | 0.10 × 0.20 = **0.02** |
| **Total** | | **0.72, so a person** |

The weights are a judgement call, not learned from data (there is no real labelled data to
learn from yet). See `understanding_the_project.md`, entries ST10 to ST13.

**4. The AI writes a reply** (`policy_reply.py`, `ai.py`). The AI gets strict instructions:
use only the 3 policy sections given, name the section after each sentence, never invent
prices, dates, links or order details, answer "NO_ANSWER" if the sections don't cover it,
and stay under 120 words.

Which AI writes it:

```mermaid
flowchart LR
    q(["Write this reply"]) --> c1{"Cloud AI<br/>set up and reachable?"}
    c1 -- yes --> cloud["Cloud AI writes it<br/>~1 to 3 s"]
    c1 -- no --> l1{"Ollama running<br/>with the model?"}
    cloud -- "fails: no internet,<br/>timeout" --> l1
    l1 -- yes --> local["Local AI writes it<br/>slower, private, free"]
    l1 -- no --> text["No AI: suggest the<br/>policy text itself"]
    local -- fails --> text
```

The cloud AI is off until someone sets it up, so by default nothing leaves the computer.
The order can be changed with the `AI_ORDER` setting.

**5. Fact check** (`policy_reply.py`). Before anyone sees the AI's reply, a program checks
that it names at least one policy section, names only sections it was given, and that every
number, link and email address in it appears in those sections or in the customer's own
message. A reply that fails is not suggested: the message goes to a person, who can still
see the rejected reply. It cannot catch a wrong claim with no number in it, such as
"returns are free".

### 5.3 What the agent sees

The web page shows each step as a card: the policies found (and how alike they are), each
safety rule (passed or not), the score with its five parts and reasons, who handles it and
which AI wrote it, and the suggested reply with the fact-check result. Nothing is hidden:
the page only displays what the app actually decided.

## 6. The other two modes

### 6.1 General help articles

```mermaid
flowchart TD
    m(["Customer message"]) --> t["Topic finder picks 1 of 27 topics<br/>(trained on 24,184 examples)"]
    m --> n["Closest practice message<br/>by meaning"]
    t --> r{"Any rule fires?"}
    n --> r
    r -- "topic finder under 50% sure<br/>or closest practice message under 65% alike" --> p1["Person, no draft"]
    r -- "sensitive topic (refund, cancel, complaint,<br/>delete account, talk to a human)<br/>or upset customer" --> p2["Person, with a draft to start from"]
    r -- none --> d["Draft from the help article<br/>(or Gemini, if a key is set)"]
    d --> a(["Agent reviews"])
    p1 --> a
    p2 --> a
```

The model router in this mode picks Gemini's **Fast** model for short, calm, simple messages
and the **Advanced** model for upset customers, sensitive topics, long messages and "why"
questions. It has never been called, because there is no Gemini key.

### 6.2 Amazon's past replies

```mermaid
flowchart TD
    m(["Customer message"]) --> k["Find the 10 most similar<br/>past Amazon tickets"]
    k --> o{"Closest one under 60% alike?"}
    o -- yes --> p["Person: nothing similar before"]
    o -- no --> c["Draft = the most typical reply<br/>among those 10 (the 'consensus')"]
    c --> e{"Follow-up model: 70%+ chance<br/>they'll need another reply?<br/>Or upset customer?"}
    e -- yes --> p2["Person, with the draft"]
    e -- no --> a(["Agent reviews, sees the 5<br/>most similar past cases"])
    p --> a
    p2 --> a
```

This mode uses a **trained model** for the decision because it has real data to learn
from: whether each past customer wrote again after the first reply.

## 7. The human review loop

Every message is saved with a status. An agent's review moves it on:

```mermaid
stateDiagram-v2
    [*] --> pending_review: AI or template draft suggested
    [*] --> escalated: sent to a person
    pending_review --> accepted: agent sends it unchanged
    pending_review --> edited: agent changes it, then sends
    pending_review --> rejected: agent throws it away
    escalated --> accepted
    escalated --> edited
    escalated --> rejected
    accepted --> [*]
    edited --> [*]
    rejected --> [*]
```

From this log the app works out (`GET /stats`): the share sent to a person, how often agents
accept a draft unchanged, a rough check of whether escalations were needed, median time to
reply, and AI tokens used.

The review step currently exists in the API only; the web page does not have accept, edit
and reject buttons yet.

## 8. Where the data comes from

```mermaid
flowchart LR
    bitext[("Bitext dataset<br/>26,872 practice messages<br/>(synthetic)")] --> split["Shuffle, split 90/10"]
    split --> train["bitext_train.jsonl<br/>24,184"]
    split --> held["bitext_heldout.jsonl<br/>2,688 (testing only)"]
    train --> docs["help_docs.json<br/>27 help articles"]

    tw[("twitter_dataset/twcs.csv<br/>2.8M real tweets, 2017")] --> sample["twitter_eval.jsonl<br/>300 conversations (testing)"]
    tw --> prep["scripts/prep_brand.py"] --> amz["brands/amazonhelp/<br/>54,008 train + 22,773 test"]
    sample --> labels["Claude's labels:<br/>right article, upset or not"]

    claude(["Written by Claude"]) --> pp["pebble_pine/<br/>38 policy sections<br/>80 test questions"]
```

| Data | Real or made up? | Used for |
|---|---|---|
| Bitext | Synthetic (written by a data company) | Teaching the topic finder; help articles |
| Twitter sample (300) | Real customers | Testing on real wording |
| AmazonHelp (76,781) | Real, from 2017, private details replaced | Amazon mode drafts and the follow-up model |
| Pebble & Pine | Made up by Claude | Store policies mode and its tests |
| All test labels | Claude's judgement, not checked by a person | Measuring accuracy |

## 9. Technology

| Part | Choice | Why (short; full reasons in `understanding_the_project.md`) |
|---|---|---|
| Web server | FastAPI + Uvicorn (Python) | Came from the earlier starter project; gives a free API page at `/docs`. |
| Web page | One HTML file, no libraries | Nothing to build or install. |
| Topic finder | TF-IDF + logistic regression (scikit-learn) | Most accurate of the options tried (99.9%), trains in seconds. |
| Meaning model | all-MiniLM-L6-v2 via ONNX Runtime | Small, fast on a CPU, no PyTorch needed. |
| Emotion model | roberta-base-go_emotions via ONNX | Beat a plain sentiment model, which rated "forgot my password" as angry. |
| Database | SQLite | One file, nothing to set up. Postgres is the upgrade path. |
| Local AI | Ollama running Qwen3 8B | Private, no cost per message. |
| Cloud AI | Any host that accepts "OpenAI-style" requests | Fast. Off until set up. |
| Gemini (other modes) | Through LiteLLM | Came from the starter project. Needs a key; never used yet. |
| Tests | pytest, 91 checks | A pretend AI stands in, so they run offline in about 2 minutes. |

**The app's API** (what the web page calls; also usable by other programs):

| Call | What it does |
|---|---|
| `POST /shop/draft` | Store policies mode for one message. |
| `GET /shop/status`, `GET /shop/policies` | Which AI is connected; the store's policy sections. |
| `POST /draft` | General help mode, or Amazon mode with `"brand": "AmazonHelp"`. |
| `GET /draft/{id}`, `POST /draft/{id}/review` | Read one saved message; accept, edit or reject it. |
| `GET /queue`, `GET /stats` | Messages waiting (for a person, or for approval); the team numbers. |
| `GET /health`, `GET /` | Is it running, with which cut-offs; the web page. |

## 10. Results so far

All measured with scripts in `scripts/`, saved in `reports/`. Read the caveats next to each.

| What was measured | Result | Caveat |
|---|---|---|
| Store: right policy in the 3 given to the AI | 69 of 72 | Policies and questions written by the same author. |
| Store: emergencies caught | 8 of 8, no false alarms | Small set. |
| Store: sent to the right place (AI or person) | 72 of 80 (38 of 40 on the test half) | Weights adjusted after seeing all 80, so optimistic. |
| Upset check on 300 real tweets | Finds 80% of upset customers; right 87% of the time it flags one | Labels are Claude's. |
| General help: right article (synthetic test set) | 99.93% | Synthetic data is easy; says little about real messages. |
| General help: real tweets covered | ~1.6% | Generic articles don't fit real companies' questions. |
| Amazon: tickets that get a draft | 88.5% | |
| Amazon: draft closeness to the real agent reply | 0.51 (generic articles: 0.21) | An automatic measure, not a human rating. |
| Amazon: follow-up model precision | 68.8% (hand rules: 53.3%) | Weak label; AUC 0.63. |

## 11. Limits and honest caveats

- **The local AI has run for real only on the 80 made-up store questions** (28 Nov 2026).
  There is no cloud host set up and no Gemini key, so those paths are tested with a stand-in.
- **On this laptop the local AI takes about 13 seconds a reply** (34 s if the model has to
  load first). The page shows no "the AI is writing" message during that wait.
- **The fact check only checks numbers, links and sources**, not every claim. With the real
  model, 5 of 48 replies that passed it were plainly wrong, and the model never answered
  "I can't answer this" (NO_ANSWER), even for off-topic questions.
- **Phrase lists miss rewordings** ("the third email I've had to write") and misfire
  ("can I order this again?" looks like repeat contact).
- **All labels are Claude's**, not checked by a person. The store is made up. The Amazon
  data is from 2017 and may repeat old policies, and its licence is non-commercial.
- **One computer, one user.** No logins, no deployment, SQLite only.
- **Approving, editing and rejecting happen on the manager's dashboard** (`/dashboard`, added
  28 Nov 2026), but only Claude's test clicks have used it, so acceptance rates have no real data yet.
  The dashboard isn't connected to a real inbox: a saved reply never reaches a customer.

## 12. Running it

From `customer-support-ai-codebase/customer-support-ai/` in PowerShell:

```powershell
.venv\Scripts\python -m uvicorn app.main:app      # then open http://127.0.0.1:8000
.venv\Scripts\python -m pytest -q                 # the 91 automatic checks
```

To let the local AI write replies: install Ollama, run `ollama pull qwen3:8b`, and the
page's "AI connected" label turns green. For the cloud AI and every setting, see the
technical README.

## 13. What could come next

- Finish the model download, measure real speed and how often the fact check rejects replies.
- Add accept, edit and reject buttons to the page, so real acceptance rates can be collected.
- Have a person spot-check the labels and the made-up policies.
- Show "the AI is writing, about N seconds" while a slow local reply is being written.
- Once there are a few hundred real reviews: consider learning the score weights from them.
- Later: real help content for a real company, Postgres, logins and deployment.

## 14. Plain-word glossary

| Term | Meaning |
|---|---|
| **AI model / LLM** | A program trained on lots of text that can write replies. Qwen3 8B and Gemini are examples. |
| **API** | The set of web addresses a program can call to use the app, like `/shop/draft`. |
| **Embedding / meaning-numbers** | A sentence turned into a list of numbers so that sentences with similar meaning have similar numbers. |
| **Escalate / send to a person** | The app decides a human must handle the message. |
| **Fact check** | The program's check that the AI's reply only uses facts from the policies it was given. |
| **Intent / topic** | What the customer wants (track an order, get a refund...). |
| **Ollama** | A free program that runs AI models on your own computer. |
| **RAG** | "Retrieval-augmented generation": find the right text first, then let the AI write only from that text. Store policies mode works this way. |
| **Threshold / cut-off / limit** | A number that decides a yes/no, like "0.40 or more goes to a person". All are settings that can be changed. |
| **Trained model** | A model that learned its rules from labelled examples, instead of rules written by hand. |
