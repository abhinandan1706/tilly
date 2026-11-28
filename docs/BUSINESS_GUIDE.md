# Taking the Support Reply Assistant to real stores

Written 28 Nov 2026 after web research. Prices and laws change: check the sources at the end
before quoting any number to a customer. Anything marked **(guess)** is a starting point to
test with your first customers, not a researched figure.

---

## 1. What you have today, honestly

**What already works, and is worth selling:**
- **Simple questions get the AI's reply in seconds.** Anything else goes to an agent, with a
  reply already drafted.
- **Checked before it is sent:**
  - every AI reply passes a fact check;
  - emergencies, legal threats and "I want a person" always reach a person.
- **An agent can take over any chat** and talk to the customer directly, then hand it back.
- **A manager dashboard shows everything live**, with the reasons messages needed a person.

**What it is not yet:**
- It runs for one made-up store, on one laptop, with no logins.
- Its policies are files edited by hand.
- It can't look up an order.

**Quality evidence so far is small:**
- On 50 test questions, 33 of the 38 replies that would have gone out instantly were right, about 87%.
- On 3,000 real AmazonHelp messages, it would have answered about 16% instantly.

A real store's numbers will differ. Measuring them is part of onboarding (section 5).

## 2. Who to sell to first

**Indian online stores (D2C brands, Shopify and WooCommerce shops)**, ideally:
- with 300 to 5,000 support messages a month;
- with 1 to 10 support agents;
- answering on WhatsApp, a website chat and email.

**Why them:**
- **The big tools charge in dollars, per answer.** Per-resolution pricing is now the norm:
  - Fin (Intercom) is about $0.99 per resolution;
  - Zendesk is about $1.50 to $2.00;
  - Gorgias is about $0.60 to $1.27.

  At roughly ₹85 to the dollar, that is ₹50 to ₹170 for every question the AI settles. That is a
  lot for a small Indian store whose agents cost far less than US agents.
- **Indian human support is cheap per minute but adds up.** One Indian vendor estimate:
  - a person costs about ₹8 to ₹12 a minute;
  - an AI agent costs ₹1 to ₹4 a minute.

  Meesho reported cutting some call costs by 75% with AI.
- **Most online-store questions are routine.** Delivery, returns, refunds and payments make up
  most of them, so the instant part pays off fastest here.

**Don't start with banks, insurance, healthcare or large enterprises.** Their legal and
security reviews take months, and one wrong answer costs far more.

## 3. How a store plugs it in

These are ways to fit into what the store already uses, easiest first. Most stores will want
two of them.

| Way in | What the store does | What you build | Notes |
|---|---|---|---|
| **A. Chat bubble on their website** | Pastes one line of code into their site | A small script that shows the customer chat as a bubble; a key per store | Fastest to launch: this is the `/chat` page in a bubble. |
| **B. WhatsApp** | Connects their WhatsApp Business number through a provider (Gupshup, AiSensy, Interakt and others) | Receive messages from the provider's webhook; send replies back through its API | Where Indian customers actually write. Replies inside the 24-hour window are free or cheap; check the provider's current India rates. |
| **C. Alongside their helpdesk** (Zendesk, Freshdesk, Gorgias) | Installs your app in their helpdesk | When a ticket arrives, draft a reply. Post it as a private note for the agent, or send it if it is simple. | Agents keep the tool they know. Your inbox and live chat become optional, and the dashboard stays yours. This is how most AI add-ons sell. |
| **D. Email** | Forwards support@ to an address you give them | Read incoming mail and reply the same way | Simple; slower customers, so fewer instant answers needed. |
| **E. Shopify / WooCommerce app** | Clicks "install", allows "read orders" | Look up the customer's order (status, tracking, return window) | **The most important one.** On real messages, many "simple" questions were about one specific order. Today those must go to a person; with order lookup the AI can answer them. |

**What the store gives you during setup:**
- **Their policies:** returns page, shipping page, FAQ. Today these are hand-made JSON files;
  you need an upload or "paste your page link" screen that splits them into sections.
- **Their tone and sign-off,** for example "Team Pebble & Pine".
- **Who their agents are** (logins).
- **Their limits:**
  - which topics always go to a person;
  - how cautious to be, which is the instant-reply limit, per store.

## 4. What must be built before a paying store can use it

In order. The first five are needed for even one real pilot.

1. **More than one store (multi-tenant).**
   - Every message, policy and setting belongs to a store.
   - Each store gets its own key and its own dashboard.
2. **Logins and roles.**
   - Agent, manager and admin.
   - Agent names in the live chat ("Priya has joined the chat").
   - Who answered what, for the manager.
3. **A policy editor.**
   - Upload or paste policies, see the sections, test a question against them. This is the
     current test chat, per store.
4. **Hosting it properly.**
   - A real database (Postgres) instead of the SQLite file.
   - Pages pushed instantly (websockets) instead of asking every 3 seconds.
   - Backups, and an alert when something breaks.
5. **A faster AI.** The local qwen3:8b takes 10 to 20 s per reply on the laptop. Customers
   expect 2 to 5 s. Two choices:
   - **A cloud model:** fast, but costs a little per reply, and messages leave your servers.
     The app already supports it.
   - **Your own GPU server running the open model:** data stays with you, but you pay for the
     server even when idle.

   You could offer both: cloud by default, "private" as a premium plan.
6. **Order lookup** (section 3E), then **WhatsApp** (3B), then a **helpdesk app** (3C).
7. **Billing:** count instant answers per store per month, plan limits, invoices with GST.

**Rules you must follow:**
- **India's data law (DPDP Act 2023, Rules notified Nov 2025).** The main duties apply from
  about **May 2027**:
  - tell customers what you collect and why;
  - keep data secure;
  - report breaches;
  - keep data only as long as needed. One summary says personal data goes after one year of
    the customer not using the service, while logs must be kept at least a year for breach checks.

  The store is the main party responsible. You are their processor, and you can't take that
  duty off them. So sign a data processing agreement with each store and set a fixed retention
  period for chat logs.
- **Tell customers they are talking to an AI.** The EU AI Act requires it from **2 Aug 2026**
  for any EU customer, with fines up to €15 million or 3% of turnover. It is good practice
  everywhere. The customer chat already labels "AI assistant" and "Support agent"; keep that in
  every channel, WhatsApp included.
- **The store is responsible for what its bot says.** In 2024 a Canadian tribunal held Air
  Canada liable for wrong fare information its chatbot gave. This is from my own background
  knowledge and not re-checked in this research. Your fact check, instant-reply limit and agent
  take-over are your answer to "what if it's wrong?". Put them in the sales pitch. Also cap your
  liability in your contract terms.

## 5. Onboarding a store: earn trust before going instant

This is what makes a cautious product credible, and the code already supports it.

1. **Week 1 to 2, "suggest only":**
   - set the store's instant-reply limit to 0, so every message goes to an agent with a suggestion;
   - agents approve or edit;
   - nothing reaches customers unchecked.
2. **Read the results:** per topic, how often agents sent the suggestion unchanged. The
   dashboard's "AI suggestions approved" tile is this number.
3. **Turn instant on topic by topic,** only where agents approved, for example, 95% or more
   unchanged **(guess at the bar)**.
4. **Every month:**
   - spot-check a sample of instant answers;
   - report to the store: instant share, wrong-answer rate found in the sample, time to first
     reply, agent hours saved.

## 6. How to sell it

**The pitch in one line:**
"We answer the routine questions in seconds, hand everything else to your team with a reply
already written, and you can watch it all live."

**What sets you apart from Fin, Zendesk, Gorgias and the Shopify chat apps:**
- **Priced in rupees, for Indian volumes.**
- **Careful by design:**
  - the fact check;
  - emergencies always go to a person;
  - an agent can take over any chat;
  - "suggest only" until the store's own numbers say otherwise.
- **WhatsApp first.**
- **A private option** where the AI runs on your own servers in India.

**Pricing (guess, to test with the first stores):**

| Plan | For | Price idea |
|---|---|---|
| Pilot | First 3 to 5 stores, 2 months | Free or ₹2,000/month, in exchange for feedback and a case study |
| Starter | Up to ~1,000 messages/month, website chat + WhatsApp | ₹5,000 to ₹8,000/month including a set number of instant answers |
| Growth | Up to ~5,000 messages/month, helpdesk app, order lookup | ₹15,000 to ₹25,000/month |
| Extra instant answers | Above the plan | ₹5 to ₹10 each, still well under the ₹50 to ₹170 of the dollar-priced tools |
| Private AI | Data never leaves your servers | Add-on, priced on server cost |

Charge for **instant answers the AI settled**, not for every message. It matches the market and
the store's own view of value.

**Show the store its own sums (a calculator on your website).** For example **(guess at every
input)**:
- the store gets 2,000 messages a month;
- 2 agents at ₹25,000/month each handle them, so about ₹25 a message;
- if the AI settles 20% instantly and drafts the rest, saving each agent a third of their typing
  time, that is roughly 400 messages that need no agent, plus faster work on the other 1,600;
- that comes to about ₹10,000 to ₹20,000 a month of agent time, against a ₹5,000 to ₹8,000 plan.

Fill in the store's real numbers from last month.

**Where to find stores:**
- **Shopify App Store listing,** once the Shopify app exists. Stores search there.
- **WhatsApp providers** (Gupshup, AiSensy, Interakt): their partner directories send
  customers to add-ons.
- **Agencies** that build Shopify and WooCommerce stores: they recommend tools to every client.
  Offer them a referral share.
- **D2C founder communities** and LinkedIn, with real numbers from the pilot stores.

## 7. A sensible order of work

| Step | What | Why first |
|---|---|---|
| 1 | Multi-store, logins, policy upload, cloud AI, hosting (section 4, items 1 to 5) | Without these no real store can try it |
| 2 | Website chat bubble + "suggest only" onboarding | The fastest way to a first pilot |
| 3 | 3 to 5 pilot stores for 2 months | Real numbers to sell with; fixes for what breaks |
| 4 | Order lookup (Shopify first), then WhatsApp | Lifts the instant share most, and meets customers where they write |
| 5 | Billing, Shopify App Store listing, helpdesk app | Selling at scale |

## 8. Risks to plan for

- **A confident wrong answer to a customer.** Mitigations:
  - suggest-only onboarding;
  - the instant limit set per topic;
  - monthly spot checks;
  - clear contract terms.
- **AI costs moving.** Gartner expects AI cost per resolution to exceed offshore human agent
  costs by 2030. Keep the model choice switchable (the app already is) and price on value, not on cost.
- **Big players moving down-market** with rupee pricing. Your defence:
  - a close fit for Indian stores (WhatsApp, Indian languages later, order systems they use);
  - the private-AI option;
  - service.
- **Data law.** Treat DPDP as a selling point (Indian hosting, retention controls, a signed
  data agreement), not an afterthought.

---

## Sources

- AI support pricing: [Fin/Intercom pricing comparison 2026](https://fin.ai/learn/ai-customer-service-agent-pricing-comparison), [State of AI support pricing 2026 (Drag)](https://www.dragapp.com/blog/state-of-ai-support-pricing/), [Intercom Fin vs Zendesk AI vs Agentforce 2026](https://tech-insider.org/intercom-fin-vs-zendesk-ai-vs-agentforce-2026/), [How 20 vendors charge (My AskAI)](https://myaskai.com/blog/ai-customer-service-pricing-models), [Gleap: Fin pricing 2026](https://www.gleap.io/blog/intercom-fin-ai-pricing-2026). Several are written by vendors, so check their own pricing pages.
- Shopify and helpdesk add-ons: [My AskAI on Shopify](https://apps.shopify.com/my-askai-ai-support-agent), [Chad on Shopify](https://apps.shopify.com/chad), [Vennie for Zendesk](https://apps.shopify.com/vennie), [eesel: AI helpdesks for Shopify](https://www.eesel.ai/blog/best-ai-helpdesk-for-shopify), [eDesk: AI support tools for Shopify compared](https://www.edesk.com/blog/best-ai-customer-support-tool-shopify/).
- Costs: [AI agent vs call centre cost in India (MyOperator)](https://myoperator.com/blog/ai-support-agent-vs-call-center-india-cost-2026), [Meesho cuts call costs with AI (TechCrunch)](https://techcrunch.com/2024/11/26/ai-helps-indias-meesho-cut-customer-call-costs-by-75), [AI chatbot cost benchmarks 2026](https://ecorpit.com/ai-chatbots-customer-service-cost-reduction-2026/), [AI cost savings by industry (Fin)](https://fin.ai/learn/ai-customer-service-cost-savings-industry), [The cost-cutting case for bots (CMSWire)](https://www.cmswire.com/customer-experience/the-cost-cutting-case-for-customer-service-bots-is-falling-apart/).
- India data law: [DPDP Rules 2025 (PIB document)](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf), [EY on the DPDP Rules](https://ey.com/en_in/insights/cybersecurity/transforming-data-privacy-digital-personal-data-protection-rules-2025), [India Briefing: DPDP Rules notified](https://www.india-briefing.com/news/dpdp-rules-2025-india-data-protection-law-compliance-40769.html/), [Taxmann: timeline and obligations](https://www.taxmann.com/post/blog/analysis-indias-dpdp-act-and-rules/).
- AI disclosure: [European Commission: safer and more transparent AI](https://commission.europa.eu/news-and-média/news/safer-and-more-transparent-ai-2026-08-02_en), [Cooley: transparency duties from 2 Aug 2026](https://www.cooley.com/news/insight/2026/2026-08-03-eu-ai-act-transparency-obligations-take-effect-2-august-2026), [CMSWire: does your chatbot meet the rules](https://www.cmswire.com/customer-experience/does-your-chatbot-meet-eu-ai-act-disclosure-rules/).
- WhatsApp: [Meta: WhatsApp Business Platform pricing](https://developers.facebook.com/docs/whatsapp/pricing), [MyOperator: WhatsApp API pricing in India 2026](https://myoperator.com/blog/whatsapp-business-api-pricing-india-2026). Third-party India rates disagree; use Meta's rate card.
