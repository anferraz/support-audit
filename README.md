# support-voice

A Claude skill. Give it an export of your support tickets and see what it uncovers: a ticket audit PDF of about seven slides, built from the tickets themselves. Every number is counted from the tickets by a script, and every quote is exact, with its ticket ID.

**Read this first.** Ticket exports are full of customers' personal data. A local script masks it before the model reads anything, and anything the script is unsure about is masked too. That masking is pattern matching, not a guarantee: read the redaction report and do the spot check it asks for. Masked text is still personal data under GDPR, and it is sent to your model provider when the skill reads it. Nothing is ever sent to your helpdesk.

> **Want this running on your tickets every day?** This skill is free and stays free. [Frontline](https://frontlinesupport.ai) is the product we build on the same ideas: an AI agent that answers your customers in your team's voice, handles refunds and disputes, and hands the rest to your team. [Book a 20-minute call](https://cal.com/ferraz/introcall) and we'll run it on your own tickets.

## What you get

```
/support-voice export.json
```

One file, `ticket-audit.pdf`, landscape, made to be read in five minutes and forwarded.

| Page | What it shows |
|---|---|
| 1 | Cover: "What 200 support tickets uncovered at {your brand}" |
| 2 | Executive summary: up to four headline numbers and up to five findings, each with the page it comes from |
| 3 | What customers write in about, largest first, and the facts behind the biggest ticket type |
| 4 | How many replies are a paragraph the team had already written, which ones are used most, and where one was sent to a different question |
| 5 | How the team arrives at a refund, return or replacement decision: the steps in order, the number of tickets at each step, and the team's exact words |
| 6 | Where the same request ends differently, by what the team did, with the reason given each time |
| 7 | The decisions only the owner can settle, each with the count that raised it |

What it tends to find:

- **The same request, different answers.** Eight replies say the refund window is 30 days and two say 14. Ten customers asked to cancel: six were refused, three were refunded.
- **One paragraph doing most of the work.** In the store example, 60 of 69 replies are a paragraph the team had already written, and one paragraph went out with 20% to five customers and 40% to another.
- **How a decision is actually reached.** A return request is met with an offer to keep the item, then a request for a photo, then a larger offer, then the return address. The audit shows how many tickets reached each step.
- **Customers writing twice.** How many tickets are a second message about the same order, and what they were told the first time.

The page count follows the data. A section with too little behind it is dropped or merged, so a small export gives five pages, not seven thin ones. Every list is sorted largest first, with "Other" last. Under 20 tickets there is no audit.

It works for ecommerce stores and for course, coaching and community businesses. Both are in [`examples/`](examples/), with the HTML and PDF the skill wrote.

**What it is not.** It is not a set of rules for your team and it does not tell you how a reply should read. It reports what the tickets show and leaves the decisions to you.

## How it works

1. **Mask, locally, first.** `prepare.py` reads the export in memory and masks emails, links, phone numbers, card numbers, order and tracking numbers, addresses, postcodes and names. A capitalised word it does not recognise is masked. A message that still shows a pattern after masking is withheld whole. Raw text is never written to disk, and the skill's instructions forbid the model from opening the export.
2. **Count.** `audit.py draft` counts the ticket mix, the period, and every reply whose wording matches a reply in another ticket (at least 80% the same after names, dates and numbers are removed). It also lists candidates to read: customers who say they are writing again, times and percentages the team states.
3. **Read every ticket.** The model reads the masked tickets and records what it finds in `audit.coding.json`: the type of each ticket, named lists of ticket IDs, the steps of a decision, the outcomes of a request, and the sentences on each page. It never writes a count. A count is the length of a list of ticket IDs.
4. **Build.** `audit.py build` turns the lists into counts and shares, sorts every list, and refuses the file if a number in a sentence is not one of those counts, if a quote is not word for word in the ticket it names, or if a section has too little behind it.
5. **Render.** `render.py` writes `ticket-audit.html` and prints it to PDF with Chrome, Chromium, Edge or Brave if one is installed (macOS, Linux and Windows). With no browser you get the HTML, which prints to PDF from any browser.
6. **Check.** `check.py audit` rebuilds everything from the tickets and compares. It fails a changed number, a changed quote, an unsorted list, personal data, a missing source line, and a page that was edited by hand.

## Install

**Claude Code, as a plugin**

```
/plugin marketplace add anferraz/support-voice
/plugin install support-voice@support-voice
```

Then run `/support-voice:support-voice`, or say "audit my support tickets" and give it the file path.

**Claude Code, manual copy**

```bash
git clone https://github.com/anferraz/support-voice.git
cp -R support-voice/skills/support-voice ~/.claude/skills/
```

Then run `/support-voice`.

**claude.ai**

```bash
bash scripts/build-zip.sh        # writes dist/support-voice.zip
```

Upload the zip under Settings, Capabilities, Skills. Code execution must be on: without it the masking step cannot run, and the skill stops. Upload the export as a file. Do not paste tickets into the chat, because pasted text reaches the model before any script can mask it. The sandbox may have no browser, in which case you get `ticket-audit.html` and print it to PDF yourself.

**Claude API**

Upload the same zip as a custom skill and attach it to a request that has the code execution tool. The current steps are in Anthropic's guide: [Using Agent Skills with the API](https://platform.claude.com/docs/en/build-with-claude/skills-guide).

**Requirements:** Python 3.8 or later, nothing to `pip install`. A Chromium-based browser for the PDF. No helpdesk API key. The scripts make no network calls.

## Modes

| Mode | What it does |
|---|---|
| `audit <file>` (the default, also `learn`) | The ticket audit PDF |
| `voice` | Optional. A voice guide where every rule has a count and quoted replies, a list of facts agents answer differently, decision rules and a 200-word voice card |
| `macros <platform>` | Optional. Saved replies for `gorgias`, `zendesk`, `helpscout`, `intercom` or `plain`, in each helpdesk's documented variable syntax |
| `rewrite <draft>` | The draft in your team's voice, with a list of what changed and a check that no fact did. Needs `voice` first |
| `check <draft>` | The voice rules a draft breaks, with counts. Needs `voice` first |

The scripts also run by themselves, with no model. That gives you the masked file, the ticket mix and the reused paragraphs:

```bash
S=skills/support-voice/scripts
python3 $S/prepare.py export.json --business "Your Store" --keep "Product One,Product Two" --out support-voice-out
python3 $S/audit.py build --dir support-voice-out      # after audit.coding.json is filled in
python3 $S/render.py --dir support-voice-out
python3 $S/check.py audit --dir support-voice-out
```

## Input formats

Last checked 2026-12-11. Every source, with what was and was not confirmed: [`sources.md`](skills/support-voice/references/sources.md). How to get each export: [`export-formats.md`](skills/support-voice/references/export-formats.md).

| Input | Has reply text | Status |
|---|---|---|
| Gorgias REST API JSON (messages, or tickets with messages) | Yes | Confirmed at the API reference |
| Gorgias ticket export CSV | No. Gives a ticket mix, and joins to the JSON for tags and contact reasons | Confirmed against real export headers, including custom-field columns that differ by account |
| Gorgias "Export with message content" CSV | Yes | Exists and has a "Message text" column. Row layout UNVERIFIED, so it goes through the column mapping |
| Zendesk JSON export, Ticket Comments API JSON | Yes | API fields confirmed. Comment fields inside the export file UNVERIFIED |
| Help Scout Mailbox API JSON, v2 or v3 | Yes | Confirmed |
| Intercom conversation JSON from the REST API | Yes | Confirmed, except the full list of author types |
| Intercom Inbox text export | Yes | Layout UNVERIFIED. Read as a transcript, on a best-effort basis |
| MBOX (Gmail through Google Takeout, or any mail client) | Yes | Standard MBOX. That Takeout writes MBOX is UNVERIFIED on Google's own pages |
| Any CSV, with a column mapping | Yes | This tool's own format |
| A text file of replies or transcripts | Yes | This tool's own format |

Most "export tickets" buttons give one row per ticket and no message text. If that is what you have, the skill says so and tells you the shortest route to the text.

## Macro output (optional `macros` mode)

| Platform | Variables | Import file | Not confirmed |
|---|---|---|---|
| Gorgias | `{{ticket.customer.firstname}}`, `{{current_user.firstname}}` and the others printed on its variables page | Bodies for `POST /api/macros` | Order number, tracking number and tracking link variables. A missing first name renders as a blank |
| Zendesk | `{{ticket.requester.first_name}}`, `{{current_user.first_name}}` and others | Bodies for `POST /api/v2/macros`, created inactive | Fallback syntax in macros |
| Help Scout | `{%customer.firstName,fallback=there%}`, `{%user.firstName%}` and others | Bodies for the saved-replies endpoint | Whether the text field is parsed as HTML |
| Intercom | `{{first_name\|fallback:"there"}}` only | None. Copy and paste | Every other attribute. The stable API cannot create macros |
| Plain text | `[first name]` | None | |

The skill writes the files. It never calls a helpdesk API, and you import them yourself after reading them.

## Limits

- **Masking is pattern matching.** It finds what has a shape (emails, numbers, addresses) and names it can learn from the export's name fields, greetings and signatures. It misses a name written in lower case in the middle of a sentence, a person identified by description, and anything in an attachment or image. There is no named-entity model. [`redaction.md`](skills/support-voice/references/redaction.md) lists what is missed.
- **Fail closed costs readability.** Unknown capitalised words are masked, so product names disappear until you pass them with `--keep`. Multi-word product and plan names that agents write in 2 or more tickets are kept automatically and listed in `redaction-report.md`. A sentence with a masked word in it cannot be quoted in the audit.
- **The "never open the export" rule is an instruction to the model.** The scripts cannot enforce it. On claude.ai, an uploaded file sits in the same sandbox the model works in.
- **The scripts prove a number is a real count. They cannot prove it is the right count for the sentence.** Every number on a page must equal the size of some list of ticket IDs, and every list is kept in `audit.json` so you can open the tickets behind it. Which tickets belong on a list ("refused", "asked for a photo first") is the model's reading.
- **Ticket types are read, not detected.** The script's first guess comes from keywords and is often wrong. The model corrects it ticket by ticket. A ticket about two things is counted under what the customer asked for first.
- **Reused paragraphs are found by wording.** Two replies count as the same paragraph at 80% matching text. A reply rewritten in other words each time is not found.
- **It reports, it does not advise.** The audit does not say which answer is right, what a reply should say, or what anything costs. It has no order, payment or delivery data, only the ticket text.
- **Small exports say less.** Under 20 tickets there is no audit. Under 40 the cover says the sample is small. Sections without enough tickets behind them are left out.
- **Several export layouts are unconfirmed**: the Gorgias message-content CSV, the fields inside a Zendesk JSON export, the Intercom text export, and Takeout's MBOX. The parsers follow the API references. A real file may need the CSV mapping instead.
- **English only.** Other languages get the number and email patterns but more masking.
- **Tested on real exports, not many.** The evals run on invented tickets. The audit was also run on real exports from one store and one course business, 200 tickets each. Those runs are not committed here.
- **The optional modes have their own limits**, listed in [`voice-mode.md`](skills/support-voice/references/voice-mode.md).
- **Not legal advice**, including on GDPR.

## Privacy

- The scripts run on your machine and make no network calls.
- The model reads the redacted file only. That file is still sent to your model provider. What happens to it depends on your plan and settings: see Anthropic's pages for [commercial](https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training) and [consumer](https://privacy.claude.com/en/articles/10023580-is-my-data-used-for-model-training) products.
- Masked text is pseudonymised, not anonymous, because the original export still exists. Under GDPR it is still personal data.
- The output folder gets a `.gitignore` that ignores everything in it. `.local/` inside it maps the masked ticket IDs back to yours and lists the words masked as unsure. It is for you. The skill is told never to read it.
- If no ticket text may leave your machine, run the scripts without the model. You still get the ticket mix and the reused paragraphs in `audit.draft.json`.

## When you outgrow this

The audit shows where your team gives different answers to the same request. Once you have settled those, the same tickets are what an AI support agent learns from: it resolves the routine tickets the way your team already does and hands the rest to your team. That is what [Frontline](https://frontlinesupport.ai) does. [Book a 20-minute call](https://cal.com/ferraz/introcall) and we will run it on your own tickets.

## Repo layout

```
.claude-plugin/                 plugin and marketplace manifests
skills/support-voice/           the skill: SKILL.md, references/, scripts/, templates/
examples/                       two worked audits (all invented): a store and a course business
evals/                          fixtures, planted personal data, tampered audits, a test runner
scripts/make_audit_examples.py  generates the example tickets and readings
scripts/make_examples.py        generates the fixtures for the optional modes
scripts/make_rules.py           generates references/rules.json
scripts/build-zip.sh            builds dist/support-voice.zip
```

Run the tests with `python3 evals/run_evals.py`.

## Credits

The We are / We are not table, confidence levels on each rule and the open-questions section follow the brand-voice plugin by Tribe AI in [anthropics/knowledge-work-plugins](https://github.com/anthropics/knowledge-work-plugins) (MIT). Measuring a corpus before describing it, and testing the guide against held-out text, follow [kkarpushin/tone-of-voice](https://github.com/kkarpushin/tone-of-voice) (MIT). No code or prompt text was taken from either. Variable syntax and API shapes are facts from each vendor's public documentation, linked in `sources.md`. SKILL.md conventions follow [anthropics/skills](https://github.com/anthropics/skills).

## License

MIT. See [LICENSE](LICENSE).

Built by the team behind [Frontline](https://frontlinesupport.ai), AI customer operations for ecommerce and creator businesses. Questions or a demo: [book a call](https://cal.com/ferraz/introcall).
