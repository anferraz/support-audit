# Best-practice gaps: Your Store

How the replies read to a customer, measured against practices with a public source. This is about wording and service steps only. Refund and cancellation rules are the owner's and are in decisions.md.

Ranked by impact: the tool's weight for each practice (3 high, 1 low) times the share of replies with the gap. Each gap shows one real sentence and a rewrite that keeps its facts.

The macros and the voice card keep the team's current voice. To use a practice in them, add its id (shown in brackets after "Practice") to "best_practices" in macros.json.

### 1. Apologises for a wait without thanking the customer for it
Evidence: 3 of 3 replies. Metric: `bp.delay_sorry_without_thanks`. Confidence: low.
Practice (`thanks_for_patience`): When the customer waited, thank them for their patience. An apology can stay, but the thanks does more.
Source: B6 (You, Yang, Wang and Deng, Journal of Marketing 84(2), 2020). Read 2026-12-23. Details in references/best-practices.md.

> I'm sorry nobody answered you sooner. (T-0023)
> I'm sorry about the wait. (T-0036)

Before (T-0023): I'm sorry nobody answered you sooner.
After: Thank you for waiting, and I'm sorry nobody answered you sooner.

## Already in line

- When a reply promises something (an update, a call, a refund, a delivery), say when: a day, a date or a number of days. Evidence: 0 of 14 replies. Metric: `bp.promise_without_time`. Confidence: low.
- Do not ask for a detail the customer already gave in the ticket. Evidence: 0 of 37 replies. Metric: `bp.asks_for_given_detail`. Confidence: high.
- Send a password reset link, never a password. Evidence: 0 of 45 replies. Metric: `bp.password_in_reply`. Confidence: high.
- Sign each reply with the agent's first name, for example "Best, {first name}". Evidence: 0 of 45 replies. Metric: `signoff.no_agent_name`. Confidence: high.
- Put the answer first and keep paragraphs short, so a customer who scans still finds it. Evidence: 0 of 45 replies. Metric: `bp.long_paragraph`. Confidence: high.

## Seen, below the ranking threshold

- Writes only as "we", never "I". Evidence: 8 of 45 replies. Metric: `person.we_only`. Confidence: low.
- Uses "apologize for any inconvenience" or "unfortunately". Evidence: 4 of 45 replies. Metric: `bp.stock_service_phrase`. Confidence: low.
