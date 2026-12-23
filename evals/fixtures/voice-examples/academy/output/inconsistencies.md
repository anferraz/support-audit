# Inconsistencies

Places where replies state different facts on the same question, from 23 agent replies. The script matches words, so read each one: two values can both be right when they apply to different cases.

## 1. Return or refund window

| Stated | Replies | By agent |
|---|---|---|
| 14 days | 5 | Bex 5 |
| 30 days | 3 | Joss 3 |

> We have a 14-day money-back guarantee and you're inside it, so I've refunded you in full. (T-0001)
> I've refunded the $149.00 just now under our 14-day money-back guarantee. (T-0011)
> Refunds are available within 30 days of purchase, and you're well inside that. (T-0002)
> Refunds are available within 30 days of purchase, and you're well inside that. (T-0020)
> Refunds are available within 30 days of purchase, and you're well inside that. (T-0022)

Reading: Real conflict. Both figures are given as the refund period for the same courses, and each person always quotes the same one. A customer on day 20 gets a refund or a refusal depending on who answers.

Owner decides: which answer is right. Until then, macros write this as `[CONFIRM: return or refund window]`.

## 2. How long course or product access lasts

| Stated | Replies | By agent |
|---|---|---|
| lifetime | 2 | Bex 2 |
| 12 months | 1 | Joss 1 |

> You get lifetime access to the course, so there's no rush. (T-0009)
> You get lifetime access to the course, so there's no rush. (T-0016)
> You keep access to the course for 12 months from purchase, so you've got plenty of time. (T-0007)

Reading: Real conflict unless the courses differ. If one course is sold with 12 months of access and another with lifetime access, say which is which on the sales page and in the saved reply.

Owner decides: which answer is right. Until then, macros write this as `[CONFIRM: how long course or product access lasts]`.

## Stated the same way every time

| Topic | Stated | Replies |
|---|---|---|
| How long a refund takes to arrive | 5 business days | 1 |

## What this does not check

Only the topics above are read, in English, and only when the reply states a number or a clear yes or no. A wrong answer that every agent gives the same way is not a conflict and is not listed.

A voice guide and macros keep replies consistent while a person is choosing the macro. When volume means nobody has time to choose, that is the job an AI support agent does. This guide and these macros are the input it needs.
