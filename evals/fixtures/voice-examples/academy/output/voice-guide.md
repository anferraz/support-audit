# Support audit guide: Your Academy

Built from 23 agent replies in 23 tickets. Language: en. Bex wrote 14 replies and Joss wrote 9. Five more tickets are held out for the side-by-side test.

## We are / We are not

| We are | We are not | Based on |
|---|---|---|
| Short: the answer, the next step, done. Most replies are 60 words or fewer. | Long explanations | `length.at_or_under_60`, `length.over_150` |
| Personal: "I've refunded", "I've resent", signed with a first name | A faceless "we" with a team signature | `person.i`, `signoff.signature.first_name_only`, `person.we_only` |
| Casual: "Hey", contractions, "Cheers," | Formal: "Dear customer", "kindly", "please be advised" | `greeting.hey_name_excl`, `contractions.used`, `signoff.closing.cheers`, `stiff.dear_customer` |
| Open door: the reply ends by asking the customer to hit reply | Closing the ticket on the customer | `closing_offer.present` |
| Plain about the problem: we fix it and say so | Apologetic by default | `apology.none`, `bp.stock_service_phrase` |

## Voice rules

### Open with "Hey {first name}!"
Evidence: 14 of 23 replies. Metric: `greeting.hey_name_excl`. Confidence: medium.
> Hey [NAME]! (T-0001)
> Hey [NAME]! (T-0004)

All 14 are Bex. Joss opens with a comma instead (see Worth reconsidering).

### Close with "Cheers," and your first name only
Evidence: 23 of 23 replies. Metric: `signoff.closing.cheers`. Confidence: high.
Evidence: 23 of 23 replies. Metric: `signoff.signature.first_name_only`. Confidence: high.
> Cheers, Bex (T-0001)
> Cheers, Joss (T-0002)

### Keep it to 60 words or fewer
Evidence: 23 of 23 replies. Metric: `length.at_or_under_60`. Confidence: high.
> No worries at all! (T-0001)
> Sure thing. (T-0002)

The median reply is 38 words. A short first line, the fix, one next step.

### Write as "I" for what you did
Evidence: 21 of 23 replies. Metric: `person.i`. Confidence: high.
> I've processed yours now. (T-0002)
> I've reset your password and sent a new login link, which works for 24 hours. (T-0007)

### Use contractions
Evidence: 23 of 23 replies. Metric: `contractions.used`. Confidence: high.
> We have a 14-day money-back guarantee and you're inside it, so I've refunded you in full. (T-0001)
> I've attached the invoice to this email with the details you gave me. (T-0006)

### No emoji
Evidence: 23 of 23 replies. Metric: `emoji.none`. Confidence: high.
> Great question! (T-0004)
> No problem! (T-0006)

### Use at least one exclamation mark
Evidence: 14 of 23 replies. Metric: `exclaim.some`. Confidence: medium.
> Hey [NAME]! (T-0001)
> Hey [NAME]! (T-0004)

### End by inviting a reply
Evidence: 20 of 23 replies. Metric: `closing_offer.present`. Confidence: high.
> Hit reply if you get stuck. (T-0007)
> Hit reply if anything on it needs changing. (T-0006)

The usual form is "Hit reply if ..." with the one thing that could still go wrong.

### Do not apologise unless something went wrong on our side
Evidence: 17 of 23 replies. Metric: `apology.none`. Confidence: medium.
> No worries at all! (T-0001)
> Sure thing. (T-0002)

When a reply does apologise, it is once, short, and names the problem.
Evidence: 6 of 23 replies. Metric: `apology.once`. Confidence: low.
> Ugh, sorry the videos are playing up! (T-0013)
> So sorry about that! (T-0024)

### Name a day or a number of days for the next step
Evidence: 9 of 9 replies. Metric: `next_step.dated`. Confidence: low.
> You'll see it back on your card within 5 business days. (T-0001)
> I've refunded the extra $149.00 and it'll be back on your card within 5 business days. (T-0024)

### Say a refund is "back on your card within 5 business days"
Evidence: 9 of 23 replies. Metric: `stock.within_5_business_days`. Confidence: low.
Evidence: 9 of 23 replies. Metric: `stock.back_on_your_card`. Confidence: low.
> You'll see it back on your card within 5 business days. (T-0001)
> It'll be back on your card within 5 business days. (T-0011)

### For a missing login, say "I've resent your login details"
Evidence: 6 of 23 replies. Metric: `stock.resent_your_login_details`. Confidence: low.
> I've just resent your login details. (T-0009)
> I've resent your login details to this address. (T-0015)

### Phrases this team does not use
- "apologize for any inconvenience". Evidence: 0 of 23 replies. Metric: `stiff.apologize_for_any_inconvenience`. Confidence: high.
- "dear customer". Evidence: 0 of 23 replies. Metric: `stiff.dear_customer`. Confidence: high.
- "do not hesitate". Evidence: 0 of 23 replies. Metric: `stiff.do_not_hesitate`. Confidence: high.
- "kindly". Evidence: 0 of 23 replies. Metric: `stiff.kindly`. Confidence: high.
- "per our policy". Evidence: 0 of 23 replies. Metric: `stiff.per_our_policy`. Confidence: high.
- "reach out". Evidence: 0 of 23 replies. Metric: `stiff.reach_out`. Confidence: high.
- "unfortunately". Evidence: 0 of 23 replies. Metric: `stiff.unfortunately`. Confidence: high.
- "we are unable to". Evidence: 0 of 23 replies. Metric: `stiff.we_are_unable_to`. Confidence: high.

## Tone by situation

### Login or access problem: apologise only when it was our fault (median 46 words)
Evidence: 3 of 9 replies. Metric: `type.access_login.apology`. Confidence: low.
> Sorry for the runaround. (T-0007)
> Ugh, sorry the videos are playing up! (T-0013)

The other access replies open with thanks: "Thanks for flagging this!" or "Thanks for the heads up."
Evidence: 6 of 23 replies. Metric: `thanks_open.present`. Confidence: low.
> Thanks for flagging this! (T-0009)
> Thanks for the heads up. (T-0015)

### Refund request: say it is done and when it lands (median 48 words)
Evidence: 8 of 8 replies. Metric: `type.return_refund.dated`. Confidence: low.
Evidence: 0 of 8 replies. Metric: `type.return_refund.apology`. Confidence: low.
> You'll see it back on your card within 5 business days. (T-0001)
> It'll be back on your card within 5 business days. (T-0011)

No refund reply apologises. The refund window they quote differs by agent: see inconsistencies.md.

### Discount code problem: one short apology, then the fix
Evidence: 2 of 2 replies. Metric: `type.discount_code.apology`. Confidence: low.
> Sorry about that! (T-0014)
> Sorry about that! (T-0023)

## Worth reconsidering

The guide follows Bex's voice, the majority. Joss writes a calmer version of it. The owner decides whether both are fine.

### Joss opens with a comma, not an exclamation mark
Evidence: 9 of 23 replies. Metric: `greeting.hey_name_comma`. Confidence: low.
> Hey [NAME], (T-0002)
> Hey [NAME], (T-0007)

### Joss uses no exclamation marks at all
Evidence: 9 of 23 replies. Metric: `exclaim.none`. Confidence: low.
> Good question. (T-0012)
> Thanks for the heads up. (T-0015)

### Some refund replies end without inviting a reply
Evidence: 3 of 23 replies. Metric: `closing_offer.absent`. Confidence: low.
> Sure thing. (T-0002)
> Sure thing. (T-0020)

All three are Joss's 30-day refund reply, which ends on the 5 business days line.

## Open questions for the owner

- **Which refund window is right, 14 days or 30 days?** Bex quotes a 14-day money-back guarantee in 5 replies. Joss quotes 30 days in 3. Recommendation: pick one and put it in every refund macro. See inconsistencies.md.
- **Is course access lifetime or 12 months?** Bex says lifetime in 2 replies. Joss says 12 months in 1. Recommendation: confirm it before the access macro states either.
- **Greeting with "!" or ","?** The split follows the agent: 14 Bex, 9 Joss. Recommendation: keep "Hey {first name}!" as the default, since it is the majority, and let either form pass review.
