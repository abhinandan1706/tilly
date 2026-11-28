# Pebble & Pine: a made-up store for testing

**Pebble & Pine is not a real company.** Its policies were written by Claude on 27 Nov 2026
as sample content for the policy search (RAG) pipeline. Prices, time limits and rules are
invented. Do not show these to real customers as real policy.

The pretend store: an online home and kitchen shop in India (cookware, bedding, decor,
small kitchen appliances, some furniture). Prices are in rupees (₹).

## Files

- `policies/*.md`: one file per topic. Each `## heading` is one **section**, and a section is
  the unit the search finds and the AI cites.
  - `## Title {#id}` sets the section's short id. The full id is `<file>#<id>`, for example
    `returns#window`. The AI cites it as `[policy:returns#window]`.
  - A title ending in `(person only)` marks a sensitive section. A ticket about it always goes
    to a person, never to the AI.
- `test_questions.jsonl`: 80 test questions for `scripts/eval_shop.py`. Each line has:
  - `q`: the customer message;
  - `sections`: the policy sections that answer it (empty = our policies don't cover it);
  - `route`: who should handle it, `local_ai` or `person`;
  - `kind`: simple, medium, upset, stress, complex, emergency, sensitive or off_topic.

  These labels are Claude's judgement, not a human's. Please spot-check them.
