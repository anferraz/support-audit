#!/usr/bin/env python3
"""Measure how the team writes, from redacted tickets.

Reads tickets.redacted.jsonl and writes metrics.json: for every measured habit
a count (n of N replies), a confidence level and quoted examples with ticket
IDs. The voice guide may only state what is in this file.

Also sorts tickets into types and, with --skeleton, writes a voice-guide draft
with the evidence lines already filled in.

Usage:
  python3 metrics.py support-audit-out/tickets.redacted.jsonl --out support-audit-out [--skeleton]

Standard library only. No network.
"""

import argparse
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sv_common as c  # noqa: E402

NAME_SLOT = r"(?:\[[A-Za-z][A-Za-z _:]*\]|\{\{[^{}]+\}\}|\{%[^{}%]+%\}|\{[a-z_]+\}|[A-ZÀ-Ö][\w'’-]+)"


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


# ------------------------------------------------------------ ticket types

def classify_ticket(t, types):
    """First the subject, tags, contact-reason fields and the first customer message. Then all customer text.

    The opening message says what the ticket is about. A later message ("the link expired", "I want a refund
    now") would otherwise pull the ticket into another type.
    """
    meta = " \n ".join([t.get("subject") or "", " ".join(t.get("tags") or []),
                        " ".join(str(v) for k, v in (t.get("fields") or {}).items()
                                 if re.search(r"(?i)reason|intent|topic|category|type of|issue", k) and not re.search(r"(?i)customer type", k))])
    cust = [m.get("text") or "" for m in t.get("messages", []) if m.get("role") == "customer" and not m.get("withheld")]
    first = cust[0] if cust else ""
    hays = [re.sub(r"\s+", " ", c.straight(" \n ".join([meta, first]))).lower(),
            re.sub(r"\s+", " ", c.straight(" \n ".join([meta] + cust))).lower()]
    if not hays[1].strip():
        # no customer text: fall back to the first agent reply
        hays = [c.straight(" ".join(m.get("text", "") for m in t.get("messages", []) if m.get("role") == "agent")).lower()]
    # a dispute or chargeback mention anywhere in the ticket decides the type
    for ty in types[:1]:
        if ty["id"] == "dispute" and any(re.search(p, hays[-1]) for p in ty["patterns"]):
            return ty["id"]
    # an explicit request in the opening message ("I'd like a full refund") outranks what else it mentions
    for ty in types:
        if any(re.search(p, hays[0]) for p in ty.get("strong", [])):
            return ty["id"]
    for k, hay in enumerate(hays):
        if not hay.strip():
            continue
        for ty in types:
            if k and ty.get("first_only"):
                continue
            for p in ty["patterns"]:
                if re.search(p, hay):
                    return ty["id"]
    return "other"


# ------------------------------------------------------------- reply shape

def greeting_of(text, greetings):
    lines = c.lines_nonempty(text)
    if not lines:
        return "none", "No greeting", ""
    first = lines[0]
    low = first.lower()
    for g in greetings:
        if low.startswith(g) and (len(low) == len(g) or not low[len(g)].isalpha()):
            rest = first[len(g):]
            m = re.match(r"^[ \t]+(" + NAME_SLOT + r")(?:[ \t]+" + NAME_SLOT + r")?(?:\.?[ \t]+[A-Z]\.?(?=[ \t]*[,!:]))?[ \t]*(\.?[,!:\-–\u2014]|[,!.:\-–\u2014]?)", rest)
            word = g.capitalize() if g != "hi there" else "Hi there"
            if m and not re.match(r"(?i)^[ \t]+(there|all|team|everyone|again|folks)\b", rest):
                punct = m.group(2)
                if len(punct) == 2:
                    punct = punct[1]  # "Hi [NAME].," is a comma greeting with a typo
                span = first[:len(g) + m.end()]
                # a greeting line followed by more text on the same line is still the greeting
                return slug(g) + "_name" + ("_comma" if punct == "," else "_excl" if punct == "!" else ""), \
                    "%s {first name}%s" % (word, punct), span
            m2 = re.match(r"^(?:[ \t]+(there|all|team|everyone|again|folks))?[ \t]*([,!.:\-–\u2014]?)", rest)
            tail = (" " + m2.group(1)) if m2 and m2.group(1) else ""
            punct = m2.group(2) if m2 else ""
            span = first[:len(g) + (m2.end() if m2 else 0)]
            return slug(g + tail) + ("_comma" if punct == "," else "_excl" if punct == "!" else ""), \
                "%s%s%s" % (word, tail, punct), span
    return "none", "No greeting", ""


def signoff_of(text, closings):
    """Return (closing phrase key, label, closing span, signature form, signature span)."""
    lines = c.lines_nonempty(text)
    tail = lines[-5:]
    for i, line in enumerate(tail):
        # "Thank you! Best regards," on one line: the closing is the last phrase
        for _ in range(2):
            low = line.lower()
            hit = next((cl for cl in closings if low.startswith(cl) and not (line[len(cl):len(cl) + 1].isalpha())), None)
            nxt = re.match(r"^[\s,.!\-–\u2014]*(.*)$", line[len(hit):]).group(1).strip() if hit else ""
            if hit and nxt and any(nxt.lower().startswith(cl) and not nxt[len(cl):len(cl) + 1].isalpha() for cl in closings):
                line = nxt
                continue
            break
        low = line.lower()
        for cl in closings:
            if low.startswith(cl):
                rest = line[len(cl):]
                if rest and rest[0].isalpha():
                    continue
                m = re.match(r"^[\s,.!\-–\u2014]*(.*)$", rest)
                inline = (m.group(1) if m else "").strip()
                after = tail[i + 1:]
                if len(inline.split()) > 4 or len(after) > 3:
                    continue
                if not inline and after and any(after[0].lower().startswith(cl2) and not after[0][len(cl2):len(cl2) + 1].isalpha()
                                                for cl2 in closings):
                    continue
                # "Thank you for reaching out." is a sentence, not a closing
                if inline and (re.match(r"(?i)(for|so|again for|very)\b", inline) or re.search(r"[.?]$", inline) and len(inline.split()) > 1):
                    continue
                if any(len(a.split()) > 6 or re.search(r"[.?!]$", a) and len(a.split()) > 2 for a in after):
                    continue
                punct = "," if rest.strip().startswith(",") else "!" if rest.strip().startswith("!") else ""
                sig_lines = ([inline] if inline else []) + after
                return slug(cl), cl.capitalize() + punct, line[:len(cl) + (1 if punct else 0)], \
                    signature_form(sig_lines), (sig_lines[0] if sig_lines else "")
    # a token such as [URL] or [EMAIL] on the last line is not a name
    if lines and re.match(r"^\[(?!NAME|AGENT)[A-Z_]+\]", lines[-1]):
        return "none", "No closing phrase", "", "none", ""
    # no closing phrase: a short final line can still be a signature
    if len(lines) > 1 and len(lines[-1].split()) <= 4 and re.match(r"^[-–\u2014 ]*" + NAME_SLOT, lines[-1]) \
            and not re.search(r"[.!?]$", lines[-1]):
        return "none", "No closing phrase", "", signature_form([lines[-1]]), lines[-1]
    return "none", "No closing phrase", "", "none", ""


def signed_name(text, closings):
    """The agent's first name from the sign-off ("Best, Hannah"), or "" when the reply is unsigned."""
    _, _, _, form, span = signoff_of(text, closings)
    if form not in ("first_name_only", "name_and_team", "full_name"):
        return ""
    tok = re.sub(r"^[-–\u2014 ]+", "", span).split()
    tok = tok[0].strip(",.") if tok else ""
    return tok if re.match(r"^[A-ZÀ-Ö][a-zà-öø-ÿ'’-]+$", tok) else ""


def signature_form(sig_lines):
    if not sig_lines:
        return "none"
    first = re.sub(r"^[-–\u2014 ]+", "", sig_lines[0]).strip()
    toks = first.split()
    names = [x for x in toks if re.match("^" + NAME_SLOT + r"[,.]?$", x)]
    teamish = any(re.search(r"(?i)\b(team|support|customer (care|service|success|happiness)|help ?desk|from|at|@|\|)\b", x) for x in sig_lines)
    if not names:
        return "team_only" if teamish else "other"
    # "The Academy Support Team" names a team, not a person. A first name followed by "from" and the brand names a person.
    if re.search(r"(?i)\b(team|support|customer (care|service|success|happiness)|help ?desk)\b", first) and \
            not re.match("^" + NAME_SLOT + r"\s*(,|-|–|\||from\b|at\b|@)", first):
        return "team_only"
    if teamish or len(sig_lines) > 1:
        return "name_and_team"
    if len(toks) == 1:
        return "first_name_only"
    return "full_name" if len(names) >= 2 else "name_and_team"


SIG_LABEL = {"first_name_only": "First name only", "name_and_team": "Name plus team or business",
             "full_name": "Full name", "team_only": "Team name, no person", "other": "Other", "none": "No signature"}


def body_without_frame(text, gspan, closing_span, sig_span):
    """Text with the greeting line and sign-off block removed, for sentence-level checks."""
    lines = c.lines_nonempty(text)
    if gspan and lines and lines[0].startswith(gspan):
        rest = lines[0][len(gspan):].strip()
        lines = ([rest] if rest else []) + lines[1:]
    if closing_span:
        for i in range(len(lines) - 1, max(-1, len(lines) - 6), -1):
            if lines[i].startswith(closing_span):
                lines = lines[:i]
                break
    elif sig_span and lines and lines[-1] == sig_span:
        lines = lines[:-1]
    return "\n".join(lines)


NEXT_STEP_RE = (r"\b(please allow|you can expect|expect (it|your|the|a|an)|should (arrive|reach|be with|land|appear|show|be delivered)|"
                r"next step|we('ll| will) (send|ship|process|update|check|look|let)|i('ll| will) (send|ship|process|update|check|look|let))\b")


def find_span(text, patterns):
    """Sentence that holds the first match of any pattern, exact characters, never across a line break.
    Curly apostrophes match straight ones."""
    for s in c.sentences(text):
        for line in s.split("\n"):
            probe = c.straight(line)
            for p in patterns:
                if re.search(p, probe, re.I):
                    return line.strip()
    return ""


def is_promise(sent, patterns):
    """A sentence that commits to a future action. "If it hasn't arrived, I'll ..." is an offer, not a promise."""
    if re.search(r"\b(happy|glad|pleased|here) to (help|assist)\b|\bclos(e|ing) (this|the|your) (ticket|conversation|case|chat)\b", sent):
        return False
    for p in patterns:
        m = re.search(p, sent)
        if m and not re.search(r"\b(if|unless|in case|should you|whether)\b", sent[:m.start()]):
            return True
    return False


def any_match(patterns, text):
    return any(re.search(p, text) for p in patterns)


GIVEN_ORDER_RE = re.compile(r"\[ORDER_NO\]|(?i:\border (?:number|no\.?|#)\s*(?:is|:)?\s*#?\[?[A-Z0-9])")
GIVEN_EMAIL_RE = re.compile(r"\[EMAIL\]")
NAMED_FORMS = ("first_name_only", "name_and_team", "full_name")


def clip(s, limit=220):
    s = c.norm_ws(s)
    if len(s) <= limit:
        return s
    cut = s[:limit]
    return cut[:cut.rfind(" ")] if " " in cut else cut


class Metric(object):
    def __init__(self, mid, label, N, group="voice"):
        self.id, self.label, self.N, self.group = mid, label, N, group
        self.hits = []  # (ref, agent, span)
        self.extra = {}

    def add(self, ref, agent, span):
        # a quote is one line of the reply: keep the longest line of a span that crossed a line break
        if span and "\n" in span:
            span = max((x.strip() for x in span.split("\n")), key=len)
        self.hits.append((ref, agent, clip(span)))

    def to_json(self, limits, dominant):
        n = len(self.hits)
        share = (float(n) / self.N) if self.N else 0.0
        conf = confidence(n, self.N, limits)
        ex, seen_agents, seen_text = [], set(), set()
        pool = [h for h in self.hits if h[2] and len(h[2]) >= 2]
        pool.sort(key=lambda h: (len(h[2]) > 160, h[0]))
        for want_new_agent in (True, False):
            for ref, agent, span in pool:
                if len(ex) >= 4:
                    break
                if span in seen_text:
                    continue
                if want_new_agent and agent in seen_agents:
                    continue
                ex.append({"ref": ref.split("/")[0], "quote": span, "agent": agent})
                seen_agents.add(agent)
                seen_text.add(span)
        if len(ex) < min(2, n):
            for ref, agent, span in pool:
                if len(ex) >= min(2, n):
                    break
                if not any(e["quote"] == span and e["ref"] == ref.split("/")[0] for e in ex):
                    ex.append({"ref": ref.split("/")[0], "quote": span, "agent": agent})
        d = {"id": self.id, "label": self.label, "group": self.group, "n": n, "N": self.N,
             "share": round(share, 3), "confidence": conf, "examples": ex}
        by_agent = collections.Counter(a for _, a, _ in self.hits if a)
        if by_agent:
            d["by_agent"] = dict(by_agent)
        d.update(self.extra)
        return d


def confidence(n, N, limits):
    cf = limits["confidence"]
    if N < limits["small_sample"]:
        return "low"
    share = float(n) / N if N else 0
    share = max(share, 1 - share) if n == 0 else share
    if share >= cf["high_share"] and max(n, N - n if n == 0 else n) >= cf["high_n"]:
        return "high"
    if share >= cf["medium_share"]:
        return "medium"
    return "low"


def compute(tickets, held=0):
    R = c.rules()
    P, limits = R["phrases"], R["limits"]
    BP = R["bp_phrases"]
    types = R["ticket_types"]
    type_label = dict((t["id"], t["label"]) for t in types)
    type_label["other"] = "Other"

    live = [t for t in tickets if not t.get("holdout")]
    type_of = dict((t["id"], classify_ticket(t, types)) for t in tickets)
    replies = []
    closings_ = R["phrases"]["closings"]
    for t, i, m in c.agent_replies(live):
        replies.append({"ref": "%s/%d" % (t["id"], i), "tid": t["id"], "agent": m.get("agent") or signed_name(m["text"], closings_), "text": m["text"],
                        "type": type_of[t["id"]], "lang": c.detect_language(m["text"]), "before": t["messages"][:i]})
    langs = collections.Counter(r["lang"] for r in replies)
    main_lang = langs.most_common(1)[0][0] if langs else "en"
    others = [r for r in replies if r["lang"] != main_lang]
    replies = [r for r in replies if r["lang"] == main_lang]
    N = len(replies)
    agents = collections.Counter(r["agent"] for r in replies if r["agent"])
    dominant = None
    if agents and N and agents.most_common(1)[0][1] / float(N) > 0.7 and len(agents) > 1:
        dominant = agents.most_common(1)[0][0]

    M = collections.OrderedDict()

    def metric(mid, label, group="voice", total=None):
        if mid not in M:
            M[mid] = Metric(mid, label, N if total is None else total, group)
        return M[mid]

    wcounts, scounts = [], []
    n_next = [0]
    type_n = collections.Counter(r["type"] for r in replies)
    for r in replies:
        text, ref, ag = r["text"], r["ref"], r["agent"]
        gkey, glabel, gspan = greeting_of(text, P["greetings"])
        metric("greeting." + gkey, "Greeting: %s" % glabel, "greeting").add(ref, ag, gspan or c.lines_nonempty(text)[0])
        ckey, clabel, cspan, sform, sspan = signoff_of(text, P["closings"])
        metric("signoff.closing." + ckey, "Closing phrase: %s" % clabel, "signoff").add(ref, ag, cspan or c.lines_nonempty(text)[-1])
        metric("signoff.signature." + sform, "Signature: %s" % SIG_LABEL[sform], "signoff").add(
            ref, ag, " ".join(x for x in (cspan, sspan) if x) if (cspan and sspan and (cspan + " " + sspan) in c.norm_ws(text)) else (sspan or c.lines_nonempty(text)[-1]))
        body = body_without_frame(text, gspan, cspan, sspan)
        low = c.straight(body).lower()
        wc = len(c.words(text))
        wcounts.append(wc)
        sents = c.sentences(body)
        scounts.extend(len(c.words(s)) for s in sents if c.words(s))
        r["words"] = wc
        first_sent = sents[0] if sents else c.lines_nonempty(text)[0]
        r["first"] = first_sent

        emo = c.EMOJI_RE.findall(text) + c.EMOTICON_RE.findall(text)
        if emo:
            metric("emoji.some", "Uses an emoji or emoticon", "punctuation").add(ref, ag, find_span(text, [c.EMOJI_RE.pattern, c.EMOTICON_RE.pattern]) or text)
        else:
            metric("emoji.none", "No emoji", "punctuation").add(ref, ag, first_sent)
        ex = text.count("!")
        if ex == 0:
            metric("exclaim.none", "No exclamation marks", "punctuation").add(ref, ag, first_sent)
        else:
            metric("exclaim.some", "At least one exclamation mark", "punctuation").add(ref, ag, find_span(text, [r"!"]))
            if ex >= 3:
                metric("exclaim.three_plus", "Three or more exclamation marks", "punctuation").add(ref, ag, find_span(text, [r"!"]))
        ap = sum(len(re.findall(p, low)) for p in P["apology"])
        if ap == 0:
            metric("apology.none", "No apology", "apology").add(ref, ag, first_sent)
        elif ap == 1:
            metric("apology.once", "One apology", "apology").add(ref, ag, find_span(body, P["apology"]))
        else:
            metric("apology.twice_plus", "Two or more apologies in one reply", "apology").add(ref, ag, find_span(body, P["apology"]))
        if ap:
            metric("apology.any", "Apologises at least once", "apology").add(ref, ag, find_span(body, P["apology"]))
        if any(re.search(p, low) for p in P["contraction"]):
            metric("contractions.used", "Uses contractions (I'm, we'll, don't)", "wording").add(ref, ag, find_span(body, P["contraction"]))
        else:
            metric("contractions.none", "No contractions", "wording").add(ref, ag, first_sent)
        has_i = bool(re.search(r"(?<![\w'’.])(i|i'm|i've|i'll|i'd|my|me)(?![\w]|\.\w)", low))
        has_we = bool(re.search(r"(?<![\w'’])(we|we're|we've|we'll|we'd|our|us)(?![\w])", low))
        if has_i:
            metric("person.i", "Writes as \"I\"", "wording").add(ref, ag, find_span(body, [r"(?<![\w'’])(I|I'm|I've|I'll|I'd)(?![\w])"]))
        if has_we and not has_i:
            metric("person.we_only", "Writes as \"we\" only, never \"I\"", "wording").add(ref, ag, find_span(body, [r"(?<![\w'’])(we|we're|we've|we'll|we'd|our)(?![\w])"]))
        last_two = " ".join(sents[-2:]).lower()
        if any(re.search(p, last_two) for p in P["closing_offer"]):
            metric("closing_offer.present", "Ends by inviting a reply", "structure").add(ref, ag, find_span("\n".join(sents[-2:]), P["closing_offer"]))
        else:
            metric("closing_offer.absent", "Ends without inviting a reply", "structure").add(ref, ag, first_sent)
        if any(re.search(p, first_sent.lower()) for p in P["thanks_open"]):
            metric("thanks_open.present", "First sentence thanks the customer", "structure").add(ref, ag, first_sent)
        # only replies that promise something or set out a next step count here
        promises = [s_ for s_ in sents if is_promise(c.straight(s_).lower(), BP["promise"])]
        dated = any(re.search(p, low) for p in P["time_commitment"])
        if dated or promises or re.search(NEXT_STEP_RE, low):
            n_next[0] += 1
            if dated:
                metric("next_step.dated", "Names a day or a number of days", "structure").add(ref, ag, find_span(body, P["time_commitment"]))
            else:
                nxt = promises[0] if promises else find_span(body, [NEXT_STEP_RE])
                metric("next_step.undated", "Sets out a next step but names no day and no number of days", "structure").add(ref, ag, nxt or first_sent)
        for name, pat in sorted(P["stiff"].items()):
            if re.search(pat, low):
                metric("stiff." + slug(name), "Uses \"%s\"" % name, "stiff").add(ref, ag, find_span(body, [pat]))
        if body.rstrip().endswith("?"):
            metric("ends_with_question.present", "Ends with a question", "structure").add(ref, ag, sents[-1] if sents else "")

        # best-practice measures (references/best-practices.md)
        last = c.lines_nonempty(text)[-1]
        if sform in NAMED_FORMS:
            metric("signoff.agent_name", "Signs off with an agent's name", "signoff").add(ref, ag, " ".join(x for x in (cspan, sspan) if x) if (cspan and sspan and (cspan + " " + sspan) in c.norm_ws(text)) else (sspan or last))
        else:
            metric("signoff.no_agent_name", "Sign-off has no agent's name", "bp").add(ref, ag, cspan or last)
        promises = [s_ for s_ in sents if is_promise(c.straight(s_).lower(), BP["promise"])]
        if promises:
            if any_match(BP["when"], low):
                metric("bp.promise_with_time", "Promises something and says when", "bp", total=None).add(ref, ag, find_span(body, BP["when"]))
            else:
                metric("bp.promise_without_time", "Promises an update or an action with no day or time", "bp").add(ref, ag, promises[0])
        refs_ = [s_ for s_ in sents if any_match(BP["refusal"], c.straight(s_).lower())]
        if refs_:
            rest_ = [s_ for s_ in sents if s_ not in refs_]
            if any(any_match(BP["alternative"], c.straight(s_).lower()) for s_ in rest_) or \
                    any(re.search(r"\b(however|instead|but you can|but we can|but i can)\b", c.straight(s_).lower()) for s_ in refs_):
                metric("bp.refusal_with_alternative", "Says no and offers something else", "bp").add(ref, ag, refs_[0])
            else:
                metric("bp.refusal_without_alternative", "Says no and offers nothing else", "bp").add(ref, ag, refs_[0])
        earlier = "\n".join(x.get("text") or "" for x in r["before"] if x.get("role") == "customer")
        gave_order, gave_email = bool(GIVEN_ORDER_RE.search(earlier)), bool(GIVEN_EMAIL_RE.search(earlier))
        if gave_order or gave_email:
            metric("bp.given_detail_context", "Customer had already given an order number or email", "bp")
            asked = (gave_order and any_match(BP["asks_order"], low)) or (gave_email and any_match(BP["asks_email"], low))
            r["gave_detail"] = True
            if asked:
                metric("bp.asks_for_given_detail", "Asks for an order number or email the customer already gave", "bp").add(
                    ref, ag, find_span(body, (BP["asks_order"] if gave_order else []) + (BP["asks_email"] if gave_email else [])))
        if "[PASSWORD]" in text:
            metric("bp.password_in_reply", "Sends a password in the reply", "bp").add(ref, ag, find_span(text, [r"\[PASSWORD\]"]) or "[PASSWORD]")
        if any_match(BP["delay_apology"], low):
            r["delay_apology"] = True
            if not any_match(BP["patience_thanks"], low):
                metric("bp.delay_sorry_without_thanks", "Apologises for a wait and does not thank the customer for it", "bp").add(ref, ag, find_span(body, BP["delay_apology"]))
            else:
                metric("bp.delay_sorry_with_thanks", "Apologises for a wait and thanks the customer for their patience", "bp").add(ref, ag, find_span(body, BP["patience_thanks"]))
        if any_match(BP["stock_service"], low):
            metric("bp.stock_service_phrase", "Uses \"apologize for any inconvenience\" or \"unfortunately\"", "bp").add(ref, ag, find_span(body, BP["stock_service"]))
        long_paras = [p_ for p_ in re.split(r"\n\s*\n", text) if len(c.words(p_)) > limits["long_paragraph_words"]]
        if long_paras:
            metric("bp.long_paragraph", "Has a paragraph over %d words" % limits["long_paragraph_words"], "bp").add(
                ref, ag, (c.sentences(long_paras[0]) or [first_sent])[0])

    # best-practice metrics over a subset of replies: N is the size of that subset
    n_promise = sum(len(M[k].hits) for k in ("bp.promise_with_time", "bp.promise_without_time") if k in M)
    n_refusal = sum(len(M[k].hits) for k in ("bp.refusal_with_alternative", "bp.refusal_without_alternative") if k in M)
    n_delay = sum(1 for r in replies if r.get("delay_apology"))
    n_given = sum(1 for r in replies if r.get("gave_detail"))
    for k, lab, tot in (("bp.promise_with_time", "Promises something and says when", n_promise),
                        ("bp.promise_without_time", "Promises an update or an action with no day or time", n_promise),
                        ("bp.refusal_with_alternative", "Says no and offers something else", n_refusal),
                        ("bp.refusal_without_alternative", "Says no and offers nothing else", n_refusal),
                        ("bp.delay_sorry_with_thanks", "Apologises for a wait and thanks the customer for their patience", n_delay),
                        ("bp.delay_sorry_without_thanks", "Apologises for a wait and does not thank the customer for it", n_delay),
                        ("bp.asks_for_given_detail", "Asks for an order number or email the customer already gave", n_given)):
        metric(k, lab, "bp").N = tot
    M.pop("bp.given_detail_context", None)
    for k, lab in (("signoff.agent_name", "Signs off with an agent's name"), ("signoff.no_agent_name", "Sign-off has no agent's name"),
                   ("bp.password_in_reply", "Sends a password in the reply"),
                   ("bp.stock_service_phrase", "Uses \"apologize for any inconvenience\" or \"unfortunately\""),
                   ("bp.long_paragraph", "Has a paragraph over %d words" % limits["long_paragraph_words"]),
                   ("person.we_only", "Writes as \"we\" only, never \"I\""), ("person.i", "Writes as \"I\"")):
        metric(k, lab, "signoff" if k.startswith("signoff") else "bp" if k.startswith("bp") else "wording")

    # every stiff phrase gets a metric, so "never used" can be stated with a count
    for name in sorted(P["stiff"]):
        metric("stiff." + slug(name), "Uses \"%s\"" % name, "stiff")

    # length bands
    p10, med, p90 = c.percentile(wcounts, 10), c.percentile(wcounts, 50), c.percentile(wcounts, 90)
    cap = int(round(p90 / 10.0 + 0.49) * 10) if wcounts else 0
    cap = max(cap, 10)
    under = metric("length.at_or_under_%d" % cap, "Reply is %d words or fewer" % cap, "length")
    longm = metric("length.over_%d" % limits["long_reply_words"], "Reply is over %d words" % limits["long_reply_words"], "length")
    for r in replies:
        if r["words"] <= cap:
            under.add(r["ref"], r["agent"], r["first"])
        if r["words"] > limits["long_reply_words"]:
            longm.add(r["ref"], r["agent"], r["first"])
    # short replies quoted whole make the best length evidence
    shortest = sorted(replies, key=lambda r: abs(r["words"] - med))[:4]
    under.extra["typical_replies"] = [{"ref": r["tid"], "words": r["words"]} for r in shortest]

    # stock phrases: word 4-grams that recur across replies
    gram_refs = collections.defaultdict(set)
    gram_text = {}
    for r in replies:
        _, _, gspan = greeting_of(r["text"], P["greetings"])
        _, _, cspan, _, sspan = signoff_of(r["text"], P["closings"])
        body = body_without_frame(r["text"], gspan, cspan, sspan)
        for s in c.sentences(body):
            toks = re.findall(r"[A-Za-z'’]+|\d+(?:-\d+)?|\[[A-Z_0-9]+\]", s)
            lowt = [x.lower() for x in toks]
            for i in range(len(lowt) - 3):
                g = " ".join(lowt[i:i + 4])
                if "[" in g:
                    continue
                gram_refs[g].add(r["ref"])
                gram_text.setdefault(g, {})[r["ref"]] = s
    min_stock = max(3, int(round(N * 0.15)))
    stock = sorted(((len(v), g) for g, v in gram_refs.items() if len(v) >= min_stock), reverse=True)
    chosen = []
    for n, g in stock:
        if any(len(set(g.split()) & set(o.split())) >= 3 for o in chosen):
            continue
        chosen.append(g)
        if len(chosen) >= 6:
            break
    by_ref = dict((r["ref"], r) for r in replies)
    for g in chosen:
        m_ = metric("stock." + slug(g), "Recurring phrase: \"%s\"" % g, "stock")
        for ref in sorted(gram_refs[g]):
            m_.add(ref, by_ref[ref]["agent"], gram_text[g][ref])

    # tone by ticket type
    type_stats = collections.OrderedDict()
    for ty, n_ty in type_n.most_common():
        rs = [r for r in replies if r["type"] == ty]
        wl = [r["words"] for r in rs]
        ma = metric("type.%s.apology" % ty, "%s: reply apologises" % type_label[ty], "type", total=n_ty)
        md = metric("type.%s.dated" % ty, "%s: reply names a day or a number of days" % type_label[ty], "type", total=n_ty)
        for r in rs:
            low = r["text"].lower()
            if any(re.search(p, low) for p in P["apology"]):
                ma.add(r["ref"], r["agent"], find_span(r["text"], P["apology"]))
            if any(re.search(p, low) for p in P["time_commitment"]):
                md.add(r["ref"], r["agent"], find_span(r["text"], P["time_commitment"]))
        type_stats[ty] = {"label": type_label[ty], "replies": n_ty, "median_words": int(round(c.percentile(wl, 50)))}

    for k_ in ("next_step.dated", "next_step.undated"):
        if k_ in M:
            M[k_].N = n_next[0]
    tickets_by_type = collections.Counter(type_of[t["id"]] for t in live)
    out_metrics = collections.OrderedDict((k, v.to_json(limits, dominant)) for k, v in M.items())
    return {
        "replies": N,
        "tickets": len(live),
        "holdout_tickets": held + len(tickets) - len(live),
        "small_sample": N < limits["small_sample"],
        "language": main_lang,
        "languages": dict(langs),
        "other_language_replies": len(others),
        "agents": dict(agents),
        "dominant_agent": dominant,
        "length": {"median_words": int(round(med)), "p10_words": int(round(p10)), "p90_words": int(round(p90)),
                   "mean_words": round(sum(wcounts) / float(len(wcounts)), 1) if wcounts else 0,
                   "mean_sentence_words": round(sum(scounts) / float(len(scounts)), 1) if scounts else 0,
                   "cap_words": cap},
        "ticket_types": [{"id": ty, "label": type_label[ty], "tickets": n,
                          "replies": type_n.get(ty, 0),
                          "refs": [t["id"] for t in live if type_of[t["id"]] == ty][:40]}
                         for ty, n in tickets_by_type.most_common()],
        "type_stats": type_stats,
        "ticket_type_of": type_of,
        "metrics": out_metrics,
    }


# -------------------------------------------------------------- skeleton

def evidence_block(m, quotes=2):
    L = ["Evidence: %d of %d replies. Metric: `%s`. Confidence: %s." % (m["n"], m["N"], m["id"], m["confidence"])]
    for e in m["examples"][:quotes]:
        L.append("> %s (%s)" % (e["quote"], e["ref"]))
    return L


def top(metrics, prefix, k=1):
    ms = [m for m in metrics.values() if m["id"].startswith(prefix) and m["n"] > 0]
    return sorted(ms, key=lambda m: -m["n"])[:k]


def skeleton(data, business="[business name]"):
    ms = data["metrics"]
    N = data["replies"]
    L = ["# Support audit guide: %s" % business, ""]
    L.append("Built from %d agent replies in %d tickets. Language: %s." % (N, data["tickets"], data["language"]))
    if data["small_sample"]:
        L.append("")
        L.append("**Small sample.** Under %d replies, so every rule below is low confidence. Treat this as a first draft and run it again with more." % c.rules()["limits"]["small_sample"])
    if data.get("dominant_agent"):
        L.append("")
        L.append("One agent (%s) wrote most of these replies, so this is close to one person's voice." % data["dominant_agent"])
    L += ["", "## We are / We are not", "",
          "| We are | We are not | Based on |", "|---|---|---|",
          "| [DRAFT: one plain trait] | [DRAFT: its opposite] | `metric.id` |", "",
          "## Voice rules", ""]

    def rule(title, m, quotes=2):
        L.append("### %s" % title)
        L.extend(evidence_block(m, quotes))
        L.append("")

    for m in top(ms, "greeting.", 2):
        rule(m["label"], m)
    for m in top(ms, "signoff.closing.", 2):
        rule(m["label"], m)
    for m in top(ms, "signoff.signature.", 1):
        rule(m["label"], m)
    ln = data["length"]
    for m in top(ms, "length.at_or_under", 1):
        rule("Length: median %d words, most replies %d or fewer" % (ln["median_words"], ln["cap_words"]), m)
    for key in ("emoji.none", "emoji.some", "exclaim.none", "exclaim.some", "apology.once", "apology.none", "apology.any",
                "contractions.used", "contractions.none", "person.i", "person.we_only", "closing_offer.present",
                "thanks_open.present", "next_step.dated"):
        m = ms.get(key)
        if m and m["n"] and m["share"] >= 0.5:
            rule(m["label"], m)
    for m in top(ms, "stock.", 4):
        rule(m["label"], m)
    never = [m for m in ms.values() if m["group"] == "stiff" and m["n"] == 0]
    if never:
        L.append("### Phrases this team does not use")
        for m in never:
            L.append("- \"%s\". Evidence: 0 of %d replies. Metric: `%s`. Confidence: %s." % (
                m["label"][6:-1], m["N"], m["id"], m["confidence"]))
        L.append("")
    L += ["## Tone by situation", ""]
    for ty, st in data["type_stats"].items():
        if st["replies"] < 3:
            continue
        for suffix in ("apology", "dated"):
            m = ms.get("type.%s.%s" % (ty, suffix))
            if m and m["n"]:
                rule("%s (median %d words)" % (m["label"], st["median_words"]), m)
    L += ["## Worth reconsidering", "", "Habits the owner may want to change. Practices with a public source are compared in best-practice-gaps.md.", ""]
    any_rec = False
    for key in ["apology.twice_plus", "length.over_%d" % c.rules()["limits"]["long_reply_words"], "next_step.undated",
                "exclaim.three_plus"] + [m["id"] for m in ms.values() if m["group"] == "stiff" and m["n"] > 0]:
        m = ms.get(key)
        if m and m["n"]:
            rule(m["label"], m)
            any_rec = True
    if not any_rec:
        L.append("Nothing measured here stood out.")
        L.append("")
    L += ["## Open questions for the owner", "", "- [DRAFT: a choice the data does not settle, with a recommendation]", ""]
    return "\n".join(L)


def mix_md(data):
    L = ["# Ticket mix", "", "| Type | Tickets | Share |", "|---|---|---|"]
    total = sum(t["tickets"] for t in data["ticket_types"]) or 1
    for t in data["ticket_types"]:
        L.append("| %s | %d | %d%% |" % (t["label"], t["tickets"], round(100.0 * t["tickets"] / total)))
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Measure reply habits from redacted tickets.")
    ap.add_argument("redacted")
    ap.add_argument("--out", required=True)
    ap.add_argument("--skeleton", action="store_true", help="also write voice-guide.draft.md")
    ap.add_argument("--business", default="[business name]")
    a = ap.parse_args(argv)
    tickets = c.read_jsonl(a.redacted)
    data = compute(tickets)
    os.makedirs(a.out, exist_ok=True)
    c.write_json(os.path.join(a.out, "metrics.json"), data)
    if a.skeleton:
        with open(os.path.join(a.out, "voice-guide.draft.md"), "w", encoding="utf-8") as f:
            f.write(skeleton(data, a.business))
    print("Measured %d replies in %d tickets. %d metrics. %s" % (
        data["replies"], data["tickets"], len(data["metrics"]),
        "Small sample: all rules are low confidence." if data["small_sample"] else ""))


if __name__ == "__main__":
    main()
