# Saved replies: Your Academy

Written from this team's own past replies. Variables are in Help Scout syntax (`{%object.field%}`), checked against the vendor's documentation on 2026-12-11.

A macro with a `[FILL: ...]` or `[CONFIRM: ...]` left in must never be sent. `[FILL]` is for the agent, each time. `[CONFIRM]` is for the owner, once: decide the answer, then edit the macro.

**When a variable has no data.** A fallback is written inside the variable: {%customer.firstName,fallback=there%} (S16).

**Not confirmed.** What a variable with no value and no fallback renders as. Whether the `text` field of the saved-reply API is HTML: the reference example uses <br /> in `text` and line breaks in `chatText`, and the JSON follows that example. `conversation.subject` is not available in saved replies (S16).

## 1. Login or access problem

Seen in 9 of 23 tickets, 9 replies. Written from: T-0007, T-0009, T-0013, T-0016.

```text
Hey {%customer.firstName,fallback=there%},

Thanks for the heads up. I've resent your login details to this address. Give it 10 minutes and check your spam folder too.

Hit reply if nothing arrives and I'll get you in myself.

Cheers,
{%user.firstName%}
```

## 2. Return or refund request

Seen in 8 of 23 tickets, 8 replies. Written from: T-0001, T-0008, T-0011, T-0019.
Owner to confirm once: `[CONFIRM: refund guarantee, 14 or 30 days]`.

```text
Hey {%customer.firstName,fallback=there%},

Sure thing. You're inside our [CONFIRM: refund guarantee, 14 or 30 days] refund period, so I've refunded you in full.

You'll see it back on your card within 5 business days.

Hit reply if it hasn't shown up by then.

Cheers,
{%user.firstName%}
```

## Not covered by a macro

Ticket types with too few replies to write a macro from: product question (2), billing (2), discount code (2).

If the bank has already opened a dispute or chargeback, do not answer it with a macro. That is a different job with its own deadlines: use the `chargeback-reply` skill.

Refund macros state the policy on file and nothing more. If a `refund-policy` pack exists, its `profile.json` is the source for the window and conditions, and its `macros.md` covers the refund decisions in full.
