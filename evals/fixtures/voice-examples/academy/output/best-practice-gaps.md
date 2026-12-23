# Best-practice gaps: Your Academy

How the replies read to a customer, measured against practices with a public source. This is about wording and service steps only. Refund and cancellation rules are the owner's and are in decisions.md.

Ranked by impact: the tool's weight for each practice (3 high, 1 low) times the share of replies with the gap. Each gap shows one real sentence and a rewrite that keeps its facts.

The macros and the voice card keep the team's current voice. To use a practice in them, add its id (shown in brackets after "Practice") to "best_practices" in macros.json.

No gap passed the threshold. Nothing to change here.

## Already in line

- When a reply promises something (an update, a call, a refund, a delivery), say when: a day, a date or a number of days. Evidence: 0 of 7 replies. Metric: `bp.promise_without_time`. Confidence: low.
- Do not ask for a detail the customer already gave in the ticket. Evidence: 0 of 14 replies. Metric: `bp.asks_for_given_detail`. Confidence: low.
- Send a password reset link, never a password. Evidence: 0 of 23 replies. Metric: `bp.password_in_reply`. Confidence: high.
- Sign each reply with the agent's first name, for example "Best, {first name}". Evidence: 0 of 23 replies. Metric: `signoff.no_agent_name`. Confidence: high.
- Let the agent say "I" for what they did and will do ("I've refunded", "I'll check"). Evidence: 0 of 23 replies. Metric: `person.we_only`. Confidence: high.
- Name the actual problem and what is being done, instead of "we apologize for any inconvenience". Evidence: 0 of 23 replies. Metric: `bp.stock_service_phrase`. Confidence: high.
- Put the answer first and keep paragraphs short, so a customer who scans still finds it. Evidence: 0 of 23 replies. Metric: `bp.long_paragraph`. Confidence: high.

## Seen, below the ranking threshold

- Apologises for a wait without thanking the customer for it. Evidence: 1 of 1 replies. Metric: `bp.delay_sorry_without_thanks`. Confidence: low.
