# Inconsistencies

Places where replies state different facts on the same question, from 45 agent replies. The script matches words, so read each one: two values can both be right when they apply to different cases.

## 1. How long a refund takes to arrive

| Stated | Replies | By agent |
|---|---|---|
| 5 business days | 9 | Maya 5, Priya 4 |
| 10 business days | 1 | Tom 1 |

> Once the parcel is scanned by the courier, I'll refund you and you'll see the refund back on your card within 5 business days. (T-0001)
> Your refund will be back on your card within 5 business days of us receiving it. (T-0022)
> Please be advised that a refund can take up to 10 business days to appear on your statement. (T-0017)

Reading: Real conflict. One agent quotes 10 business days and two quote 5. The card networks, not the shop, set how long a refund takes to show, so pick the longer honest figure or say "5 to 10".

Owner decides: which answer is right. Until then, macros write this as `[CONFIRM: how long a refund takes to arrive]`.

## 2. Return or refund window

Policy on file (refund-policy `profile.json`): **30 days**.

| Stated | Replies | By agent |
|---|---|---|
| 30 days | 7 | Maya 4, Priya 3 |
| 14 days (differs from the policy on file) | 1 | Tom 1 |

> You can return anything within 30 days of delivery, opened or not. (T-0001)
> We accept returns within 30 days of delivery. (T-0026)
> As per our policy, returns are accepted within 14 days of delivery. (T-0017)

Reading: Real conflict, and the one that costs money. Seven replies and the policy on file say 30 days. One reply told a customer 14, inside a refusal to pay return shipping.

Owner decides: which answer is right. The policy on file says 30 days, so the macros use 30.

## 3. Who pays for return shipping

| Stated | Replies | By agent |
|---|---|---|
| business pays | 5 | Maya 4, Priya 1 |
| customer pays | 1 | Tom 1 |

> I've attached a prepaid return label, so there's no cost to you. (T-0001)
> I've emailed you a prepaid label for the return. (T-0026)
> Unfortunately return shipping is at your own expense. (T-0017)

Reading: Real conflict. Five replies send a prepaid label and one says the customer pays. The policy on file says the business pays.

Owner decides: which answer is right. The policy on file says the business pays, so the macros send a prepaid label.

## 4. Delivery time

| Stated | Replies | By agent |
|---|---|---|
| 3-5 business days | 4 | Maya 2, Priya 2 |
| 5-7 business days | 3 | Tom 3 |

> Delivery usually takes 3-5 business days from dispatch. (T-0018)
> Standard delivery takes 3-5 business days. (T-0032)
> Please be advised that delivery takes 5-7 business days. (T-0007)
> Delivery normally takes 5-7 business days, and we apologize for any inconvenience this may have caused. (T-0014)

Reading: Real conflict between agents, not between cases: both figures are given for standard delivery in the same country. Check what the courier contract says.

Owner decides: which answer is right. Until then, macros write this as `[CONFIRM: delivery time]`.

## 5. Damaged item: send it back or keep it (found by reading, not by the script)

> There's no need to send the damaged one back. (T-0010)
> Please keep the one you received or pass it on to a friend. (T-0013)
> Kindly return the item to us so that we may inspect it. (T-0004)

Reading: Real conflict. All six damaged-item replies were read for this. Four send a replacement and tell the customer to keep the broken one. Two ask for it back before anything is sent.

Owner decides: which answer is right. Until then, macros write this as `[CONFIRM: damaged item, keep or send back]`.

## 6. Pause or cancel a subscription (found by reading, not by the script)

> Your subscription has been cancelled. (T-0027)

Reading: The customer asked to pause the subscription for a couple of months, and the reply cancelled it. No reply in the set pauses one, so the data does not show whether a pause is offered.

Owner decides: whether a pause is offered. Until then, the subscription macro covers cancelling only.

## Stated the same way every time

| Topic | Stated | Replies |
|---|---|---|
| Notice needed to cancel or change before renewal | 5 days | 1 |

## What this does not check

Only the topics above are read, in English, and only when the reply states a number or a clear yes or no. A wrong answer that every agent gives the same way is not a conflict and is not listed.

A voice guide and macros keep replies consistent while a person is choosing the macro. When volume means nobody has time to choose, that is the job an AI support agent does. This guide and these macros are the input it needs.
