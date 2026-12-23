#!/usr/bin/env python3
"""Read a helpdesk export and normalize it to one ticket per record.

The output of this script is raw: it still holds names, emails and order
numbers. prepare.py calls it in memory and passes the result straight to
redact.py, so nothing raw is written to disk. Run this file directly only to
look at column names (--columns) or counts (the default), neither of which
prints ticket content.

Formats (--format, or detected):
  gorgias_api          Gorgias REST API JSON: a messages list, a ticket with messages, or a list of those
  gorgias_tickets_csv  Gorgias ticket export CSV (ticket-level data, no message text)
  zendesk_json         Zendesk JSON export (one ticket per line) or Ticket Comments API JSON
  helpscout_json       Help Scout Mailbox API JSON: conversations with embedded threads, or a threads list
  intercom_json        Intercom conversation objects from the REST API
  mbox                 MBOX mailbox, for example from Google Takeout (needs --agent-email or --agent-domain)
  transcript           Text with "Customer:" / "Agent:" speaker lines (or names, with --agent-names)
  paste                Plain text, one agent reply per block, blocks separated by a line of ---
  csv                  Any CSV, with --map

Usage:
  python3 ingest.py export.csv --columns
  python3 ingest.py export.json
  python3 ingest.py tickets.csv --map ticket_id="Ticket #" --map customer_message=Question --map agent_reply=Answer

Standard library only. No network.
"""

import argparse
import csv
import email
import email.header
import email.utils
import io
import json
import mailbox
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sv_common as c  # noqa: E402

FORMATS = ["gorgias_api", "gorgias_tickets_csv", "zendesk_json", "helpscout_json", "intercom_json", "mbox",
           "transcript", "paste", "csv"]

csv.field_size_limit(min(sys.maxsize, 2 ** 31 - 1))


class IngestError(Exception):
    pass


def _text(*candidates):
    """First usable body. HTML is converted, plain text is cleaned."""
    for kind, val in candidates:
        if not val or not str(val).strip():
            continue
        val = str(val)
        if kind == "html" or c.looks_like_html(val):
            t = c.html_to_text(val)
        else:
            t = c.clean_text(val)
        if t:
            return t
    return ""


def _ticket(tid, fmt):
    return {"ticket_id": str(tid), "source_format": fmt, "customer": {}, "agent": {}, "messages": []}


def _msg(role, text, name="", addr="", public=True, created=""):
    return {"role": role, "text": text, "author_name": name or "", "author_email": addr or "",
            "public": bool(public), "created": str(created or "")}


def _read_text(path):
    with open(path, "rb") as f:
        data = f.read()
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def _load_json_any(path):
    """Return a list of top-level JSON values: one for a JSON file, many for JSON Lines."""
    raw = _read_text(path).strip()
    if not raw:
        raise IngestError("the file is empty")
    try:
        return [json.loads(raw)]
    except ValueError:
        pass
    out = []
    for n, line in enumerate(raw.split("\n"), 1):
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except ValueError:
            raise IngestError("line %d is not valid JSON, and the file is not one JSON document" % n)
    return out


# ------------------------------------------------------------- Gorgias

GORGIAS_CSV_CORE = {"ticket id", "channel", "subject", "assignee name", "customer email"}


def read_csv_rows(path):
    raw = _read_text(path)
    sample = raw[:8192]
    delim = ","
    first = sample.split("\n", 1)[0]
    counts = dict((d, first.count(d)) for d in (",", ";", "\t", "|"))
    best = max(counts, key=counts.get)
    if counts[best] > 0:
        delim = best
    reader = csv.reader(io.StringIO(raw, newline=""), delimiter=delim)
    rows = list(reader)
    if not rows:
        raise IngestError("the CSV has no rows")
    header = [h.strip() for h in rows[0]]
    return header, [r for r in rows[1:] if any(x.strip() for x in r)]


def is_gorgias_tickets_header(header):
    low = set(h.lower() for h in header)
    return GORGIAS_CSV_CORE.issubset(low)


def parse_gorgias_tickets_csv(path):
    """Ticket-level export. Custom field columns ("Ticket Field: X", "Customer Field: X")
    differ per account and come in any order, so columns are read by name."""
    header, rows = read_csv_rows(path)
    if not is_gorgias_tickets_header(header):
        raise IngestError("this does not look like a Gorgias ticket export: expected columns such as "
                          "Ticket id, Channel, Subject, Assignee name, Customer email")
    idx = dict((h.lower(), i) for i, h in enumerate(header))
    custom = [(i, h) for i, h in enumerate(header) if re.match(r"(?i)^(ticket|customer) field:", h)]

    def get(row, name):
        i = idx.get(name)
        return row[i].strip() if i is not None and i < len(row) else ""

    def num(row, name):
        v = get(row, name)
        try:
            return float(v) if "." in v else int(v)
        except ValueError:
            return None

    out = []
    for row in rows:
        tid = get(row, "ticket id")
        if not tid:
            continue
        t = _ticket(tid, "gorgias_tickets_csv")
        t["channel"] = get(row, "channel")
        t["subject"] = get(row, "subject")
        t["created"] = get(row, "creation date")
        t["tags"] = [x.strip() for x in re.split(r"[,;]", get(row, "tags")) if x.strip()]
        t["customer"] = {"name": get(row, "customer name"), "email": get(row, "customer email")}
        t["agent"] = {"name": get(row, "assignee name"), "email": get(row, "assignee email")}
        t["fields"] = {}
        for i, h in custom:
            if i < len(row) and row[i].strip():
                t["fields"][re.sub(r"(?i)^(ticket|customer) field:\s*", "", h).strip()] = row[i].strip()
        t["stats"] = {
            "agent_messages": num(row, "number of agent messages"),
            "customer_messages": num(row, "number of customer messages"),
            "first_response_s": num(row, "first response time (s)"),
            "resolution_s": num(row, "resolution time (s)"),
            "survey_score": num(row, "survey score"),
            "created_by_agent": get(row, "created by an agent").lower() in ("true", "1", "yes"),
            "priority": get(row, "priority"),
        }
        # the "Export with message content" drill-down adds a "Message text" column.
        # Its layout is not documented (UNVERIFIED), so the sender is unknown.
        mt = get(row, "message text")
        if mt:
            t["messages"].append(_msg("unknown", _text(("text", mt))))
        out.append(t)
    return out


def _gorgias_message(m):
    text = _text(("text", m.get("stripped_text")), ("text", m.get("body_text")),
                 ("html", m.get("stripped_html")), ("html", m.get("body_html")))
    s = m.get("sender") or {}
    name = s.get("name") or " ".join(x for x in (s.get("firstname"), s.get("lastname")) if x)
    return _msg("agent" if m.get("from_agent") else "customer", text, name, s.get("email"),
                m.get("public", True), m.get("created_datetime") or m.get("sent_datetime"))


def _gorgias_ticket(obj):
    t = _ticket(obj.get("id"), "gorgias_api")
    t["subject"] = obj.get("subject") or ""
    t["channel"] = obj.get("channel") or ""
    t["created"] = obj.get("created_datetime") or ""
    cu = obj.get("customer") or {}
    t["customer"] = {"name": cu.get("name") or " ".join(x for x in (cu.get("firstname"), cu.get("lastname")) if x),
                     "email": cu.get("email") or ""}
    au = obj.get("assignee_user") or {}
    t["agent"] = {"name": au.get("name") or " ".join(x for x in (au.get("firstname"), au.get("lastname")) if x),
                  "email": au.get("email") or ""}
    t["tags"] = [x.get("name") if isinstance(x, dict) else str(x) for x in (obj.get("tags") or [])]
    for m in obj.get("messages") or []:
        t["messages"].append(_gorgias_message(m))
    return t


def parse_gorgias_api(path):
    tickets, by_id, order = [], {}, []

    def add_message(m):
        tid = str(m.get("ticket_id"))
        if tid not in by_id:
            by_id[tid] = _ticket(tid, "gorgias_api")
            order.append(tid)
        t = by_id[tid]
        msg = _gorgias_message(m)
        if not t.get("subject") and m.get("subject"):
            t["subject"] = m["subject"]
        if not t.get("channel") and m.get("channel"):
            t["channel"] = m["channel"]
        t["messages"].append(msg)

    def walk(obj):
        if isinstance(obj, list):
            for x in obj:
                walk(x)
        elif isinstance(obj, dict):
            if isinstance(obj.get("data"), list) and "messages" not in obj:
                walk(obj["data"])
            elif "messages" in obj and isinstance(obj["messages"], list):
                tickets.append(_gorgias_ticket(obj))
            elif "ticket_id" in obj and "from_agent" in obj:
                add_message(obj)
            elif isinstance(obj.get("tickets"), list):
                walk(obj["tickets"])

    for doc in _load_json_any(path):
        walk(doc)
    tickets.extend(by_id[k] for k in order)
    for t in tickets:
        t["messages"].sort(key=lambda m: m.get("created") or "")
        _fill_parties(t)
    return tickets


def _fill_parties(t):
    for m in t["messages"]:
        if m["role"] == "customer" and not t["customer"].get("name") and (m["author_name"] or m["author_email"]):
            t["customer"] = {"name": m["author_name"], "email": m["author_email"]}
        if m["role"] == "agent" and not t["agent"].get("name") and m["author_name"]:
            t["agent"] = {"name": m["author_name"], "email": m["author_email"]}
    if not t.get("created") and t["messages"]:
        t["created"] = t["messages"][0].get("created", "")


# ------------------------------------------------------------- Zendesk

def parse_zendesk_json(path, ticket_id=None):
    docs = _load_json_any(path)
    tickets = []
    users = {}

    def note_users(obj):
        for u in obj.get("users") or []:
            if isinstance(u, dict) and "id" in u:
                users[u["id"]] = u

    def one(tk, comments):
        t = _ticket(tk.get("id", ticket_id or "1"), "zendesk_json")
        t["subject"] = tk.get("subject") or tk.get("raw_subject") or ""
        t["created"] = tk.get("created_at") or ""
        t["tags"] = list(tk.get("tags") or [])
        via = tk.get("via") or {}
        t["channel"] = via.get("channel") or ""
        requester_id = tk.get("requester_id")
        req = tk.get("requester") if isinstance(tk.get("requester"), dict) else users.get(requester_id, {})
        asg = tk.get("assignee") if isinstance(tk.get("assignee"), dict) else users.get(tk.get("assignee_id"), {})
        if requester_id is None and req:
            requester_id = req.get("id")
        t["customer"] = {"name": req.get("name", ""), "email": req.get("email", "")}
        t["agent"] = {"name": asg.get("name", ""), "email": asg.get("email", "")}
        for cm in comments or []:
            if not isinstance(cm, dict):
                continue
            if cm.get("type") not in (None, "Comment"):
                continue
            aid = cm.get("author_id")
            author = cm.get("author") if isinstance(cm.get("author"), dict) else users.get(aid, {})
            role_hint = (author.get("role") or "").lower()
            if role_hint in ("agent", "admin"):
                role = "agent"
            elif role_hint == "end-user":
                role = "customer"
            elif requester_id is not None:
                role = "customer" if aid == requester_id else "agent"
            else:
                role = "unknown"
            text = _text(("text", cm.get("plain_body")), ("html", cm.get("html_body")), ("text", cm.get("body")))
            if not t["channel"]:
                t["channel"] = (((cm.get("metadata") or {}).get("via") or {}).get("channel")
                                or (cm.get("via") or {}).get("channel") or "")
            t["messages"].append(_msg(role, text, author.get("name"), author.get("email"),
                                      cm.get("public", True), cm.get("created_at")))
        t["messages"].sort(key=lambda m: m.get("created") or "")
        _fill_parties(t)
        tickets.append(t)

    for doc in docs:
        if isinstance(doc, dict):
            note_users(doc)
    for doc in docs:
        if isinstance(doc, list):
            for tk in doc:
                if isinstance(tk, dict):
                    one(tk, tk.get("comments"))
        elif isinstance(doc, dict):
            if isinstance(doc.get("tickets"), list):
                for tk in doc["tickets"]:
                    one(tk, tk.get("comments"))
            elif isinstance(doc.get("ticket"), dict):
                one(doc["ticket"], doc["ticket"].get("comments") or doc.get("comments"))
            elif isinstance(doc.get("comments"), list) and "id" not in doc:
                one({"id": ticket_id or "1"}, doc["comments"])
            elif "id" in doc and ("comments" in doc or "requester_id" in doc):
                one(doc, doc.get("comments"))
    return tickets


# ----------------------------------------------------------- Help Scout

HS_SKIP = {"lineitem", "forwardchild", "forwardparent"}


def parse_helpscout_json(path, ticket_id=None):
    tickets = []

    def threads_to(t, threads):
        for th in sorted(threads or [], key=lambda x: x.get("createdAt") or ""):
            typ = (th.get("type") or "").lower()
            if typ in HS_SKIP:
                continue
            if (th.get("state") or "published").lower() != "published":
                continue
            by = th.get("createdBy") or {}
            by_type = (by.get("type") or "").lower()
            public = typ != "note"
            if typ == "customer":
                role = "customer"
            elif typ in ("message", "note"):
                role = "agent"
            else:  # chat, beaconchat, phone: either side can write
                role = "customer" if by_type == "customer" else "agent"
            name = " ".join(x for x in (by.get("first"), by.get("last")) if x)
            t["messages"].append(_msg(role, _text(("html", th.get("body"))), name, by.get("email"), public, th.get("createdAt")))

    def conv(cv):
        t = _ticket(cv.get("number") or cv.get("id"), "helpscout_json")
        t["subject"] = cv.get("subject") or ""
        t["created"] = cv.get("createdAt") or ""
        t["channel"] = (cv.get("source") or {}).get("type") or cv.get("type") or ""
        pc = cv.get("primaryCustomer") or {}
        t["customer"] = {"name": " ".join(x for x in (pc.get("first"), pc.get("last")) if x), "email": pc.get("email", "")}
        asg = cv.get("assignee") or {}
        t["agent"] = {"name": " ".join(x for x in (asg.get("first"), asg.get("last")) if x), "email": asg.get("email", "")}
        t["tags"] = [x.get("tag") or x.get("name") if isinstance(x, dict) else str(x) for x in (cv.get("tags") or [])]
        threads_to(t, (cv.get("_embedded") or {}).get("threads"))
        _fill_parties(t)
        tickets.append(t)

    def walk(doc):
        if isinstance(doc, list):
            for d in doc:
                walk(d)
            return
        if not isinstance(doc, dict):
            return
        emb = doc.get("_embedded") or {}
        if isinstance(emb.get("conversations"), list):
            for cv in emb["conversations"]:
                conv(cv)
        elif isinstance(emb.get("threads"), list) and ("subject" in doc or "number" in doc):
            conv(doc)
        elif isinstance(emb.get("threads"), list):
            t = _ticket(ticket_id or "1", "helpscout_json")
            threads_to(t, emb["threads"])
            _fill_parties(t)
            tickets.append(t)

    for doc in _load_json_any(path):
        walk(doc)
    return tickets


# ------------------------------------------------------------- Intercom

IC_AGENT = {"admin", "team"}
IC_CUSTOMER = {"user", "lead", "contact", "visitor"}


def parse_intercom_json(path):
    tickets = []

    def role_of(author):
        typ = ((author or {}).get("type") or "").lower()
        if typ in IC_AGENT:
            return "agent"
        if typ in IC_CUSTOMER:
            return "customer"
        if typ == "bot":
            return "bot"
        return "unknown"

    def conv(cv):
        t = _ticket(cv.get("id"), "intercom_json")
        t["created"] = _epoch(cv.get("created_at"))
        src = cv.get("source") or {}
        t["subject"] = c.html_to_text(src.get("subject") or "") if src.get("subject") else (cv.get("title") or "")
        t["channel"] = src.get("type") or ""
        tags = (cv.get("tags") or {}).get("tags") if isinstance(cv.get("tags"), dict) else cv.get("tags")
        t["tags"] = [x.get("name") if isinstance(x, dict) else str(x) for x in (tags or [])]
        if src.get("body") and not src.get("redacted"):
            a = src.get("author") or {}
            r = role_of(a)
            if r != "bot":
                t["messages"].append(_msg(r, _text(("html", src.get("body"))), a.get("name"), a.get("email"), True, t["created"]))
        parts = ((cv.get("conversation_parts") or {}).get("conversation_parts")) or []
        for p in sorted(parts, key=lambda x: x.get("created_at") or 0):
            pt = (p.get("part_type") or "").lower()
            if pt not in ("comment", "note", "open", "close", "assignment"):
                continue
            if not p.get("body") or p.get("redacted"):
                continue
            a = p.get("author") or {}
            r = role_of(a)
            if r == "bot":
                continue
            t["messages"].append(_msg(r, _text(("html", p.get("body"))), a.get("name"), a.get("email"),
                                      pt != "note", _epoch(p.get("created_at"))))
        _fill_parties(t)
        tickets.append(t)

    def walk(doc):
        if isinstance(doc, list):
            for d in doc:
                walk(d)
        elif isinstance(doc, dict):
            if "conversation_parts" in doc or doc.get("type") == "conversation":
                conv(doc)
            elif isinstance(doc.get("conversations"), list):
                walk(doc["conversations"])
            elif isinstance(doc.get("data"), list):
                walk(doc["data"])

    for doc in _load_json_any(path):
        walk(doc)
    return tickets


def _epoch(v):
    if isinstance(v, (int, float)) and v > 0:
        import datetime
        return datetime.datetime.utcfromtimestamp(v).strftime("%Y-%m-%dT%H:%M:%SZ")
    return str(v or "")


# ----------------------------------------------------------------- MBOX

def _decode_header(v):
    if not v:
        return ""
    try:
        parts = email.header.decode_header(v)
    except Exception:
        return str(v)
    out = []
    for val, enc in parts:
        if isinstance(val, bytes):
            try:
                out.append(val.decode(enc or "utf-8", "replace"))
            except LookupError:
                out.append(val.decode("utf-8", "replace"))
        else:
            out.append(val)
    return "".join(out)


def _mail_body(msg):
    plain, htmls = [], []
    for part in (msg.walk() if msg.is_multipart() else [msg]):
        if part.is_multipart():
            continue
        if (part.get("Content-Disposition") or "").lower().startswith("attachment"):
            continue
        ctype = part.get_content_type()
        if ctype not in ("text/plain", "text/html"):
            continue
        payload = part.get_payload(decode=True)
        if payload is None:
            continue
        charset = part.get_content_charset() or "utf-8"
        try:
            text = payload.decode(charset, "replace")
        except LookupError:
            text = payload.decode("utf-8", "replace")
        (plain if ctype == "text/plain" else htmls).append(text)
    if plain:
        return c.strip_quoted("\n".join(plain))
    if htmls:
        return c.strip_quoted(c.html_to_text("\n".join(htmls)))
    return ""


def parse_mbox(path, agent_emails=(), agent_domains=(), label=None):
    agent_emails = set(x.strip().lower() for x in agent_emails if x.strip())
    agent_domains = set(x.strip().lower().lstrip("@") for x in agent_domains if x.strip())
    if not agent_emails and not agent_domains:
        raise IngestError("an MBOX file needs --agent-email or --agent-domain, so replies from your team can be told "
                          "apart from customer messages")
    box = mailbox.mbox(path, create=False)
    threads, order, by_msgid = {}, [], {}
    for msg in box:
        labels = _decode_header(msg.get("X-Gmail-Labels", ""))
        if label and label.lower() not in [x.strip().lower() for x in labels.split(",")]:
            continue
        if re.search(r"(?i)\b(spam|trash|draft|drafts)\b", labels):
            continue
        name, addr = email.utils.parseaddr(_decode_header(msg.get("From", "")))
        addr = addr.lower()
        dom = addr.split("@")[-1] if "@" in addr else ""
        role = "agent" if (addr in agent_emails or dom in agent_domains) else "customer"
        subject = _decode_header(msg.get("Subject", ""))
        base = re.sub(r"(?i)^\s*((re|fwd?|aw|tr|rv)\s*:\s*)+", "", subject).strip()
        mid = (msg.get("Message-ID") or "").strip()
        refs = re.findall(r"<[^>]+>", (msg.get("References") or "") + " " + (msg.get("In-Reply-To") or ""))
        key = msg.get("X-GM-THRID")
        if not key:
            for r in refs:
                if r in by_msgid:
                    key = by_msgid[r]
                    break
        if not key:
            key = "subj:" + base.lower()
        if mid:
            by_msgid[mid] = key
        try:
            dt = email.utils.parsedate_to_datetime(msg.get("Date"))
            created = dt.strftime("%Y-%m-%dT%H:%M:%S")
        except Exception:
            created = ""
        body = _mail_body(msg)
        if not body:
            continue
        if key not in threads:
            t = _ticket("M-%04d" % (len(order) + 1), "mbox")
            t["subject"] = base
            t["channel"] = "email"
            threads[key] = t
            order.append(key)
        threads[key]["messages"].append(_msg(role, body, name, addr, True, created))
    out = []
    for k in order:
        t = threads[k]
        t["messages"].sort(key=lambda m: m.get("created") or "")
        _fill_parties(t)
        out.append(t)
    return out


# ---------------------------------------------------- transcript, paste

SEP_RE = re.compile(r"^\s*(-{3,}|={3,}|\*{3,}|#{3,})\s*$")
CUST_LABELS = {"customer", "client", "user", "buyer", "visitor", "shopper", "student", "member", "question", "q", "them"}
AGENT_LABELS = {"agent", "support", "reply", "team", "admin", "staff", "us", "we", "answer", "a", "me", "operator", "teammate"}
NOT_SPEAKERS = {"note", "ps", "p.s", "p.s.", "update", "edit", "re", "subject", "order", "tracking", "link", "email", "phone",
                "address", "name", "date", "to", "from", "cc", "thanks", "hi", "hello", "regards", "best", "question", "answer",
                "step", "option", "example", "reminder", "important", "warning", "summary"}
SPEAKER_RE = re.compile(
    r"^\s*(?:\[?\(?(?:\d{4}-\d{2}-\d{2}[ T])?\d{1,2}:\d{2}(?::\d{2})?(?:\s?[APap][Mm])?\)?\]?\s*[-|,]?\s*)?"
    r"([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ.'’ \-]{0,40}?)(?:\s*\(([^)]{1,40})\))?\s*:\s?(.*)$")


def parse_text(path, agent_names=(), fmt="transcript"):
    raw = _read_text(path).replace("\r\n", "\n").replace("\r", "\n")
    agent_names = set(x.strip().lower() for x in agent_names if x.strip())
    blocks, cur = [], []
    for line in raw.split("\n"):
        if SEP_RE.match(line):
            blocks.append(cur)
            cur = []
        else:
            cur.append(line)
    blocks.append(cur)
    blocks = [b for b in blocks if any(x.strip() for x in b)]

    def speaker(line):
        m = SPEAKER_RE.match(line)
        if not m:
            return None
        label, paren, rest = m.group(1).strip(), (m.group(2) or "").strip(), m.group(3)
        low = label.lower()
        if low in AGENT_LABELS:
            return "agent", paren, rest
        if low in CUST_LABELS:
            return "customer", paren, rest
        if agent_names:
            first = low.split()[0]
            if low in agent_names or first in agent_names:
                return "agent", label, rest
            if len(label.split()) <= 3 and label[0].isupper() and low not in NOT_SPEAKERS:
                return "customer", label, rest
        return None

    labelled = any(speaker(x) for b in blocks for x in b)
    tickets = []
    for n, b in enumerate(blocks, 1):
        t = _ticket("P-%04d" % n, fmt if labelled else "paste")
        if not labelled:
            t["messages"].append(_msg("agent", c.clean_text("\n".join(b))))
            tickets.append(t)
            continue
        role, name, buf = None, "", []

        def flush():
            if role and any(x.strip() for x in buf):
                t["messages"].append(_msg(role, c.clean_text("\n".join(buf)), name))

        for line in b:
            sp = speaker(line)
            if sp:
                flush()
                role, name, first = sp
                buf = [first]
            elif role:
                buf.append(line)
        flush()
        _fill_parties(t)
        if t["messages"]:
            tickets.append(t)
    return tickets


# ----------------------------------------------------------- generic CSV

SYNONYMS = {
    "ticket_id": ["ticket_id", "ticket id", "ticket", "id", "conversation id", "conversation_id", "case id", "case", "ticket #", "ticket number", "thread id"],
    "customer_message": ["customer_message", "customer message", "question", "customer", "request", "inquiry", "enquiry", "description", "first message", "customer text", "incoming"],
    "agent_reply": ["agent_reply", "agent reply", "reply", "answer", "response", "agent response", "agent message", "our reply", "outgoing"],
    "body": ["body", "message", "message text", "text", "content", "comment", "message body"],
    "role": ["role", "sender type", "sender_type", "author type", "author_type", "from_agent", "direction", "sender role", "type"],
    "agent_name": ["agent_name", "agent name", "agent", "assignee", "assignee name", "replied by", "owner"],
    "customer_name": ["customer_name", "customer name", "requester", "requester name", "name", "contact name"],
    "customer_email": ["customer_email", "customer email", "email", "requester email", "contact email"],
    "author_name": ["author_name", "author", "sender", "sender name", "from", "from name"],
    "subject": ["subject", "title", "topic"],
    "created": ["created", "created at", "created_at", "date", "creation date", "timestamp", "sent at"],
    "tags": ["tags", "labels", "tag"],
    "channel": ["channel", "source", "via"],
}
AGENT_ROLE_VALUES = {"agent", "staff", "admin", "support", "operator", "true", "1", "yes", "outbound", "out", "outgoing",
                     "teammate", "user", "rep", "team", "us"}
CUSTOMER_ROLE_VALUES = {"customer", "client", "end-user", "end user", "enduser", "false", "0", "no", "inbound", "in",
                        "incoming", "contact", "visitor", "lead", "requester", "buyer"}


def parse_csv(path, mapping=None):
    header, rows = read_csv_rows(path)
    low = dict((h.lower(), i) for i, h in enumerate(header))
    cols = {}
    for key, col in (mapping or {}).items():
        if key not in SYNONYMS:
            raise IngestError("unknown field in --map: %s. Fields: %s" % (key, ", ".join(sorted(SYNONYMS))))
        if col.lower() not in low:
            raise IngestError("--map %s=%s: no such column. Columns: %s" % (key, col, ", ".join(header)))
        cols[key] = low[col.lower()]
    taken = set(cols.values())
    explicit_wide = "agent_reply" in cols or "customer_message" in cols
    explicit_long = "body" in cols
    for key, names in SYNONYMS.items():
        if key in cols:
            continue
        if explicit_wide and key in ("body", "role"):
            continue
        if explicit_long and key in ("agent_reply", "customer_message"):
            continue
        for nm in names:
            if nm in low and low[nm] not in taken:
                cols[key] = low[nm]
                taken.add(low[nm])
                break
    wide = "agent_reply" in cols
    long_ = "body" in cols and "role" in cols and not (wide and explicit_wide)
    if wide and not explicit_long:
        long_ = False
    if not wide and not long_:
        raise IngestError(
            "cannot tell which column holds the replies. Columns: %s. Map them, for example "
            "--map agent_reply=\"<column>\" --map customer_message=\"<column>\", or for one row per message "
            "--map body=\"<column>\" --map role=\"<column>\"" % ", ".join(header))

    def get(row, key):
        i = cols.get(key)
        return row[i].strip() if i is not None and i < len(row) else ""

    tickets, by_id, order = [], {}, []
    for n, row in enumerate(rows, 1):
        tid = get(row, "ticket_id") or "R-%04d" % n
        if tid not in by_id:
            t = _ticket(tid, "csv")
            t["subject"] = get(row, "subject")
            t["created"] = get(row, "created")
            t["channel"] = get(row, "channel")
            t["tags"] = [x.strip() for x in re.split(r"[,;|]", get(row, "tags")) if x.strip()]
            t["customer"] = {"name": get(row, "customer_name"), "email": get(row, "customer_email")}
            t["agent"] = {"name": get(row, "agent_name"), "email": ""}
            by_id[tid] = t
            order.append(tid)
        t = by_id[tid]
        if long_:
            rv = get(row, "role").lower()
            role = "agent" if rv in AGENT_ROLE_VALUES else ("customer" if rv in CUSTOMER_ROLE_VALUES else "unknown")
            name = get(row, "author_name") or (get(row, "agent_name") if role == "agent" else get(row, "customer_name"))
            body = _text(("text", get(row, "body")))
            if body:
                t["messages"].append(_msg(role, body, name, "", True, get(row, "created")))
        else:
            cm = _text(("text", get(row, "customer_message")))
            ar = _text(("text", get(row, "agent_reply")))
            if cm:
                t["messages"].append(_msg("customer", cm, get(row, "customer_name"), get(row, "customer_email"), True, get(row, "created")))
            if ar:
                t["messages"].append(_msg("agent", ar, get(row, "agent_name"), "", True, get(row, "created")))
    for tid in order:
        _fill_parties(by_id[tid])
        tickets.append(by_id[tid])
    return tickets


# ------------------------------------------------------------- dispatch

def detect_format(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".mbox":
        return "mbox"
    head = _read_text(path)[:200000]
    stripped = head.lstrip()
    if ext in (".csv", ".tsv") or (ext not in (".json", ".jsonl", ".ndjson", ".txt", ".md") and "," in head.split("\n", 1)[0]
                                   and not stripped.startswith(("{", "[", "From "))):
        first = next(csv.reader(io.StringIO(head.split("\n", 1)[0])), [])
        return "gorgias_tickets_csv" if is_gorgias_tickets_header([h.strip() for h in first]) else "csv"
    if stripped.startswith("From ") and re.search(r"(?m)^(Subject|Message-ID|From):", head):
        return "mbox"
    if stripped.startswith(("{", "[")):
        if not re.match(r'^[\[{]\s*["\[{\]}]', stripped):
            return "transcript"
        if '"conversation_parts"' in head or '"part_type"' in head:
            return "intercom_json"
        if '"_embedded"' in head or '"createdBy"' in head:
            return "helpscout_json"
        if '"from_agent"' in head or '"stripped_text"' in head or '"body_text"' in head:
            return "gorgias_api"
        if '"requester_id"' in head or '"plain_body"' in head or '"html_body"' in head or '"author_id"' in head:
            return "zendesk_json"
        raise IngestError("JSON file, but not a shape this script knows. Pass --format, or convert to CSV and use --map")
    return "transcript"


def ingest(path, fmt="auto", mapping=None, agent_emails=(), agent_domains=(), agent_names=(), ticket_id=None,
           meta=None, label=None):
    if not os.path.isfile(path):
        raise IngestError("file not found: %s" % path)
    if fmt == "auto":
        fmt = detect_format(path)
    if fmt == "gorgias_api":
        tickets = parse_gorgias_api(path)
    elif fmt == "gorgias_tickets_csv":
        tickets = parse_gorgias_tickets_csv(path)
    elif fmt == "zendesk_json":
        tickets = parse_zendesk_json(path, ticket_id)
    elif fmt == "helpscout_json":
        tickets = parse_helpscout_json(path, ticket_id)
    elif fmt == "intercom_json":
        tickets = parse_intercom_json(path)
    elif fmt == "mbox":
        tickets = parse_mbox(path, agent_emails, agent_domains, label)
    elif fmt in ("transcript", "paste"):
        tickets = parse_text(path, agent_names, fmt)
    elif fmt == "csv":
        tickets = parse_csv(path, mapping)
    else:
        raise IngestError("unknown format: %s. Formats: %s" % (fmt, ", ".join(FORMATS)))
    if fmt in ("transcript", "paste") and tickets:
        fmt = "paste" if all(t["source_format"] == "paste" for t in tickets) else "transcript"
    if meta:
        join_meta(tickets, parse_gorgias_tickets_csv(meta))
    for t in tickets:
        t["messages"] = [m for m in t["messages"] if (m.get("text") or "").strip()]
    return fmt, tickets


def join_meta(tickets, meta_tickets):
    """Add ticket-level fields from a Gorgias ticket CSV to tickets that came with message text."""
    by = dict((m["ticket_id"], m) for m in meta_tickets)
    n = 0
    for t in tickets:
        m = by.get(t["ticket_id"])
        if not m:
            continue
        n += 1
        for k in ("fields", "stats"):
            t[k] = m.get(k) or {}
        for k in ("subject", "channel", "created", "tags"):
            if not t.get(k):
                t[k] = m.get(k)
        for k in ("customer", "agent"):
            if not (t.get(k) or {}).get("name"):
                t[k] = m.get(k) or {}
    return n


def summary(fmt, tickets):
    roles = {"customer": 0, "agent": 0, "unknown": 0}
    internal = 0
    with_reply = 0
    for t in tickets:
        has = False
        for m in t["messages"]:
            if not m.get("public", True):
                internal += 1
                continue
            roles[m["role"] if m["role"] in roles else "unknown"] += 1
            has = has or m["role"] == "agent"
        with_reply += 1 if has else 0
    return {"format": fmt, "tickets": len(tickets), "tickets_with_agent_reply": with_reply,
            "customer_messages": roles["customer"], "agent_replies": roles["agent"],
            "sender_unknown": roles["unknown"], "internal_notes": internal}


def parse_map(items):
    out = {}
    for it in items or []:
        if "=" not in it:
            raise IngestError("--map takes field=column, got: %s" % it)
        k, v = it.split("=", 1)
        out[k.strip()] = v.strip().strip('"')
    return out


def add_args(ap):
    ap.add_argument("--format", default="auto", choices=["auto"] + FORMATS)
    ap.add_argument("--map", action="append", default=[], metavar="FIELD=COLUMN", help="generic CSV column mapping, repeatable")
    ap.add_argument("--agent-email", default="", help="MBOX: comma-separated addresses your team sends from")
    ap.add_argument("--agent-domain", default="", help="MBOX: comma-separated domains your team sends from")
    ap.add_argument("--agent-names", default="", help="transcript: comma-separated names of your agents")
    ap.add_argument("--label", default=None, help="MBOX: only messages with this Gmail label")
    ap.add_argument("--ticket-id", default=None, help="ID to use when the file holds one ticket's comments or threads")
    ap.add_argument("--meta", default=None, help="a Gorgias ticket CSV to join by ticket ID for tags, channel and custom fields")


def from_args(a):
    return ingest(a.export, a.format, parse_map(a.map), a.agent_email.split(","), a.agent_domain.split(","),
                  a.agent_names.split(","), a.ticket_id, a.meta, a.label)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Normalize a helpdesk export. Prints counts only.")
    ap.add_argument("export")
    add_args(ap)
    ap.add_argument("--columns", action="store_true", help="print the CSV column names and stop (no ticket content)")
    ap.add_argument("--raw-out", default=None, help="write the raw normalized JSONL here. It holds personal data: "
                                                     "prefer prepare.py, which never writes it")
    a = ap.parse_args(argv)
    try:
        if a.columns:
            header, rows = read_csv_rows(a.export)
            print(json.dumps({"columns": header, "rows": len(rows),
                              "gorgias_ticket_export": is_gorgias_tickets_header(header)}, indent=2))
            return
        fmt, tickets = from_args(a)
    except IngestError as e:
        c.die(str(e))
    if a.raw_out:
        c.write_jsonl(a.raw_out, tickets)
    print(json.dumps(summary(fmt, tickets), indent=2))


if __name__ == "__main__":
    main()
