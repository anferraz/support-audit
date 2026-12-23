# How the team decides

10 decisions recorded in 7 tickets. The script flagged 7 tickets by their wording. Held-out tickets are not read.

Every count here comes from `decisions.py tally`. Conditions are what the ticket text shows. Reasons are the agents' own words, quoted exactly from the named ticket.

## Decisions

| Decision | Tickets | Reason stated | Stated as an exception |
|---|---|---|---|
| Full refund | 3 | 0 of 3 | 0 of 3 |
| Refund refused | 1 | 1 of 1 | 0 of 1 |
| Order cancelled | 2 | 0 of 2 | 0 of 2 |
| Cancellation refused | 2 | 1 of 2 | 0 of 2 |
| Return offered | 1 | 0 of 1 | 0 of 1 |
| Photo, video or proof asked for before deciding | 1 | 0 of 1 | 0 of 1 |

## Full refund: 3 tickets

| Condition | Tickets |
|---|---|
| Customer asks to cancel | 2 of 3 |
| Order already shipped or in transit | 2 of 3 |
| Customer mentions their bank, a chargeback or a dispute | 2 of 3 |
| Customer asks for a refund | 1 of 3 |
| Customer mentions a lawyer or legal action | 1 of 3 |

No reason stated: T-0003, T-0004, T-0006.

## Refund refused: 1 ticket

| Condition | Tickets |
|---|---|
| Customer changed their mind | 1 of 1 |
| Customer asks for a refund | 1 of 1 |

Reasons stated:

> because it was a final sale (T-0007)

## Order cancelled: 2 tickets

| Condition | Tickets |
|---|---|
| Customer asks to cancel | 2 of 2 |
| Order already shipped or in transit | 2 of 2 |
| Customer mentions their bank, a chargeback or a dispute | 2 of 2 |

No reason stated: T-0003, T-0004.

## Cancellation refused: 2 tickets

| Condition | Tickets |
|---|---|
| Customer asks to cancel | 2 of 2 |
| Order already shipped or in transit | 2 of 2 |

Reasons stated:

> Your order has already shipped, so we can't cancel it now (T-0001)

No reason stated: T-0002.

## Return offered: 1 ticket

| Condition | Tickets |
|---|---|
| Customer asks to cancel | 1 of 1 |
| Order already shipped or in transit | 1 of 1 |

No reason stated: T-0001.

## Photo, video or proof asked for before deciding: 1 ticket

| Condition | Tickets |
|---|---|
| Item faulty or stopped working | 1 of 1 |

No reason stated: T-0009.

## By condition

| Condition | Tickets | Decisions |
|---|---|---|
| Item faulty or stopped working | 1 | Photo, video or proof asked for before deciding 1 |
| Customer changed their mind | 1 | Refund refused 1 |
| Customer asks to cancel | 4 | Full refund 2, Order cancelled 2, Cancellation refused 2, Return offered 1 |
| Customer asks for a refund | 2 | Full refund 1, Refund refused 1 |
| Order already shipped or in transit | 4 | Full refund 2, Order cancelled 2, Cancellation refused 2, Return offered 1 |
| Customer mentions their bank, a chargeback or a dispute | 2 | Full refund 2, Order cancelled 2 |
| Customer mentions a lawyer or legal action | 1 | Full refund 1 |

## Risk rules

What the team does when a customer mentions a chargeback, a bank or payment-provider dispute, a lawyer or a regulator. Each one is reported as the team's rule, with its count, next to the same request without that mention. The usual business reason: every card dispute costs a fee whether it is won or lost, and the card networks treat a dispute rate above 0.75% of payments as excessive and can fine the business (Stripe, read 2026-12-23). Legal and regulator complaints carry their own cost in time and fees.

### 1. Customer mentions their bank, a chargeback or a dispute, with Customer asks to cancel + Order already shipped or in transit

Risk rule: when a customer mentions their bank, a chargeback or a dispute (Customer asks to cancel + Order already shipped or in transit), the team does this: Full refund + Order cancelled. 2 of 2 tickets (T-0003, T-0004).
Same request without that mention: Cancellation refused 1 (T-0002); Cancellation refused + Return offered 1 (T-0001).

Owner decides: confirm this as the team's rule. If it is, the same outcome can also be offered earlier, to customers who ask without mentioning it.

### 2. Customer mentions a lawyer or legal action, with Customer asks for a refund

Risk rule: when a customer mentions a lawyer or legal action (Customer asks for a refund), the team does this: Full refund. 1 of 1 ticket (T-0006).
Same request without that mention: no other ticket has exactly these conditions. Closest comparison, tickets that share "Customer asks for a refund" but differ in other conditions: Refund refused 1 (T-0007).

Owner decides: confirm this as the team's rule. If it is, the same outcome can also be offered earlier, to customers who ask without mentioning it.

## Same situation, different decision

Tickets in the risk rules above are left out of this section and the next.

Tickets with exactly the same conditions that ended in different decisions. The owner decides which is right. Until then, no macro states a rule for these, and the voice card says to ask a person.

### 1. Customer asks to cancel + Order already shipped or in transit: 2 tickets

| Decision | Tickets | Reason stated |
|---|---|---|
| Cancellation refused | T-0002 | 0 of 1 |
| Cancellation refused + Return offered | T-0001 | 1 of 1 |

- T-0002, Cancellation refused. Agent gave no reason.
- T-0001, Cancellation refused + Return offered. Agent: "Your order has already shipped, so we can't cancel it now".

Owner decides: which decision fits this situation.

## Same situation, same decision

No situation was seen in two or more tickets with one decision every time.

## Not counted

- Read, no decision: none.
- Candidates with no record in decisions.json: none.
- No condition recorded, so left out of the situation sections: none.

## What this does not check

The script checks that each record names a real ticket, uses the vocabulary, and quotes that ticket exactly. It does not check that the conditions are right: a person who reads the ticket can. Two tickets count as the same situation only when every condition matches.
