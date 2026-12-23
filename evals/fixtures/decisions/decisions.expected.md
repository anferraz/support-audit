# How the team decides

11 decisions recorded in 11 tickets. The script flagged 12 tickets by their wording. Held-out tickets are not read.

Every count here comes from `decisions.py tally`. Conditions are what the ticket text shows. Reasons are the agents' own words, quoted exactly from the named ticket.

## Decisions

| Decision | Tickets | Reason stated | Stated as an exception |
|---|---|---|---|
| Full refund | 3 | 2 of 3 | 0 of 3 |
| Partial refund | 1 | 1 of 1 | 1 of 1 |
| Refund refused | 2 | 2 of 2 | 0 of 2 |
| Replacement sent | 2 | 1 of 2 | 0 of 2 |
| Store credit | 1 | 1 of 1 | 1 of 1 |
| Discount or goodwill code | 1 | 1 of 1 | 0 of 1 |
| Passed to a manager or another team | 1 | 1 of 1 | 0 of 1 |

## Full refund: 3 tickets

| Condition | Tickets |
|---|---|
| Outside the return window | 3 of 3 |
| Item arrived damaged | 2 of 3 |
| Customer changed their mind | 1 of 3 |

Reasons stated:

> because it arrived damaged, even though it's been longer than 30 days (T-0005)
> since the bottle arrived damaged (T-0006)

No reason stated: T-0004.

## Partial refund: 1 ticket

| Condition | Tickets |
|---|---|
| Forgot to cancel a subscription | 1 of 1 |
| Subscription order | 1 of 1 |

Reasons stated:

> As a one-time exception I've refunded half of this month's charge (T-0009, stated as an exception)

## Refund refused: 2 tickets

| Condition | Tickets |
|---|---|
| Outside the return window | 2 of 2 |
| Customer changed their mind | 2 of 2 |

Reasons stated:

> because it's outside our 30-day return window (T-0001)
> since the order is more than 30 days old (T-0002)

## Replacement sent: 2 tickets

| Condition | Tickets |
|---|---|
| Inside the return window | 2 of 2 |
| Item arrived damaged | 2 of 2 |

Reasons stated:

> so you're not left without it (T-0008)

No reason stated: T-0007.

## Store credit: 1 ticket

| Condition | Tickets |
|---|---|
| Outside the return window | 1 of 1 |
| Customer changed their mind | 1 of 1 |

Reasons stated:

> as a one-time exception I've added the full amount as store credit to your account (T-0003, stated as an exception)

## Discount or goodwill code: 1 ticket

| Condition | Tickets |
|---|---|
| Delivery late | 1 of 1 |

Reasons stated:

> since your order took longer than it should have (T-0014)

## Passed to a manager or another team: 1 ticket

| Condition | Tickets |
|---|---|
| Parcel lost or never arrived | 1 of 1 |
| Customer has written in before about this | 1 of 1 |
| Customer mentions their bank, a chargeback or a dispute | 1 of 1 |

Reasons stated:

> because this is the third time you've contacted us (T-0010)

## By condition

| Condition | Tickets | Decisions |
|---|---|---|
| Inside the return window | 2 | Replacement sent 2 |
| Outside the return window | 6 | Full refund 3, Refund refused 2, Store credit 1 |
| Item arrived damaged | 4 | Full refund 2, Replacement sent 2 |
| Parcel lost or never arrived | 1 | Passed to a manager or another team 1 |
| Delivery late | 1 | Discount or goodwill code 1 |
| Customer changed their mind | 4 | Refund refused 2, Full refund 1, Store credit 1 |
| Forgot to cancel a subscription | 1 | Partial refund 1 |
| Subscription order | 1 | Partial refund 1 |
| Customer has written in before about this | 1 | Passed to a manager or another team 1 |
| Customer mentions their bank, a chargeback or a dispute | 1 | Passed to a manager or another team 1 |

## Risk rules

What the team does when a customer mentions a chargeback, a bank or payment-provider dispute, a lawyer or a regulator. Each one is reported as the team's rule, with its count, next to the same request without that mention. The usual business reason: every card dispute costs a fee whether it is won or lost, and the card networks treat a dispute rate above 0.75% of payments as excessive and can fine the business (Stripe, read 2026-12-23). Legal and regulator complaints carry their own cost in time and fees.

### 1. Customer mentions their bank, a chargeback or a dispute, with Parcel lost or never arrived + Customer has written in before about this

Risk rule: when a customer mentions their bank, a chargeback or a dispute (Parcel lost or never arrived + Customer has written in before about this), the team does this: Passed to a manager or another team. 1 of 1 ticket (T-0010).
Same request without that mention: no other ticket has exactly these conditions (Parcel lost or never arrived + Customer has written in before about this).

Owner decides: confirm this as the team's rule, or set a different one for these tickets.

## Same situation, different decision

Tickets in the risk rules above are left out of this section and the next.

Tickets with exactly the same conditions that ended in different decisions. The owner decides which is right. Until then, no macro states a rule for these, and the voice card says to ask a person.

### 1. Outside the return window + Customer changed their mind: 4 tickets

| Decision | Tickets | Reason stated |
|---|---|---|
| Refund refused | T-0001, T-0002 | 2 of 2 |
| Full refund | T-0004 | 0 of 1 |
| Store credit | T-0003 | 1 of 1 |

- T-0001, Refund refused. Customer: "I changed my mind about the Sea Fennel Serum". Agent: "because it's outside our 30-day return window".
- T-0002, Refund refused. Customer: "I changed my mind". Agent: "since the order is more than 30 days old".
- T-0004, Full refund. Customer: "I've changed my mind on the eye balm. I ordered it two months ago". Agent gave no reason.
- T-0003, Store credit. Customer: "I changed my mind about the moisturiser". Agent: "as a one-time exception I've added the full amount as store credit to your account".

Owner decides: which decision fits this situation.

## Same situation, same decision

Situations seen in two or more tickets where every ticket got the same decision. Only these may go in the voice card or a macro as a rule.

| Situation | Decision | Tickets |
|---|---|---|
| Inside the return window + Item arrived damaged | Replacement sent | 2 of 2 (T-0007, T-0008) |
| Outside the return window + Item arrived damaged | Full refund | 2 of 2 (T-0005, T-0006) |

## Not counted

- Read, no decision: T-0011.
- Candidates with no record in decisions.json: none.
- No condition recorded, so left out of the situation sections: none.

## What this does not check

The script checks that each record names a real ticket, uses the vocabulary, and quotes that ticket exactly. It does not check that the conditions are right: a person who reads the ticket can. Two tickets count as the same situation only when every condition matches.
