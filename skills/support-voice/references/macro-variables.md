# Macro variables by platform

Generated values live in `rules.json` (from `scripts/make_rules.py`). `macros.py` and `check.py` read that file. This page explains it and links the sources. Checked 2026-12-11. Sources are numbered as in `sources.md`.

In `macros.json` write neutral tokens only. The script converts them. A token with no documented variable on a platform becomes `[FILL: what]`, which the agent completes by hand each time.

| Neutral token | Gorgias (S4) | Zendesk (S9) | Help Scout (S16) | Intercom (S21) |
|---|---|---|---|---|
| `{customer_first_name}` | `{{ticket.customer.firstname}}` | `{{ticket.requester.first_name}}` | `{%customer.firstName,fallback=there%}` | `{{first_name|fallback:"there"}}` |
| `{customer_full_name}` | `[FILL]` | `{{ticket.requester.name}}` | `{%customer.fullName%}` | `[FILL]` |
| `{customer_email}` | `{{ticket.customer.email}}` | `{{ticket.requester.email}}` | `{%customer.email%}` | `[FILL]` |
| `{agent_first_name}` | `{{current_user.firstname}}` | `{{current_user.first_name}}` | `{%user.firstName%}` | `[FILL]` |
| `{agent_full_name}` | `{{current_user.name}}` | `{{current_user.name}}` | `{%user.fullName%}` | `[FILL]` |
| `{ticket_id}` | `{{ticket.id}}` | `{{ticket.id}}` | `{%conversation.number%}` | `[FILL]` |
| `{ticket_subject}` | `{{ticket.subject}}` | `{{ticket.title}}` | `[FILL]` | `[FILL]` |
| `{business_name}` | `[FILL]` | `{{ticket.account}}` | `{%mailbox.name%}` | `[FILL]` |
| `{order_number}` | `[FILL]` | `[FILL]` | `[FILL]` | `[FILL]` |
| `{tracking_number}` | `[FILL]` | `[FILL]` | `[FILL]` | `[FILL]` |
| `{tracking_url}` | `[FILL]` | `[FILL]` | `[FILL]` | `[FILL]` |

`plain` writes `[first name]`, `[your first name]`, `[order number]` and so on, for Gmail templates and tools with no variables.

## Gorgias

- Syntax `{{object.field}}` (S4). "If the data isn't available for that ticket, the variable is replaced with a blank space", so "Hi {{ticket.customer.firstname}}," can send as "Hi ,". No fallback syntax is documented. Say this in the output. A team that often lacks first names should open with "Hi there,".
- The same page says `current_user` variables "default to the account owner". When that applies was not established, so check a macro's sign-off on a test ticket.
- Also documented and accepted by the check: `{{current_user.lastname}}`, `{{ticket.assignee_user.name}}`, `{{ticket.created_datetime}}`, and Shopify variables for the customer's first and last name, last order ID, total price, first line item name and variant, and default address fields. The exact strings are in `rules.json` under `platforms.gorgias.also_allowed`.
- UNVERIFIED, and so not emitted: the order number as the customer sees it, tracking number, tracking link, fulfillment status. They are not printed on the variables page. Insert them from the variable picker in the macro editor.
- JSON: one body per macro for `POST /api/macros` (S5). Only `name` is required. The reply text is an action: `{"name": "setResponseText", "title": ..., "type": "user", "arguments": {"body_text": ..., "body_html": ...}}`. The action `title` is this tool's wording, because the reference shows no example for this action.

## Zendesk

- Syntax `{{object.field}}`, case-sensitive (S9).
- Liquid control statements work in a macro's comment (S10), so a fallback greeting is possible with an if/else block. This tool does not emit one: no official example of the test for an empty first name was found, and `| default:` in macros is UNVERIFIED.
- Also accepted: `{{ticket.assignee.name}}`, `{{ticket.assignee.first_name}}`, `{{satisfaction.rating_section}}`, `{{satisfaction.rating_url}}`.
- Order and tracking placeholders depend on custom fields or an integration: `[FILL]`.
- JSON: `{"macro": {"title": ..., "active": false, "actions": [{"field": "comment_value", "value": ...}, {"field": "comment_mode_is_public", "value": true}]}}` for `POST /api/v2/macros` (S11, S12). `active` is false so nothing goes live before a person has read it. `comment_value` with plain text is used because the value format of `comment_value_html` is not specified.

## Help Scout

- Syntax `{%object.field%}`, fallback inside the variable: `{%customer.firstName,fallback=there%}` (S16).
- Available in saved replies: `customer.fullName`, `customer.firstName`, `customer.lastName`, `customer.email`, `user.fullName`, `user.firstName`, `user.lastName`, `user.email`, `user.jobTitle`, `user.phone`, `conversation.number`, `mailbox.name`, `mailbox.email`. Not available in saved replies: `conversation.subject` (S16).
- JSON: `{"name": ..., "text": ..., "chatText": ...}` for `POST /v2/mailboxes/{mailboxId}/saved-replies` (S17). Only `name` is required. `text` follows the reference example and uses `<br />`. Whether it is parsed as HTML is UNVERIFIED. The saved-replies endpoints carry no deprecation notice (S18).

## Intercom

- The only variable printed in Intercom's help pages is the first name: `{{first_name|fallback:"there"}}` (S21). Everything else is inserted from the attribute picker in the macro editor and is `[FILL]` here.
- The stable API can list and read macros but not create them (S22). A create endpoint exists in the Preview version only (S23), and the two references disagree on the attribute key. So the output is copy and paste: `macros.intercom.json` holds `name` and `body_text` and is marked `"import": "copy_paste"`.

## Rules the check enforces

1. A variable in a platform file must be in that platform's list. `{{ticket.customer.first_name}}` in a Gorgias macro fails.
2. Another platform's syntax fails: `{%...%}` in Gorgias or Zendesk, `{{...}}` in Help Scout.
3. A neutral token left in a platform file fails.
4. `macros.json` must not contain platform syntax.
5. Unknown neutral tokens fail, and `macros.py build` writes nothing.

## Writing the macro body

- Open the way the guide's greeting rule says, with `{customer_first_name}`. Close with the guide's sign-off and `{agent_first_name}`.
- Decision or answer first. Then what happens next and when. Then the team's own closing line.
- One macro per ticket type, not per sentence. If a type needs two different answers (order still in transit, order marked delivered), write two macros and say which is which in the title.
- `[CONFIRM: what]` for any fact the replies do not agree on or do not state twice. Name the options when you know them: `[CONFIRM: delivery time, 3-5 or 5-7 business days]`.
- Never: a threat, "fraud" or "abuse", "as clearly stated", a fee for disputing, a request for a review. `check.py` fails all five.
