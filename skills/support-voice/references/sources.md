# Sources

Every format, variable and JSON shape in these files comes from one of the pages below. Each was read on the date shown. "UNVERIFIED" means the page could not be read, or the fact was not found on it, and the skill treats that item as unknown.

The sources behind the best practices (B1 to B9) and the risk-rule business reason (B10, B11) are in `best-practices.md`, with their URLs and read dates.

Helpdesk APIs and help centres change. If a date here is more than three months old, re-read the page before relying on a variable or a field name.

## Gorgias

| # | Source | Used for | Checked | Status |
|---|---|---|---|---|
| S1 | [API reference: List messages](https://developers.gorgias.com/reference/list-messages) | Message fields (`ticket_id`, `from_agent`, `public`, `body_text`, `body_html`, `stripped_text`, `sender`), list envelope, cursor, limit 100 | 2026-12-11 | Read |
| S2 | [API reference: Retrieve a ticket](https://developers.gorgias.com/reference/get-ticket) | A ticket embeds a `messages` array. `customer`, `assignee_user`, `tags`, `subject`, `channel` | 2026-12-11 | Read. The schema was cut off when fetched, so fields beyond the example are UNVERIFIED |
| S3 | [Help: Export tickets](https://docs.gorgias.com/en-US/export-tickets-404844) | Which export has message text, its limits (30 days, 100,000 tickets, public messages only), the `Message text` column | 2026-12-11 | Read |
| S4 | [Help: Macro variables 101](https://helpcenter.gorgias.com/en-US/macro-variables-101-81845) | Variable strings, blank space when data is missing | 2026-12-11 | Read |
| S5 | [API reference: Create a macro](https://developers.gorgias.com/reference/create-macro) | Request body: `name`, `language`, `actions[]` with `name`, `title`, `type`, `arguments` | 2026-12-11 | Read |

The ticket export CSV layout (column names, and custom-field columns named `Ticket Field: ...` and `Customer Field: ...` that differ by account) was confirmed from the header rows of four real exports. No row of those files is in this repository.

UNVERIFIED: the layout of the "Export with message content" CSV (one row per ticket or per message, how senders are marked). Variables for the customer-facing order number, tracking number, tracking link and fulfillment status. Any fallback syntax. An example `title` for the `setResponseText` action. API rate limits.

## Zendesk

| # | Source | Used for | Checked | Status |
|---|---|---|---|---|
| S6 | [Help: Exporting ticket, user, or organization data](https://support.zendesk.com/hc/en-us/articles/4408886165402) | JSON export is one ticket per line with comments, CSV has none, plan and enablement limits | 2026-12-11 | Read |
| S7 | [API reference: Ticket Comments](https://developer.zendesk.com/api-reference/ticketing/tickets/ticket_comments/) | Comment fields: `author_id`, `body`, `html_body`, `plain_body`, `public`, `created_at`, `metadata.via.channel`. `include=users` | 2026-12-11 | Read |
| S8 | [API reference: Users](https://developer.zendesk.com/api-reference/ticketing/users/users/) | `role` is `end-user`, `agent` or `admin` | 2026-12-11 | Read |
| S9 | [Help: Zendesk Support placeholders reference](https://support.zendesk.com/hc/en-us/articles/4408886858138) | Placeholder strings, case sensitivity | 2026-12-11 | Read. First-name placeholders for assignee and current user come from the page's general user-property table, not a row of their own |
| S10 | [Help: Using Liquid markup](https://support.zendesk.com/hc/en-us/articles/4408883291290) | Liquid control statements work in a macro's comment action | 2026-12-11 | Read |
| S11 | [API reference: Macros](https://developer.zendesk.com/api-reference/ticketing/business-rules/macros/) | `POST /api/v2/macros`, `title` and `actions` required, `active`, `description` | 2026-12-11 | Read |
| S12 | [Actions reference](https://developer.zendesk.com/documentation/ticketing/reference-guides/actions-reference/) | `comment_value`, `comment_value_html`, `comment_mode_is_public` | 2026-12-11 | Read |

UNVERIFIED: the fields of a comment inside the JSON export file (the parser assumes the API shape in S7). That an author whose ID equals `requester_id` is the customer (an inference). The `| default:` filter in macros. The value format of `comment_value_html`.

## Help Scout

| # | Source | Used for | Checked | Status |
|---|---|---|---|---|
| S13 | [Mailbox API: List conversations (v2)](https://developer.helpscout.com/mailbox-api/endpoints/conversations/list/) | Deprecation, removal on 2027-03-01, `_embedded.conversations[]`, `embed=threads`, truncated chat threads | 2026-12-11 | Read |
| S14 | [Mailbox API: List threads](https://developer.helpscout.com/mailbox-api/endpoints/conversations/threads/list/) | Thread fields and types, `createdBy.type` is `user` or `customer` | 2026-12-11 | Read |
| S15 | [Mailbox API: List conversations (v3)](https://developer.helpscout.com/mailbox-api/endpoints/conversations/list-v3/) | v3 envelope and cursor links | 2026-12-11 | Read |
| S16 | [Help: Work with variables](https://docs.helpscout.com/article/468-work-with-variables) | Variable strings, fallback syntax, which variables work in saved replies | 2026-12-11 | Read |
| S17 | [Mailbox API: Create saved reply](https://developer.helpscout.com/mailbox-api/endpoints/inboxes/saved_Replies/saved-replies-create/) | `name` required, `text`, `chatText` | 2026-12-11 | Read |
| S18 | [Mailbox API changelog](https://developer.helpscout.com/mailbox-api/changelog/) | Only list conversations and list customers are deprecated in v2 | 2026-12-11 | Read |

UNVERIFIED: whether `text` is parsed as HTML. What a variable with no value and no fallback renders as. v3 page size and rate limits.

## Intercom

| # | Source | Used for | Checked | Status |
|---|---|---|---|---|
| S19 | [API reference: Retrieve a conversation](https://developers.intercom.com/docs/references/rest-api/api.intercom.io/conversations/retrieveconversation) | `source`, `conversation_parts`, `part_type`, `author`, 500 most recent parts | 2026-12-11 | Read, version 2.18 |
| S20 | [Help: Export your conversations data](https://www.intercom.com/help/en/articles/2046229-export-your-conversations-data) | Inbox export to text or PDF, 200 to 300 conversations per run, notes excluded | 2026-12-11 | Read |
| S21 | [Help: How to use name variables](https://www.intercom.com/help/en/articles/12458988-how-to-use-name-variables-in-intercom) | `{{first_name|fallback:"..."}}` | 2026-12-11 | Read |
| S22 | [API reference: Retrieve a macro](https://developers.intercom.com/docs/references/rest-api/api.intercom.io/macros/getmacro) | Stable API reads macros only. `body` and `body_text` formats | 2026-12-11 | Read |
| S23 | [API reference, Preview: Create a macro](https://developers.intercom.com/docs/references/preview/rest-api/api.intercom.io/macros/createmacro) | A create endpoint exists in Preview only | 2026-12-11 | Read |

UNVERIFIED: the layout of the Inbox text export (shown only as an image in S20). The full list of `author.type` values (the example shows `admin` and `bot`, and the parser also treats `team` as an agent and `user`, `lead`, `contact` as a customer). Any variable other than first name. Which attribute key the Preview create endpoint accepts.

## Gmail

| # | Source | Used for | Checked | Status |
|---|---|---|---|---|
| S24 | [Google Account Help: How to download your Google data](https://support.google.com/accounts/answer/3024190) | Labels are kept in an `X-Gmail-Labels` header | 2026-12-11 | Read |
| S25 | [Gmail Help: Export your data](https://support.google.com/mail/answer/10016932) | Takeout limits | 2026-12-11 | Read |

UNVERIFIED: that the Takeout mail file is MBOX (neither page names the format), that one label can be selected for export, and the exact form of the `X-Gmail-Labels` value. The parser reads standard MBOX with Python's `mailbox` module whatever its origin.

## Privacy

| # | Source | Used for | Checked | Status |
|---|---|---|---|---|
| S26 | [Regulation (EU) 2016/679 (GDPR)](https://eur-lex.europa.eu/eli/reg/2016/679/oj) | Art. 4(5) pseudonymisation, Recital 26 | Not re-read for this version | UNVERIFIED here. Cited from the regulation's well-known numbering |
| S27 | [Anthropic Privacy Center: commercial products and model training](https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training) | Where to read about data use on commercial plans | Not re-read for this version | UNVERIFIED. Linked, not summarised |
| S28 | [Anthropic Privacy Center: consumer products and model training](https://privacy.claude.com/en/articles/10023580-is-my-data-used-for-model-training) | Where to read about data use on consumer plans | Not re-read for this version | UNVERIFIED. Linked, not summarised |

## Not sources

Vendor blog posts with macro templates, agency guides and forum answers were not used. Macro text comes only from the user's own replies.
