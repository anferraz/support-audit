# Getting replies out of a helpdesk

A voice guide needs the text of agent replies. Most "export tickets" buttons give ticket-level rows with no message text. This file says which export has the text, for each platform, and what `ingest.py` reads. Sources are numbered as in `sources.md`. Checked 2026-12-11.

| You have | `--format` | Message text | Status |
|---|---|---|---|
| Gorgias REST API JSON | `gorgias_api` | Yes | Verified (S1, S2) |
| Gorgias ticket export CSV | `gorgias_tickets_csv` | No | Verified against real export headers |
| Gorgias "Export with message content" CSV | `csv` with `--map` | Yes | Layout UNVERIFIED (S3) |
| Zendesk JSON export, or Ticket Comments API JSON | `zendesk_json` | Yes | API verified (S7, S8). Comment fields inside the export file UNVERIFIED (S6) |
| Help Scout Mailbox API JSON | `helpscout_json` | Yes | Verified (S13, S14, S15) |
| Intercom conversation JSON from the REST API | `intercom_json` | Yes | Verified (S19). Full list of author types UNVERIFIED |
| Intercom Inbox text export | `transcript` | Yes | Layout UNVERIFIED (S20) |
| MBOX mailbox | `mbox` | Yes | Parser is standard MBOX. That Google Takeout writes MBOX is UNVERIFIED on Google's pages (S24, S25) |
| Anything in a spreadsheet | `csv` with `--map` | Yes | This tool's own format |
| Text with speaker lines | `transcript` | Yes | This tool's own format |
| Replies pasted into a file | `paste` | Replies only | This tool's own format |

The format is detected from the file. Pass `--format` when detection is wrong.

## Gorgias

**Ticket export CSV** (a view's export): one row per ticket, no message text. Columns include `Ticket id`, `Tags`, `Channel`, `Subject`, `Creation date`, `Assignee name`, `Customer email`, `Number of agent messages`, then one column per custom field, named `Ticket Field: <name>` or `Customer Field: <name>`. The custom-field columns differ by account in number and order, so they are read by name. Alone, this file gives a ticket mix and nothing else (`prepare.py` exits with code 3). Joined with message JSON using `--meta`, it adds tags, channel and contact reason to each ticket.

**Message text, route 1: the REST API.** `GET /api/messages` returns `{"object": "list", "data": [...], "meta": {"next_cursor": ...}}`, up to 100 per page (S1). `GET /api/tickets/{id}` returns a ticket with a `messages` array (S2). Fields read: `ticket_id`, `from_agent`, `public` (false is an internal note), `stripped_text`, then `body_text`, then `body_html`, `sender.name`, `sender.email`, `created_datetime`. Save the JSON responses to one file, as one array or one object per line. The user runs the export with their own API key. This skill makes no API calls.

**Message text, route 2: Statistics drill-down, "Export with message content"** (S3). The most recent 30 days of the chosen period, up to 100,000 tickets, public messages only, oldest first, with a `Message text` column. The help article does not say whether a row is a ticket or a message, or how senders are marked, so this layout is UNVERIFIED and has no dedicated parser. Run `ingest.py <file> --columns`, then map: `--map body="Message text" --map ticket_id="Ticket id"` and a `role` column if the file has one. With no sender column the script cannot tell an agent reply from a customer message and stops.

## Zendesk

**JSON export** (S6): one ticket per line, with comments, except tickets over 1 MB. Not on the Team plan. The account owner asks Zendesk support to switch exports on. The CSV export has no comments. The fields of a comment inside the export file are not documented, so the parser assumes the Ticket Comments API shape (S7): `comments[]` with `author_id`, `plain_body`, `html_body`, `body`, `public`, `created_at`.

**Who wrote it:** a sideloaded or embedded user with `role` `agent` or `admin` is an agent and `end-user` is a customer (S8). Without roles, the author is a customer when `author_id` equals the ticket's `requester_id`. That second rule is an inference, not something the reference states.

**Ticket Comments API** (`GET /api/v2/tickets/{id}/comments?include=users`): one file per ticket also works. Pass `--ticket-id`.

Not read in this version: the incremental ticket events export.

## Help Scout

No built-in export has thread text. Use the Mailbox API: list conversations with `embed=threads` (S15), or list threads per conversation (S14). The v2 list-conversations endpoint is deprecated and will be removed on 2027-03-01. v3 is its successor (S13). Both return `_embedded.conversations[]`, and the parser reads either.

Thread `type`: `customer` is the customer, `message` is an agent reply, `note` is internal and dropped, `lineitem` and forwards are skipped. For `chat`, `beaconchat` and `phone`, `createdBy.type` (`user` or `customer`) decides. Only `state: published` threads are read. With `embed=threads`, chat threads come back truncated (S13): fetch those through the threads endpoint.

## Intercom

**REST API conversation objects** (S19): `source` is the first message. `conversation_parts.conversation_parts[]` holds the rest. `part_type` `comment` is a message and `note` is internal. `author.type` `admin` or `team` is an agent, `user`, `lead` or `contact` is a customer, and `bot` is skipped, because a bot's wording is not the team's voice. Without the `page` parameter the API returns the 500 most recent parts.

**Inbox export to text** (S20): about 200 to 300 conversations per run, one file each, internal notes excluded. The file layout is shown only as an image in the help article, so it is UNVERIFIED. Try `--format transcript --agent-names "First,Second"`. It reads any line that starts with an optional time and then `Name:`. If the counts `ingest.py` prints look wrong, convert to CSV and use `--map`.

## Gmail and other mailboxes

Google Takeout keeps Gmail labels in an `X-Gmail-Labels` header (S24). `--label Support` reads one label. Spam, Trash and Drafts are skipped. Messages are threaded by `References` and `In-Reply-To`, then by subject. Quoted earlier messages and lines starting with `>` are cut. The team's messages are told apart by `--agent-domain yourshop.example` or `--agent-email`, and one of the two is required.

## CSV with a column mapping

```bash
python3 scripts/ingest.py export.csv --columns
python3 scripts/prepare.py export.csv --map ticket_id="Case" --map customer_message="Question" --map agent_reply="Answer" --out support-audit-out
```

One row per ticket: `agent_reply` (required), `customer_message`, `ticket_id`, `agent_name`, `customer_name`, `customer_email`, `subject`, `created`, `tags`, `channel`.
One row per message: `body` and `role` (required), `ticket_id`, `author_name`. Role values such as `agent`, `staff`, `admin`, `true`, `outbound` are an agent, and `customer`, `end-user`, `false`, `inbound` are a customer.

Mapping the name and email columns matters: it is how the script learns which names to mask.

## Text

Transcript: tickets separated by a line of `---`, turns starting `Customer:` or `Agent:` (or `Agent (first name):`).
Paste: replies only, separated by a line of `---`. Each block is one agent reply. No customer side means no ticket types and no macros by type.

## How many

50 replies is the target. Under 20, every rule is low confidence. Take them from at least two weeks and from every agent, or the guide describes one person on one bad day.
