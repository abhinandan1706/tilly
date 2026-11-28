# Understanding the project: why each decision was made

Written 28 Nov 2026. This file records **why** things are the way they are.
`PROJECT_HANDOFF.md` records **what** was built and where it stands; read that
for how to run things. Add to this file whenever a decision is made (template at
the end).

## How to read it

Every decision has a **basis**, so you can tell a measured choice from a
convenient one:

| Basis | Meaning |
|---|---|
| **Your choice** | You decided or asked for it. |
| **Measured** | Options were compared on data and the numbers picked the winner. |
| **Observed** | Seen while testing and fixed, but not measured on a data set. |
| **Judgement** | Claude's (or the plan's) reasoned call. Sensible, not proven. |
| **Easier** | Simplest thing that works. No deeper reason. |
| **Inherited** | Came from an earlier plan or the semantic-cache-router scaffold. |
| **Not recorded** | The reason was never written down. Said honestly rather than invented. |

Each entry has: the decision, its basis, why, and what it cost or what was given up.

---

## 1. Ground rules behind most decisions

**P1. A person approves every reply. Nothing is sent automatically.**
*Basis: your choice (build plan, 20 Nov 2026).*
Why: a wrong reply reaches a real customer, and the AI parts were never tested
against real outcomes. The tool drafts, a person decides.
Cost: no time is saved unless someone reviews the drafts.
**Changed 28 Nov 2026 (your choice, C2):** in the customer chat, simple questions now get the
AI's reply straight away when it passes every check (C3). Everything else still waits for an agent.

**P2. Simple and explainable beats clever.**
*Basis: your choice + inherited.* The scaffold said "rule-based first,
explainable in interviews" and "No LangChain: the cache, router and logging
logic stay visible". In session 2 you asked to keep the code simple to read,
and on 28 Nov you chose to keep the weighted score instead of adding a model (see ST10).
Why: every decision can be shown on screen with its reason, and anyone can change
a rule without retraining anything.
Cost: rules miss things a good model would catch (rewordings, sarcasm).

**P3. Measure before claiming, and say what it cost.**
*Basis: your choice (you value honest results).*
Why: numbers with their caveats (who labelled the data, whether the test set
was seen during tuning) are worth more than impressive numbers.

**P4. Everything works without an API key or an AI model, and never fails a request.**
*Basis: easier, and forced at first.* There was no Gemini key and no local model.
Why: the whole pipeline can be built, tested and demoed with no paid service.
When an AI is missing or fails, the reply falls back to a template, a past
reply or the policy text, and the page says so.

**P5. Few installs. Use the standard library where it is enough.**
*Basis: easier.* The Ollama and cloud AI clients use Python's own `urllib`.
The embedding model runs through ONNX, not PyTorch.
Why: a smaller, quicker install with fewer things that can break.

**P6. Safety rules come before any score.**
*Basis: judgement.*
Why: a calm-sounding emergency ("my kettle sparked") must never be outvoted by
"but the message was short and polite". See ST7 and ST9.

---

## 2. Data

**D1. Train on Bitext, evaluate on real Twitter support tweets.**
*Basis: your choice (21 Nov 2026, 10:22 IST).*
Why: you asked for "a real public support dataset". Bitext isn't real (synthetic
paraphrases), but it has step-by-step help content for every intent, and its
intents map straight onto escalation (refunds, complaints, cancellations).
Twitter is genuinely real but has no help content, so it became the test set.
The earlier plan to test on a 100-conversation set was dropped; that set was never downloaded.
Cost: Bitext's 99.9% accuracy says almost nothing about real tickets.

**D2. Twitter data from a Hugging Face mirror, not Kaggle.**
*Basis: easier (forced).* There were no Kaggle credentials on the machine, and
none were requested. The mirror was checked to be identical by row counts.

**D3. 300 Twitter conversations for testing: half with complaint words, half without; at most 5 per brand.**
*Basis: judgement.*
Why: a mix of upset and calm customers, and no single brand dominating.

**D4. Bitext split 90/10 after shuffling (seed 42); help docs built from the training part only.**
*Basis: standard practice.*
Why: the raw file is grouped by intent, so not shuffling would give a lopsided split.
Building docs from training rows only keeps test answers out of the help content.

**D5. Claude labelled the test sets (doc fit, upset or not, store questions).**
*Basis: easier.* No human labeller was available.
Why: without labels nothing can be measured.
Cost: the labels are one AI's opinion and **have not been checked by a person**.
Doc-fit labels were made lenient on purpose, so every counted error is a clear one.

**D6. AmazonHelp as the brand for brand mode.**
*Basis: your choice (offered several brands in session 1, you picked this one).*
Why brand mode at all: the 27 generic Bitext docs cover only ~1.6% of real tweets.

**D7. Brand data split by time: learn from before 20 Nov 2017, test on 20 Nov to 3 Dec 2017.**
*Basis: judgement.*
Why: real use means answering future tickets from past ones. A random split
would let near-identical tickets sit on both sides and flatter the results.
The test period includes Black Friday, which makes it harder, not easier.

**D8. Private details in past replies are replaced with placeholders (`{{Link}}`, `{{Order Number}}`, names, phones, emails, agent initials).**
*Basis: judgement.*
Why: privacy, and a draft must never contain someone else's order number.
Cost: the agent-initials scrub misses non-English replies (see B6).

**D9. A made-up store, Pebble & Pine, with policies written by Claude.**
*Basis: your choice* (you asked for a made-up store with sample policies).
Making it an Indian home-and-kitchen shop with prices in ₹ was Claude's pick. *Basis: not recorded* beyond "a believable shop".
Cost: every store result is measured on text written by the same author as the
rules, so it is a sanity check, not proof.

**D10. The 80 store test questions were written before the router.**
*Basis: judgement.*
Why: so the labels couldn't be bent to fit the router.
Cost: the router's weights were later adjusted after seeing mistakes on all 80
(see ST11), which partly undoes this.

---

## 3. Tools and building blocks

**S1. FastAPI for the app.**
*Basis: inherited* from the semantic-cache-router scaffold (chosen 4 Nov 2026, now in `history/`).
The plan said to copy its shape. No other reason was recorded. A side benefit is
the free API page at `/docs`.

**S2. SQLite instead of Postgres/pgvector (Supabase).**
*Basis: easier.* The plan said not to assume Supabase was available (that
project was paused), and to start in memory and move only if the flow proved itself.
Cost: one machine, one user. Postgres/pgvector is still a "later" item.

**S3. Similarity search done in memory with numpy, not a vector database.**
*Basis: easier.* 24k (Bitext) and 54k (AmazonHelp) vectors fit comfortably in memory.

**S4. all-MiniLM-L6-v2 for meaning, run through ONNX.**
*Basis: inherited + measured.* The scaffold's threshold experiment (9 Nov) used it.
ONNX because PyTorch would not download in that earlier environment, and ONNX
stays small and fast on a CPU.

**S5. Gemini (Flash and Pro) through LiteLLM for the general and brand modes.**
*Basis: inherited* from the scaffold's stack: a cheap model plus a strong model behind one library.
Cost: **it has never been called.** There is no key, so only a fake has been tested.

**S6. Slow results are cached in `var/` and rebuilt automatically when their inputs change.**
*Basis: easier.* Building them takes 3 to 24 minutes.

**S7. Models are loaded from the local cache first; the network is only used if a file is missing.**
*Basis: observed.* Startup hung on the Hugging Face network check even with the models already downloaded.

---

## 4. General help mode (Bitext help docs)

**G1. Picking the help doc is a classifier (TF-IDF + logistic regression), not embedding search.**
*Basis: measured.* 99.93% vs 99.3% (nearest-neighbour embeddings) on held-out Bitext.
There is exactly one doc per intent, so "which doc" is the same question as "which intent".

**G2. An embedding "is this in scope?" check (closest training ticket at least 0.65 alike).**
*Basis: measured.* The classifier must always pick one of 27 docs, so it was
confidently wrong on real tweets: 28 of 32 auto-drafts used the wrong doc.
With the check: 1 of 3.
Rejected: a word-overlap check. Bitext's vocabulary is tiny ("please" never
appears), so it flagged plain tickets (6 of 20, against 2 of 20).
The 0.65 was set on Bitext held-out only, not on the Twitter labels.

**G3. Topic confidence below 0.5 goes to a person.**
*Basis: not recorded.* It looks like a round starting value; it was never tuned.

**G4. Five sensitive intents always go to a person: cancel order, complaint, contact a human, delete account, refund.**
*Basis: inherited* (build plan, 21 Nov) + judgement.
Why: these are where a wrong reply costs money or trust.

**G5. Sensitive intents still get a suggested draft; low-confidence and out-of-scope tickets don't.**
*Basis: judgement.*
Why: when the topic is known, a draft is a useful start for the agent. When the
topic is unknown, a draft would mislead.

**G6. Without a key, the draft is the help doc's real agent response that best matches the ticket's words.**
*Basis: easier.* It needs no key and is grounded by construction (0 AI tokens).

---

## 5. Is the customer upset? (all modes)

**T1. Upset = the emotion model says so OR a frustration phrase is found.**
*Basis: measured* on Claude's 300 tone labels (test half): finds 80% of upset customers, against 48% for the old keyword rule.
When it says "upset", it is right 87% of the time (the old rule: 96%).
Cost: it flags about 9% of calm Bitext tickets, mostly ones that swear.

**T2. A plain positive/negative sentiment model was tried and rejected.**
*Basis: observed.* It rated "I forgot my password" as more negative than real complaints.

**T3. The emotion model counts as "upset" at 15% or more.**
*Basis: measured.* Picked on the dev half of the labels, reported on the test half.

**T4. Shouted words are lowercased before the emotion model sees them.**
*Basis: measured.* The model reads capitals poorly: "this is RIDICULOUS" scored 8%
upset, "ridiculous" 29%. The test-half numbers rose slightly (precision 86 to 87%, recall 79 to 80%).
Shouting itself is still caught by the phrase check.

---

## 6. Fast or Advanced model (general and brand modes)

**R1. Fixed rules choose the model, not a trained router.**
*Basis: inherited + easier.* The scaffold's router was rule-based. There was also
nothing to train on: no AI reply has ever been rated.

**R2. Upset customers go to the Advanced model.**
*Basis: your choice.* You flagged "My delivery was marked as delivered, but I
never received my order. Do something." being sent to the Fast model as wrong.

**R3. Sensitive topics, messages over 60 words and "why / explain / compare" questions also go to Advanced.**
*Basis: judgement.* Never measured: no AI replies to compare.

---

## 7. AmazonHelp brand mode

**B1. The draft is the "consensus" reply among the 10 most similar past tickets.**
*Basis: measured.* Meaning similarity to what the agent really sent:
0.51 consensus, 0.45 nearest single reply, 0.32 most common reply, 0.21 Bitext template.
Why it wins: it prefers the brand's standard answer over a one-off reply that happened to sit closest.
"10 neighbours": *basis: not recorded*, a common default.

**B2. Past tickets less than 0.6 alike count as out of scope.**
*Basis: measured.* Below 0.6, reply quality drops (similarity 0.41). At 0.6, 88.5% of test tickets still get a draft.

**B3. A learned model decides "needs a person" here, unlike the store mode.**
*Basis: measured.* At the same threshold it is right 68.8% of the time vs 53.3% for the hand rules.
Why a model here and not in the store: this mode has 54,000 real past
conversations to learn from. The store has 80 made-up questions.

**B4. "The customer tweeted again" is the label the model learns from.**
*Basis: easier.* It is the only signal in the data.
Cost: it is weak (some follow-ups are "thanks" or answers to the agent's question).
The model's AUC is 0.63, where 0.5 is a coin flip.

**B5. The model sends a ticket to a person at 70% probability or more.**
*Basis: judgement,* precision first: it flags about a fifth of tickets and is
right more often than flagging everything would be.

**B6. The bug that leaves agent initials in non-English replies is left unfixed.**
*Basis: easier.* Fixing it means rebuilding the data, which triggers a ~24 minute re-embed, for a small gain.

---

## 8. Store policies mode (Pebble & Pine)

**ST1. Policies are Markdown files; each `##` heading is one section with a short id.**
*Basis: easier.* A person can read and edit them. A section is the unit the
search finds and the AI cites (`[policy:returns#window]`).

**ST2. Each section lists 3 to 4 example customer questions ("Customers ask:").**
*Basis: measured.* Customers word things nothing like policy prose. Searching
the text alone put the right section first for 53 of 72; with the questions
added, 54 first and 68 in the top 3 (adding word search, ST3, then gave 57 and 69).

**ST3. Search score = meaning + 0.5 × shared exact words.**
*Basis: measured.* Right section in the top 3: 69 of 72. Meaning only: 68.
Words only: 58. Rank fusion (RRF), a common textbook method: 61.

**ST4. The AI is given the top 3 sections.**
*Basis: judgement.* The top 3 contain the right section 69 times in 72. More
sections would mean a longer prompt for a slow local model.

**ST5. A best meaning match under 0.40 means "our policies don't cover this" and goes to a person.**
*Basis: measured.* At 0.45, 8 of 72 real questions were wrongly turned away; at
0.40, 3 were, but 2 of 8 off-topic questions got through. The lower value was
kept because off-topic questions that get through still face the AI's
"NO_ANSWER" rule and the fact check.

**ST6. Some sections are "person only": account security, deleting an account, product safety, talk to a person, complaints.**
*Basis: judgement.* Same thinking as G4: mistakes there are costly.

**ST7. Emergencies (safety, security, legal, personal crisis) are phrase lists and a hard rule, not part of the score.**
*Basis: judgement* (P6), checked on the test set: 8 of 8 caught, 0 false alarms (a small set).
Some phrases were narrowed after misfiring, e.g. "I'm shocked at the service".
Cost: phrase lists miss other wordings.

**ST8. For an emergency, the agent gets the store's policy for that kind of emergency, not the top search result.**
*Basis: observed.* "The kettle sparked" ranked "Product recalls" above "Product safety".
A personal crisis gets no canned text at all: a person writes from scratch.

**ST9. Two stages: hard rules first, then a score.**
*Basis: judgement.* Rules handle what must never be a matter of degree; the score handles the grey area.

**ST10. The score is a hand-weighted sum of five parts, not a trained model (XGBoost or similar).**
*Basis: your choice (28 Nov 2026: "the existing system works") + judgement.*
Why:
- there is no real labelled data to train on: only 80 questions, written and labelled by Claude;
- on so little data a model would likely not beat the rules, and the difference could not be told apart from noise (each question is 2.5 points on a 40-question test);
- every part can be shown on screen with its reason, and a person can change a weight without retraining;
- it fits P2.
Cost: phrase lists miss rewordings ("the third email I've had to write") and
misfire ("can I order this again?" counts as "contacted before"). The weights
are judgement, not learned.
Revisit when: the app has a few hundred real accept, edit and reject decisions to learn from.

**ST11. The weights don't add up to 1: frustration 0.40, complexity 0.40, upset feeling 0.30, stress 0.30, weak policy match 0.20.**
*Basis: judgement, after a design flaw was found.* The first version summed to 1,
which meant a long, calm message with three problems could never reach the limit.
Now frustration or complexity can each decide alone. Feeling, stress and a weak
match need a second sign. Feeling was lowered because the emotion model rates
plain problem reports ("the reset link isn't working") as fully "disappointed".
Cost: tuned after seeing mistakes on all 80 questions, so the 72 of 80 result is optimistic.

**ST12. A score of 0.40 or more goes to a person.**
*Basis: measured* on the tuning half; 38 of 40 on the test half.

**ST13. The "signs" are phrase lists: one sign found = half marks, two or more = full marks.**
*Basis: easier + judgement.* Easy to read and explain. "Two signs is clearly
frustrated" is a judgement call, not measured.

**ST14. The fact check only checks things a program can check: numbers, links, emails and cited sections.**
*Basis: easier.* Every number, link or email in the reply must appear in the
given sections or the customer's message; the reply must cite a section it was given.
Cost: it cannot catch a wrong claim with no number in it ("returns are free"), or numbers written as words.

**ST15. A reply that fails the fact check is not shown as the suggestion; the message goes to a person with the policy text.**
*Basis: judgement.* The rejected reply is still viewable, so you can see what went wrong.

**ST16. The AI may answer "NO_ANSWER" when the sections don't answer the question.**
*Basis: judgement.* Gives the model an honest way out instead of pushing it to make something up.

**ST17. Replies: under 120 words, start "Hi {{Customer Name}}", placeholders for order details, temperature 0.2.**
*Basis: judgement.* Short and consistent. Placeholders match the Bitext style
and stop the AI inventing order numbers. Low temperature for factual, steady replies.

---

## 9. The AI that writes store replies: local, cloud, or both

**L1. A local model through Ollama, Qwen3 8B.**
*Basis: your choice (session 2).*
Why local: no customer message leaves the computer, and there is no cost per message.

**L2. The Ollama client uses only Python's standard library.**
*Basis: easier* (P5).

**L3. Qwen3's "thinking" mode is switched off.**
*Basis: judgement.* It makes replies much slower, and a short drafted reply doesn't need it. Not measured yet.

**L4. The context window is set to 4096 tokens.**
*Basis: judgement.* Ollama's default can be smaller, and then it silently cuts off the policy text.

**L5. Ollama is reached at `127.0.0.1`, not `localhost`, with a 0.5 s check cached for 10 s.**
*Basis: measured.* On Windows, `localhost` tries IPv6 first, and a closed port
waits out the whole timeout. Requests went from ~4.2 s to ~0.6 s.

**L6. The cloud is supported as well.**
*Basis: your choice (session 3).* Qwen3 is an open model, so cloud hosts run it.
This laptop has no usable GPU (estimated 30 to 90 s per reply at the time;
**measured on 28 Nov: about 13 s**, 34 s when the model must load first, see E5);
a cloud GPU is about 1 to 3 s.
Cost: needs internet, a small fee per message, and customer messages go to that host.

**L7. When a cloud AI is set up, it is tried first and the local one is the backup.**
*Basis: judgement.* If you've set up a cloud key, you probably want its speed;
the local model covers no-internet times. The cloud stays off until you set it up,
so sending messages out is always opt-in. Change the order with `AI_ORDER`.

**L8. The cloud client uses the "OpenAI-style" request; the local one keeps Ollama's own request.**
*Basis: judgement.* Almost every host accepts the OpenAI style, so one client
works anywhere. Only Ollama's own request reliably accepts the context size and "no thinking" settings.

**L9. A failed AI is skipped until its next status check (local 10 s, cloud 60 s).**
*Basis: judgement.* Otherwise every request would wait out a 60 s timeout while the internet is down.

**L10. The cloud AI only counts as connected if the host lists the model by name.**
*Basis: observed.* Ollama with no models downloaded returns an empty list;
trusting that would have shown "connected" wrongly.

**L11. The API key lives only in the shell, never in a file in the project.**
*Basis: judgement.* So a key can't end up shared or committed by accident.

**L12. The route is still called `local_ai` in the API, even when the AI is in the cloud.**
*Basis: easier.* Renaming it touches the API, 50 test labels, the eval and the
UI for no change in behaviour. The screen says "AI", "Local AI" or "Cloud AI" correctly.

---

## 10. The web page

**U1. No em dashes; plain words, no jargon.**
*Basis: your choice.*

**U2. A large two-column desktop layout, glass cards, light and dark themes, and a short (~1 s) loading animation.**
*Basis: your choice.* You said the first version was too small and asked for something classy with a short animation.

**U3. The page only displays what the server returns (checks, scores, reasons).**
*Basis: judgement.* So the screen always shows the rules that were actually applied, never a copy that could drift.

**U4. One HTML file with no outside libraries.**
*Basis: easier.* Nothing to build or install.

**U5. "Store policies" is the first tab.**
*Basis: judgement.* It is the mode being worked on now.

**U6. Two store example buttons were swapped ("Do you take UPI?" and a wedding question).**
*Basis: observed.* Both fell just under the policy cut-off and went to a person,
so the demo never showed the AI route.

**U7. Store results show who answers first, then the suggested reply, then how it was decided.**
*Basis: your choice (28 Nov 2026).* The order used to follow the pipeline (policies,
checks, score, who, reply). You asked for the answer first: who handles it, then
the reply, then the complexity score and the rest under "How the assistant decided".
The "Who handles it" card was merged into the top card.
Cost: the steps no longer appear in the order the server ran them.

**U8. A manager's dashboard at `/dashboard`, laid out like the reference image you shared.**
*Basis: your choice (28 Nov 2026).* Light grey page, white cards, big numbers, a
greeting with "N messages need a person", stat tiles, a "who handles messages" bar,
lists waiting for a person or for approval, an AI card and a live activity table.
It follows the layout of your image, not its brand, names or data.

**U8a. The dashboard uses the full screen width, with one grid of cards that adapts to the screen.**
*Basis: your feedback (28 Nov 2026, screenshot at 1920 px).* The first version stopped at
1360 px in the middle of the screen, and stretched its tiles to match the tall card next
to them, which left big empty boxes. Now: 4 columns from 1500 px (tiles, who handles,
your AI / waiting for a person, drafts to approve, live activity), 2 columns below
that, 1 on a phone. Cards in a row share one height; spare height goes between parts
of a card, not inside a tile. The insight moved under the tiles to balance the top row.
Checked at 2400, 1920, 1280 and 375 px: no sideways scrolling, rows even, and at
2400 px the whole dashboard fits on one screen.
Cost: on screens much wider than 2400 px the cards just get wider; nothing new appears.

**U8b. Larger text that grows with the screen, 3 columns, and a page that scrolls (replaces U8a's 4 columns).**
*Basis: your feedback (28 Nov 2026, second screenshot): "it should be scroll-able and the
text font should be larger so that everything is visible clearly."* Fitting everything
on one screen had made the text too small. Now every size is in rem from one root size,
`clamp(16px, 0.42vw + 10.5px, 21px)`: 16px on a 1280 px laptop, 18.6px at 1920, 20.6px at
2400, against 15.5px fixed before. Body text at 1920 went from 15.5px to about 20px, card
titles 17 to 24px, numbers 32 to 48px. A browser zoomed out reports a wider screen, so the
text grows back instead of shrinking. Layout: 3 columns from 1400 px (tiles + who
handles / your AI + the two waiting lists / live activity across the full width), 2 below,
1 on a phone. List messages wrap to 2 lines instead of being cut at one; the activity
table shows 10 rows.
Cost: the dashboard is about 2.7 screens tall at 1920 px, so the activity table needs a scroll.

**U9. "Live" means the page asks the server for new numbers every 3 seconds.**
*Basis: easier.* Polling needs nothing new on the server; push updates (server-sent
events or websockets) would. 3 s feels live for a support queue, and the summary is
cheap on a small SQLite log. It pauses while the browser tab is hidden.
Cost: up to 3 s delay, and every open dashboard asks 20 times a minute. Worth
revisiting with a big log or many managers.

**U10. The dashboard works its numbers out from the existing log; nothing new is stored.**
*Basis: judgement.* "Urgent" and "why it went to a person" are read from the reasons
each mode already logs (`app/dashboard.py`, `REASON_KINDS`). No database change, so
the existing `var/drafts.db` keeps working.
Cost: if a reason's wording changes, its prefix in `REASON_KINDS` must change too
(tests cover the current ones).

**U11. "Take over" and "Review" reuse the existing review endpoint (`POST /draft/{id}/review`).**
*Basis: easier.* Take over = a person saves their own reply (`edit`); Review = approve
as written (`accept`), change it (`edit`) or reject. This finally gives the approval
rate (`/stats`) real data. The page says plainly that nothing reaches a customer:
the demo has no real inbox.
Cost: "Take over" doesn't claim a message while someone writes, so two managers could
open the same one; the second save gets "Someone already handled this message."

**U12. Waiting lists show everything still open, whatever the period; tiles follow the period.**
*Basis: judgement.* Old work still needs doing, so a period filter must not hide it.
Urgent messages are listed first, then the oldest.

**U13. "Drafted by the assistant" is kept apart from "written by AI".**
*Basis: observed.* In general mode without a Gemini key, and when the local AI is
off, the draft is a template, past reply or policy text. Calling those "AI" would overstate it.

**U14. Lists are rebuilt only when what they show changes.**
*Basis: observed.* Rebuilding every 3 s replaced the buttons under the pointer and
would knock a keyboard user's focus off the list.

**U15. The two pages tell the browser not to reuse an old copy (`Cache-Control: no-cache`).**
*Basis: observed.* After an update, the preview kept showing the old page order.

---

## 10b. Customer chat, agent inbox and test chat (28 Nov 2026)

**C1. Four pages: customer chat (`/chat`), admin test chat (`/`), agent inbox (`/agent`), manager dashboard (`/dashboard`).**
*Basis: your choice.* Customers only see a chat box. The admin tests in a chat that also
shows why. Agents answer what the AI hands over. The manager sees customer traffic.

**C2. Simple questions get the AI's reply instantly; complex ones get "An agent is replying to your query, please wait 2-5 minutes."**
*Basis: your choice.* This replaces P1 ("a person approves every reply") for the customer
chat's simple questions. P1 still holds for everything else: an agent approves or edits.
The wait text is your wording.

**C3. A reply goes out instantly only if the router chose the AI, the score is under `INSTANT_LIMIT` (0.20), the fact check passed and no blank needs an agent.**
*Basis: measured (on the 50 real AI replies, read by Claude) and judgement.* Under 0.20: 38 of
the 48 passed replies, 33 right. The 3 replies stating facts about the customer's order the AI
can't know, and 2 of the 5 wrong ones, scored 0.20 or more. The other 3 wrong ones scored 0.10
or less: no threshold catches those; a better prompt or the trained model (E8) is needed.
Between 0.20 and the router's 0.40, the AI still writes the reply but an agent checks it first.
Cost: picked on the same 50 it is judged on, so expect a little worse. On real Amazon wording,
16% of messages would be answered instantly (E7).

**C4. For messages going to an agent, the customer is answered at once and the AI writes its suggestion afterwards.**
*Basis: observed.* Writing takes about 13 s; the wait text shouldn't wait for it. Measured:
customer told "an agent is replying" in 1.0 s; suggestion in the inbox 12 s later.
Simple questions do wait for the AI (the customer sees "typing"), because that reply is the answer.

**C5. The AI also suggests a reply for messages the router sends to a person, emergencies included; not for a crisis or a message no policy covers.**
*Basis: your request ("suggested AI reply" in the agent inbox).* An emergency suggestion starts
from the store's policy for that kind of emergency. The agent always decides what is sent.
Cost: the agent may lean on a suggestion for a sensitive case; it is labelled as a suggestion.

**C6. Test-chat messages are logged with channel "test" and never reach the agent inbox or the dashboard.**
*Basis: your choice.* The log gained 4 columns (channel, conversation, delivery, ai_text), added
in place on start-up; the 28 older messages count as tests, as they were all typed on the testing page.

**C7. The agent inbox has Approve and send / Edit; no Reject.**
*Basis: judgement.* A customer told "an agent is replying" must get a reply, so rejecting
would strand them. An agent who dislikes the suggestion edits it or writes their own.

**C8. The dashboard no longer has its own reply panel; its lists open the agent inbox.**
*Basis: judgement.* One place for agents to answer avoids two people answering the same message
two ways. The dashboard is for watching; the inbox for working.

**C9. The Ollama status check waits up to 2 s, not 0.5 s.**
*Basis: observed (28 Nov 2026).* With the processor busy, the check once took over 0.5 s, the
AI counted as switched off, and an agent's suggestion silently became the policy text.
Cost: a switched-off Ollama costs up to 2 s once every 10 s. The inbox now says when the AI couldn't write a suggestion.

**C10. Customer chat: a full-window chat in the store's own colours; one conversation per browser.**
*Basis: your feedback on the old page ("stays in the center", "should be like a normal chatting
interface").* The bars span the window; messages keep a readable width. A random conversation
id is kept in the browser so a reload keeps the chat; "New chat" starts another.

**C11. An agent can take over a customer's chat and talk to them directly, then hand it back to the AI.**
*Basis: your request (28 Nov 2026, after a customer asked for a human and the AI's suggestion
didn't help).* "Take over chat" on any question in the inbox. The customer sees "A support agent
has joined the chat"; their new messages skip the AI and the wait text and go straight to the
agent; "Hand back to AI" ends it ("The support agent has left the chat...").

**C12. While an agent is in a chat, one agent message answers every message still waiting in it.**
*Basis: judgement.* In a conversation, people answer the chat, not each message. Those messages
are logged as "Answered by an agent" (status edited, note "answered in a live chat") so the
dashboard counts them; the agent's words show once, as a live message, not again under each question.

**C13. In a taken-over chat the AI writes no suggestions; messages are still checked for emergencies.**
*Basis: judgement.* The agent is typing live; a 13 s suggestion would arrive late. The checks take
well under a second and keep urgent flags on the dashboard. "Use the AI's suggestion" still offers
a suggestion that was written before the take-over.

**C14. On hand-back, unanswered messages return to the inbox as normal questions.**
*Basis: judgement.* Nothing is lost if the agent leaves mid-conversation.
Cost: no agent names or logins yet, so the customer sees "a support agent", and two agents could
both type in the same live chat. Logins come with multi-store work (BUSINESS_GUIDE.md section 4).

---

## 10b2. Gemini answers everything (28 Nov 2026)

**G1. The AI is Google's Gemini 3.5 Flash, not 2.5 Flash; with a Gemini key it answers everything and the local qwen3:8b is not used.**
*Basis: your choice.* Setting only `GEMINI_API_KEY` switches it on (`app/cloud_llm.py`), through
Google's OpenAI-style door, so no new library is needed. The general help and Amazon modes use
it too. If Gemini can't answer, the reply falls back to the policy text and an agent, never to qwen.

**G2. The key is typed into a hidden prompt (`scripts/run_with_gemini.ps1`) and lives only in that window's memory.**
*Basis: the standing rule (keys in the shell only, never in a file or the chat).*

**G3. One slow Gemini reply is retried once, and after a failure Gemini is checked again within 10 s (was 60 s).**
*Basis: observed.* In the first Gemini test, call 10 hung until it timed out; the app then counted
Gemini as off for a minute and the next 40 of 50 calls failed without trying. In the live app the
same thing silently handed replies to qwen, which is what you saw in the inbox.

**G4. Gemini thinks at the lowest level ("minimal"), each try waits at most 20 s, and the connection is kept open.**
*Basis: measured.* At "low" the 9 replies that worked took 3 to 25 s (median 7.8 s), too slow for a
chat. Our replies are short and come from given policy text, so deep thinking mostly adds time.
`scripts/bench_gemini.py` times each level (reports/gemini_latency.json). Change with `CLOUD_AI_THINKING`.

**G6. Gemini 3.1 Flash Lite instead of 3.5 Flash.** *Basis: your choice (28 Nov 2026).* Model id
`gemini-3.1-flash-lite` (Google's stable release); everything else in G1 to G5 stands.

**G5. Pages show "Gemini 3.5 Flash", not the raw model id.** *Basis: your feedback.* The log keeps the exact id.

**G7. The complexity limit is 0.70 (was 0.40).**
*Basis: your choice (a much larger model now writes the replies).* Messages scoring 0.20 to 0.70
are drafted by the AI and checked by an agent; under 0.20 still go out instantly; the safety rules
are unchanged. On the 40 tune questions this adds one more "should have gone to a person" case
(4 against 3), and those now get an agent's check rather than an instant reply.

**G8. The AI sees the chat so far (last 8 messages, each cut to 600 characters) and greets only in its first reply.**
*Basis: your feedback ("Hi there" in every reply, no context).* Numbers from earlier messages count
as known in the fact check. The policy search still reads only the new message: searching it with
the previous one was tried and dropped, because the old topic drowned out the new one ("Do you
take UPI?" after a refund question found the refund policies) and made off-topic messages look
covered (found by the code review, measured).

**G9. Our own cap: at most 14 Gemini calls a minute; past it, a chat reply waits up to 5 s, then goes to an agent.**
*Basis: your free key's limit is 15 a minute; one under, because our minute and Google's may start
at different moments.* Google's own "too many requests" now means busy, not off, with one retry
after the wait it asks for (at most 5 s). The test scripts wait for room instead. `CLOUD_AI_PER_MINUTE`
changes the cap (0 = none) for a paid key. The cap counts per app process.

## 10b3. The new look (28 Nov 2026)

Built with the design skills you installed in `.agents/skills`: `design-taste-frontend` (its rules
for one system, colour, type, access) and `emil-design-eng` (motion and polish). The taste skill's
page pipeline (photographs, dealt heroes, its checker) is for marketing sites, so it was not run on
these app screens; its rules were applied by hand.

**D1. One stylesheet for the staff pages (`app/static/app.css`): one button family, one card, one radius scale, one hairline.**
*Basis: the taste skill ("one system").* Before, each page had its own copy of the styles.

**D2. Colours: off-white and white, one deep green accent (#1f6b3a); no violet.**
*Basis: the taste skill dealt three palettes for software; the second was taken over the first
(near-black with lime) because agents read in this tool for hours and the store chat is already green.*
Status colours (amber: needs an agent, red: urgent, blue: an agent checks the AI first) are kept for status only.

**D3. Type: Familjen Grotesk (and IBM Plex Mono for numbers), sentence case, no tracked capitals.**
*Basis: the taste skill's first pairing for software.* Loaded from Google Fonts; self-host before selling.

**D4. A left sidebar (Inbox with its count, Dashboard, Test chat, Customer chat, the AI's status) replaces the pill tabs.**
*Basis: judgement; it is how support tools are laid out, and it frees the width for the work.*

**D5. The agent inbox has three panes: the queue, the conversation as a real chat with the reply box under it, and why it came.**
*Basis: judgement.* A question and a live chat now look the same, so taking over doesn't change
the screen. Ctrl+Enter sends a reply; in a live chat Enter sends. Under 1600 px wide the "why" pane
moves under the conversation, so the conversation keeps its width.

**D6. Motion: press feedback (scale .97), strong ease-out curves, 140 to 220 ms, only new messages ease in, hover only with a mouse, fades only under reduced motion; no pulsing dots.**
*Basis: emil-design-eng.*

**D7. The customer chat keeps the store's own green, with the phone fixes: 16 px+ text (no zoom), home-bar inset, real visible height, 44 px targets.**
*Basis: the taste and mobile-native skills.*

## 10c. Taking it to real stores (28 Nov 2026)

**B1. First customers: Indian online stores with 300 to 5,000 messages a month, reached through a website chat bubble and WhatsApp.**
*Basis: web research (BUSINESS_GUIDE.md, with sources).* The big tools charge about $0.99 to
$2.00 per AI answer, which is high for Indian stores; most online-store questions are routine.

**B2. Onboard each store in "suggest only" mode first; turn instant replies on topic by topic from the agents' approval rate.**
*Basis: judgement, using what the app already measures.* Our quality evidence is small (50
questions); each store's own numbers should decide what the AI may send alone.

**B3. Order lookup (a Shopify app) is the most valuable integration.**
*Basis: measured.* On real messages many "simple" questions are about one order, which today
must go to a person (E7).

The pricing in BUSINESS_GUIDE.md is marked as guesses to test, not decisions.

## 11. Testing and measuring

**E1. Thresholds are picked on one half of the labelled data and reported on the other.**
*Basis: standard practice.* Where that wasn't kept (the store weights, ST11), the README says so.

**E2. Tests use a fake AI instead of a real one.**
*Basis: easier (and forced).* There was no key or model, and tests should be fast and run offline.

**E3. Brand drafts are scored by meaning similarity to the reply the agent really sent.**
*Basis: easier.* There are no human ratings. It is a stand-in; the real measure
is reviewers accepting drafts (`/stats`).

**E4. The real-AI test (`eval_shop.py --with-ai`) runs on the questions the router sends to the AI, not on the questions labelled "AI".**
*Basis: judgement (28 Nov 2026).*
Why: that is what happens in the app, so it includes the 4 router mistakes
(the shouted refund, the triple "why", "car tyres", "train delayed"). It came to
exactly 50, the number planned. It goes through `build_ai()`, so the same script
tests a cloud host by changing `AI_ORDER`.
Cost: the 4 questions the router wrongly sends to a person are never written by
the AI here. A different router gives a different set, so compare runs made with the same router.

**E5. The first reply's time is reported apart from the rest.**
*Basis: measured (28 Nov 2026).* The very first reply took 33.9 s because Ollama loads
the model into memory; once loaded, replies take 6 to 17 s (median 13.4). Mixing them
would hide both numbers.
Cost: none. Ollama unloads an idle model after 5 minutes, so a quiet shop sees the slow one often.

**E6. Every AI reply is saved in the report and read by hand, not just counted by the fact check.**
*Basis: observed (28 Nov 2026).* The fact check rejected 2 of 50, both for naming no
section; its number and link checks never fired. Reading the 48 that passed found 5
plainly wrong claims and 3 that state facts about the customer's order, all with no
number in them, so the fact check could not see them.
Cost: reading takes time, and the judgement is Claude's, not a person's.

**E7. The router's score is checked on 3,000 real customer messages (`scripts/eval_router_real.py`).**
*Basis: your request (28 Nov 2026: "can we train our model on more than 50 real replies").*
The real data is the AmazonHelp part of twcs.csv: 76,781 real messages, each with one real
outcome, "did the customer write again after the first reply". That outcome can check
whether the score means "hard"; it can NOT grade our AI's replies, because those customers
asked Amazon about Amazon's policies, not Pebble & Pine's. Result on 3,000 English tickets
(`reports/router_real_eval.json`): wrote again 48% below a score of 0.10, rising steadily to
60% at 0.40 and above (AUC 0.53: a real but weak link). Under the 0.20 instant limit, 52.8%
wrote again, against 58.2% for messages the AI handles with an agent's check. 43% of the real
messages aren't covered by the made-up store's policies at all.
Found: many real messages under 0.20 ask about one specific order ("please check out this
order", "cancel this order") or aren't questions ("2 hours delivery #amazeballs"). The policy
AI can't act on an order, so these shouldn't be answered instantly. Not fixed yet.
Cost: the label is weak (a "thanks!" counts as writing again), and it is Amazon's customers, not ours.

**E8. Nothing is "trained" on the 50 AI replies; a model could be trained on the 54,008 real tickets.**
*Basis: judgement.* The instant limit was picked by looking at the 50 replies, not learned.
What could be trained: an "is one reply likely to settle this?" model on the real tickets'
outcome, as brand mode already does (`app/escalation_model.py`, AUC 0.63 on AmazonHelp,
against 0.53 for the hand-made score). Proposed, not done: it is a change of approach (ST10).

---

## 12. Decided against, or not yet

- **A trained model for the store router.** See ST10.
- **A semantic cache in front of `/draft`.** Not started. With no AI calls being made, there are no tokens to save yet.
- **Postgres/pgvector, deployment.** Later: SQLite is enough for one machine (S2).
- **LangChain or similar frameworks.** *Inherited* (P2): keep the logic visible.
- **Auto-sending replies.** Never, by design (P1).
- **Using the laptop's Intel graphics for the local model.** Ollama doesn't use it by default; the cloud option (L6) was chosen as the speed fix instead.
- **A git repository.** *Not recorded:* none was ever set up.

---

## 13. Keeping the folder tidy (28 Nov 2026)

**F1. Clutter went to the Recycle Bin, not permanent deletion.**
*Basis: judgement.* You asked for useless files to be removed; the Recycle Bin does that
and can still be undone. Removed: an exact duplicate of five data files
(`customer-support-ai-datasets/`, checked byte for byte), the Twitter folder's empty dataset
card and its upload-settings file, two old console logs whose results are already in
`reports/`, and Python's own cache folders.

**F2. Old plans and the older starter project were moved to `history/`, not deleted.**
*Basis: judgement.* The app doesn't use them, but several decisions in this file point back
to them ("inherited", "build plan").

**F3. The app stays two folders deep (`customer-support-ai-codebase/customer-support-ai/`).**
*Basis: your choice (28 Nov: "leave it as is") + easier.* Moving it would break the installed Python environment's commands (they
store their full path) and need a reinstall. The confusing depth is explained in
`project_info.md` instead.

**F4. Documents at the top: a one-screen `README.md` that points to four documents, each with one job.**
*Basis: your choice + judgement.* You asked for `project_info.md` (where things are) and a
fuller overview with diagrams (`PROJECT_OVERVIEW.md`). The README routes people to the right one.

**F5. Diagrams are written in Mermaid inside the Markdown.**
*Basis: easier.* They are plain text, so they can be edited and stay up to date, and GitHub
and most Markdown viewers draw them. All 9 were checked to render (28 Nov).

---

## Adding a decision

Copy this, give it the next number in its section, and keep it short:

```
**XX. The decision in one line.**
*Basis: your choice / measured / observed / judgement / easier / inherited / not recorded.*
Why: the reason, with numbers if measured.
Cost: what it gave up, or what would make us revisit it.
```


**F6. The app folder is the git repo (github.com/abhinandan1706/tilly); docs moved into its `docs/`.**
*Basis: your request (structure it and push it for deployment).* The repo root is the folder that
runs, so a host can build it as it is. The folder was not renamed or moved: the venv's launchers
hold its full path. The Twitter-derived data is left out: it holds real people's tweets under a
non-commercial licence, and the store mode does not need it (the Amazon mode and its 5 tests skip).

**F7. Deploy with a plain `Dockerfile`, caches built at build time.**
*Basis: judgement.* Every common host builds a Dockerfile, so no host is chosen for you yet.
Building the models and embeddings during the build moves the 3-minute first start off the first
customer. The key stays a host secret, as on this computer.

**F8. Host: Render, from `render.yaml`, starting on the free plan.**
*Basis: your choice (Render); free plan by judgement, so you can try it at no cost.* The free plan
sleeps when idle and has no disk, so chats are lost on redeploy; a paid plan with a disk fixes both.

**F9. The AI models hand memory back after each run (ONNX memory arena off), and the training
texts are read one row at a time.**
*Basis: measured.* The app used ~900 MB after start, over Render's 512 MB; now ~494 MB. Results are
unchanged (126 tests pass); only memory reuse changes, which may cost a few milliseconds a reply.

**F10. After F9 Render still ran out of memory at startup, so: the old `/draft` help-doc index loads
on first use, the AI models use 2 threads, and the server limits glibc's memory pools.**
*Basis: Render's log ("Out of memory (used over 512Mi)") and measurement.* The store chat never uses
that index (24k sample tickets, their vectors, the classifier); `/health` no longer loads it either.
A cloud server reports the whole machine's CPU cores, and each AI thread keeps its own memory.
On this computer the app now uses ~445 MB, down from ~900 MB. The floor is the code libraries
(~190 MB, scikit-learn alone ~100 MB, needed by the policy search) plus the two AI models (~270 MB).

**F11. On Render the emotion model is off (`EMOTION_MODEL=off` in `render.yaml`); upset customers
are spotted by frustration cues only. Said plainly at the top of the README.**
*Basis: your choice (over the paid plan), after F10 still did not fit 512 MB.* Saves ~140 MB.
Measured on the 300 labelled tweets (reports/tone_eval.json, test half): cues alone catch 69% of
upset messages against 80% with the model, and flag 2.2% of calm messages against 9.2%. Locally the
model stays on (the switch is unset).
Store test questions (80): with it off, 3 more upset customers reach the AI instead of a person
(10 such mistakes against 7), because the model's feeling score (weight 0.30) is what lifts upset
messages over the 0.70 limit; the three are written up in the README warning.

**F12. `EMOTION_MODEL=off` moved from `render.yaml` into the `Dockerfile`; startup logs its memory.**
*Basis: Render still ran out of memory after F11.* `render.yaml` is only read when the service is
made as a Blueprint, so the setting may never have reached Render; the Dockerfile is always used.
Each startup step now logs the peak memory (Linux only), so the next failure shows where it happens.

**F13. The Docker build only downloads the search model; it no longer embeds the 24k `/draft` tickets.**
*Basis: a Render build still running after 90 minutes.* That step took ~3 min here, but Render's
build machine is far slower, and since F10 the app doesn't load that index at startup anyway. The
old `/draft` page now builds it on first use (slow, and likely over 512 MB on the free plan).

**F14. Not deployed for now; the code stays on GitHub.**
*Basis: your choice (28 Nov 2026).* Render's free plan kept running out of memory; Google Cloud Run
needs a billing account, which you won't add; Vercel can't keep the chats between requests; the other
free hosts give 512 MB or need a card. The Dockerfile and render.yaml stay for later.
