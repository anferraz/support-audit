# Rewrite and check

## What a rewrite may change

- The greeting and sign-off, to the forms in the guide.
- Length: cut filler, merge sentences, drop a second apology.
- Person and contractions ("we are unable to" to "I can't", if the guide says the team writes as "I").
- Stock phrases the guide lists as not used.
- Order: answer first, then the next step, then the closing line.
- Punctuation and emoji, to the guide's habit.

## What a rewrite may never change

- Amounts, percentages, quantities.
- Dates, days, times, and every number of days or hours.
- Names, order details, product names.
- Links, email addresses, phone numbers.
- Variables and placeholders: `{{...}}`, `{%...%}`, `[CONFIRM: ...]`, `[FILL: ...]`.
- The decision. A no stays a no. A maybe does not become a yes.
- Policy and promises. Nothing is added: no "today", no "right away", no "whichever you prefer", unless the draft said it.

If shortening would drop a fact, keep the fact and stay longer.

## The two checks

```bash
python3 scripts/check.py rewrite --original draft.txt --rewrite rewritten.txt
python3 scripts/check.py draft --dir support-audit-out --file rewritten.txt
```

`rewrite` compares the amounts, dates, links, emails, variables and numbers in both texts. Anything dropped or added is an error. It also warns when one text has a "no" or "not" and the other has none. It cannot tell whether the meaning of a sentence changed, so read both versions once more for the decision and the promises.

`draft` scores a text against `metrics.json`: greeting, closing phrase, signature form, length, emoji, exclamation marks, apology count, contractions, and phrases the team does not use. Each finding cites its count.

## When the draft is wrong on the facts

If the draft states a return window, delivery time or other fact that differs from the majority answer in `inconsistencies.md` or from the policy on file, do not correct it in the rewrite. Rewrite the wording, keep the number, and say underneath: "This draft says 14 days. Eight of nine past replies and the policy on file say 30. Check before sending."

## Output of a rewrite

1. The rewritten reply, ready to paste.
2. "What changed": three to six short lines (greeting, length from N to M words, phrases removed, order).
3. "Not changed": the facts kept, in one line.
4. Any flag from the paragraph above.

## Output of a check

Each rule the draft breaks, in a sentence, with the count ("Opens with Dear. The team opens with Hi {first name}, in 36 of 45 replies"). No rewrite unless asked.

## Length by channel

The guide's length comes from the export, which is usually email. For chat and SMS, shorter is normal. If the user says the draft is for chat, keep the voice and ignore the length rule, and say that you did.
