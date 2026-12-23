#!/usr/bin/env python3
"""Ticket audit: count what can be counted, then join the counts with the reading.

    audit.py draft --dir OUT [--business NAME]   counts from tickets.redacted.jsonl -> audit.draft.json
                                                 and a starter audit.coding.json (never overwritten)
    audit.py build --dir OUT                     audit.coding.json + the counts -> audit.json

The draft is everything a script can count: the ticket mix by the customer's first request, replies that reuse
a paragraph, customers writing again, delivery times customers quote, values the team states, decision words.
The coding file is the reading: the ticket type where the script was unsure, the steps the team takes, which
findings lead, the decisions for the owner. Every count in audit.json is the length of a list of ticket IDs,
and every quote is checked against the ticket it names. Standard library only.
"""

import argparse
import collections
import difflib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sv_common as c  # noqa: E402

VERSION = 1
WEBSITE = "frontlinesupport.ai"
REUSE_THRESHOLD = 0.8
REUSE_MIN_WORDS = 8
MIN_TICKETS = 20
SMALL_SAMPLE = 40
MAX_BARS = 8
MAX_REUSED_BARS = 8
SECTION_IDS = ("mix", "reused", "paths", "outcomes", "next")
TRACKS = {"mix": "What customers write in about", "reused": "What is already written", "paths": "How the team decides",
          "outcomes": "Where the answer changes", "next": "What to do with this"}

TID_RE = re.compile(r"\bT-\d{4,}\b")
REF_RE = re.compile(r"\[(T-\d{4,}(?:\s*,\s*T-\d{4,})*)\]")
CQUOTE_RE = re.compile("\u201c([^\u201c\u201d]*)\u201d")
SQUOTE_RE = re.compile(r'"([^"\n]{2,})"')
NUM_RE = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")
WORD_NUM = {"two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
            "ten": "10", "eleven": "11", "twelve": "12"}
WORD_NUM_RE = re.compile(r"(?i)\b(%s)\b" % "|".join(WORD_NUM))
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")

# What the audit never says. The owner's refund rules are the owner's: a refund given because a customer
# mentioned their bank, or a reply that deals with a public review, is deliberate and is not a finding.
BANNED_TOPICS = [
    ("audit.bank_dispute", r"(?i)\bcharge[- ]?backs?\b|\bdisput(?:e|es|ed|ing)\b|\b(?:their|his|her|my|the) bank\b|\bcard (?:issuer|company)\b|\bpaypal (?:claim|case)\b"),
    ("audit.review_handling", r"(?i)\btrust ?pilot\b|\bbbb\b|\bbetter business bureau\b|\b(?:google|yelp|facebook|public|online|bad|negative|positive|one[- ]star|1[- ]star|five[- ]star|5[- ]star|star) reviews?\b"
                              r"|\breviews? (?:site|platform|page)s?\b|\b(?:leave|leaving|left|post|posted|write|wrote|remove|removed|delete|deleted|change|changed|update|updated) (?:a|an|the|their|your|his|her|my|us a) (?:\w+ )?review\b"
                              r"|\breview (?:in exchange|for a refund|for refund)\b"),
]
# Lectures about how replies read are not findings, and neither is consultant filler.
BANNED_WORDS = [
    "best practice", "best practices", "sign-off", "sign-offs", "signoff", "tone of voice", "empathy", "empathetic", "delve", "leverage",
    "leverages", "seamless", "seamlessly", "robust", "unlock", "unlocks", "elevate", "game-changer", "game changer", "pain point",
    "pain points", "streamline", "streamlined", "customer journey", "crucial", "holistic", "synergy", "low-hanging fruit", "actionable",
    "world-class", "cutting-edge", "supercharge", "revolutionize", "revolutionise", "furthermore", "moreover", "in today's",
    "inconsistent", "inconsistency", "inconsistencies", "sloppy", "careless", "mistake", "mistakes", "failure", "failures", "failed to",
]
BANNED_CHARS = [("audit.em_dash", "\u2014", "an em dash"), ("audit.middle_dot", "\u00b7", "a middle dot"),
                ("audit.middle_dot", "\u2022", "a bullet dot"), ("audit.ellipsis_char", "\u2026", "a one-character ellipsis (write three dots)")]
MONEY_RE = re.compile(r"[$\u20ac\u00a3]\s?\d")

LIMITS = {"title": 185, "subtitle": 260, "kpi.value": 14, "kpi.label": 90, "finding.head": 70, "finding.body": 280, "finding.detail": 230,
          "fact.head": 80, "fact.body": 240, "fact.quote": 150, "step.label": 52, "step.text": 210, "step.count_label": 30,
          "note": 380, "takeaway": 280, "decision.question": 110, "decision.shows": 200, "narrow.request": 50, "narrow.sub": 50,
          "narrow.text": 470, "mismatch.customer": 190, "mismatch.team": 330, "box.heading": 40, "box.text": 280, "reason.label": 44,
          "reason.text": 170, "outcome.label": 40, "heading": 90, "sub": 110, "reused.label": 100, "type.label": 40}
QUOTE_MAX = 230
QUOTE_MIN_WORDS = 3


class Problems(object):
    def __init__(self):
        self.items = []

    def add(self, rule, where, msg, quote=""):
        self.items.append({"rule": rule, "where": where, "message": msg, "quote": (quote or "")[:160]})

    def __bool__(self):
        return bool(self.items)

    __nonzero__ = __bool__


# ------------------------------------------------------------------ tickets

def load_tickets(dirpath):
    p = os.path.join(dirpath, "tickets.redacted.jsonl")
    if not os.path.exists(p):
        c.die("not found: %s. Run prepare.py first." % p)
    return [t for t in c.read_jsonl(p) if not t.get("holdout")]


def texts(t, role=None):
    out = []
    for m in t.get("messages", []):
        if m.get("withheld") or not m.get("public", True):
            continue
        if role in (None, "any") or m.get("role") == role:
            out.append(m.get("text") or "")
    return out


def first_reply(t):
    a = texts(t, "agent")
    return a[0] if a else ""


def fmt_share(n, total):
    if not total:
        return "0"
    s = "%.1f" % (100.0 * n / total)
    return s[:-2] if s.endswith(".0") else s


def period_of(tickets):
    days = sorted(set(str(m.get("created") or "")[:10] for t in tickets for m in t.get("messages", [])
                      if m.get("role") == "agent" and re.match(r"\d{4}-\d{2}-\d{2}", str(m.get("created") or ""))))
    if not days:
        return {"first": "", "last": "", "text": ""}
    a, b = days[0], days[-1]
    ya, ma, da = int(a[:4]), int(a[5:7]), int(a[8:10])
    yb, mb, db = int(b[:4]), int(b[5:7]), int(b[8:10])
    if a == b:
        text = "%d %s %d" % (da, MONTHS[ma - 1], ya)
    elif (ya, ma) == (yb, mb):
        text = "%d to %d %s %d" % (da, db, MONTHS[mb - 1], yb)
    elif ya == yb:
        text = "%d %s to %d %s %d" % (da, MONTHS[ma - 1], db, MONTHS[mb - 1], yb)
    else:
        text = "%d %s %d to %d %s %d" % (da, MONTHS[ma - 1], ya, db, MONTHS[mb - 1], yb)
    return {"first": a, "last": b, "text": text}


# -------------------------------------------------------------- ticket type

def first_request(t, types):
    """The type of the customer's first request, and whether the script is sure.

    Only the subject, the contact-reason fields and the first customer message are read: the audit sorts a
    ticket by what the customer asked for first. A mention of a bank or a card dispute never sets the type.
    Sure means exactly one type matched.
    """
    meta = " \n ".join([t.get("subject") or "", " ".join(t.get("tags") or []),
                        " ".join(str(v) for k, v in (t.get("fields") or {}).items()
                                 if re.search(r"(?i)reason|intent|topic|category|type of|issue", k) and not re.search(r"(?i)customer type", k))])
    cust = texts(t, "customer")
    first = cust[0] if cust else ""
    hay = re.sub(r"\s+", " ", c.straight(" \n ".join([meta, first]))).lower()
    thin = len(c.words(first)) < 4
    if thin:
        hay = re.sub(r"\s+", " ", c.straight(" \n ".join([meta] + cust))).lower()
    hits = []
    strong = None
    for ty in types:
        if ty["id"] == "dispute":
            continue
        if strong is None and any(re.search(p, hay) for p in ty.get("strong", [])):
            strong = ty["id"]
        if any(re.search(p, hay) for p in ty["patterns"]):
            hits.append(ty["id"])
    if strong:
        return strong, len(hits) <= 1 and not thin, hits
    if not hits:
        return "other", False, []
    return hits[0], len(hits) == 1 and not thin, hits


def type_labels():
    labels = collections.OrderedDict()
    for ty in c.rules()["ticket_types"]:
        if ty["id"] != "dispute":
            labels[ty["id"]] = ty["label"]
    labels["product_question"] = "Product question"
    labels["other"] = "Other"
    return labels


# ---------------------------------------------------------- reused replies

_MONTH_WORDS = "jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"


def norm_reply(text):
    """A reply with everything that changes from ticket to ticket removed: names, dates, numbers, greeting."""
    t = (text or "").lower()
    t = re.sub(r"\[[a-z_0-9]+\]", " ", t)
    t = re.sub(r"^\s*(?:hi|hello|hey|dear|good (?:morning|afternoon|evening))[^,\n]*,", " ", t)
    t = re.sub(r"(?:best|kind|warm) regards,?|warmly,?", " ", t)
    t = re.sub(r"\b(?:%s)\.? ?\d+|\d+" % _MONTH_WORDS, " ", t)
    t = re.sub(r"[^a-z ]", " ", t)
    return " ".join(t.split())


_VARY = [("percent", re.compile(r"(?<![\d.])(\d{1,3}) ?%"), lambda m: "%s%%" % m.group(1)),
         ("time", re.compile(r"(?i)(?<![\d.])(\d{1,3}(?:\s?(?:-|\u2013|to)\s?\d{1,3})?)[\s-]?(business |working )?(day|hour|week|month)s?\b"),
          lambda m: "%s %s%ss" % (re.sub(r"\s?(?:-|\u2013|to)\s?", "-", m.group(1)), (m.group(2) or "").lower(), m.group(3).lower())),
         ("amount", re.compile(r"([$\u20ac\u00a3])\s?(\d+(?:\.\d\d)?)"), lambda m: m.group(1) + m.group(2))]


def reused_replies(tickets, threshold=REUSE_THRESHOLD):
    """Group agent replies whose wording matches. A paragraph is reused when its group spans two tickets or more.

    Greedy: each reply joins the group whose first reply it matches best, if the match is at least the
    threshold, and starts a new group otherwise. Order is file order, so the result is the same on every run.
    """
    msgs = []
    for t in tickets:
        k = 0
        for m in t.get("messages", []):
            if m.get("role") != "agent" or m.get("withheld") or not m.get("public", True) or not (m.get("text") or "").strip():
                continue
            k += 1
            msgs.append((t["id"], k, m["text"], norm_reply(m["text"])))
    groups = []
    sm = difflib.SequenceMatcher(None, "", "", autojunk=False)
    for tid, k, raw, n in msgs:
        best, bs = None, 0.0
        bag = collections.Counter(n.split())
        size = sum(bag.values())
        if size >= REUSE_MIN_WORDS:
            sm.set_seq2(n)
            for g in groups:
                # cheap test first: replies that match on 80% of their characters share most of their words
                if g["short"] or 2.0 * sum((bag & g["bag"]).values()) / (size + g["size"]) < 0.5:
                    continue
                sm.set_seq1(g["rep"])
                if sm.real_quick_ratio() < threshold or sm.quick_ratio() < threshold:
                    continue
                s = sm.ratio()
                if s > bs:
                    best, bs = g, s
        if best is not None and bs >= threshold:
            best["items"].append((tid, k, raw))
        else:
            groups.append({"rep": n, "items": [(tid, k, raw)], "short": size < REUSE_MIN_WORDS, "bag": bag, "size": size})
    multi = [g for g in groups if not g["short"] and len(set(i[0] for i in g["items"])) >= 2]
    multi.sort(key=lambda g: (-len(g["items"]), g["items"][0][0], g["items"][0][1]))
    clusters = []
    for i, g in enumerate(multi):
        tids = []
        for tid, k, raw in g["items"]:
            if tid not in tids:
                tids.append(tid)
        varying = []
        for kind, rx, fmt in _VARY:
            vals = collections.OrderedDict()
            for tid, k, raw in g["items"]:
                for m in rx.finditer(raw):
                    v = fmt(m)
                    vals.setdefault(v, [])
                    if tid not in vals[v]:
                        vals[v].append(tid)
            partial = [(v, ids) for v, ids in vals.items() if len(ids) < len(tids)]
            if len(partial) >= 2:
                partial.sort(key=lambda x: (-len(x[1]), x[0]))
                varying.append({"kind": kind, "values": [{"value": v, "n": len(ids), "tickets": ids} for v, ids in partial]})
        clusters.append({"id": "P%02d" % (i + 1), "replies": len(g["items"]), "tickets": tids,
                         "first_reply_tickets": [tid for tid, k, raw in g["items"] if k == 1],
                         "sample": {"ticket": g["items"][0][0], "text": g["items"][0][2]}, "varying": varying})
    first = []
    for cl in clusters:
        for tid in cl["first_reply_tickets"]:
            if tid not in first:
                first.append(tid)
    any_ = []
    for cl in clusters:
        for tid in cl["tickets"]:
            if tid not in any_:
                any_.append(tid)
    return {"threshold": threshold, "replies": len(msgs), "replies_reused": sum(cl["replies"] for cl in clusters),
            "paragraphs": len(clusters), "first_reply_reused": sorted(first), "any_reply_reused": sorted(any_), "clusters": clusters}


# ---------------------------------------------------- candidates for reading

CUSTOMER_AGAIN = [
    r"\b(?:e-?mailed|wrote|written|messaged|contacted|reached out|sent (?:an?|you|\d+|two|three|several|multiple|many) (?:e-?mails?|messages?|requests?))\b[^.?!\n]{0,90}"
    r"\b(?:already|before|twice|times|ago|last week|yesterday|no (?:reply|response|answer)|(?:haven't|have not|never|didn't|did not) (?:received?|heard|gotten|got))",
    r"\b(?:second|third|2nd|3rd|fourth|4th|another) (?:time|e-?mail|message|attempt|request)\b",
    r"\b(?:haven't|have not|never|didn't|did not|not) (?:heard (?:back|anything|from)|received (?:a|any|an) (?:reply|response|answer)|gotten (?:a|any) (?:reply|response)|got (?:a|any) (?:reply|response))",
    r"\bno (?:reply|response|answer) (?:yet|from|to my|so far)\b|\b(?:no one|nobody) (?:has |ever )?(?:replied|responded|answered|got back|gotten back)\b",
    r"\b(?:any|anymore|any more|an) updates?\b|\bupdate on this\b|\blook into this again\b|\b(?:enquired|inquired|asked|requested|e-?mailed|wrote) (?:previously|earlier|before|already)\b|\bpreviously (?:enquired|asked|e-?mailed|wrote|contacted)\b"
    r"|\bthanks? (?:you )?for the (?:e-?mail|update|reply|response)\b|\bstill (?:haven't|have not|do not have|don't have|not|no|waiting)\b|\bi (?:have )?sent an e-?mail\b",
    r"\bfollow(?:ing)? up (?:on|to|again|with)\b|\bas (?:i )?(?:mentioned|said|stated) (?:before|earlier|in my (?:last|previous))\b|\bmy (?:last|previous|earlier|first) (?:e-?mail|message|request)\b"
    r"|\b(?:asking|writing|e-?mailing|contacting|messaging) (?:you )?(?:again|once more)\b|\bemailed on\b|\bi (?:e-?mailed|wrote|messaged) (?:you )?(?:on|last|yesterday|\d)",
]
AGENT_AGAIN = [
    r"\bas (?:mentioned|stated|noted|explained|shared|advised) (?:in|on) (?:my|our) (?:previous|earlier|last)\b",
    r"\b(?:my|our) (?:previous|earlier|last) (?:e-?mail|message|reply|response)\b",
    r"\b(?:sorry|apolog\w+) for the (?:late|delayed|delay in) (?:reply|response|responding|getting back)",
    r"\breplied to you (?:on|in) another thread\b|\bas previously (?:mentioned|stated|advised|explained)\b|^hi again\b|\bthanks? (?:you )?for following up\b",
]
DURATION_RE = re.compile(r"(?i)\b(next[- ]day|same[- ]day|overnight|\d{1,3}\s?(?:-|\u2013|to)\s?\d{1,3}|\d{1,3})(?:[\s-]?(business |working )?(day|hr|hour|week|month)s?\b)?")
PROMISE_CUSTOMER = r"(?i)\b(?:site|website|page|said|says|say|promis|advertis|told|stat(?:es|ed)|guarantee|estimat|supposed|expected|was meant)\w*"
PROMISE_TEAM = r"(?i)\b(?:deliver|arriv|ship|dispatch|transit|takes?|processing|respond|reply|within)\w*"


def _duration_values(sentence):
    out = []
    for m in DURATION_RE.finditer(sentence):
        head = m.group(1).lower()
        unit = (m.group(3) or "").lower()
        if not unit and not re.match(r"next|same|overnight", head):
            continue
        if unit == "hr":
            unit = "hour"
        num = re.sub(r"\s?(?:-|\u2013|to)\s?", "-", head)
        if re.match(r"next|same|overnight", num):
            v = num.replace("-", " ")
        else:
            v = "%s %s%ss" % (num, (m.group(2) or "").lower(), unit)
        if v not in out:
            out.append(v)
    return out


def candidates(tickets):
    """Sentences worth reading, by ticket. These are hints: the reading decides what each one means."""
    again, promised, team_times = [], [], []
    for t in tickets:
        hit = None
        for text in texts(t, "customer"):
            for s in c.sentences(text):
                if any(re.search(p, c.straight(s).lower()) for p in CUSTOMER_AGAIN):
                    hit = {"ticket": t["id"], "role": "customer", "sentence": c.norm_ws(s)[:260]}
                    break
            if hit:
                break
        if not hit:
            for text in texts(t, "agent"):
                for s in c.sentences(text):
                    if any(re.search(p, c.straight(s).lower()) for p in AGENT_AGAIN):
                        hit = {"ticket": t["id"], "role": "agent", "sentence": c.norm_ws(s)[:260]}
                        break
                if hit:
                    break
        if hit:
            again.append(hit)
        for role, ctx, bucket in (("customer", PROMISE_CUSTOMER, promised), ("agent", PROMISE_TEAM, team_times)):
            for text in texts(t, role):
                for s in c.sentences(text):
                    if not re.search(ctx, s):
                        continue
                    vals = _duration_values(s)
                    if vals:
                        bucket.append({"ticket": t["id"], "values": vals, "sentence": c.norm_ws(s)[:260]})
    pct = collections.OrderedDict()
    for t in tickets:
        for text in texts(t, "agent"):
            for s in c.sentences(text):
                for m in re.finditer(r"(?<![\d.])(\d{1,3}) ?%", s):
                    v = pct.setdefault(m.group(1) + "%", {"value": m.group(1) + "%", "tickets": [], "sentence": c.norm_ws(s)[:260]})
                    if t["id"] not in v["tickets"]:
                        v["tickets"].append(t["id"])
    pcts = sorted(pct.values(), key=lambda v: (-len(v["tickets"]), v["value"]))
    for v in pcts:
        v["n"] = len(v["tickets"])
    return {"writing_again": again, "times_customers_quote": promised, "times_the_team_states": team_times, "percentages_the_team_states": pcts}


def stated_facts(tickets):
    import facts
    data = facts.build(tickets)
    out = []
    for tp in data["topics"]:
        out.append({"topic": tp["label"], "more_than_one_answer": tp["conflict"],
                    "values": [{"value": v["value"], "n": v["n"], "tickets": v["refs"],
                                "sentence": (v["examples"][0]["quote"] if v["examples"] else "")} for v in tp["values"]]})
    return out


def decision_words(tickets):
    import decisions
    return [{"ticket": r["ticket"], "words": r["matched"], "reason_sentences": r["reason_sentences"][:2]} for r in decisions.candidates(tickets)]


def draft(tickets, business=""):
    types = c.rules()["ticket_types"]
    labels = type_labels()
    of = collections.OrderedDict()
    for t in tickets:
        ty, sure, hits = first_request(t, types)
        of[t["id"]] = {"type": ty, "sure": sure, "also": [h for h in hits if h != ty]}
    mix = collections.Counter(v["type"] for v in of.values())
    reused = reused_replies(tickets)
    d = collections.OrderedDict()
    d["version"] = VERSION
    d["how"] = ("Counts from the script. Read tickets.redacted.jsonl in full, then fill audit.coding.json as "
                "references/audit-schema.md describes, and run audit.py build. Do not edit this file.")
    d["brand"] = business
    d["tickets"] = len(tickets)
    d["replies"] = reused["replies"]
    d["customer_messages"] = sum(len(texts(t, "customer")) for t in tickets)
    d["period"] = period_of(tickets)
    d["small_sample"] = len(tickets) < SMALL_SAMPLE
    d["types"] = {"labels": dict((k, labels[k]) for k in labels if mix.get(k)),
                  "guess": [{"id": k, "label": labels[k], "n": n} for k, n in sorted(mix.items(), key=lambda kv: (kv[0] == "other", -kv[1], kv[0]))],
                  "unsure": [k for k, v in of.items() if not v["sure"]],
                  "of": of}
    d["reused"] = reused
    d["candidates"] = candidates(tickets)
    d["values_the_team_states"] = stated_facts(tickets)
    d["decision_words"] = decision_words(tickets)
    return d


def coding_skeleton(d):
    """The file the reading fills in. The script's guess at each ticket type is the starting point."""
    return collections.OrderedDict([
        ("how", "Fill this in from your reading of tickets.redacted.jsonl. Schema, limits and a worked example: references/audit-schema.md."),
        ("brand", d["brand"]),
        ("business", "ecom"),
        ("types", {"labels": d["types"]["labels"], "of": collections.OrderedDict((k, v["type"]) for k, v in d["types"]["of"].items())}),
        ("counts", []),
        ("evidence", []),
        ("cover", {}),
        ("summary", {"title": "", "kpis": [], "findings": []}),
        ("mix", {"title": "", "note": "", "facts_heading": "", "facts": [], "takeaway": ""}),
        ("reused", {"title": "", "labels": {}, "note": "", "mismatch": [], "takeaway": ""}),
        ("paths", {"title": "", "paths": [], "takeaway": ""}),
        ("outcomes", {"title": "", "groups": [], "narrow": [], "takeaway": ""}),
        ("next", {"title": "", "decisions": [], "boxes": []}),
    ])


# ------------------------------------------------------------------- text

def plain(text):
    """Rich text with the ticket references and bold marks removed."""
    return REF_RE.sub("", (text or "")).replace("**", "")


def refs_in(text):
    out = []
    for m in REF_RE.finditer(text or ""):
        for x in TID_RE.findall(m.group(1)):
            out.append(x)
    return out


def quotes_in(text):
    """(quote, ticket) for each curly-quoted span. The ticket is the first reference after the quote, else the last before it."""
    text = text or ""
    refs = [(m.start(), TID_RE.findall(m.group(1))) for m in REF_RE.finditer(text)]
    out = []
    for m in CQUOTE_RE.finditer(text):
        after = [ids for pos, ids in refs if pos >= m.end()]
        before = [ids for pos, ids in refs if pos < m.start()]
        tid = after[0][0] if after else (before[-1][-1] if before else None)
        out.append((m.group(1), tid))
    return out


def quote_core(q):
    q = c.norm_ws(q)
    q = re.sub(r"^\.\.\.\s*", "", q)
    q = re.sub(r"\s*\.\.\.$", "", q)
    return q


def quote_in_ticket(q, t, role=None):
    core = quote_core(q)
    if not core:
        return False
    return any(core in c.norm_ws(x) for x in texts(t, role))


def numbers_in(text):
    """Number tokens outside quotes and ticket references, digits and the words two to twelve."""
    s = CQUOTE_RE.sub(" ", REF_RE.sub(" ", text or ""))
    s = TID_RE.sub(" ", s)
    out = [m.group(0) for m in NUM_RE.finditer(s)]
    out += [WORD_NUM[m.group(1).lower()] for m in WORD_NUM_RE.finditer(s)]
    return out


def norm_num(x):
    s = str(x)
    if re.match(r"^\d+\.0+$", s):
        s = s.split(".")[0]
    return s


def check_text(P, where, text, by_id, kind=None, quote_numbers=None, role=None):
    """Everything that can be checked on one piece of written text, apart from its numbers."""
    if not isinstance(text, str):
        P.add("audit.not_text", where, "Expected text here.")
        return
    limit = LIMITS.get(kind or "")
    if limit and len(plain(text)) > limit:
        P.add("audit.too_long", where, "%d characters, the page holds %d. Shorten it." % (len(plain(text)), limit), text)
    for rule, ch, name in BANNED_CHARS:
        if ch in text:
            P.add(rule, where, "Has %s." % name, text)
    if c.EMOJI_RE.search(text):
        P.add("audit.emoji", where, "Has an emoji. Pick a quote without one.", text)
    if "\u2013" in CQUOTE_RE.sub("", text):
        P.add("audit.en_dash", where, "Has an en dash outside a quote. Write \"to\" or a hyphen.", text)
    outside = CQUOTE_RE.sub(" ", text)
    for rule, rx in BANNED_TOPICS:
        m = re.search(rx, text)
        if m:
            P.add(rule, where, "The audit does not report on this. Remove it, and pick another quote if it is inside one.", m.group(0))
    low = " " + re.sub(r"\s+", " ", c.straight(outside).lower()) + " "
    for w in BANNED_WORDS:
        if re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(w), low):
            P.add("audit.banned_word", where, "\"%s\" is not a word this audit uses. Say what the tickets show." % w, text)
    if MONEY_RE.search(outside):
        P.add("audit.money", where, "A money amount outside a quote. The audit states no amounts of its own.", text)
    if c.PLACEHOLDER_RE.search(REF_RE.sub("", text)):
        P.add("audit.masked_word", where, "Shows a masked word like [NAME]. Start or end the quote somewhere else.", text)
    if text.count("\u201c") != text.count("\u201d"):
        P.add("audit.quote_marks", where, "Opening and closing quote marks do not pair up.", text)
    for tid in refs_in(text):
        if tid not in by_id:
            P.add("audit.unknown_ticket", where, "%s is not in tickets.redacted.jsonl." % tid, text)
    for q, tid in quotes_in(text):
        core = quote_core(q)
        if tid is None:
            P.add("audit.quote_no_ticket", where, "A quote with no ticket. Put [T-0000] after it.", q)
            continue
        if tid not in by_id:
            continue
        if len(c.words(core)) < QUOTE_MIN_WORDS:
            P.add("audit.quote_short", where, "A quote needs at least %d words." % QUOTE_MIN_WORDS, q)
        if len(core) > QUOTE_MAX:
            P.add("audit.quote_long", where, "Quote over %d characters. The audit shows a line, not a whole reply." % QUOTE_MAX, q)
        if not quote_in_ticket(q, by_id[tid], role):
            P.add("audit.quote_not_found", where, "Not found word for word in %s%s." % (tid, " (%s messages)" % role if role else ""), q)
        elif quote_numbers is not None:
            quote_numbers.update(norm_num(x) for x in NUM_RE.findall(core))
    for m in SQUOTE_RE.finditer(outside):
        core = c.norm_ws(m.group(1))
        if len(c.words(core)) >= 2 and not any(core in c.norm_ws(x) for t in by_id.values() for x in texts(t)):
            P.add("audit.quote_not_found", where, "Words in straight quotes must be in a ticket word for word.", core)


# ------------------------------------------------------------------ build

class Sets(object):
    """Named lists of ticket IDs. Every count in the audit is the length of one."""

    def __init__(self, P, tickets, type_of, reused):
        self.P = P
        self.by_id = collections.OrderedDict((t["id"], t) for t in tickets)
        self.order = dict((tid, i) for i, tid in enumerate(self.by_id))
        self.named = collections.OrderedDict()
        self.named["all"] = list(self.by_id)
        for tid, ty in type_of.items():
            self.named.setdefault("type:" + ty, []).append(tid)
        self.named["reused:first"] = list(reused["first_reply_reused"])
        self.named["reused:any"] = list(reused["any_reply_reused"])
        for cl in reused["clusters"]:
            self.named["reused:" + cl["id"]] = list(cl["tickets"])

    def sort(self, ids):
        return sorted(set(ids), key=lambda x: self.order.get(x, 10 ** 9))

    def ids(self, value, where):
        """A list of ticket IDs, or the name of a set."""
        if isinstance(value, str):
            if value not in self.named:
                self.P.add("audit.unknown_set", where, "No set named \"%s\". Define it under \"counts\" first, or use all, type:<id>, reused:first, reused:any, reused:P01." % value)
                return []
            return list(self.named[value])
        if not isinstance(value, list):
            self.P.add("audit.bad_tickets", where, "Expected a list of ticket IDs or a set name.")
            return []
        out = []
        for x in value:
            if x not in self.by_id:
                self.P.add("audit.unknown_ticket", where, "%s is not in tickets.redacted.jsonl." % x)
            elif x in out:
                self.P.add("audit.ticket_twice", where, "%s is listed twice." % x)
            else:
                out.append(x)
        return self.sort(out)

    def of(self, item, where, required=True):
        if "tickets" in item:
            return self.ids(item["tickets"], where)
        if "set" in item:
            return self.ids(item["set"], where)
        if required:
            self.P.add("audit.no_tickets", where, "Needs \"tickets\" (a list of IDs) or \"set\" (a name from counts). A count with no tickets behind it is a guess.")
        return []

    def define(self, spec, where):
        name = spec.get("name")
        if not name or not re.match(r"^[a-z0-9_]+$", str(name)):
            self.P.add("audit.bad_count", where, "A count needs a \"name\" in lower case letters, digits and underscores.")
            return
        if name in self.named:
            self.P.add("audit.bad_count", where, "The name \"%s\" is used twice." % name)
            return
        base = self.ids(spec["in"], where) if "in" in spec else list(self.by_id)
        if "tickets" in spec:
            ids = [x for x in self.ids(spec["tickets"], where) if x in base]
        elif "pattern" in spec:
            try:
                rx = re.compile(spec["pattern"], re.I)
            except re.error as e:
                self.P.add("audit.bad_count", where, "Pattern does not compile: %s" % e)
                return
            role = spec.get("role", "any")
            if role not in ("customer", "agent", "any"):
                self.P.add("audit.bad_count", where, "role is customer, agent or any.")
                return
            ids = []
            for tid in base:
                t = self.by_id[tid]
                hay = [first_reply(t)] if spec.get("first_reply") else texts(t, role)
                if any(rx.search(c.straight(x)) for x in hay) != bool(spec.get("absent")):
                    ids.append(tid)
        elif "all_of" in spec:
            parts = [set(self.ids(x, where)) for x in spec["all_of"]]
            ids = [x for x in base if all(x in p for p in parts)] if parts else []
        elif "any_of" in spec:
            parts = [set(self.ids(x, where)) for x in spec["any_of"]]
            ids = [x for x in base if any(x in p for p in parts)]
        elif "from" in spec:
            minus = set(x for s in spec.get("minus", []) for x in self.ids(s, where))
            ids = [x for x in self.ids(spec["from"], where) if x not in minus and x in base]
        else:
            self.P.add("audit.bad_count", where, "A count needs one of: tickets, pattern, all_of, any_of, from/minus.")
            return
        self.named[name] = self.sort(ids)


def _sorted_desc(items, key="n", label="label"):
    """Largest first. Anything called Other goes last. Ties keep the order they came in."""
    idx = dict((id(x), i) for i, x in enumerate(items))
    return sorted(items, key=lambda x: (str(x.get(label, "")).strip().lower() == "other", -x[key], idx[id(x)]))


def is_sorted_desc(items, key="n", label="label"):
    body = [x for x in items if str(x.get(label, "")).strip().lower() != "other"]
    others = [i for i, x in enumerate(items) if str(x.get(label, "")).strip().lower() == "other"]
    if others and others != [len(items) - 1]:
        return False
    return all(body[i][key] >= body[i + 1][key] for i in range(len(body) - 1))


def auto_label(cluster, all_clusters):
    """A line from the paragraph that the other paragraphs do not share."""
    others = " ".join(norm_reply(x["sample"]["text"]) for x in all_clusters if x["id"] != cluster["id"])
    best, score = None, None
    for s in c.sentences(cluster["sample"]["text"]):
        s = c.norm_ws(s)
        if c.PLACEHOLDER_RE.search(s) or c.EMOJI_RE.search(s) or "\u201c" in s or "\u201d" in s or "\u2014" in s:
            continue
        w = c.words(s)
        if len(w) < 5 or len(s) > 95:
            continue
        sc = (norm_reply(s) in others, abs(len(w) - 11))
        if score is None or sc < score:
            best, score = s, sc
    return "\u201c%s\u201d [%s]" % (best, cluster["sample"]["ticket"]) if best else ""


def source_line(brand, tickets, replies, period):
    when = " answered %s" % period if period else ""
    return ("Source: %d %s support tickets%s, with %d team replies. Personal data masked before reading. "
            "Counts are from the ticket text and quotes are exact." % (tickets, brand, when, replies))


def build(tickets, coding):
    """Returns (audit, problems). audit is None when there are problems."""
    P = Problems()
    by_id = collections.OrderedDict((t["id"], t) for t in tickets)
    N = len(tickets)
    if N < MIN_TICKETS:
        P.add("audit.too_few", "tickets", "%d tickets with replies. An audit needs at least %d." % (N, MIN_TICKETS))
        return None, P
    if not isinstance(coding, dict):
        P.add("audit.coding", "audit.coding.json", "Must be a JSON object.")
        return None, P
    known = set(["how", "brand", "business", "types", "counts", "evidence", "cover", "summary"]) | set(SECTION_IDS)
    for k in coding:
        if k not in known:
            P.add("audit.unknown_key", k, "Unknown key. Allowed: %s." % ", ".join(sorted(known)))
    brand = c.norm_ws(coding.get("brand") or "")
    if not brand or "[" in brand:
        P.add("audit.brand", "brand", "Set \"brand\" to the business name.")
    business = coding.get("business") or "ecom"
    if business not in ("ecom", "course"):
        P.add("audit.business", "business", "business is \"ecom\" or \"course\" (courses, coaching, memberships, communities).")

    # ---- ticket types
    types = coding.get("types") or {}
    labels = dict(type_labels())
    for k, v in (types.get("labels") or {}).items():
        if not re.match(r"^[a-z0-9_]+$", str(k)):
            P.add("audit.type_id", "types.labels." + str(k), "A type id is lower case letters, digits and underscores.")
        labels[k] = v
    labels["other"] = "Other"
    of = types.get("of") or {}
    type_of = collections.OrderedDict()
    missing = [tid for tid in by_id if tid not in of]
    if missing:
        P.add("audit.type_missing", "types.of", "%d tickets have no type, starting with %s. Every ticket gets one." % (len(missing), ", ".join(missing[:5])))
    for tid, ty in of.items():
        if tid not in by_id:
            P.add("audit.unknown_ticket", "types.of", "%s is not in tickets.redacted.jsonl." % tid)
        elif ty not in labels:
            P.add("audit.type_unknown", "types.of." + tid, "Type \"%s\" has no label under types.labels." % ty)
        else:
            type_of[tid] = ty
    for tid in missing:
        type_of[tid] = "other"
    quote_numbers = set()
    mix_counter = collections.Counter(type_of.values())
    for k in mix_counter:
        check_text(P, "types.labels." + k, labels.get(k, ""), by_id, "type.label")
    mix = [{"id": k, "label": labels.get(k, k), "n": n} for k, n in mix_counter.items()]
    mix.sort(key=lambda x: (x["id"] == "other", -x["n"], x["label"]))
    if len(mix) > MAX_BARS:
        keep = [x for x in mix if x["id"] != "other"][:MAX_BARS - 1]
        rest = [x for x in mix if x not in keep]
        mix = keep + [{"id": "other", "label": "Other", "n": sum(x["n"] for x in rest), "merged": [x["id"] for x in rest if x["id"] != "other"]}]
    for x in mix:
        x["share"] = fmt_share(x["n"], N)

    reused = reused_replies(tickets)
    S = Sets(P, tickets, type_of, reused)
    for i, spec in enumerate(coding.get("counts") or []):
        if not isinstance(spec, dict):
            P.add("audit.bad_count", "counts[%d]" % i, "Each count is an object.")
            continue
        S.define(spec, "counts[%d] %s" % (i, spec.get("name", "")))
    for i, ev in enumerate(coding.get("evidence") or []):
        check_text(P, "evidence[%d]" % i, ev, by_id, None, quote_numbers)
        if isinstance(ev, str) and not quotes_in(ev):
            P.add("audit.evidence", "evidence[%d]" % i, "An evidence line is an exact quote with its ticket: \u201c...\u201d [T-0000].")

    def T(where, text, kind, required=True, role=None):
        text = text if text is not None else ""
        if required and not str(text).strip():
            P.add("audit.missing", where, "Missing.")
            return ""
        if str(text).strip():
            check_text(P, where, text, by_id, kind, quote_numbers, role)
        return text.strip() if isinstance(text, str) else ""

    dropped = []
    period = period_of(tickets)
    replies = reused["replies"]
    audit = collections.OrderedDict()
    audit["version"] = VERSION
    audit["brand"] = brand
    audit["business"] = business
    audit["website"] = WEBSITE
    audit["tickets"] = N
    audit["replies"] = replies
    audit["period"] = period
    audit["small_sample"] = N < SMALL_SAMPLE
    audit["source"] = source_line(brand, N, replies, period["text"])
    sections = collections.OrderedDict()

    # ---- mix
    cm = coding.get("mix") or {}
    sec = collections.OrderedDict()
    sec["title"] = T("mix.title", cm.get("title"), "title")
    sec["heading"] = "What %d tickets were about" % N
    sec["sub"] = "Tickets by what the customer asked for first"
    sec["bars"] = mix
    sec["note"] = T("mix.note", cm.get("note"), "note", False)
    facts = []
    for i, f in enumerate(cm.get("facts") or []):
        w = "mix.facts[%d]" % i
        ids = S.of(f, w)
        if not ids:
            P.add("audit.empty", w, "No tickets behind this fact. Drop it.")
        facts.append({"n": len(ids), "tickets": ids, "head": T(w + ".head", f.get("head"), "fact.head"),
                      "body": T(w + ".body", f.get("body"), "fact.body", False), "quote": T(w + ".quote", f.get("quote"), "fact.quote", False)})
    if len(facts) > 4:
        P.add("audit.too_many", "mix.facts", "At most 4 facts fit. Keep the ones with the most tickets.")
    sec["facts_heading"] = T("mix.facts_heading", cm.get("facts_heading"), "heading", bool(facts))
    sec["facts_sub"] = T("mix.facts_sub", cm.get("facts_sub") or ("Counted in what customers and the team wrote" if facts else ""), "sub", False)
    sec["facts"] = _sorted_desc(facts, label="head")
    sec["takeaway"] = T("mix.takeaway", cm.get("takeaway"), "takeaway", False)
    sec["source_extra"] = "Ticket type is the customer's first request, read ticket by ticket."
    sections["mix"] = sec

    # ---- reused
    cr = coding.get("reused") or {}
    enough = reused["paragraphs"] >= 2 and reused["replies_reused"] >= 10 and reused["replies_reused"] * 10 >= replies
    wants = any(str(cr.get(k) or "").strip() for k in ("title", "note", "takeaway")) or cr.get("mismatch")
    if not enough:
        dropped.append({"section": "reused", "why": "%d of %d replies reuse a paragraph. Under 10 replies or under 10%% is too little to show." % (reused["replies_reused"], replies)})
        if wants:
            P.add("audit.thin_section", "reused", "Too few reused replies for this section (%d of %d). Empty it." % (reused["replies_reused"], replies))
    elif not str(cr.get("title") or "").strip():
        dropped.append({"section": "reused", "why": "Left out by the reading (no title)."})
    else:
        top_type = mix[0]["id"] if mix else ""
        sec = collections.OrderedDict()
        sec["title"] = T("reused.title", cr.get("title"), "title")
        sec["heading"] = "The paragraphs used most"
        shown = reused["clusters"][:MAX_REUSED_BARS]
        shown = [cl for cl in shown if cl["replies"] >= 3] or shown[:3]
        bars = []
        lab = cr.get("labels") or {}
        for k in lab:
            if k not in [cl["id"] for cl in shown]:
                P.add("audit.unknown_paragraph", "reused.labels." + k, "Not one of the paragraphs shown (%s)." % ", ".join(cl["id"] for cl in shown))
        for cl in shown:
            w = "reused.labels." + cl["id"]
            text = lab.get(cl["id"]) or auto_label(cl, reused["clusters"])
            text = T(w, text, "reused.label")
            for q, tid in quotes_in(text):
                if tid and tid not in cl["tickets"]:
                    P.add("audit.label_wrong_paragraph", w, "%s did not get this paragraph. Quote one of: %s." % (tid, ", ".join(cl["tickets"][:6])), q)
            in_top = sum(1 for tid in cl["tickets"] if type_of.get(tid) == top_type)
            bars.append({"id": cl["id"], "label": text, "n": cl["replies"], "tickets": cl["tickets"], "dark": in_top * 2 > len(cl["tickets"]),
                         "varying": cl["varying"]})
        sec["bars"] = _sorted_desc(bars)
        rest = reused["clusters"][len(shown):]
        sec["sub"] = T("reused.sub", cr.get("sub") or ("Replies that used each one, shown by a line from it. Dark bars went mostly to the biggest ticket type."
                                                      if any(b["dark"] for b in bars) and not all(b["dark"] for b in bars)
                                                      else "Replies that used each one, shown by a line from it."), "sub", False)
        first_top = [tid for tid in reused["first_reply_reused"] if type_of.get(tid) == top_type]
        sec["stats"] = {"replies_reused": reused["replies_reused"], "replies": replies, "paragraphs": reused["paragraphs"],
                        "tickets_first_reply_reused": len(reused["first_reply_reused"]), "top_type": top_type,
                        "top_type_tickets": mix[0]["n"] if mix else 0, "top_type_first_reply_reused": len(first_top),
                        "rest_paragraphs": len(rest), "rest_replies": sum(cl["replies"] for cl in rest),
                        "rest_min": min([cl["replies"] for cl in rest] or [0]), "rest_max": max([cl["replies"] for cl in rest] or [0])}
        sec["note"] = T("reused.note", cr.get("note"), "note", False)
        rows = []
        for i, r in enumerate(cr.get("mismatch") or []):
            w = "reused.mismatch[%d]" % i
            rows.append({"customer": T(w + ".customer", r.get("customer"), "mismatch.customer", role="customer"),
                         "team": T(w + ".team", r.get("team"), "mismatch.team")})
            if not quotes_in(r.get("customer") or ""):
                P.add("audit.no_quote", w + ".customer", "Quote the customer exactly, with the ticket.")
        if len(rows) > 3:
            P.add("audit.too_many", "reused.mismatch", "At most 3 rows.")
        sec["mismatch_heading"] = T("reused.mismatch_heading", cr.get("mismatch_heading") or ("Same paragraph, different question" if rows else ""), "heading", False)
        sec["mismatch_sub"] = T("reused.mismatch_sub", cr.get("mismatch_sub") or ("What the customer wrote and what was sent back" if rows else ""), "sub", False)
        sec["mismatch"] = rows
        sec["takeaway"] = T("reused.takeaway", cr.get("takeaway"), "takeaway", False)
        sec["source_extra"] = ("A reply counts as reused when at least %d%% of its wording matches a reply in another ticket, "
                               "after names, dates and numbers are removed." % int(round(REUSE_THRESHOLD * 100)))
        sections["reused"] = sec

    # ---- paths
    cp = coding.get("paths") or {}
    paths = []
    for i, p in enumerate(cp.get("paths") or []):
        w = "paths.paths[%d]" % i
        ids = S.of(p, w)
        steps = []
        for j, st in enumerate(p.get("steps") or []):
            ws = "%s.steps[%d]" % (w, j)
            sids = S.of(st, ws)
            outside = [x for x in sids if x not in ids]
            if outside:
                P.add("audit.step_outside", ws, "%s not among this path's tickets." % ", ".join(outside[:5]))
            if not sids and not str(st.get("count_label") or "").strip():
                P.add("audit.empty", ws, "No tickets show this step. Drop it, or give a count_label that says so.")
            text = T(ws + ".text", st.get("text"), "step.text")
            if text and not quotes_in(text):
                P.add("audit.no_quote", ws + ".text", "Each step shows the team's or the customer's exact words, with the ticket.")
            steps.append({"label": T(ws + ".label", st.get("label"), "step.label"), "n": len(sids), "tickets": sids,
                          "count_label": T(ws + ".count_label", st.get("count_label"), "step.count_label", False), "text": text})
        if len(ids) < 5:
            P.add("audit.thin_path", w, "%d tickets. A path needs at least 5 to be shown. Drop it." % len(ids))
        if not 3 <= len(steps) <= 5:
            P.add("audit.steps", w + ".steps", "A path has 3 to 5 steps (this one has %d). The audit shows how the decision is reached, not the whole playbook." % len(steps))
        paths.append({"heading": T(w + ".heading", p.get("heading"), "heading"), "n": len(ids), "tickets": ids, "steps": steps,
                      "note": T(w + ".note", p.get("note"), "note", False)})
    if len(paths) > 2:
        P.add("audit.too_many", "paths.paths", "At most 2 paths: the two request types with the most tickets where a decision is made.")
    if paths:
        sections["paths"] = collections.OrderedDict([("title", T("paths.title", cp.get("title"), "title")), ("paths", paths),
                                                     ("takeaway", T("paths.takeaway", cp.get("takeaway"), "takeaway", False))])
    else:
        dropped.append({"section": "paths", "why": "No decision path with at least 5 tickets and 3 steps."})
        if str(cp.get("title") or "").strip():
            P.add("audit.thin_section", "paths", "A title with no paths. Empty the section.")

    # ---- outcomes
    co = coding.get("outcomes") or {}
    groups = []
    for i, g in enumerate(co.get("groups") or []):
        w = "outcomes.groups[%d]" % i
        segs, seen = [], {}
        for label, ids in (g.get("outcomes") or {}).items():
            ids = S.ids(ids, "%s.outcomes.%s" % (w, label))
            for x in ids:
                if x in seen:
                    P.add("audit.outcome_twice", w, "%s is under \"%s\" and \"%s\". One outcome per ticket." % (x, seen[x], label))
                seen[x] = label
            if not ids:
                P.add("audit.empty", "%s.outcomes.%s" % (w, label), "No tickets. Drop this outcome.")
            segs.append({"label": T("%s.outcomes.%s" % (w, label), label, "outcome.label"), "n": len(ids), "tickets": ids})
        total = sum(s["n"] for s in segs)
        if total < 5 or len(segs) < 2:
            P.add("audit.thin_group", w, "%d tickets, %d outcomes. A group needs at least 5 tickets and 2 outcomes. Drop it." % (total, len(segs)))
        if len(segs) > 6:
            P.add("audit.too_many", w + ".outcomes", "At most 6 outcomes fit. Merge the smallest into \"Other\".")
        segs = _sorted_desc(segs)
        grp = collections.OrderedDict([("heading", T(w + ".heading", g.get("heading"), "heading")), ("n", total), ("outcomes", len(segs)),
                                       ("segments", segs)])
        rs = g.get("reasons") or {}
        rows = []
        for j, r in enumerate(rs.get("rows") or []):
            wr = "%s.reasons.rows[%d]" % (w, j)
            ids = S.of(r, wr)
            if not ids:
                P.add("audit.empty", wr, "No tickets. Drop this row.")
            rows.append({"label": T(wr + ".label", r.get("label"), "reason.label"), "n": len(ids), "tickets": ids,
                         "text": T(wr + ".text", r.get("text"), "reason.text", False)})
        if len(rows) > 5:
            P.add("audit.too_many", w + ".reasons.rows", "At most 5 rows.")
        if rows:
            grp["reasons"] = {"heading": T(w + ".reasons.heading", rs.get("heading"), "heading"),
                              "words_heading": T(w + ".reasons.words_heading", rs.get("words_heading") or "In the team's words", "sub"),
                              "n": len(set(x for r in rows for x in r["tickets"])), "rows": _sorted_desc(rows)}
        grp["note"] = T(w + ".note", g.get("note"), "note", False)
        groups.append(grp)
    if len(groups) > 2:
        P.add("audit.too_many", "outcomes.groups", "At most 2 groups.")
    narrow = []
    for i, r in enumerate(co.get("narrow") or []):
        w = "outcomes.narrow[%d]" % i
        text = T(w + ".text", r.get("text"), "narrow.text")
        if len(quotes_in(text)) < 2:
            P.add("audit.no_quote", w + ".text", "A request with more than one answer shows at least two exact quotes, each with its ticket.")
        narrow.append({"request": T(w + ".request", r.get("request"), "narrow.request"), "sub": T(w + ".sub", r.get("sub"), "narrow.sub", False), "text": text})
    if len(narrow) > 3:
        P.add("audit.too_many", "outcomes.narrow", "At most 3 rows.")
    will_merge = len(paths) == 1 and len(groups) == 1 and not narrow
    if groups or len(narrow) >= 2:
        sections["outcomes"] = collections.OrderedDict([
            ("title", T("outcomes.title", co.get("title"), "title", not will_merge)), ("groups", groups),
            ("narrow_heading", T("outcomes.narrow_heading", co.get("narrow_heading"), "heading", bool(narrow))), ("narrow", narrow),
            ("takeaway", T("outcomes.takeaway", co.get("takeaway"), "takeaway", False))])
    else:
        dropped.append({"section": "outcomes", "why": "No request type with at least 5 tickets and 2 different outcomes."})
        if str(co.get("title") or "").strip() or narrow:
            P.add("audit.thin_section", "outcomes", "Too little for this section: it needs a group, or two narrow requests. Empty it.")

    # ---- next
    cn = coding.get("next") or {}
    decisions = []
    for i, d in enumerate(cn.get("decisions") or []):
        w = "next.decisions[%d]" % i
        decisions.append({"question": T(w + ".question", d.get("question"), "decision.question"), "shows": T(w + ".shows", d.get("shows"), "decision.shows")})
        if d.get("question") and not str(d["question"]).strip().endswith("?"):
            P.add("audit.decision_question", w + ".question", "A decision for the owner is a question. The audit does not pick the answer.")
    if not 3 <= len(decisions) <= 5:
        P.add("audit.decisions", "next.decisions", "3 to 5 decisions for the owner (found %d)." % len(decisions))
    boxes = []
    for i, b in enumerate(cn.get("boxes") or []):
        w = "next.boxes[%d]" % i
        boxes.append({"heading": T(w + ".heading", b.get("heading"), "box.heading"), "text": T(w + ".text", b.get("text"), "box.text")})
    if len(boxes) > 2:
        P.add("audit.too_many", "next.boxes", "At most 2 boxes.")
    sections["next"] = collections.OrderedDict([
        ("title", T("next.title", cn.get("title"), "title")),
        ("decisions_heading", "%s decisions for the owner" % {3: "Three", 4: "Four", 5: "Five"}.get(len(decisions), str(len(decisions)))),
        ("decisions_sub", T("next.decisions_sub", cn.get("decisions_sub") or "Each one is answered more than one way in these tickets", "sub")),
        ("decisions", decisions), ("boxes", boxes),
        ("source_extra", "Made with the free support-audit skill by Frontline.")])

    # ---- pages
    order = [k for k in SECTION_IDS if k in sections]
    merged = ("paths" in sections and "outcomes" in sections and len(sections["paths"]["paths"]) == 1
              and len(sections["outcomes"]["groups"]) == 1 and not sections["outcomes"]["narrow"])
    page_of, page, n_track = {}, 2, 0
    pages = []
    for k in order:
        if merged and k == "outcomes":
            page_of[k] = page_of["paths"]
            pages[-1]["also"] = "outcomes"
            continue
        page += 1
        page_of[k] = page
        if k != "next":
            n_track += 1
        pages.append({"section": k, "page": page, "track": TRACKS[k] if k == "next" else "%d. %s" % (n_track, TRACKS[k])})
    audit["pages"] = pages
    audit["page_count"] = page

    # ---- cover and summary
    cc = coding.get("cover") or {}
    parts = ["What customers write in about"]
    if "reused" in sections:
        parts.append("how much of the answering is already written")
    if "paths" in sections:
        parts.append("how the team arrives at its decisions")
    if "outcomes" in sections:
        parts.append("where the same request gets a different answer")
    default_sub = (", ".join(parts[:-1]) + " and " + parts[-1] + ".") if len(parts) > 1 else parts[0] + "."
    audit["cover"] = collections.OrderedDict([
        ("kicker", "Support ticket audit"), ("title", "What %d support tickets uncovered at %s" % (N, brand)),
        ("subtitle", T("cover.subtitle", cc.get("subtitle") or default_sub, "subtitle")),
        ("line", "%d tickets%s, personal data masked" % (N, " answered " + period["text"] if period["text"] else ""))])
    cs = coding.get("summary") or {}
    kpis = []
    for i, k in enumerate(cs.get("kpis") or []):
        w = "summary.kpis[%d]" % i
        kpis.append({"value": T(w + ".value", k.get("value"), "kpi.value"), "label": T(w + ".label", k.get("label"), "kpi.label")})
    if not 2 <= len(kpis) <= 4:
        P.add("audit.kpis", "summary.kpis", "2 to 4 headline numbers (found %d)." % len(kpis))
    findings = []
    for i, f in enumerate(cs.get("findings") or []):
        w = "summary.findings[%d]" % i
        secid = f.get("section")
        if secid not in sections:
            P.add("audit.finding_section", w + ".section", "section is one of: %s. \"%s\" is not in this audit%s." % (
                ", ".join(order), secid, " (dropped: too little evidence)" if secid in SECTION_IDS else ""))
        findings.append({"head": T(w + ".head", f.get("head"), "finding.head"), "body": T(w + ".body", f.get("body"), "finding.body"),
                         "detail": T(w + ".detail", f.get("detail"), "finding.detail", False), "section": secid, "page": page_of.get(secid, 0)})
    if not 3 <= len(findings) <= 5:
        P.add("audit.findings", "summary.findings", "3 to 5 findings (found %d)." % len(findings))
    pg = [f["page"] for f in findings]
    if pg != sorted(pg):
        P.add("audit.findings_order", "summary.findings", "Findings follow the page order: %s." % ", ".join(order))
    audit["summary"] = collections.OrderedDict([("title", T("summary.title", cs.get("title"), "title")), ("kpis", kpis), ("findings", findings)])
    audit["sections"] = sections
    audit["merged"] = ["paths", "outcomes"] if merged else []
    audit["dropped"] = dropped

    # ---- the numbers the text may use
    reg = set(["0", "1"])

    def put(*vals):
        for v in vals:
            reg.add(norm_num(v))

    put(N, replies, audit["page_count"])
    put(*NUM_RE.findall(period["text"]))
    put(*range(1, audit["page_count"] + 1))
    for x in mix:
        put(x["n"], x["share"])
    put(len(mix), len([x for x in mix if x["id"] != "other"]))
    put(reused["replies_reused"], reused["paragraphs"], len(reused["first_reply_reused"]), len(reused["any_reply_reused"]),
        int(round(REUSE_THRESHOLD * 100)), fmt_share(reused["replies_reused"], replies), replies - reused["replies_reused"])
    for cl in reused["clusters"]:
        put(cl["replies"], len(cl["tickets"]), len(cl["first_reply_tickets"]))
        for v in cl["varying"]:
            put(len(v["values"]))
            for x in v["values"]:
                put(x["n"], *NUM_RE.findall(x["value"]))
    if "reused" in sections:
        put(*sections["reused"]["stats"].values() if False else [v for v in sections["reused"]["stats"].values() if isinstance(v, int)])
        put(len(sections["reused"]["bars"]), len(sections["reused"]["mismatch"]))
    counts = collections.OrderedDict()
    for name, ids in S.named.items():
        put(len(ids), fmt_share(len(ids), N))
        if not name.startswith(("type:", "reused:")) and name != "all":
            counts[name] = {"n": len(ids), "tickets": ids}
    if "mix" in sections:
        put(len(sections["mix"]["facts"]))
        for f in sections["mix"]["facts"]:
            put(f["n"])
    for p in paths:
        put(p["n"], len(p["steps"]))
        for st in p["steps"]:
            put(st["n"])
    put(len(paths))
    for g in groups:
        put(g["n"], g["outcomes"])
        for s in g["segments"]:
            put(s["n"])
        if g.get("reasons"):
            put(g["reasons"]["n"], len(g["reasons"]["rows"]))
            for r in g["reasons"]["rows"]:
                put(r["n"])
    put(len(groups), len(narrow), len(decisions), len(findings), len(kpis), len(boxes))
    cand = candidates(tickets)
    for v in cand["percentages_the_team_states"]:
        put(v["n"], *NUM_RE.findall(v["value"]))
    for tp in stated_facts(tickets):
        put(len(tp["values"]))
        for v in tp["values"]:
            put(v["n"], *NUM_RE.findall(v["value"]))
    reg |= quote_numbers
    audit["counts"] = counts
    audit["types"] = {"labels": dict((k, labels[k]) for k in mix_counter), "of": type_of}
    audit["numbers"] = sorted(reg, key=lambda s: (float(s), s))

    # ---- every number in the written text is one of them
    for where, text in written_text(audit):
        bad = [n for n in numbers_in(text) if norm_num(n) not in reg]
        if bad:
            P.add("audit.number", where, "%s: not a count from the tickets, and not in any quote. Count it under \"counts\" and use that number, "
                                         "or add the quote that states it under \"evidence\"." % ", ".join(sorted(set(bad))), text)
    if P:
        return None, P
    return audit, P


_TEXT_KEYS = ("title", "subtitle", "value", "label", "head", "body", "detail", "note", "takeaway", "heading", "sub", "text", "customer",
              "team", "question", "shows", "request", "count_label", "facts_heading", "facts_sub", "mismatch_heading", "mismatch_sub",
              "narrow_heading", "decisions_sub", "words_heading")


def written_text(audit):
    """(where, text) for every piece of text the reading wrote."""
    out = []

    def walk(node, where):
        if isinstance(node, dict):
            for k, v in node.items():
                if k in ("tickets", "varying", "stats"):
                    continue
                if isinstance(v, str):
                    if k in _TEXT_KEYS and v:
                        out.append(("%s.%s" % (where, k), v))
                else:
                    walk(v, "%s.%s" % (where, k))
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, "%s[%d]" % (where, i))

    walk({"subtitle": audit["cover"]["subtitle"]}, "cover")
    walk(audit["summary"], "summary")
    for k, sec in audit["sections"].items():
        walk(dict((kk, vv) for kk, vv in sec.items() if kk not in ("heading", "decisions_heading", "source_extra") or k == "outcomes"), k)
    return out


# ------------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(description="Ticket audit: counts, then the audit file the renderer reads.")
    ap.add_argument("cmd", choices=["draft", "build"])
    ap.add_argument("--dir", required=True, help="the output folder from prepare.py")
    ap.add_argument("--business", default="", help="business name for the cover")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    tickets = load_tickets(a.dir)
    dpath = os.path.join(a.dir, "audit.draft.json")
    cpath = os.path.join(a.dir, "audit.coding.json")
    if a.cmd == "draft":
        business = a.business
        if not business and os.path.exists(dpath):
            business = c.load_json(dpath).get("brand", "")
        d = draft(tickets, business)
        c.write_json(dpath, d)
        made = False
        if not os.path.exists(cpath):
            c.write_json(cpath, coding_skeleton(d))
            made = True
        print(json.dumps({"status": "ready" if len(tickets) >= MIN_TICKETS else "too_few_tickets", "tickets": d["tickets"], "replies": d["replies"],
                          "period": d["period"]["text"], "small_sample": d["small_sample"],
                          "ticket_mix_guess": dict((x["id"], x["n"]) for x in d["types"]["guess"]),
                          "types_unsure": len(d["types"]["unsure"]),
                          "replies_reused": d["reused"]["replies_reused"], "reused_paragraphs": d["reused"]["paragraphs"],
                          "writing_again_candidates": len(d["candidates"]["writing_again"]),
                          "wrote": ["audit.draft.json"] + (["audit.coding.json"] if made else []),
                          "next": "Read tickets.redacted.jsonl in full, fill audit.coding.json, then: audit.py build --dir %s" % a.dir}, indent=2))
        return
    if not os.path.exists(cpath):
        c.die("not found: %s. Run audit.py draft first." % cpath)
    try:
        coding = c.load_json(cpath)
    except ValueError as e:
        c.die("audit.coding.json is not valid JSON: %s" % e)
    audit, P = build(tickets, coding)
    if P:
        if a.json:
            print(json.dumps({"status": "fail", "errors": len(P.items), "findings": P.items}, indent=2))
        else:
            sys.stderr.write("FAIL  audit build: %d problems. Fix audit.coding.json and run again.\n" % len(P.items))
            for i in P.items:
                q = ' "%s"' % i["quote"] if i["quote"] else ""
                sys.stderr.write("  %s [%s]: %s%s\n" % (i["rule"], i["where"], i["message"], q))
        sys.exit(1)
    c.write_json(os.path.join(a.dir, "audit.json"), audit)
    print(json.dumps({"status": "built", "wrote": "audit.json", "pages": audit["page_count"],
                      "sections": [p["section"] + ("+" + p["also"] if p.get("also") else "") for p in audit["pages"]],
                      "dropped": audit["dropped"],
                      "next": "render.py --dir %s, then check.py audit --dir %s" % (a.dir, a.dir)}, indent=2))


if __name__ == "__main__":
    main()
