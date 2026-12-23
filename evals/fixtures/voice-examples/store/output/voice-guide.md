# Support voice guide: Your Store

Built from 45 agent replies in 45 tickets. Language: en. Maya wrote 24 replies, Priya 13 and Tom 8.

Maya and Priya write the same way. Tom writes in a more formal voice, and his habits are listed under "Worth reconsidering".

## We are / We are not

| We are | We are not | Based on |
|---|---|---|
| On first-name terms: "Hi {first name}," and "Best, {first name}" | Formal: "Hello {first name}," and "Kind regards" with a team line | `greeting.hi_name_comma`, `signoff.closing.best`, `signoff.signature.first_name_only` |
| One person helping: "I've sent", "I'll check" | A faceless "we" | `person.i`, `person.we_only` |
| Short: 52 words at the median, almost never over 70 | Long letters | `length.at_or_under_70` |
| Specific about time: a day or a number of days | Open-ended: "we will contact you" | `next_step.dated`, `next_step.undated` |
| Plain and calm: no emoji, no exclamation marks | Stock phrases: "please be advised", "do not hesitate" | `emoji.none`, `exclaim.none`, `stiff.please_be_advised`, `stiff.do_not_hesitate` |

## Voice rules

### Open with "Hi {first name},"
Evidence: 37 of 45 replies. Metric: `greeting.hi_name_comma`. Confidence: high.
> Hi [NAME], (T-0001)
> Hi [NAME], (T-0003)

### Sign off "Best," and your first name only
Evidence: 37 of 45 replies. Metric: `signoff.closing.best`. Confidence: high.
Evidence: 37 of 45 replies. Metric: `signoff.signature.first_name_only`. Confidence: high.
> Best, Maya (T-0001)
> Best, Priya (T-0006)

### Keep it short: median 52 words, 70 at most
Evidence: 44 of 45 replies. Metric: `length.at_or_under_70`. Confidence: high.
> No problem at all. (T-0001)
> Thank you for reaching out. (T-0004)

### No emoji and no exclamation marks
Evidence: 45 of 45 replies. Metric: `emoji.none`. Confidence: high.
Evidence: 45 of 45 replies. Metric: `exclaim.none`. Confidence: high.
> No problem at all. (T-0001)
> Thank you for reaching out. (T-0004)

### Write as "I" and use contractions
Evidence: 37 of 45 replies. Metric: `person.i`. Confidence: high.
Evidence: 37 of 45 replies. Metric: `contractions.used`. Confidence: high.
> I've attached a prepaid return label, so there's no cost to you. (T-0001)
> I've corrected the address and your order will ship today. (T-0006)

### Say when: name a day or a number of days
Evidence: 33 of 35 replies. Metric: `next_step.dated`. Confidence: high.
> You can return anything within 30 days of delivery, opened or not. (T-0001)
> I've corrected the address and your order will ship today. (T-0006)

### End by inviting a reply
Evidence: 35 of 45 replies. Metric: `closing_offer.present`. Confidence: medium.
> Let me know if you need anything else. (T-0001)
> Just reply here if you spot anything else. (T-0006)

The usual wording is "Let me know if" or "Just reply here if".
Evidence: 14 of 45 replies. Metric: `stock.let_me_know_if`. Confidence: low.
Evidence: 11 of 45 replies. Metric: `stock.just_reply_here_if`. Confidence: low.
> Let me know if you don't see it. (T-0016)
> Just reply here if it turns up in the meantime. (T-0008)

### Apologise only when something went wrong
About half the replies have no apology. The ones that do are about a delay, a damaged item or a billing mistake.
Evidence: 24 of 45 replies. Metric: `apology.none`. Confidence: low.
Evidence: 19 of 45 replies. Metric: `apology.once`. Confidence: low.
> No problem at all. (T-0001)
> I'm sorry for the mix-up. (T-0016)

### Refund timing is "within 5 business days"
Evidence: 9 of 45 replies. Metric: `stock.within_5_business_days`. Confidence: low.
> Once the parcel is scanned by the courier, I'll refund you and you'll see the refund back on your card within 5 business days. (T-0001)
> I've refunded the duplicate payment just now, and it will appear on your statement within 5 business days. (T-0016)

### Phrases this team does not use
- "at this time". Evidence: 0 of 45 replies. Metric: `stiff.at_this_time`. Confidence: high.
- "dear customer". Evidence: 0 of 45 replies. Metric: `stiff.dear_customer`. Confidence: high.
- "rest assured". Evidence: 0 of 45 replies. Metric: `stiff.rest_assured`. Confidence: high.
- "valued customer". Evidence: 0 of 45 replies. Metric: `stiff.valued_customer`. Confidence: high.
- "we are unable to". Evidence: 0 of 45 replies. Metric: `stiff.we_are_unable_to`. Confidence: high.

## Tone by situation

### Where is my order: always give a day or a number of days
Evidence: 15 of 15 replies. Metric: `type.wismo.dated`. Confidence: low.
> Standard delivery takes 3-5 business days, so it should be with you by Friday. (T-0003)
> That takes up to 2 business days. (T-0008)

Most of these replies do not apologise. One in three does, when the parcel is late.
Evidence: 5 of 15 replies. Metric: `type.wismo.apology`. Confidence: low.
> I'm sorry your order is taking longer than it should. (T-0018)
> I'm sorry about the wait. (T-0036)

### Return or refund request: state the window and when the money comes back
Evidence: 6 of 8 replies. Metric: `type.return_refund.dated`. Confidence: low.
> You can return anything within 30 days of delivery, opened or not. (T-0001)
> Your refund will be back on your card within 5 business days of us receiving it. (T-0022)

Half of these replies say sorry that the product did not suit.
Evidence: 4 of 8 replies. Metric: `type.return_refund.apology`. Confidence: low.
> I'm sorry the sea fennel serum didn't work out. (T-0022)
> I'm sorry it wasn't right for you. (T-0030)

### Damaged, faulty or wrong item: apologise and say when the replacement arrives
Evidence: 6 of 6 replies. Metric: `type.damaged_or_wrong.apology`. Confidence: low.
Evidence: 6 of 6 replies. Metric: `type.damaged_or_wrong.dated`. Confidence: low.
> I'm really sorry about this. (T-0009)
> I've arranged a replacement and it ships today. (T-0009)
> I've sent a replacement today by tracked post, and it will be with you within 3 business days. (T-0010)

### Billing problem or double charge: apologise, refund, give the timing
Evidence: 3 of 3 replies. Metric: `type.billing.apology`. Confidence: low.
Evidence: 3 of 3 replies. Metric: `type.billing.dated`. Confidence: low.
> I'm sorry for the mix-up. (T-0016)
> You'll see the refund back on your card within 5 business days. (T-0033)

### Cancel or pause a subscription: confirm it, no apology
Evidence: 0 of 3 replies. Metric: `type.cancel_subscription.apology`. Confidence: low.

## Worth reconsidering

Habits the owner may want to change. All of these come from one agent's replies. Practices with a public source are compared in best-practice-gaps.md.

### The formal voice: "Hello", "Kind regards", "we" only, no contractions
Evidence: 8 of 45 replies. Metric: `greeting.hello_name_comma`. Confidence: low.
Evidence: 8 of 45 replies. Metric: `signoff.closing.kind_regards`. Confidence: low.
Evidence: 8 of 45 replies. Metric: `person.we_only`. Confidence: low.
> Hello [NAME], (T-0004)
> Kind regards, (T-0007)

### Two or more apologies in one reply
Evidence: 2 of 45 replies. Metric: `apology.twice_plus`. Confidence: low.
> We apologize for any inconvenience caused by the damaged item. (T-0004)
> We apologize for any inconvenience caused by the damaged item. (T-0034)

### A next step with no day and no number of days
Evidence: 2 of 35 replies. Metric: `next_step.undated`. Confidence: low.
> I'll refund the full amount as soon as it's on its way back. (T-0030)
> I'll refund the full amount as soon as it's on its way back. (T-0050)

### Stock service phrases
Evidence: 6 of 45 replies. Metric: `stiff.please_be_advised`. Confidence: low.
Evidence: 5 of 45 replies. Metric: `stiff.do_not_hesitate`. Confidence: low.
Evidence: 5 of 45 replies. Metric: `stiff.reach_out`. Confidence: low.
Evidence: 3 of 45 replies. Metric: `stiff.kindly`. Confidence: low.
Evidence: 3 of 45 replies. Metric: `stiff.apologize_for_any_inconvenience`. Confidence: low.
Evidence: 2 of 45 replies. Metric: `stiff.unfortunately`. Confidence: low.
> Please be advised that delivery takes 5-7 business days. (T-0007)
> Please do not hesitate to contact us if you have further questions. (T-0017)

### Quoting policy at the customer
Evidence: 1 of 45 replies. Metric: `stiff.as_per`. Confidence: low.
> As per our policy, returns are accepted within 14 days of delivery. (T-0017)

## Open questions for the owner

- **Which facts are right?** The formal replies give a 14-day return window, paid return postage, 5-7 business days for delivery and up to 10 business days for a refund. The other replies give 30 days, a prepaid label, 3-5 business days and 5 business days. See inconsistencies.md. Recommendation: confirm one set and put it in the macros.
- **One voice or two?** 37 of 45 replies use the first-name voice and 8 use the formal one. Recommendation: use the first-name voice for everyone, since it is the majority and it states times more often.
- **Pausing a subscription.** One reply cancelled a subscription when the customer asked to pause it. Recommendation: confirm whether a pause is offered, and how.
