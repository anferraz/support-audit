# audit.coding.json

The file you fill in after reading the tickets. `audit.py build` joins it with the script's counts and writes `audit.json`, which `render.py` turns into the PDF. `prepare.py` writes a starter copy with the script's type guesses. Two full worked copies are in the repo under `examples/`: a store and a course business. The snippets below come from the store.

## Three rules for everything you write

1. **A number is never typed from memory.** Every number in your text must be a count the build can reproduce: the ticket total, the reply total, a ticket type's count or share, a figure from `reused`, the length of a list you gave, or a number inside an exact quote somewhere in the file. Anything else fails with `audit.number`. To use a new number, add it under `counts`, build, and read it from the error-free output (`audit.json` > `counts`).
2. **A quote is exact.** Curly quotes `“ ”` mark words copied from a ticket, followed by the ticket in square brackets: `“your site said delivery takes 3-5 days” [T-0015]`. The build finds the words in that ticket, ignoring line breaks only. Start with `...` when the quote begins mid-sentence. A quote has at least 3 words, at most 230 characters, no masked word (`[NAME]`), no emoji. A second quote with no bracket after it belongs to the ticket named just before. Words in straight quotes ("one final offer") must also be in some ticket.
3. **Plain text only.** `**bold**` and `[T-0001]` or `[T-0001, T-0002]` are the only marks. A line break inside a table cell is `\n`. No em dash, no middle dot, no emoji, no en dash outside a quote.

## Top level

```json
{
  "brand": "the business name, as given to prepare.py",
  "business": "ecom",
  "types": {"labels": {}, "of": {}},
  "counts": [],
  "evidence": [],
  "cover": {},
  "summary": {},
  "mix": {},
  "reused": {},
  "paths": {},
  "outcomes": {},
  "next": {}
}
```

`business` is `ecom`, or `course` for courses, coaching, memberships and communities. It changes one sentence on the last page.

## types

```json
"types": {
  "labels": {"wismo": "Where is my order", "lesson_question": "Question about a lesson"},
  "of": {"T-0001": "wismo", "T-0002": "lesson_question"}
}
```

Every ticket in `tickets.redacted.jsonl` needs an entry in `of`. The type is the customer's first request. The script's ids and labels are available without listing them (`wismo`, `return_refund`, `cancel_order`, `damaged_or_wrong`, `access_login`, `billing`, `cancel_subscription`, `order_change`, `call_booking`, `setup_help`, `presale_question`, `product_question`, `discount_code`, `other`). Add your own id with a label of at most 40 characters when the business needs it, or to rename one. More than 8 types: the smallest are merged into "Other" on the chart.

## counts

Named lists of ticket IDs. Each becomes a number you may write. Later entries may use earlier ones.

```json
"counts": [
  {"name": "writing_again", "tickets": ["T-0018", "T-0022"]},
  {"name": "mentions_gift", "pattern": "christmas|gift", "role": "customer"},
  {"name": "offer_20", "pattern": "20% partial refund", "role": "agent"},
  {"name": "first_reply_in_transit", "pattern": "in transit", "role": "agent", "first_reply": true, "in": "writing_again"},
  {"name": "no_refund_word", "pattern": "refund", "role": "agent", "absent": true, "in": "type:damaged_or_wrong"},
  {"name": "again_delivery", "all_of": ["writing_again", "type:wismo"]},
  {"name": "any_offer", "any_of": ["offer_20", "offer_40"]},
  {"name": "no_offer", "from": "type:return_refund", "minus": ["any_offer"]}
]
```

| Form | Meaning |
|---|---|
| `tickets` | The list you read. Use this for anything that takes judgement |
| `pattern` + `role` | Tickets where the regular expression matches a `customer`, `agent` or `any` message, case ignored. `first_reply` reads only the team's first reply. `absent` gives the tickets where it does not match |
| `all_of`, `any_of` | Tickets in all, or in any, of the named lists |
| `from` + `minus` | One list without the others |
| `in` | Limits any form to the tickets of another list |

Built-in lists: `all`, `type:<id>`, `reused:first` (tickets whose first reply is a reused paragraph), `reused:any`, `reused:P01` and so on.

Prefer a pattern when words decide it and a ticket list when reading decides it. Check a pattern's count against your reading: if it surprises you, the pattern is wrong.

## evidence

Exact quotes you do not show, kept so that a number they contain may appear in your text.

```json
"evidence": ["“Delivery takes 7-10 working days.” [T-0056]"]
```

## summary

```json
"summary": {
  "title": "One or two sentences. The finding that matters most to the owner.",
  "kpis": [{"value": "26 of 60", "label": "tickets ask where an order is"}],
  "findings": [
    {"section": "mix", "head": "Nearly half the queue is one question.", "body": "26 of 60 tickets ask where an order is.", "detail": "One more line of support."}
  ]
}
```

2 to 4 `kpis` (value up to 14 characters). 3 to 5 `findings`, in page order: `mix`, `reused`, `paths`, `outcomes`, `next`. A finding may only point at a section that is in the audit. The last finding is usually the next step and points at `next`. The page number is added for you.

## mix

The ticket chart is drawn from `types`. You add the title and what lies behind the biggest type.

```json
"mix": {
  "title": "...",
  "note": "One line under the chart. Optional.",
  "facts_heading": "Where the delivery tickets start",
  "facts": [
    {"set": "again_delivery", "head": "customers were writing for the second time", "body": "One or two sentences.", "quote": "“This is my second email about order” [T-0022]"}
  ],
  "takeaway": "**First sentence in bold.** Then one more."
}
```

Up to 4 facts. Each has `set` (a name from `counts`) or `tickets`. The big number is the size of that list, and `head` continues the sentence after it. Facts are drawn largest first.

## reused

Shown only when at least 10 replies and 10% of replies reuse a paragraph. Leave `title` empty to leave the page out.

```json
"reused": {
  "title": "...",
  "labels": {"P01": "“Your order is already on its way.” [T-0001]", "P03": "“Would you be open to keeping the lamp” [T-0027] for 20% or 40% back"},
  "sub": "Optional line under the heading.",
  "note": "Optional. The line about paragraphs not shown is added for you.",
  "mismatch": [
    {"customer": "“Please take me off your mailing list.” [T-0058]", "team": "“Thank you so much for your order.” [T-0058]"}
  ],
  "takeaway": "..."
}
```

`labels` name the paragraphs on the chart (the 8 most used) by a line from each, quoted from a ticket that got that paragraph. A paragraph with no label gets a line the script picks. `mismatch` holds up to 3 cases where a reused paragraph went to a request it does not answer: the customer's exact words, then what was sent. When a paragraph's `varying` in the draft shows a number that changes (20% in five tickets, 40% in one), say so in `note`.

## paths

How the team arrives at a decision, for the one or two request types with the most tickets where money or goods are decided.

```json
"paths": {
  "title": "...",
  "paths": [
    {"heading": "A customer wants to return the lamp", "set": "type:return_refund",
     "steps": [
       {"label": "Offer 20% to keep it", "set": "return_20", "text": "“Would you be open to keeping the lamp and accepting a 20% partial refund” [T-0027]"},
       {"label": "Refund: not mentioned", "set": "refund_asked", "count_label": "4 asked, 0 offered", "text": "“Can I get a refund?” [T-0049]"}
     ],
     "note": "Optional. Where the order of steps changes, or how customers answered."}
  ],
  "takeaway": "**How the team arrives at the decision:** the two or three things that decide it."
}
```

A path needs at least 5 tickets and 3 to 5 steps, in the order the team takes them. A step's tickets are among the path's tickets, and its number is how many tickets show that step. `count_label` replaces "N tickets" when the step is a contrast (asked and offered). Each step shows one or two exact quotes. At most 2 paths.

## outcomes

Where the same request ended differently.

```json
"outcomes": {
  "title": "...",
  "groups": [
    {"heading": "10 requests to cancel, by what the team did",
     "outcomes": {"Refused": "cancel_refused", "Cancelled and refunded": ["T-0045", "T-0046", "T-0047"]},
     "reasons": {"heading": "Reason given in the 6 refusals", "rows": [
       {"label": "Already shipped", "set": "cancel_shipped", "text": "“because it has already left our warehouse” [T-0039]"}]},
     "note": "Optional."}
  ],
  "narrow_heading": "A narrower request with more than one answer",
  "narrow": [
    {"request": "A late order", "sub": "2 tickets", "text": "“I have asked our billing team to refund 10% of the order.” [T-0025]\n“I can offer a 15% discount code for your next order” [T-0026]"}
  ],
  "takeaway": "..."
}
```

A group needs at least 5 tickets and 2 to 6 outcomes. Each ticket has one outcome. Outcome labels are yours, up to 40 characters. `reasons` (optional, up to 5 rows) breaks one outcome down by the reason the team gave. `narrow` (up to 3 rows) is for requests too few to chart: each row shows at least two exact quotes that answer the same request differently. At most 2 groups. The section needs one group, or two narrow rows.

When there is exactly one path, one group and no narrow rows, they share a page.

## next

```json
"next": {
  "title": "...",
  "decisions": [{"question": "Until when can an order be cancelled?", "shows": "Replies give two cut-offs. 6 of 10 requests refused, 3 refunded."}],
  "boxes": [{"heading": "Ready to hand over", "text": "51 of 60 tickets were first answered with a paragraph the team had already written."}]
}
```

3 to 5 decisions. Each `question` ends with a question mark and does not suggest the answer. `shows` is what the tickets show today, in counts. Up to 2 boxes: what could be handed over now, and what the audit did not cover. The Frontline box and the booking link are added for you.

## Limits

Characters, not counting ticket references. The build refuses longer text, and the renderer shrinks a page that still runs long.

| Field | Limit | Field | Limit |
|---|---|---|---|
| any `title` | 185 | `cover.subtitle` | 260 |
| `kpis.value` | 14 | `kpis.label` | 90 |
| `findings.head` | 70 | `findings.body` | 280 |
| `findings.detail` | 230 | fact `head` | 80 |
| fact `body` | 240 | fact `quote` | 150 |
| step `label` | 52 | step `text` | 210 |
| step `count_label` | 30 | any `note` | 380 |
| any `takeaway` | 280 | decision `question` | 110 |
| decision `shows` | 200 | narrow `text` | 470 |
| mismatch `customer` | 190 | mismatch `team` | 330 |
| reason `label` | 44 | reason `text` | 170 |
| outcome label | 40 | box `text` | 280 |
| reused label | 100 | type label | 40 |
| narrow `request` | 50 | narrow `sub` | 50 |
| any exhibit `heading` | 90 | any `sub` line | 110 |
| box `heading` | 40 | | |

## What fails the build

| Rule | Meaning |
|---|---|
| `audit.type_missing`, `audit.type_unknown` | A ticket with no type, or a type with no label |
| `audit.unknown_ticket`, `audit.unknown_set` | A ticket ID or list name that does not exist |
| `audit.quote_not_found`, `audit.quote_no_ticket`, `audit.quote_short`, `audit.quote_long` | A quote that is not exact, has no ticket, or is too short or long |
| `audit.number` | A number that is not a count and not in a quote |
| `audit.too_long`, `audit.too_many` | More than the page holds |
| `audit.thin_path`, `audit.thin_group`, `audit.thin_section`, `audit.empty` | Too few tickets behind a path, a group, a section or a row. Drop it |
| `audit.finding_section`, `audit.findings_order` | A finding that points at a missing section, or findings out of page order |
| `audit.bank_dispute`, `audit.review_handling` | A subject the audit does not report on, in your text or in a quote |
| `audit.banned_word`, `audit.money` | Advice on how replies read, a verdict on the team, filler, or an amount of your own |
| `audit.em_dash`, `audit.middle_dot`, `audit.emoji`, `audit.en_dash`, `audit.masked_word` | Characters the page does not use |
