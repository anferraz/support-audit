# Decision vocabulary

`decisions.py` reads decisions in these words only. The lists are in the script (`DECISIONS`, `CONDITIONS`), and `decisions.draft.json` repeats them. A value that fits none of them is written `"other: what"`, in a few plain words, and is counted under that text.

Read this before filling in `decisions.json`.

## A record

```json
{
  "ticket": "T-0005",
  "decision": "refund_full",
  "conditions": ["outside_window", "item_damaged"],
  "exception": false,
  "agent_reason_quote": "because it arrived damaged",
  "customer_quote": "the lid was cracked"
}
```

- `ticket`: a ticket ID from `tickets.redacted.jsonl`. Never a held-out ticket.
- `decision`: one value from the table below. A ticket where the agent made two decisions (refused the refund, offered store credit) gets two records. A candidate with no decision gets `"none"`.
- `conditions`: what the ticket text shows about the situation. Only what is written. Leave a condition out when you would have to guess it.
- `exception`: `true` only when the agent says this is an exception ("as a one-time exception", "just this once", "as a goodwill gesture"). Then `agent_reason_quote` must hold those words.
- `agent_reason_quote`: the reason the agent gave, copied exactly from that ticket's agent reply. At least three words. `""` when no reason was given. That is counted as "no reason stated", and it matters: it shows where the team decides without saying why.
- `customer_quote`: the customer's words that show the situation, copied exactly from that ticket's customer messages. At least three words, or `""`.

`matched` and `reason_sentences` in the draft are hints from the script. Keep them or delete them. They are not counted.

## Decisions

| Value | Means |
|---|---|
| `refund_full` | The whole amount was refunded or will be |
| `refund_partial` | Part of the amount was refunded |
| `refund_refused` | The customer asked for money back and the agent said no |
| `replacement` | A new item was sent at no cost |
| `exchange` | The item was swapped for another one |
| `store_credit` | Credit, a gift card or account balance instead of money back |
| `discount` | A discount or goodwill code, for this order or the next |
| `order_cancelled` | The order was cancelled before it shipped, or stopped in transit |
| `cancellation_refused` | The customer asked to cancel an order and the agent said it cannot be cancelled |
| `subscription_cancelled` | A subscription, membership or payment plan was cancelled or stopped |
| `partial_refund_offered_to_keep` | Part of the money back was offered if the customer keeps the item. Record `refund_partial` as well if the customer took it |
| `return_offered` | The agent said the customer can send it back (often once it arrives) |
| `evidence_requested` | The agent asked for a photo, video, screenshot or other proof before deciding |
| `access_restored` | Access, a login, a reset link or a download was sent or fixed |
| `call_booked` | A call was booked, rebooked or a booking link was sent |
| `escalated` | Passed to a manager, a lead or another team to decide |
| `request_refused` | Another request was refused: an address change, a price match, a feature the product does not have |
| `none` | The script flagged the ticket by its words, and there was no decision |

## Conditions

| Value | Record it when the ticket says |
|---|---|
| `within_window` | The order is inside the return window, by the agent's words or by dates in the ticket |
| `outside_window` | The order is past the return window, by the agent's words or by dates in the ticket |
| `item_unopened` | The item is sealed or unused |
| `item_opened` | The item was opened |
| `item_used` | The item was used |
| `item_damaged` | It arrived broken, cracked, leaking or dented |
| `item_faulty` | It stopped working, or does not work as it should |
| `wrong_item` | A different item, size or colour was sent |
| `item_missing` | The parcel is lost, or says delivered and is not there |
| `late_delivery` | The order arrived late or has not arrived on time |
| `not_as_described` | The item is not what the listing said |
| `changed_mind` | The customer changed their mind or no longer wants it |
| `did_not_suit` | It did not suit, fit or work for this customer |
| `reaction` | The customer reports a reaction to the product |
| `duplicate_charge` | The customer was charged twice |
| `forgot_to_cancel` | The customer forgot to cancel a subscription before it renewed |
| `subscription` | The order is a subscription or a renewal |
| `one_off` | The order is a single purchase, and the ticket says so |
| `digital_product` | A course, download or other digital product |
| `cancel_request` | The customer asks to cancel an order, a subscription or a programme |
| `refund_request` | The customer asks for their money back |
| `order_not_shipped` | The order has not shipped yet, by the agent's words or the ticket |
| `order_processed` | The order was already processed, packed or handed to the warehouse, and not yet shipped |
| `order_in_transit` | The order has shipped or is on its way |
| `price_or_delivery_promise` | The customer cites a price, a delivery time or another promise they were given |
| `gift_or_deadline` | The customer needs it by a date: a gift, an event, a trip |
| `expected_service_not_included` | The customer expected something the purchase does not include (a store built for them, coaching, a call) |
| `purchase_not_found` | The agent cannot find the purchase or account under the details given |
| `course_not_started` | The customer says they have not started the course or programme |
| `course_used` | The customer has used the course or programme: watched lessons, joined calls |
| `payment_plan` | The purchase is on a payment plan, instalments or financing |
| `financial_hardship` | The customer says they cannot afford it or has money trouble |
| `repeat_contact` | The customer has written in before about the same problem |
| `loyal_customer` | The customer says they have ordered before |
| `first_order` | The customer says this is their first order |
| `mentions_bank` | The customer mentions their bank, a chargeback, a card dispute, or a claim with PayPal or another payment or financing provider |
| `legal_threat` | The customer mentions a lawyer, a solicitor, court or legal action |
| `regulator_complaint` | The customer mentions a complaint to a regulator, a consumer agency or a trading standards office |

The window conditions also cover a money-back guarantee period: `within_window` when the customer is inside the guarantee, `outside_window` when past it.

These pairs cannot be true at once, and the tally refuses them: `within_window` and `outside_window`, `subscription` and `one_off`, `item_unopened` and `item_opened` or `item_used`, `loyal_customer` and `first_order`, `order_not_shipped` and `order_in_transit`, `order_processed` and `order_in_transit`, `course_not_started` and `course_used`.

A vague warning such as "I will take further action" is not a `legal_threat`. Record it as `"other: says they will take further action"`.

## How the tally reads them

- Each decision gets a table of the conditions seen with it, the reasons stated, and the tickets with no reason.
- Two tickets are the same situation only when their condition lists match exactly. `outside_window` with `changed_mind` is a different situation from `outside_window` with `changed_mind` and `item_opened`.
- A situation that led to different decisions goes under "Same situation, different decision", for the owner to settle.
- A situation seen in two or more tickets with one decision every time goes under "Same situation, same decision". Only those may become a rule in the voice card or a macro.
- Records with no conditions are counted under their decision and left out of the situation sections.
- A ticket with `mentions_bank`, `legal_threat` or `regulator_complaint` goes under "Risk rules" and is left out of the two situation sections. Each risk rule is written "Risk rule: when X, the team does this: Y", with its count, the same request without that mention, and the usual business reason (fees and dispute-rate limits). The owner confirms it as a rule. Until then the voice card passes these tickets to a person.
- Tickets about changing or removing a public review are left out of the decision records, the tally, the macros and the voice card.

## What the counts mean

They describe what happened in past tickets. A refusal counted here may break the policy on file, and a refund may be a mistake. The owner reads the tally and decides what the rule should be. If a `refund-policy` pack exists, its decision macros are the rule, and this file shows where the team did something else.
