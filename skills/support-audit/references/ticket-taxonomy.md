# Ticket types

`metrics.py` sorts each ticket into one type by matching words. It reads the subject, the tags, any field whose name contains "reason", "intent", "topic" or "category" (for example Gorgias `Ticket Field: Contact reason`, or the topic of a store contact form) and the first customer message. Only when none of those match does it read the rest of the customer's messages. The opening message says what the ticket is about, so a later "the link expired" does not move a delivery ticket. The first type that matches, in this order, wins. The patterns are in `rules.json` under `ticket_types`. Two exceptions run first: a dispute or chargeback mention anywhere in the ticket makes it a dispute, and a type's `strong` patterns (an explicit "I'd like a full refund" in the opening message) win over the order. Product questions are `first_only`: a question in a later message does not set the type.

| Order | ID | Type | Typical words |
|---|---|---|---|
| 1 | `dispute` | Customer mentions their bank or a dispute | chargeback, "contact my bank", dispute the charge, PayPal claim, a case with Whop, Klarna or a financing provider |
| 2 | `presale_question` | Question before buying | before purchasing, interested in your program, what's the catch, extra costs, how much does it cost |
| 3 | `access_login` | Login or access problem | can't log in, password reset, no access, videos won't load, never got my login, not letting me in, access deactivated |
| 4 | `cancel_order` | Cancel an order | cancel my order, cancelling an order, stop the shipment |
| 5 | `damaged_or_wrong` | Damaged, faulty or wrong item | damaged, broken, leaking, wrong item, missing part, won't charge, won't turn on, only got two |
| 6 | `cancel_subscription` | Cancel or pause a subscription | cancel my subscription, pause, skip a month, stop charging me |
| 7 | `billing` | Billing problem or double charge | charged twice, duplicate charge, double payment, overcharged, need an invoice |
| 8 | `return_refund` | Return or refund request | refund, return, money back, exchange |
| 9 | `call_booking` | Book, reschedule or chase a call | book a call, missed my meeting, waiting for the call, nobody called |
| 10 | `setup_help` | Setup help or next steps | help me set up, next steps, how do I start, walk me through |
| 11 | `wismo` | Where is my order | where is my order, hasn't arrived, tracking, status of my order, before Christmas |
| 12 | `order_change` | Change an order or address | change the address, wrong size, add to my order |
| 13 | `discount_code` | Discount code or promotion | code not working, promo, coupon, price adjustment |
| 14 | `product_question` | Product question | is it suitable, ingredients, sizing, which do you recommend, buy a replacement band |
| | `other` | Nothing matched | |

## Why this order

Specific before general. "My order arrived broken and I want a refund" is a damaged-item ticket, because the damage decides the answer. "I'll call my bank if I don't get a refund" is a dispute-risk ticket first. "Please cancel my order, I ordered the wrong size" is a cancellation, because what the customer asks for decides the reply.

## What you do with it

- The script reads words, not meaning. Read the tickets and say so when a type is clearly wrong. You may describe the mix in your own words, but the counts in the guide and in `macros.md` are the script's.
- A type with fewer than 3 replies gets no macro. It is listed in `macros.md` under "Not covered by a macro".
- `other` gets no macro. If `other` is more than a third of the tickets, say so: the taxonomy does not fit this business, and the macro list will be thin.
- A paste of replies with no customer side is typed from the reply text, which is weaker.

## The dispute type

A customer who mentions their bank has not filed a dispute yet. The reply that works is the fix, fast, with no pressure: what you have done, when the money arrives, how to reach a person today. No mention of consequences, fees or the dispute process. This is the same rule as the `refund-policy` skill's "customer mentions their bank" macro.

Once the bank has opened a dispute, replying to the customer does not answer it. That is evidence, reason codes and deadlines: the `chargeback-reply` skill.

## Refund and return tickets

If a `refund-policy` pack is in the working directory, its `profile.json` gives `refund_window_days`. `prepare.py --profile` compares every return window an agent stated against it, and `check.py --profile` fails a macro that states another number. The approve, deny and partial decisions are in that pack's own `macros.md`. This skill writes the first reply to a return request in the team's voice and leaves the decisions there.

## Creator and course businesses

`access_login` and `return_refund` usually lead, then `call_booking`, `setup_help` and `presale_question` for coaching and done-for-you programmes. Facts to watch in `inconsistencies.md`: the length of the refund guarantee, and how long access lasts.
