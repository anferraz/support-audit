# Redaction

`redact.py` runs on the user's machine, in memory, before anything is written. `prepare.py` calls it. The assistant reads the result, never the export.

## What is masked

| Placeholder | What | How it is found |
|---|---|---|
| `[EMAIL]` | Email addresses, also written "name (at) domain (dot) com", and an address with its ending cut off. Found before kept terms are protected, so a brand name inside an address does not shield it | Pattern |
| `[URL]` | Every link and bare web address, unless its domain is passed with `--keep-domain` and it carries no query string | Pattern |
| `[PHONE]` | 7 to 15 digits with separators, or 9 or more in a row | Pattern |
| `[CARD]` | 13 to 19 digits, with or without spaces and dashes | Pattern |
| `[CARD_LAST4]` | Four digits after "ending in", "last four", or a run of `*` or `x` | Pattern |
| `[ORDER_NO]` | A code after order, invoice, reference, ticket, account and similar words, and anything after `#` | Pattern |
| `[TRACKING_NO]` | A code after "tracking", and UPS-style `1Z` numbers | Pattern |
| `[ADDRESS]` | A number followed by a street word, PO boxes, apartment and unit numbers, "City, ST 12345" | Pattern |
| `[POSTCODE]` | UK postcodes, and a code after "zip" or "postcode" | Pattern |
| `[DOB]` | A date after "born", "DOB", "date of birth" | Pattern |
| `[IP]`, `[IBAN]`, `[ID_NUMBER]` | IP addresses, IBANs, numbers shaped like a US SSN | Pattern |
| `[NAME]` | Customer names | The export's name and email columns, the name after "Hi" in an agent reply, the lines under a customer's sign-off, "my name is ...". A first name that is also an ordinary word, when it follows "Hi" in an agent reply. A known name typed straight onto the end of another word. A capitalised word in front of an unknown capitalised word, even if it was typed in lower case once or twice elsewhere. A middle initial next to a masked name |
| `[AGENT]` | Agent surnames. Agent first names too with `--mask-agents` | The export's assignee and sender fields, the agent's own sign-off |
| `[NUMBER]`, `[REF]` | Any other run of 5 or more digits, any 4-digit number that is not a year or an amount, any code mixing letters with 4 or more digits, a code after "payment ID", "case number", "member id" and similar, and a run of 10 or more capitals and digits with digits in more than one place | Catch-all |
| `[UNSURE]` | A capitalised word that is not in the built-in list of ordinary words, was never seen in lower case in the export, and is not in `--keep`. The same for a word with a capital inside it and a word of four or more capitals. Words inside an email address, a link or a handle do not count as "seen in lower case" | Catch-all |

Also: ticket IDs become `T-0001`, `T-0002`. The customer name and email columns are dropped. Internal notes are dropped. Agent first names are kept by default, because the sign-off is part of the voice.

Kept on purpose: amounts with a currency, percentages, dates, times, "3-5 business days", years, sizes and quantities. The voice guide and the inconsistency report need them.

## Fail closed

- **Unsure means masked.** A product name the script has not been told about is masked as `[UNSURE]`. The cost is a less readable file, and the fix is `--keep "Name One,Name Two"`.
- **A second pass checks the result.** After masking, every message is scanned again for an email, a link, a run of digits or a known name. If anything is found the whole message is replaced with `[MESSAGE WITHHELD]` and counted in the report. It is not quoted and not measured.
- **No text, no output.** An empty file, an unknown format or a file with no identifiable agent reply writes nothing.
- **An ordinary word that is also someone's first name** (a modal verb, a month, a virtue) is masked wherever it is capitalised, including at the start of a sentence. Some sentences will read "[NAME] you let me know".

## The user's spot check

The report cannot show what was masked without defeating the point, so two things are left for the person running it:

1. `.local/unsure-words.txt` lists the words masked as `[UNSURE]` with counts. The user opens it. The assistant does not. Product and brand names found there go into `--keep`.
2. Ten redacted messages, read by a person, looking for anything that identifies someone.

## What it misses

Say this plainly when asked, and in the output when `[UNSURE]` or withheld counts are high.

- A name in lower case mid-sentence that is in no name field, greeting or signature ("tell dana i said thanks").
- A person identified by description, job, health detail or circumstance, with no name.
- A surname that is also an ordinary lower-case word in the same export.
- Place names that are in the list of ordinary words, and whatever is passed to `--keep`.
- Text in attachments, images and screenshots. They are not read.
- Languages other than English get the patterns (emails, numbers, links) and the name fields, but the list of ordinary words is English, so more words are masked as `[UNSURE]`.

There is no named-entity model in this version. Names are found by structure and position only.

## What to tell the user about privacy

- Masked text is pseudonymised, not anonymous. Under GDPR it is still personal data (Art. 4(5), Recital 26), because the export it came from still exists. Source S26, not re-read for this version.
- The redacted file is sent to the model provider when the assistant reads it. What the provider does with it depends on the plan and its settings. Point to the provider's own pages (S27, S28) and do not make promises on its behalf.
- The output folder gets a `.gitignore` that ignores everything in it. Do not commit ticket data, redacted or not.
- If the user wants no ticket text to leave the machine at all, this skill is the wrong tool. The scripts still run offline by themselves and produce the metrics and the inconsistency report with no model.
