# Worked example 2: Your Academy

An invented online weaving school. Two people answer support in Help Scout: Bex and Joss. The input is 28 conversations from the Help Scout Mailbox API with their threads. No refund policy is on file.

## 1. Redaction

[`redaction-report.md`](output/redaction-report.md):

| | Count |
|---|---|
| Conversations | 28 |
| Agent replies kept | 28 |
| Internal notes dropped | 3 |
| Messages withheld whole | 0 |
| Items masked | 85 |

By type: 64 names, 8 emails, 8 order numbers, 3 card last-four fragments, 2 phone numbers. The three course names passed with `--keep` were left alone.

## 2. Ticket mix

23 conversations (5 are held out):

| Type | Tickets |
|---|---|
| Login or access problem | 9 |
| Return or refund request | 8 |
| Product or pre-sale question | 2 |
| Billing problem or double charge | 2 |
| Discount code or promotion | 2 |

## 3. Voice guide

Full file: [`voice-guide.md`](output/voice-guide.md).

| We are | We are not | Based on |
|---|---|---|
| Casual, like a message from the teacher | Corporate | `greeting.hey_name_excl`, `greeting.hey_name_comma`, `signoff.closing.cheers` |
| Brief: about 40 words | Long-winded | `length.at_or_under_60` |
| First person, with contractions | Formal or passive | `person.i`, `contractions.used` |
| Free of stock service phrases | Scripted | `stiff.unfortunately`, `stiff.reach_out`, `stiff.do_not_hesitate` |

```markdown
### End by inviting a reply: "Hit reply if ..."
Evidence: 20 of 23 replies. Metric: `closing_offer.present`. Confidence: high.
> If you ever want to try the beginner course instead, hit reply and I'll point you to the right one. (T-0001)
> Hit reply if you get stuck. (T-0007)
```

23 replies is just over the small-sample line of 20. Rules about one ticket type (8 refund replies, 9 login replies) are all marked low, and the guide says so.

The two people agree on nearly everything. The one difference: all 14 replies with an exclamation mark are Bex's. The guide follows Bex, the majority, and puts Joss's comma greeting under "Worth reconsidering" and "Open questions", with a recommendation.

## 4. Inconsistencies

Full file: [`inconsistencies.md`](output/inconsistencies.md).

| Question | Answers given |
|---|---|
| Refund guarantee | 14 days (5 replies, all Bex), 30 days (3 replies, all Joss) |
| How long course access lasts | Lifetime (2 replies, Bex), 12 months (1 reply, Joss) |

A student who asks for a refund on day 20 gets it or does not, depending on who answers. This is the most useful line in the whole output, and it came from counting, not from the voice.

## 5. Macros

Full file: [`macros.md`](output/macros.md), in Help Scout syntax. API bodies: [`macros.helpscout.json`](output/macros.helpscout.json).

```text
Hey {%customer.firstName,fallback=there%},

Sure thing. You're inside our [CONFIRM: refund guarantee, 14 or 30 days] refund period, so I've refunded you in full.

You'll see it back on your card within 5 business days.

Hit reply if it hasn't shown up by then.

Cheers,
{%user.firstName%}
```

- Help Scout documents a fallback inside the variable, so a missing first name becomes "Hey there,".
- "5 business days" is stated because all 8 refund replies say it. The guarantee length is a `[CONFIRM]`.
- The login macro leaves out how long access lasts. The replies disagree, and the answer is not needed to fix a login.
- Two macros. Product questions, billing and discount codes have 2 replies each, under the 3 a macro needs.

## 6. Check

```text
$ python3 scripts/check.py all --dir output
PASS  all: 0 errors, 0 warnings
```

## 7. Side by side

Five tickets were held out before anything was read: [`side-by-side.md`](output/side-by-side.md). Greeting and sign-off matched in all five. Word counts were 39 to 53 against 36 to 57.

**T-0005.** "I was charged twice for Tapestry Weaving Foundations. Two payments of $149.00."

| Written from the guide | What Joss sent |
|---|---|
| Hey [NAME]!<br><br>So sorry about that! The checkout took the payment twice. I've refunded the extra $149.00 and it'll be back on your card within 5 business days.<br><br>Hit reply if you don't see it by then.<br><br>Cheers,<br>[agent] | Hey [NAME],<br><br>Sorry about that. The payment went through twice, so I've refunded the extra $149.00. It should be back on your card within 5 business days.<br><br>Hit reply if you don't see it.<br><br>Cheers,<br>Joss |

Same facts, same structure. The guide writes Bex's voice, so the punctuation is Bex's, not Joss's.

**T-0018.** "I bought Loom Setup Masterclass yesterday and I can't log in. The password reset link doesn't work."

| Written from the guide | What Bex sent |
|---|---|
| Hey [NAME]!<br><br>Thanks for flagging this! I've reset your password and resent your login details to this address. Give it 10 minutes and check your spam folder too.<br><br>Hit reply if nothing arrives and I'll sort it.<br><br>Cheers,<br>[agent] | Hey [NAME]!<br><br>Sorry about that! Your account was set up under a different email, which is why the reset didn't arrive. I've moved it to the address you wrote from and sent a fresh login link.<br><br>It works for 24 hours. If it gives you any trouble, hit reply and I'll get you in myself.<br><br>Cheers,<br>Bex |

The voice matches. The real reply has the actual cause, which only someone looking at the account can know. A macro is a starting point for the agent, not the reply.

## 8. Rewrite

A draft written in a hurry:

```text
Dear student,

Thank you for reaching out. Unfortunately we are unable to offer refunds after 14 days as per our policy. We apologize for any inconvenience. Your access to Tapestry Weaving Foundations remains active until 03/15/2027. Please do not hesitate to contact us with any further questions.

Kind regards,
Your Academy Support
```

`check.py draft` reports 11 errors: the greeting, the closing, the signature, no contractions, and seven phrases the team never uses, each with its count.

Rewritten:

```text
Hey [first name],

Sorry, I can't refund this one. Refunds aren't available after 14 days.

Your access to Tapestry Weaving Foundations stays active until 03/15/2027, so the course is still yours to finish.

Hit reply if you have any questions.

Cheers,
Joss
```

`check.py draft` passes. `check.py rewrite` passes: "14 days" and "03/15/2027" are in both, and nothing was added. The refusal is still a refusal.

One flag goes with it: the draft says 14 days, and 3 of 8 past refund replies say 30. The rewrite keeps the draft's number and tells the user to check it.
