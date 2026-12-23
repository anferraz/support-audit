# Voice guide template

`prepare.py` writes `voice-guide.draft.md` with every measured habit and its evidence. The guide is that draft, edited: fewer rules, plainer headings, the same numbers.

## Layout

```markdown
# Support audit guide: <business>

Built from N agent replies in M tickets. Language. Who wrote how many.
(Under 20 replies: a line that starts "**Small sample.**")

## We are / We are not
| We are | We are not | Based on |
| One plain trait | Its opposite | `metric.id`, `metric.id` |

## Voice rules
### <Rule as an instruction>
Evidence: n of N replies. Metric: `metric.id`. Confidence: level.
> exact quote (T-0001)
> exact quote (T-0002)

### Phrases this team does not use
- "phrase". Evidence: 0 of N replies. Metric: `stiff.phrase`. Confidence: level.

## Tone by situation
### <Ticket type>: <what the replies do>
Evidence: n of N replies. Metric: `type.<type>.<measure>`. Confidence: level.
> quote (T-0003)
> quote (T-0004)

## Worth reconsidering
### <Habit>
Evidence line and quotes, same format.

## Open questions for the owner
- **Question.** What the data shows. Recommendation.
```

## What the check requires

- Every `###` under "Voice rules", "Tone by situation" and "Worth reconsidering" has at least one evidence line in exactly this form: `Evidence: 36 of 45 replies. Metric: \`greeting.hi_name_comma\`. Confidence: high.`
- The counts and the confidence level equal those in `metrics.json` for that metric.
- At least two quotes per rule (one when n is 1, none when n is 0), each a `>` line ending in a ticket ID in brackets. The quote must appear, character for character, in an agent reply in that ticket. Customer messages do not count.
- A rule made only of list items with their own evidence lines (the "does not use" list) needs no quotes.
- Every row of the We are / We are not table names at least one metric that exists.
- No `[DRAFT`, no personal data, and the words "small sample" when the sample is small.

## Choosing rules

Keep a rule when it would change what a new agent writes. Usually: greeting, sign-off, length, person ("I" or "we"), contractions, emoji, exclamation marks, how a reply ends, whether it names a day, the apology habit, and three to six phrases the team never uses.

Drop a rule when its metric is near half and half with nothing to say about it. Put it under "Open questions" if the owner should choose.

Merge two metrics under one rule when they describe one habit (closing phrase and signature form). Put both evidence lines under the heading.

## Confidence

Set by the script, never by you.

| Level | When |
|---|---|
| high | 20 or more replies in the sample, the habit is in at least 80% of them, and at least 10 replies show it |
| medium | 20 or more replies, at least 60% |
| low | Everything else, and every metric when the sample is under 20 replies |

A per-type metric counts replies of that type only, so it is usually low. Say "in 6 of 8 damaged-item replies", not "always".

## We are / We are not

Four to six rows. Each trait is something a reader can check against a reply: "Short: the answer, the next step, done", not "customer-centric". The right-hand column is the nearest thing the team is not, often what a minority of replies do. No row without a metric.

## Worth reconsidering

The guide describes how the team writes now. Some of it should not be copied. List, with evidence: two or more apologies in one reply, replies over 150 words, stock service phrases, replies that give no day or number of days where one was needed, three or more exclamation marks, and the minority voice when agents differ. State the count and stop. The owner decides what to change.

## Open questions

A choice the counts do not settle, the split, and one recommendation with its reason. Always include a pointer to `inconsistencies.md` when it has conflicts.

## Credits

The We are / We are not table, confidence levels and open questions follow the brand-voice plugin by Tribe AI. Measuring before describing, and the side-by-side test, follow kkarpushin/tone-of-voice. Both MIT. No text was copied.
