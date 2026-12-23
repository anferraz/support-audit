#!/usr/bin/env python3
"""Strip what the customer or agent did not write, before redaction and before anything is measured.

Runs in memory inside prepare.py, on the parsed tickets, before redact.py masks
them. Nothing here is written to disk by itself.

  - Store contact-form wrappers ("You received a new message from your online
    store's contact form", Country Code, First Name, Last Name, Email fields, the
    spam-filtering footer). The form's own topic field ("What is your inquiry
    about?") is kept as the ticket's contact reason, which the ticket-type
    classifier reads.
  - Review-app and platform notifications ("left the following 1 star review",
    "The customer's message is as follows"): only the customer's words are kept.
  - Quoted earlier emails, also when an export puts them on the same line
    ("On Mon, 21 Dec 2026 ... wrote:"), forwarded-message blocks and quote
    headers in other languages that end in "<email>:".
  - Mail-client and helpdesk footers: "Sent from my iPhone", "Get Outlook for
    iOS", "Sent by X. Reply to this email", rating surveys, unsubscribe lines.
  - Image placeholders, zero-width characters, and the same message sent twice
    in a row.

Standard library only. No network.
"""

import re

import sv_common as c

DOW = r"(?:mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)[a-z]*\.?"

CONTACT_FORM_HEAD = re.compile(r"(?i)you(?:'ve| have)? received a new message from your (?:online )?store'?s contact form\.?")
CONTACT_FORM_FOOT = re.compile(r"(?is)\s*you can enable spam filtering for contact forms in (?:your )?online store preferences\.?")
FORM_LABEL = re.compile(
    r"(?i)(?:^|(?<=\s))(country code|first name|last name|full name|your name|name|e-?mail(?: address)?|phone(?: number)?|"
    r"order(?: number| no\.?| #)?|what is your [a-z ]{1,30}? about\?|subject|topic|reason(?: for contact)?|body|message|"
    r"your message|comments?|question|enquiry details|inquiry details)\??\s*:\s*")
FORM_BODY = {"body", "message", "your message", "comment", "comments", "question", "enquiry details", "inquiry details"}
FORM_REASON_RE = re.compile(r"(?i)^(what is your .* about\?|subject|topic|reason.*)$")

REVIEW_NOTE = re.compile(
    r"(?is)^.{0,120}?\bleft (?:the following |a |an )?(\d) ?-?stars? review for (?:the )?(?:product |store |shop )?(.{0,120}?):\s*(.*?)"
    r"(?:\s+this is a web review\b|\s+this review (?:is|was)\b|\s+to curate this review\b|\s+p\.?s\.?\s|\s+you can contact the reviewer\b|"
    r"\s+kind regards,|\s+to stop receiving\b|$)")
PLATFORM_FWD = re.compile(
    r"(?is)\bmessage is as follows:\s*(.*?)\s*(?:the customer (?:indicated|has|also)\b|we encourage you\b|please remember\b|"
    r"thank you,\s*\w+ support\b|$)")

INLINE_QUOTE = [
    re.compile(r"(?is)(?:^|\s)on (?:" + DOW + r",? )?[^\n]{3,200}?\bwrote:.*$"),
    re.compile(r"(?is)(?:^|\s)-{2,}\s*(?:original message|forwarded message)\s*-{2,}.*$"),
    re.compile(r"(?is)(?:^|\s)begin forwarded message:.*$"),
    re.compile(r"(?is)(?:^|\n)[^\n]{0,160}<\s*\n?\s*[^<>\s]+@[^<>\s]+>\s*(?:wrote|schrieb am [^\n]{3,80}?|a écrit[^\n]{0,40}?|escribió[^\n]{0,40}?|ha scritto[^\n]{0,40}?|escreveu[^\n]{0,40}?)?\s*:\s*(?:\n.*)?$"),
    # the same header in any language: "... <name@host>" then a word or two and a colon at the end of the line
    re.compile(r"(?s)(?:^|\n)[^\n]{0,160}<\s*\n?\s*[^<>\s]+@[^<>\s]+>\s*\n?[ \t]*[^\n:<>@]{0,40}:[ \t]*(?:\n.*)?$"),
    re.compile(r"(?is)(?:^|\s)from:\s[^\n]{1,120}?\s(?:sent|date):\s.{1,80}?\sto:\s.*$"),
    re.compile(r"(?is)(?:^|\s)le [^\n]{5,200}?a écrit\s*:.*$"),
    re.compile(r"(?is)(?:^|\s)el [^\n]{5,200}?escribió\s*:.*$"),
    re.compile(r"(?is)(?:^|\s)am [^\n]{5,200}?schrieb [^\n]{1,100}:.*$"),
]

FOOTERS = [
    re.compile(r"\[?(?:Sent|SENT|Enviado|Inviato|Envoyé|Gesendet) (?i:(?:from|desde|da|de|do|von) (?:my |mi |meu |mon |mein )?"
               r"(?:yahoo mail for |outlook for |gmail for |samsung |galaxy |huawei |android |ios )?[\w ]{0,20}?(?:iphone|ipad|android|phone|mobile|galaxy|device|ios|mail))\b\]?(?:\([^)]*\))?\.?"),
    re.compile(r"(?i)\b[A-Za-zÀ-ÿ]{3,9} (?:da|do|desde mi|von meinem) (?:iphone|ipad|android)\b"),
    re.compile(r"(?i)\[?get (?:\[)?outlook for (?:ios|android|\w+)\]?(?:\([^)]*\))?"),
    re.compile(r"(?i)sent from (?:outlook|mail|yahoo mail|gmail)(?: for \w+)?\b"),
    re.compile(r"(?is)\bsent by [^.\n]{1,60}\. reply to this email and it comes straight back to us\.?"),
    re.compile(r"(?is)\bwe'?d love to hear your feedback!?.*?(?:open the survey\]?(?:\([^)]*\))?\.?|$)"),
    re.compile(r"(?is)\bto stop receiving [^.\n]{0,80}emails?,? click here.*$"),
    re.compile(r"(?i)\[image: [^\]]{0,200}\](?:\s*<[^>\s]{1,300}>)?"),
    re.compile(r"(?i)\[(?:image|picture|screenshot)\]"),
    re.compile(r"(?im)^[ \t]*\[attachment: [^\]\n]{0,300}\][ \t]*$"),
]
GLUED_SENT = re.compile(r"(?<=[a-z0-9.!])(?=Sent from my )")


def strip_quotes(text):
    text = c.strip_quoted(text)
    for rx in INLINE_QUOTE:
        text = rx.sub("", text)
    return text


GLUED_LABEL = re.compile(r"(?<=[\d\]])(?=(?:Email|E-mail|Phone|Tel|Mobile|Cell|Address|Name|Website)\s?:)")


def strip_footers(text):
    text = GLUED_SENT.sub("\n", text)
    text = GLUED_LABEL.sub(" ", text)
    for rx in FOOTERS:
        text = rx.sub(" ", text)
    return text


FORM_SEEN = {}


def unwrap(text):
    """Return (text, kind, contact_reason). kind is None when no wrapper was found."""
    if CONTACT_FORM_HEAD.search(text):
        body = CONTACT_FORM_HEAD.sub(" ", text)
        body = CONTACT_FORM_FOOT.sub(" ", body)
        labels = list(FORM_LABEL.finditer(body))
        reason, message = "", ""
        names = []
        for i, m in enumerate(labels):
            key = m.group(1).lower()
            end = labels[i + 1].start() if i + 1 < len(labels) else len(body)
            if key in FORM_BODY:
                message = body[m.end():].strip()
                break
            val = body[m.end():end].strip()
            if FORM_REASON_RE.match(key):
                reason = val
            elif key in ("first name", "last name", "full name", "your name", "name") and val:
                names.append(val)
            elif key.startswith("e") and "mail" in key and val:
                FORM_SEEN["email"] = val
        if not message and labels:
            message = body[labels[-1].end():].strip()
        if not labels:
            message = body.strip()
        FORM_SEEN["name"] = " ".join(names)
        return message, "contact_form", reason[:80]
    m = REVIEW_NOTE.search(text)
    if m:
        return "Review notification (%s stars): %s" % (m.group(1), m.group(3).strip()), "review_notification", ""
    m = PLATFORM_FWD.search(text)
    if m and m.group(1).strip():
        return m.group(1).strip(), "platform_forward", ""
    return text, None, ""


def clean_message(text, role):
    """Return (clean text, info). info has 'wrapper', 'reason' and 'quote_cut'."""
    raw = c.ZERO_WIDTH_RE.sub("", text or "")
    info = {"wrapper": None, "reason": "", "quote_cut": False}
    if role != "agent":
        raw, kind, reason = unwrap(raw)
        info["wrapper"], info["reason"] = kind, reason
    before = len(raw)
    raw = strip_quotes(raw)
    info["quote_cut"] = len(raw) < before
    raw = strip_footers(raw)
    raw = re.sub(r"[ \t]+\n", "\n", raw)
    return c.clean_text(raw), info


def clean_tickets(tickets):
    """Clean every message in place. Returns counts for the report."""
    stats = {"contact_form": 0, "review_notification": 0, "platform_forward": 0, "quoted_text_cut": 0,
             "duplicate_messages": 0, "emptied": 0}
    for t in tickets:
        msgs = []
        for m in t.get("messages", []):
            text, info = clean_message(m.get("text") or "", m.get("role"))
            if info["wrapper"]:
                stats[info["wrapper"]] += 1
                # the form's name and email fields are dropped from the text, so give them to the redaction step
                if FORM_SEEN.get("name") or FORM_SEEN.get("email"):
                    cust = t.setdefault("customer", {}) or {}
                    if FORM_SEEN.get("name") and not cust.get("name"):
                        cust["name"] = FORM_SEEN["name"]
                    if FORM_SEEN.get("email") and not cust.get("email"):
                        cust["email"] = FORM_SEEN["email"]
                    t["customer"] = cust
                FORM_SEEN.clear()
                if info["reason"]:
                    t.setdefault("fields", {})
                    t["fields"].setdefault("Contact reason", info["reason"])
            if info["quote_cut"]:
                stats["quoted_text_cut"] += 1
            if not text.strip():
                stats["emptied"] += 1
                continue
            m = dict(m)
            m["text"] = text
            if msgs and msgs[-1].get("role") == m.get("role") and msgs[-1].get("public", True) == m.get("public", True):
                a, b = c.norm_ws(msgs[-1]["text"]), c.norm_ws(text)
                if a == b or (len(a) >= 30 and b.startswith(a)) or (len(b) >= 30 and a.startswith(b)):
                    stats["duplicate_messages"] += 1
                    if len(b) > len(a):
                        msgs[-1] = m
                    continue
            msgs.append(m)
        t["messages"] = msgs
    return stats
