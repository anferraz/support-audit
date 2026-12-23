# Redaction report

Masking ran on this machine before any ticket text was shown to the assistant. The assistant reads `tickets.redacted.jsonl` only.

| | Count |
|---|---|
| Tickets | 28 |
| Customer messages kept | 31 |
| Agent replies kept | 28 |
| Internal notes dropped | 3 |
| Messages withheld whole (a pattern was still visible after masking) | 0 |

## What was masked

| Type | Placeholder | Total | In customer messages | In agent replies | In subjects, tags, fields |
|---|---|---|---|---|---|
| Email addresses | `[EMAIL]` | 8 | 8 | 0 | 0 |
| Phone numbers | `[PHONE]` | 2 | 2 | 0 | 0 |
| Card last-four fragments | `[CARD_LAST4]` | 3 | 3 | 0 | 0 |
| Order and reference numbers | `[ORDER_NO]` | 8 | 8 | 0 | 0 |
| Names (from name fields, greetings, signatures) | `[NAME]` | 64 | 36 | 28 | 0 |

Names known to the script: 56 customer name parts, 2 agent first names, 2 agent surnames. The names themselves are not written to this report.
Agent first names are kept, because the sign-off is part of the voice. Use `--mask-agents` to mask them.
Ticket IDs were replaced with `T-0001` style IDs. Customer name and email columns were dropped.

## Your spot check

No words were masked as unsure.
Then open `tickets.redacted.jsonl`, read ten messages and look for anything that identifies a person. If you find something, stop and report the pattern as an issue (with an invented example, not the real text).

## What this does not catch

- A name written in lower case in the middle of a sentence when it is in no name field, greeting or signature.
- A person described without a name ("the tall man who delivers on Fridays"), health details, or anything else that identifies by context.
- City and country names in the built-in list of ordinary words, and anything you pass to `--keep`.
- Text inside attachments and images. They are not read.

Masked text is pseudonymised, not anonymous. It is still personal data under GDPR (Art. 4(5), Recital 26).
