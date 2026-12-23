# Redaction report

Masking ran on this machine before any ticket text was shown to the assistant. The assistant reads `tickets.redacted.jsonl` only.

| | Count |
|---|---|
| Tickets | 50 |
| Customer messages kept | 55 |
| Agent replies kept | 50 |
| Internal notes dropped | 5 |
| Messages withheld whole (a pattern was still visible after masking) | 0 |

## What was masked

| Type | Placeholder | Total | In customer messages | In agent replies | In subjects, tags, fields |
|---|---|---|---|---|---|
| Email addresses | `[EMAIL]` | 11 | 11 | 0 | 0 |
| Links and web addresses | `[URL]` | 9 | 0 | 9 | 0 |
| Phone numbers | `[PHONE]` | 7 | 7 | 0 | 0 |
| Card last-four fragments | `[CARD_LAST4]` | 4 | 4 | 0 | 0 |
| Order and reference numbers | `[ORDER_NO]` | 39 | 36 | 3 | 0 |
| Tracking numbers | `[TRACKING_NO]` | 4 | 4 | 0 | 0 |
| Street addresses | `[ADDRESS]` | 18 | 18 | 0 | 0 |
| Names (from name fields, greetings, signatures) | `[NAME]` | 118 | 68 | 50 | 0 |
| Capitalised words masked as unsure | `[UNSURE]` | 1 | 0 | 0 | 1 |

Names known to the script: 100 customer name parts, 3 agent first names, 3 agent surnames. The names themselves are not written to this report.
Agent first names are kept, because the sign-off is part of the voice. Use `--mask-agents` to mask them.
Ticket IDs were replaced with `T-0001` style IDs. Customer name and email columns were dropped.

## Your spot check

1 capitalised words (1 distinct) were masked as `[UNSURE]` because the script could not tell a name from a product or place. The list is in `.local/unsure-words.txt`. Open it yourself. If it holds product or brand names you want kept, run again with `--keep "Name One,Name Two"`. Do not paste that file into a chat.
Then open `tickets.redacted.jsonl`, read ten messages and look for anything that identifies a person. If you find something, stop and report the pattern as an issue (with an invented example, not the real text).

## What this does not catch

- A name written in lower case in the middle of a sentence when it is in no name field, greeting or signature.
- A person described without a name ("the tall man who delivers on Fridays"), health details, or anything else that identifies by context.
- City and country names in the built-in list of ordinary words, and anything you pass to `--keep`.
- Text inside attachments and images. They are not read.

Masked text is pseudonymised, not anonymous. It is still personal data under GDPR (Art. 4(5), Recital 26).
