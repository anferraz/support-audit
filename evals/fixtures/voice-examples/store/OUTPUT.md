# Worked example 1: Your Store

An invented online skincare shop. Three agents answer in Gorgias: Maya, Priya and Tom. The owner exported 50 tickets with their messages through the Gorgias API, plus the ticket export CSV for tags and contact reasons. A `refund-policy` profile is on file with a 30-day return window.

## 1. Redaction

Before anything was read, [`redaction-report.md`](output/redaction-report.md):

| | Count |
|---|---|
| Tickets | 50 |
| Agent replies kept | 50 |
| Internal notes dropped | 5 |
| Messages withheld whole | 0 |
| Items masked | 211 |

By type: 118 names, 39 order numbers, 18 street addresses, 11 emails, 9 links, 7 phone numbers, 4 card last-four fragments, 4 tracking numbers, 1 word masked as unsure. The four product names passed with `--keep` were left alone. Amounts, dates and "3-5 business days" were left alone.

A customer message after redaction:

> Where is my order #[ORDER_NO]? The tracking number [TRACKING_NO] hasn't updated in five days. Please call me on [PHONE] if that's easier.

## 2. Ticket mix

From the customers' messages and the Gorgias contact-reason field, 45 tickets (5 are held out for the test in section 7):

| Type | Tickets |
|---|---|
| Where is my order | 15 |
| Return or refund request | 8 |
| Damaged, faulty or wrong item | 6 |
| Discount code or promotion | 4 |
| Product or pre-sale question | 3 |
| Billing problem or double charge | 3 |
| Cancel or pause a subscription | 3 |
| Change an order, bank mention | 3 |

## 3. Voice guide

Full file: [`voice-guide.md`](output/voice-guide.md). The top of it:

| We are | We are not | Based on |
|---|---|---|
| On first-name terms: "Hi {first name}," and "Best, {first name}" | Formal: "Hello {first name}," and "Kind regards" with a team line | `greeting.hi_name_comma`, `signoff.closing.best`, `signoff.signature.first_name_only` |
| One person helping: "I've sent", "I'll check" | A faceless "we" | `person.i`, `person.we_only` |
| Short: 52 words at the median, almost never over 70 | Long letters | `length.at_or_under_70` |
| Specific about time: a day or a number of days | Open-ended: "we will contact you" | `next_step.dated`, `next_step.undated` |
| Plain and calm: no emoji, no exclamation marks | Stock phrases: "please be advised", "do not hesitate" | `emoji.none`, `exclaim.none`, `stiff.please_be_advised`, `stiff.do_not_hesitate` |

One rule as it appears in the guide:

```markdown
### Open with "Hi {first name},"
Evidence: 37 of 45 replies. Metric: `greeting.hi_name_comma`. Confidence: high.
> Hi [NAME], (T-0001)
> Hi [NAME], (T-0003)
```

The other 8 of 45 replies are Tom's. He opens with "Hello", closes with "Kind regards" and the team name, writes "we", and uses the phrases the other two never use. The guide describes the majority voice and lists his habits under "Worth reconsidering" with their counts. It does not say he is wrong. The owner chooses.

## 4. Inconsistencies

Full file: [`inconsistencies.md`](output/inconsistencies.md). This comes before the macros because it decides what a macro is allowed to say.

| Question | Answers given | Settled by |
|---|---|---|
| How long a refund takes to arrive | 5 business days (9 replies), 10 business days (1) | Owner |
| Return window | 30 days (7), 14 days (1) | The policy on file says 30 |
| Who pays return shipping | The business (5), the customer (1) | The policy on file says the business |
| Delivery time | 3-5 business days (4), 5-7 business days (3) | Owner |
| Damaged item: send it back or keep it | Keep it (4), send it back (2), found by reading | Owner |
| Pause or cancel a subscription | A pause request was cancelled, found by reading | Owner |

The first four were found by the script. The last two have no number in them and were found by reading the redacted replies.

## 5. Macros

Full file: [`macros.md`](output/macros.md), in Gorgias syntax. Import-ready bodies: [`macros.gorgias.json`](output/macros.gorgias.json). The same seven macros for the other platforms are in `macros.zendesk.json`, `macros.helpscout.json`, `macros.intercom.json` and `macros.plain.json`.

```text
Hi {{ticket.customer.firstname}},

No problem at all. You can return anything within 30 days of delivery, opened or not.

I've attached a prepaid return label, so there's no cost to you. Once the parcel is scanned by the courier, I'll refund you, and you'll see it back on your card within [CONFIRM: how long a refund takes to arrive, 5 or 10 business days].

Let me know if you need anything else.

Best,
{{current_user.firstname}}
```

- "30 days" is stated because 7 replies and the policy on file agree. The refund arrival time is a `[CONFIRM]` because replies disagree.
- Gorgias prints no variable for the tracking link, so the "Where is my order" macro has `[FILL: tracking link]`.
- Gorgias replaces a missing first name with a blank space. The file says so above the first macro.
- Seven types got a macro. Order changes (2 tickets) are under the 3-reply minimum. The single ticket that mentions a bank gets no macro: `macros.md` points to the `chargeback-reply` skill for disputes and to the `refund-policy` pack for refund decisions.

## 6. Check

```text
$ python3 scripts/check.py all --dir output --profile input/profile.json
PASS  all: 0 errors, 0 warnings
```

Change "37 of 45" to "46 of 50" in the guide and the same command fails with `guide.count_mismatch`. Write "within 14 days" in the refund macro and it fails with `macro.window_differs_from_policy`.

## 7. Side by side

Five tickets were set aside before anything was measured. For each, a reply was written from the guide and the card only, then compared with what the agent sent ([`side-by-side.md`](output/side-by-side.md)). Two of the five:

**T-0005.** "Where is my order #[ORDER_NO]? The tracking number [TRACKING_NO] hasn't updated in five days."

| Written from the guide | What Maya sent |
|---|---|
| Hi {customer_first_name},<br><br>Thanks for getting in touch. I've looked at the tracking for order #{order_number} and the parcel is with the courier now. Standard delivery takes 3-5 business days from dispatch.<br><br>I'll check on it again on Thursday. If it still hasn't moved, I'll send a replacement the same day.<br><br>Just reply here if it turns up in the meantime.<br><br>Best,<br>{agent_first_name} | Hi [NAME],<br><br>I'm sorry your order is taking longer than it should. I've looked at the tracking and the parcel is with the courier now. Delivery usually takes 3-5 business days from dispatch.<br><br>I'll check on it again on Thursday. If it still hasn't moved, I'll send a new one the same day.<br><br>Let me know if anything else comes up.<br><br>Best,<br>Maya |

Same facts, shape and length. The miss: Maya apologised for the wait, and the guide's version thanked instead.

**T-0037.** "I'm still waiting on order #[ORDER_NO]. When will it arrive?"

| Written from the guide | What Tom sent |
|---|---|
| Hi {customer_first_name},<br><br>Thanks for your message. Your order shipped on [CONFIRM: dispatch day] and is on its way. Standard delivery takes 3-5 business days.<br><br>You can follow it here: {tracking_url}<br><br>Let me know if it hasn't arrived by [CONFIRM: day] and I'll sort it out.<br><br>Best,<br>{agent_first_name} | Hello [NAME],<br><br>Thank you for contacting us. Unfortunately there has been a delay with the courier. Delivery normally takes 5-7 business days, and we apologize for any inconvenience this may have caused.<br><br>We will monitor the shipment and contact you with an update.<br><br>Kind regards,<br>Tom<br>Support Team |

These differ, as the guide said they would. Whether that is an improvement is the owner's call.

The clearest miss was T-0044: the customer asked to pause a subscription, the guide's reply paused it, and Tom cancelled it. The data does not show whether a pause is offered, so it is an open question for the owner.

## 8. Check and rewrite

A new agent's draft, checked against the guide ([`evals/fixtures/drafts/stiff.txt`](../../evals/fixtures/drafts/stiff.txt)):

```text
$ python3 scripts/check.py draft --dir output --file stiff.txt
FAIL  draft: 10 errors, 0 warnings
  ERROR draft.greeting: Opens with "Dear {first name},". The team opens with "Hi {first name}," (37 of 45 replies, `greeting.hi_name_comma`).
  ERROR draft.length: 105 words. The team stays at 70 or fewer (44 of 45 replies, `length.at_or_under_70`), median 52.
  ...
```

The rewrite ([`on-voice.txt`](../../evals/fixtures/drafts/on-voice.txt)) passes the same check, and `check.py rewrite` confirms that the amount, the number of days and the variable are the same in both.
