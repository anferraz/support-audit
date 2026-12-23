# Saved replies: Your Store

Written from this team's own past replies. Variables are in Gorgias syntax (`{{object.field}}`), checked against the vendor's documentation on 2026-12-11.

A macro with a `[FILL: ...]` or `[CONFIRM: ...]` left in must never be sent. `[FILL]` is for the agent, each time. `[CONFIRM]` is for the owner, once: decide the answer, then edit the macro.

**When a variable has no data.** A variable with no data is replaced with a blank space (S4). "Hi {{ticket.customer.firstname}}," can render as "Hi ,". No fallback syntax is documented.

**Not confirmed.** Variables for the Shopify order number as the customer sees it, tracking number, tracking link and fulfillment status are not printed on the variables page read (S4). They are left as [FILL] notes. The action title in the JSON ("Set response text") is this tool's wording: the API reference shows no example title for setResponseText.

## 1. Where is my order

Seen in 15 of 45 tickets, 15 replies. Written from: T-0008, T-0028, T-0045, T-0007.
Fill each time: `[FILL: order number]`, `[FILL: tracking link]`.
Owner to confirm once: `[CONFIRM: delivery time, 3-5 or 5-7 business days]`.

```text
Hi {{ticket.customer.firstname}},

Thanks for getting in touch. I've checked order #[FILL: order number] and it's on its way. Standard delivery takes [CONFIRM: delivery time, 3-5 or 5-7 business days].

Here's your tracking link: [FILL: tracking link]

If it hasn't arrived by then, just reply to this email and I'll send a replacement.

Best,
{{current_user.firstname}}
```

## 2. Return or refund request

Seen in 8 of 45 tickets, 8 replies. Written from: T-0022, T-0042, T-0026, T-0030.
Owner to confirm once: `[CONFIRM: how long a refund takes to arrive, 5 or 10 business days]`.

```text
Hi {{ticket.customer.firstname}},

No problem at all. You can return anything within 30 days of delivery, opened or not.

I've attached a prepaid return label, so there's no cost to you. Once the parcel is scanned by the courier, I'll refund you, and you'll see it back on your card within [CONFIRM: how long a refund takes to arrive, 5 or 10 business days].

Let me know if you need anything else.

Best,
{{current_user.firstname}}
```

## 3. Damaged, faulty or wrong item

Seen in 6 of 45 tickets, 6 replies. Written from: T-0010, T-0035, T-0004, T-0034.
Owner to confirm once: `[CONFIRM: damaged item, keep or send back]`.

```text
Hi {{ticket.customer.firstname}},

I'm so sorry it arrived like that. That's not the standard we pack to.

I've sent a replacement today by tracked post, and it will be with you within 3 business days. [CONFIRM: damaged item, keep or send back]

Let me know if the new one isn't perfect.

Best,
{{current_user.firstname}}
```

## 4. Discount code or promotion

Seen in 4 of 45 tickets, 4 replies. Written from: T-0025, T-0041, T-0012, T-0029.

```text
Hi {{ticket.customer.firstname}},

Thanks for flagging this. [FILL: why the code didn't work, for example it expired or only works on a first order]

I've made you a new one that works on any order: [FILL: new code]. It's valid for 7 days.

Just reply here if it doesn't apply at checkout.

Best,
{{current_user.firstname}}
```

## 5. Product or pre-sale question

Seen in 3 of 45 tickets, 3 replies. Written from: T-0011, T-0020, T-0047.

```text
Hi {{ticket.customer.firstname}},

Good question. [FILL: the answer, in one or two sentences] The full ingredient list is on the product page.

If you'd like, tell me what else is in your routine and I'll suggest how to fit it in.

Best,
{{current_user.firstname}}
```

## 6. Billing problem or double charge

Seen in 3 of 45 tickets, 3 replies. Written from: T-0033, T-0040, T-0016.
Owner to confirm once: `[CONFIRM: how long a refund takes to arrive, 5 or 10 business days]`.

```text
Hi {{ticket.customer.firstname}},

I'm sorry about that. You're right, the payment went through twice. I've refunded the second charge of [FILL: amount] today.

You'll see the refund back on your card within [CONFIRM: how long a refund takes to arrive, 5 or 10 business days]. Just reply here if it hasn't shown up by then.

Best,
{{current_user.firstname}}
```

## 7. Cancel or pause a subscription

Seen in 3 of 45 tickets, 3 replies. Written from: T-0031, T-0039, T-0027.

```text
Hi {{ticket.customer.firstname}},

That's done. I've cancelled your subscription and you won't be charged again.

If you'd like to restart it later, just reply to this email and I'll set it up.

Best,
{{current_user.firstname}}
```

## Not covered by a macro

Ticket types with too few replies to write a macro from: order change (2), dispute (1).

If the bank has already opened a dispute or chargeback, do not answer it with a macro. That is a different job with its own deadlines: use the `chargeback-reply` skill.

Refund macros state the policy on file and nothing more. If a `refund-policy` pack exists, its `profile.json` is the source for the window and conditions, and its `macros.md` covers the refund decisions in full.
