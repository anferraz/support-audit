#!/usr/bin/env python3
"""Check what the assistant wrote against what the scripts measured.

  guide            every rule in voice-guide.md has counts that match metrics.json and quotes found in the redacted tickets
  macros           variables are the platform's own, facts are backed by replies, no personal data, no threats
  card             voice-card.md is short and clean
  inconsistencies  quotes exist, nothing left as a draft
  decisions        decisions.json passes the tally's checks and decisions.md is what the tally writes
  gaps             best-practice-gaps.md has the script's gaps in order, real sources, real Before lines, After keeps the facts
  holdout          side-by-side.md was made by holdout.py reveal from the replies in holdout-replies.json
  all              the seven above, for whatever files exist in the folder
  draft            score one reply against the measured voice (check mode)
  rewrite          a rewrite kept every number, date, link and variable of the original

Exit code 0 when there are no errors, 1 when there are, 2 for a usage problem.

Usage:
  python3 check.py all --dir support-voice-out [--profile refund-policy-pack/profile.json]
  python3 check.py draft --dir support-voice-out --file draft.txt
  python3 check.py rewrite --original draft.txt --rewrite rewritten.txt

Standard library only. No network.
"""

import argparse
import html as html_mod
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sv_common as c  # noqa: E402
import bestpractice as bp_mod  # noqa: E402
import decisions as decisions_mod  # noqa: E402
import facts as facts_mod  # noqa: E402
import macros as macros_mod  # noqa: E402
import metrics as metrics_mod  # noqa: E402
import redact as redact_mod  # noqa: E402

EVID_RE = re.compile(r"Evidence: (\d+) of (\d+) replies\. Metric: `([\w.\-]+)`\. Confidence: (high|medium|low)\.")
QUOTE_RE = re.compile(r"^>\s?(.*?)\s*\((T-\d{4,})\)\s*$")
RULE_SECTIONS = ("voice rules", "tone by situation", "worth reconsidering")
VAR_ANY = [r"\{\{[^{}]*\}\}", r"\{%[^{}%]*%\}"]
FACT_NUM_RE = re.compile(
    r"(?i)(?:[$€£]\s?\d[\d,]*(?:\.\d{1,2})?|\b\d[\d,]*(?:\.\d+)?\s?(?:%|percent)|"
    r"\b\d{1,3}(?:\s?(?:-|–|to)\s?\d{1,3})?[\s-]?(?:business |working |calendar )?(?:day|week|month|year|hour|minute)s?\b)")


class Report(object):
    def __init__(self):
        self.items = []

    def add(self, level, rule, where, msg, quote=""):
        self.items.append({"level": level, "rule": rule, "where": where, "message": msg, "quote": quote[:160]})

    def error(self, rule, where, msg, quote=""):
        self.add("error", rule, where, msg, quote)

    def warn(self, rule, where, msg, quote=""):
        self.add("warning", rule, where, msg, quote)

    @property
    def errors(self):
        return [i for i in self.items if i["level"] == "error"]

    def emit(self, as_json, label):
        if as_json:
            print(json.dumps({"check": label, "status": "fail" if self.errors else "pass", "errors": len(self.errors),
                              "warnings": len(self.items) - len(self.errors), "findings": self.items}, indent=2))
        else:
            print("%s  %s: %d errors, %d warnings" % ("FAIL" if self.errors else "PASS", label, len(self.errors),
                                                      len(self.items) - len(self.errors)))
            for i in self.items:
                q = ' "%s"' % i["quote"] if i["quote"] else ""
                print("  %s %s [%s]: %s%s" % (i["level"].upper(), i["rule"], i["where"], i["message"], q))
        return 1 if self.errors else 0


# ------------------------------------------------------------------ PII

def pii_hits(text, allow_variables=True):
    """Patterns that should never appear in an output file."""
    probe = text
    if allow_variables:
        for v in VAR_ANY:
            probe = re.sub(v, " ", probe)
    probe = re.sub(r"\(T-\d{4,}\)|\bT-\d{4,}\b", " ", probe)
    probe = re.sub(r"`[^`\n]*`", " ", probe)
    probe = re.sub(r"\b(?:19|20)\d\d-\d{2}-\d{2}\b", " ", probe)
    probe = re.sub(r"\]\((?:https?://)[^)\s]+\)", "]", probe)
    hits = []
    for m in redact_mod.EMAIL_RE.finditer(probe):
        hits.append(("email", m.group(0)))
    for m in redact_mod.URL_RE.finditer(probe):
        hits.append(("link", m.group(0)))
    for m in re.finditer(r"(?<![\w.,])\d[\d \-]{3,}\d(?![\w]|[.,]\d)", probe):
        if sum(ch.isdigit() for ch in m.group(0)) >= 5:
            hits.append(("long number", m.group(0)))
    for m in redact_mod.HASH_NUM_RE.finditer(probe):
        hits.append(("order number", m.group(0)))
    for m in redact_mod.STREET_RE.finditer(probe):
        if re.search(r"[A-Z]", m.group(0)) and re.match(r"\d{2,}", m.group(0)):
            hits.append(("street address", m.group(0)))
    for m in redact_mod.UK_POST_RE.finditer(probe):
        hits.append(("postcode", m.group(0)))
    return hits


def check_pii(rep, text, where, rule):
    for kind, val in pii_hits(text):
        rep.error(rule, where, "Looks like personal data (%s). Output files quote redacted text only." % kind, val)
    if "[MESSAGE WITHHELD]" in text:
        rep.error(rule, where, "Quotes a withheld message.")


# ---------------------------------------------------------------- guide

def corpus(dirpath):
    tickets = c.read_jsonl(os.path.join(dirpath, "tickets.redacted.jsonl"))
    by = {}
    for t in tickets:
        by[t["id"]] = [c.norm_ws(m["text"]) for m in t.get("messages", []) if m.get("role") == "agent" and not m.get("withheld")]
    return tickets, by


def quote_found(quote, ref, by):
    q = c.norm_ws(quote).strip("\"“”")
    q = c.norm_ws(q)
    if not q:
        return False
    return any(q in text for text in by.get(ref, []))


def check_guide(rep, path, dirpath):
    metrics = c.load_json(os.path.join(dirpath, "metrics.json"))
    ms = metrics["metrics"]
    _, by = corpus(dirpath)
    text = open(path, encoding="utf-8").read()
    where = os.path.basename(path)
    if "[DRAFT" in text:
        rep.error("guide.draft_left", where, "A [DRAFT: ...] note is still in the guide.")
    check_pii(rep, text, where, "guide.pii")
    if metrics.get("small_sample") and not re.search(r"(?i)small sample", text):
        rep.error("guide.small_sample_not_stated", where, "Under %d replies: the guide must say the sample is small." % c.rules()["limits"]["small_sample"])

    section, blocks, cur = "", [], None
    table_rows = []
    for line in text.split("\n"):
        if line.startswith("## "):
            section = line[3:].strip().lower()
            cur = None
            continue
        if line.startswith("### "):
            cur = {"title": line[4:].strip(), "section": section, "lines": []}
            blocks.append(cur)
            continue
        if section.startswith("we are") and line.startswith("|") and not re.match(r"^\|[\s\-|:]+\|$", line) \
                and not re.match(r"(?i)^\|\s*we are\s*\|", line):
            table_rows.append(line)
        if cur is not None:
            cur["lines"].append(line)

    rule_blocks = [b for b in blocks if b["section"] in RULE_SECTIONS]
    if not rule_blocks:
        rep.error("guide.no_rules", where, "No rules found. Rules are ### headings under \"## Voice rules\".")
    for b in rule_blocks:
        body = "\n".join(b["lines"])
        evs = list(EVID_RE.finditer(body))
        if not evs:
            rep.error("guide.no_evidence", b["title"], "Rule has no evidence line (\"Evidence: n of N replies. Metric: `id`. Confidence: level.\").")
            continue
        quotes = [QUOTE_RE.match(l) for l in b["lines"] if l.startswith(">")]
        bad_fmt = [l for l in b["lines"] if l.startswith(">") and not QUOTE_RE.match(l)]
        for l in bad_fmt:
            rep.error("guide.quote_no_ticket", b["title"], "Quote has no ticket ID at the end, like (T-0012).", l)
        quotes = [q for q in quotes if q]
        need = 0
        for ev in evs:
            n, N, mid, conf = int(ev.group(1)), int(ev.group(2)), ev.group(3), ev.group(4)
            m = ms.get(mid)
            if not m:
                rep.error("guide.unknown_metric", b["title"], "Metric `%s` is not in metrics.json." % mid)
                continue
            if (n, N) != (m["n"], m["N"]):
                rep.error("guide.count_mismatch", b["title"], "Guide says %d of %d, metrics.json says %d of %d for `%s`." % (n, N, m["n"], m["N"], mid))
            if conf != m["confidence"]:
                rep.error("guide.confidence_mismatch", b["title"], "Guide says %s, metrics.json says %s for `%s`." % (conf, m["confidence"], mid))
            need = max(need, min(2, m["n"]))
        inline_only = all(re.match(r"^\s*[-*] ", l) or not l.strip() for l in b["lines"])
        if len(quotes) < need and not inline_only:
            rep.error("guide.too_few_quotes", b["title"], "Rule needs %d quoted replies, has %d." % (need, len(quotes)))
        for q in quotes:
            if not quote_found(q.group(1), q.group(2), by):
                rep.error("guide.quote_not_found", b["title"], "Quote is not in an agent reply in %s. Quotes must be copied exactly." % q.group(2), q.group(1))
    for row in table_rows:
        ids = re.findall(r"`([\w.\-]+)`", row)
        if not ids:
            rep.error("guide.table_row_unsourced", "We are / We are not", "Row names no metric in the \"Based on\" column.", row)
        for mid in ids:
            if mid not in ms:
                rep.error("guide.unknown_metric", "We are / We are not", "Metric `%s` is not in metrics.json." % mid, row)
    # an evidence line anywhere else in the file must also be true
    for ev in EVID_RE.finditer(text):
        m = ms.get(ev.group(3))
        if m and (int(ev.group(1)), int(ev.group(2))) != (m["n"], m["N"]) and not any(ev.group(0) in "\n".join(b["lines"]) for b in rule_blocks):
            rep.error("guide.count_mismatch", "outside rules", "Says %s of %s, metrics.json says %d of %d for `%s`." % (ev.group(1), ev.group(2), m["n"], m["N"], ev.group(3)))
    return len(rule_blocks)


# --------------------------------------------------------------- macros

def supported_facts(by):
    """Numbers with units that appear in at least two agent replies."""
    counts = {}
    for texts in by.values():
        seen = set()
        for text in texts:
            for m in FACT_NUM_RE.finditer(text):
                seen.add(norm_fact(m.group(0)))
        for s in seen:
            counts[s] = counts.get(s, 0) + 1
    need = c.rules()["limits"]["min_replies_for_policy_fact"]
    return set(k for k, v in counts.items() if v >= need)


def norm_fact(s):
    s = s.lower()
    s = re.sub(r"\s*(?:-|–|to)\s*(?=\d)", "-", s)
    s = re.sub(r"\b(business|working|calendar)\s", "", s)
    s = re.sub(r"\s+", "", s).replace("percent", "%")
    s = re.sub(r"(day|week|month|year|hour|minute)s$", r"\1", s)
    return s.replace("-day", "day") if re.match(r"^\d+-day$", s) else s


def check_macros(rep, dirpath, profile=None):
    R = c.rules()
    path = os.path.join(dirpath, "macros.json")
    data = c.load_json(path)
    _, by = corpus(dirpath)
    ok_facts = supported_facts(by)
    window = None
    if profile and profile.get("refund_window_days") is not None:
        window = "%s days" % profile["refund_window_days"]
        ok_facts.add(norm_fact(window))
        ok_facts.add(norm_fact("%s-day" % profile["refund_window_days"]))
    mpath = os.path.join(dirpath, "metrics.json")
    type_replies = {}
    if os.path.exists(mpath):
        type_replies = dict((t["id"], t["replies"]) for t in c.load_json(mpath)["ticket_types"])
    topic = [t for t in R["fact_topics"] if t["id"] == "return_window"][0]
    for m in data.get("macros", []):
        where = m.get("id") or m.get("title") or "?"
        body = m.get("body") or ""
        if not body.strip():
            rep.error("macro.empty_body", where, "Macro has no body.")
            continue
        if "[DRAFT" in body:
            rep.error("macro.draft_left", where, "A [DRAFT: ...] note is still in the macro.")
        for tok in macros_mod.TOKEN_RE.findall(body):
            if tok not in R["tokens"]:
                rep.error("macro.unknown_token", where, "{%s} is not a token this tool knows." % tok)
        for v in VAR_ANY:
            for hit in re.findall(v, body):
                rep.error("macro.platform_syntax_in_source", where, "macros.json uses neutral tokens such as {customer_first_name}. Platform syntax is added by macros.py.", hit)
        check_pii(rep, body, where, "macro.pii")
        low = body.lower()
        for kind, pat in sorted(R["macro_banned"].items()):
            hit = re.search(pat, low)
            if hit:
                rep.error("macro.banned." + metrics_mod.slug(kind), where, "Macro contains a %s. State what happens next and nothing else." % kind, hit.group(0))
        plain = re.sub(r"\[CONFIRM: [^\]]*\]", " ", body)
        for hit in FACT_NUM_RE.finditer(plain):
            if norm_fact(hit.group(0)) not in ok_facts:
                rep.error("macro.unsupported_fact", where, "This number is not in at least %d past replies%s. Write it as [CONFIRM: ...]." % (
                    R["limits"]["min_replies_for_policy_fact"], " or the policy on file" if profile else ""), hit.group(0))
        if window:
            for s in c.sentences(plain):
                val = facts_mod.topic_of(s, topic)
                if val and val != window:
                    rep.error("macro.window_differs_from_policy", where, "Macro says %s, the refund policy on file says %s." % (val, window), s)
        ty = m.get("type")
        if type_replies and ty in type_replies and type_replies[ty] < R["limits"]["min_replies_for_macro"]:
            rep.error("macro.too_few_replies", where, "Only %d replies of this type. No macro under %d." % (type_replies[ty], R["limits"]["min_replies_for_macro"]))
        if type_replies and ty and ty not in type_replies:
            rep.error("macro.unknown_type", where, "No tickets of type \"%s\" were found." % ty)
        for ref in m.get("source_refs") or []:
            if ref not in by:
                rep.error("macro.unknown_source", where, "Source ticket %s is not in the redacted file." % ref)
        bp_mod.check_macro(rep, where, body, data.get("best_practices") or [])
        if not re.search(r"\{customer_first_name\}|(?i:^(hi|hello|hey)\b)", body):
            rep.warn("macro.no_greeting", where, "Macro does not open with a greeting.")
    # platform files
    for fn in sorted(os.listdir(dirpath)):
        mm = re.match(r"^macros\.([a-z]+)\.json$", fn)
        if not mm or mm.group(1) not in R["platforms"]:
            continue
        check_platform_file(rep, os.path.join(dirpath, fn), mm.group(1))
    md = os.path.join(dirpath, "macros.md")
    if os.path.exists(md):
        text = open(md, encoding="utf-8").read()
        if "chargeback-reply" not in text:
            rep.error("macro.no_dispute_pointer", "macros.md", "macros.md must point dispute tickets to the chargeback-reply skill.")
        check_pii(rep, text, "macros.md", "macro.pii")
    return len(data.get("macros", []))


def platform_strings(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("before_import", "platform", "checked", "import", "endpoint"):
                continue
            for s in platform_strings(v):
                yield s
    elif isinstance(obj, list):
        for v in obj:
            for s in platform_strings(v):
                yield s
    elif isinstance(obj, str):
        yield obj


def check_platform_text(rep, text, platform, where):
    R = c.rules()
    pf = R["platforms"][platform]
    allowed = set(v for v in pf["tokens"].values() if v) | set(pf.get("also_allowed") or [])
    fb = pf.get("fallback_regex")
    own = pf["variable_regex"]
    for hit in re.findall(own, text):
        if hit in allowed or (fb and re.match("^" + fb + "$", hit)):
            continue
        rep.error("macro.bad_variable", where, "%s is not a variable in %s's documentation as read on %s." % (hit, pf["name"], R["checked"]), hit)
    foreign = [v for v in VAR_ANY if v != own]
    if platform == "plain":
        foreign = VAR_ANY
    for v in foreign:
        for hit in re.findall(v, text):
            rep.error("macro.wrong_syntax", where, "This is another platform's variable syntax. %s uses %s." % (pf["name"], pf["syntax"]), hit)
    for tok in macros_mod.TOKEN_RE.findall(text):
        if tok in R["tokens"]:
            rep.error("macro.neutral_token_left", where, "{%s} was not converted to a %s variable." % (tok, pf["name"]))
    if platform == "gorgias" and re.search(r"\{\{ticket\.customer\.firstname\}\}", text) and "blank" not in text:
        pass


def check_platform_file(rep, path, platform):
    where = os.path.basename(path)
    data = c.load_json(path)
    for s in platform_strings(data.get("macros", [])):
        check_platform_text(rep, s, platform, where)
        check_pii(rep, s, where, "macro.pii")
    pf = c.rules()["platforms"][platform]
    if platform == "gorgias":
        for b in data.get("macros", []):
            acts = b.get("actions") or []
            if not b.get("name") or not acts or acts[0].get("name") != "setResponseText" or "body_text" not in (acts[0].get("arguments") or {}):
                rep.error("macro.bad_shape", where, "Gorgias body needs name and a setResponseText action with body_text.")
    elif platform == "zendesk":
        for b in data.get("macros", []):
            mc = b.get("macro") or {}
            if not mc.get("title") or not any(a.get("field") in ("comment_value", "comment_value_html") for a in mc.get("actions") or []):
                rep.error("macro.bad_shape", where, "Zendesk body needs macro.title and a comment_value action.")
    elif platform == "helpscout":
        for b in data.get("macros", []):
            if not b.get("name") or "text" not in b:
                rep.error("macro.bad_shape", where, "Help Scout body needs name and text.")
    if data.get("import") != pf["import"]:
        rep.error("macro.bad_shape", where, "import should be \"%s\"." % pf["import"])


# ----------------------------------------------------- card, conflicts

def check_card(rep, path):
    text = open(path, encoding="utf-8").read()
    where = os.path.basename(path)
    body = "\n".join(l for l in text.split("\n") if not l.startswith("#"))
    n = len(c.words(body))
    limit = c.rules()["limits"]["voice_card_max_words"]
    if n > limit:
        rep.error("card.too_long", where, "Voice card is %d words. Limit %d." % (n, limit))
    if n < 40:
        rep.error("card.too_short", where, "Voice card is %d words. It should stand on its own." % n)
    if "[DRAFT" in text:
        rep.error("card.draft_left", where, "A [DRAFT: ...] note is still in the card.")
    check_pii(rep, text, where, "card.pii")
    low = c.straight(text).lower()
    for kind in ("review change", "review request", "password"):
        hit = re.search(c.rules()["macro_banned"][kind], low)
        if hit:
            rep.error("card.banned." + metrics_mod.slug(kind), where, "The card contains a %s." % kind, hit.group(0))
    return n


def check_inconsistencies(rep, path, dirpath):
    text = open(path, encoding="utf-8").read()
    where = os.path.basename(path)
    _, by = corpus(dirpath)
    if "[DRAFT" in text:
        rep.error("inconsistencies.draft_left", where, "A [DRAFT: ...] note is still in the file.")
    check_pii(rep, text, where, "inconsistencies.pii")
    n = 0
    for line in text.split("\n"):
        if not line.startswith(">"):
            continue
        q = QUOTE_RE.match(line)
        if not q:
            rep.error("inconsistencies.quote_no_ticket", where, "Quote has no ticket ID.", line)
            continue
        n += 1
        if not quote_found(q.group(1), q.group(2), by):
            rep.error("inconsistencies.quote_not_found", where, "Quote is not in an agent reply in %s." % q.group(2), q.group(1))
    jpath = os.path.join(dirpath, "inconsistencies.json")
    if os.path.exists(jpath):
        data = c.load_json(jpath)
        for t in data["topics"]:
            if t["conflict"] and t["label"] not in text:
                rep.error("inconsistencies.conflict_missing", where, "A conflict the script found is not in the file: %s." % t["label"])
    return n


def check_decisions(rep, dirpath):
    jpath = os.path.join(dirpath, "decisions.json")
    mpath = os.path.join(dirpath, "decisions.md")
    where = "decisions.md"
    if not os.path.exists(jpath):
        if os.path.exists(mpath):
            rep.error("decisions.no_records", where, "decisions.md exists but decisions.json does not, so its counts cannot be checked.")
        return 0
    tickets = c.read_jsonl(os.path.join(dirpath, "tickets.redacted.jsonl"))
    try:
        data = c.load_json(jpath)
    except ValueError as e:
        rep.error("decisions.bad_shape", "decisions.json", "Not valid JSON: %s" % e)
        return 0
    errs = decisions_mod.validate(data, tickets, decisions_mod.holdout_ids(dirpath))
    for rule, w, msg, q in errs:
        rep.error(rule, "decisions.json " + w, msg, q)
    if not os.path.exists(mpath):
        rep.error("decisions.not_tallied", where, "decisions.json exists but decisions.md does not. Run decisions.py tally.")
        return 0
    text = open(mpath, encoding="utf-8").read()
    if "[DRAFT" in text:
        rep.error("decisions.draft_left", where, "A [DRAFT] note is still in the file.")
    check_pii(rep, text, where, "decisions.pii")
    for line in decisions_mod.notes(text):
        p = decisions_mod.note_problems(line)
        if p and p[0] != "decisions.draft_left":
            rep.error(p[0], where, p[1], line)
    if errs:
        return 0
    want = decisions_mod.strip_notes(decisions_mod.render(data, tickets))
    got = decisions_mod.strip_notes(text)
    if want != got:
        i = next((k for k in range(min(len(want), len(got))) if want[k] != got[k]), min(len(want), len(got)))
        rep.error("decisions.md_differs", where, "Line %d differs from what decisions.py tally writes%s. Run tally again. Add your own sentences only as lines that start with \"Note: \"." % (
            i + 1, (": expected \"%s\"" % want[i][:120]) if i < len(want) else ""), got[i] if i < len(got) else "")
    return len(decisions_mod.records_of(data) or [])


def check_gaps(rep, path, dirpath):
    _, by = corpus(dirpath)
    return bp_mod.check(rep, path, dirpath, facts_in, quote_found, by, check_pii)


def check_holdout(rep, dirpath):
    import holdout as holdout_mod
    for rule, msg in holdout_mod.verify(dirpath):
        rep.error(rule, "side-by-side.md", msg)



# ---------------------------------------------------------------- audit

AUDIT_FIXED_NUMBERS = ("20",)  # the 20-minute call on the last page


def _visible(page):
    page = re.sub(r"(?is)<style\b.*?</style\s*>", " ", page)
    page = re.sub(r"(?is)<title\b.*?</title\s*>", " ", page)
    return html_mod.unescape(re.sub(r"(?s)<[^>]+>", " ", page))


def audit_html_problems(page, audit):
    """Checks on the rendered page itself, whoever wrote it. Returns (rule, where, message, quote) tuples."""
    import audit as au
    import render
    out = []
    slides = re.findall(r'(?s)<section class="s[^"]*" data-page="(\d+)">(.*?)</section>', page)
    if len(slides) != audit["page_count"]:
        out.append(("audit.pages", "html", "%d pages in the HTML, audit.json has %d." % (len(slides), audit["page_count"]), ""))
    cal = re.sub(r"^https?://", "", render.CAL_LINK)
    reg = set(audit["numbers"]) | set(AUDIT_FIXED_NUMBERS)
    for n, body in slides:
        where = "page %s" % n
        text = _visible(body)
        if au.WEBSITE not in text:
            out.append(("audit.website", where, "%s is missing from this page." % au.WEBSITE, ""))
        if n != "1" and audit["source"] not in c.norm_ws(text):
            out.append(("audit.source_line", where, "The source line is missing or changed.", ""))
        for rule, ch, name in au.BANNED_CHARS:
            if ch in text:
                out.append((rule, where, "Has %s." % name, ""))
        if c.EMOJI_RE.search(text):
            out.append(("audit.emoji", where, "Has an emoji.", ""))
        for rule, rx in au.BANNED_TOPICS:
            m = re.search(rx, text)
            if m:
                out.append((rule, where, "The audit does not report on this.", m.group(0)))
        probe = text.replace(cal, " ").replace(au.WEBSITE, " ")
        for kind, val in pii_hits(probe):
            out.append(("audit.pii", where, "Looks like personal data (%s)." % kind, val))
        if c.PLACEHOLDER_RE.search(text):
            out.append(("audit.masked_word", where, "Shows a masked word.", c.PLACEHOLDER_RE.search(text).group(0)))
        nums = au.numbers_in(probe.replace("Exhibit", " Exhibit"))
        bad = sorted(set(x for x in nums if au.norm_num(x) not in reg))
        if bad:
            out.append(("audit.number", where, "Not in audit.json: %s." % ", ".join(bad), ""))
        for block in re.findall(r'(?s)data-sort="desc"[^>]*>(.*?)(?:</table>|</div>\s*(?:<div class="legend"|<p class="note"|</div>|<div class="so"|$))', body):
            vals = [(int(v), bool(o)) for v, o in re.findall(r'data-n="(\d+)"( data-other="1")?', block)]
            core = [v for v, o in vals if not o]
            if core != sorted(core, reverse=True) or any(o for v, o in vals[:-1]):
                out.append(("audit.unsorted", where, "A list is not largest first with Other last: %s." % ", ".join(str(v) for v, o in vals), ""))
    for col in set(x.lower() for x in re.findall(r"#[0-9a-fA-F]{3,6}\b", page)):
        if col not in render.PALETTE:
            out.append(("audit.colour", "html", "Colour %s is not in the audit's palette (white, greys, one green)." % col, ""))
    if re.search(r"(?i)border-radius:\s*(?!50%)[^;\"]+;[^}]*padding", page):
        out.append(("audit.pill", "html", "A pill tag. The audit uses none.", ""))
    return out


def check_audit(rep, dirpath):
    import audit as au
    import render
    tickets = au.load_tickets(dirpath)
    cpath = os.path.join(dirpath, "audit.coding.json")
    apath = os.path.join(dirpath, "audit.json")
    if not os.path.exists(cpath):
        rep.error("audit.no_coding", "audit.coding.json", "Not found. Run audit.py draft, fill it in, then audit.py build.")
        return
    try:
        coding = c.load_json(cpath)
    except ValueError as e:
        rep.error("audit.coding", "audit.coding.json", "Not valid JSON: %s" % e)
        return
    built, P = au.build(tickets, coding)
    for i in P.items:
        rep.error(i["rule"], i["where"], i["message"], i["quote"])
    if not os.path.exists(apath):
        rep.error("audit.not_built", "audit.json", "Not found. Run audit.py build.")
        return
    if built is None:
        return
    on_disk = c.load_json(apath)
    if json.dumps(on_disk, sort_keys=True) != json.dumps(json.loads(json.dumps(built)), sort_keys=True):
        rep.error("audit.changed", "audit.json", "Differs from what audit.py build writes from the tickets and audit.coding.json. "
                                                 "It was edited by hand or is out of date. Change audit.coding.json and build again.")
        return
    for where in render.assert_sorted(built):
        rep.error("audit.unsorted", where, "Not largest first with Other last.")
    hpath = os.path.join(dirpath, render.HTML_NAME)
    if not os.path.exists(hpath):
        rep.error("audit.not_rendered", render.HTML_NAME, "Not found. Run render.py.")
        return
    page = open(hpath, encoding="utf-8").read()
    for rule, where, msg, quote in audit_html_problems(page, built):
        rep.error(rule, where, msg, quote)
    if render.strip_fit(page) != render.strip_fit(render.render_html(built)):
        rep.error("audit.html_changed", render.HTML_NAME, "Differs from what render.py writes from audit.json. Do not edit the page by hand: render again.")


# ---------------------------------------------------------- draft check

def check_draft(rep, text, dirpath):
    R = c.rules()
    P = R["phrases"]
    metrics = c.load_json(os.path.join(dirpath, "metrics.json"))
    ms = metrics["metrics"]

    def cite(mid):
        m = ms[mid]
        return "%d of %d replies, `%s`" % (m["n"], m["N"], mid)

    def usual(prefix):
        tops = metrics_mod.top(ms, prefix, 3)
        return [m for m in tops if m["share"] >= 0.2]

    gkey, glabel, _ = metrics_mod.greeting_of(text, P["greetings"])
    us = usual("greeting.")
    if us and ("greeting." + gkey) not in [m["id"] for m in us]:
        rep.error("draft.greeting", "greeting", "Opens with \"%s\". The team opens with %s." % (
            glabel, " or ".join("\"%s\" (%s)" % (m["label"].split(": ", 1)[1], cite(m["id"])) for m in us)))
    ckey, clabel, _, sform, _ = metrics_mod.signoff_of(text, P["closings"])
    us = usual("signoff.closing.")
    if us and ("signoff.closing." + ckey) not in [m["id"] for m in us]:
        rep.error("draft.closing", "sign-off", "Closes with \"%s\". The team closes with %s." % (
            clabel, " or ".join("\"%s\" (%s)" % (m["label"].split(": ", 1)[1], cite(m["id"])) for m in us)))
    us = usual("signoff.signature.")
    if us and ("signoff.signature." + sform) not in [m["id"] for m in us]:
        rep.error("draft.signature", "sign-off", "Signature form is \"%s\". The team signs with %s." % (
            metrics_mod.SIG_LABEL[sform], " or ".join("\"%s\" (%s)" % (m["label"].split(": ", 1)[1], cite(m["id"])) for m in us)))
    wc = len(c.words(text))
    cap = metrics["length"]["cap_words"]
    capm = "length.at_or_under_%d" % cap
    if wc > cap:
        rep.error("draft.length", "length", "%d words. The team stays at %d or fewer (%s), median %d." % (wc, cap, cite(capm), metrics["length"]["median_words"]))
    low = text.lower()
    strong = lambda mid: mid in ms and ms[mid]["share"] >= 0.9  # noqa: E731
    if (c.EMOJI_RE.search(text) or c.EMOTICON_RE.search(text)) and strong("emoji.none"):
        rep.error("draft.emoji", "punctuation", "Uses an emoji. The team does not (%s)." % cite("emoji.none"))
    if "!" in text and strong("exclaim.none"):
        rep.error("draft.exclamation", "punctuation", "Uses an exclamation mark. The team does not (%s)." % cite("exclaim.none"))
    if text.count("!") >= 3 and ms.get("exclaim.three_plus", {"share": 0})["share"] < 0.1:
        rep.error("draft.exclamation", "punctuation", "Three or more exclamation marks.")
    ap = sum(len(re.findall(p, low)) for p in P["apology"])
    if ap >= 2 and ms.get("apology.twice_plus", {"share": 0})["share"] < 0.2:
        rep.error("draft.double_apology", "apology", "%d apologies. The team apologises once at most (two or more in %s)." % (
            ap, cite("apology.twice_plus") if "apology.twice_plus" in ms else "0 replies"))
    if not any(re.search(p, low) for p in P["contraction"]) and strong("contractions.used") and wc > 25:
        rep.error("draft.no_contractions", "wording", "No contractions. The team uses them (%s)." % cite("contractions.used"))
    for name, pat in sorted(P["stiff"].items()):
        mid = "stiff." + metrics_mod.slug(name)
        hit = re.search(pat, low)
        if hit and mid in ms and ms[mid]["share"] < 0.05:
            rep.error("draft.phrase_not_used", "wording", "\"%s\": the team does not write this (%s)." % (name, cite(mid)), hit.group(0))
    sents = c.sentences(text)
    if strong("closing_offer.present") and not any(re.search(p, " ".join(sents[-4:]).lower()) for p in P["closing_offer"]):
        rep.warn("draft.no_closing_offer", "structure", "Does not invite a reply at the end. The team usually does (%s)." % cite("closing_offer.present"))
    return wc


# -------------------------------------------------------- rewrite check

FACT_RES = [
    ("amount", re.compile(r"[$€£]\s?\d[\d,]*(?:\.\d{1,2})?|\b\d[\d,]*(?:\.\d{1,2})?\s?(?:usd|eur|gbp|dollars?|euros?|pounds?)\b", re.I)),
    ("link", re.compile(r"(?:https?://|www\.)[^\s<>\"')\]]+", re.I)),
    ("email", redact_mod.EMAIL_RE),
    ("variable", re.compile(r"\{\{[^{}]*\}\}|\{%[^{}%]*%\}|\[(?:CONFIRM|FILL): [^\]]*\]|\[[A-Z][A-Z0-9_]+\]")),
    ("date", re.compile(r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/.]\d{1,2}(?:[/.]\d{2,4})?|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.? \d{1,2}(?:st|nd|rd|th)?(?:,? \d{4})?|\d{1,2}(?:st|nd|rd|th)? (?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*(?:,? \d{4})?|monday|tuesday|wednesday|thursday|friday|saturday|sunday|tomorrow|today)\b", re.I)),
    ("number", re.compile(r"(?<![\w.,])\d[\d,]*(?:\.\d+)?(?:\s?(?:-|–)\s?\d+)?(?:\s?%)?(?![\w])")),
]
WORD_NUMS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8",
             "nine": "9", "ten": "10", "twelve": "12", "fourteen": "14", "thirty": "30", "sixty": "60", "ninety": "90"}


def facts_in(text):
    out, taken = [], []
    t = text
    for kind, rx in FACT_RES:
        for m in rx.finditer(t):
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            taken.append(m.span())
            val = re.sub(r"\s+", "", m.group(0).lower()).rstrip(".,")
            if kind == "number":
                val = val.replace("–", "-")
            out.append((kind, val, m.group(0)))
    for w, d in WORD_NUMS.items():
        for m in re.finditer(r"(?i)\b%s\b(?=[ -](?:business |working )?(?:day|week|month|year|hour)s?\b)" % w, t):
            out.append(("number", d, m.group(0)))
    return out


def check_rewrite(rep, original, rewrite):
    fo, fr = facts_in(original), facts_in(rewrite)
    so = set((k, v) for k, v, _ in fo)
    sr = set((k, v) for k, v, _ in fr)
    vo, vr = set(v for _, v in so), set(v for _, v in sr)
    for kind, val, raw in fo:
        if (kind, val) not in sr and val not in vr:
            rep.error("rewrite.fact_dropped", kind, "The original has this %s and the rewrite does not." % kind, raw)
            sr.add((kind, val))
    for kind, val, raw in fr:
        if (kind, val) not in so and val not in vo:
            rep.error("rewrite.fact_added", kind, "The rewrite has this %s and the original does not." % kind, raw)
            so.add((kind, val))
    neg = lambda s: len(re.findall(r"(?i)\b(not|no|never|cannot|can't|won't|unable|don't|doesn't|isn't|aren't)\b", s))  # noqa: E731
    if (neg(original) == 0) != (neg(rewrite) == 0):
        rep.warn("rewrite.negation_changed", "meaning", "One version has a \"no\" or \"not\" and the other has none. Read both and confirm the answer did not change.")
    return len(fo)


# ----------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(description="Check support-voice outputs.")
    ap.add_argument("cmd", choices=["audit", "guide", "macros", "card", "inconsistencies", "decisions", "gaps", "holdout", "all", "draft", "rewrite"])
    ap.add_argument("--dir", default=None, help="the output folder from prepare.py")
    ap.add_argument("--file", default=None, help="file to check (guide, card, draft)")
    ap.add_argument("--text", default=None, help="draft text, for the draft check")
    ap.add_argument("--profile", default=None, help="refund-policy profile.json")
    ap.add_argument("--original", default=None)
    ap.add_argument("--rewrite", default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    rep = Report()
    if a.cmd == "rewrite":
        if not a.original or not a.rewrite:
            c.die("rewrite needs --original and --rewrite")
        check_rewrite(rep, open(a.original, encoding="utf-8").read(), open(a.rewrite, encoding="utf-8").read())
        sys.exit(rep.emit(a.json, "rewrite"))
    if not a.dir or not os.path.isdir(a.dir):
        c.die("--dir must be the output folder from prepare.py")
    profile = c.load_json(a.profile) if a.profile else None
    if a.cmd == "draft":
        text = a.text if a.text is not None else (open(a.file, encoding="utf-8").read() if a.file else None)
        if not text or not text.strip():
            c.die("draft needs --text or --file")
        check_draft(rep, text, a.dir)
        sys.exit(rep.emit(a.json, "draft"))
    if a.cmd == "audit" or (a.cmd == "all" and (os.path.exists(os.path.join(a.dir, "audit.json"))
                                                or os.path.exists(os.path.join(a.dir, "ticket-audit.html")))):
        check_audit(rep, a.dir)
    if a.cmd in ("guide", "all"):
        p = a.file if (a.file and a.cmd == "guide") else os.path.join(a.dir, "voice-guide.md")
        if os.path.exists(p):
            check_guide(rep, p, a.dir)
        elif a.cmd == "guide":
            c.die("not found: %s" % p)
    if a.cmd in ("macros", "all"):
        if os.path.exists(os.path.join(a.dir, "macros.json")):
            check_macros(rep, a.dir, profile)
        elif a.cmd == "macros":
            c.die("not found: macros.json in %s" % a.dir)
    if a.cmd in ("card", "all"):
        p = a.file if (a.file and a.cmd == "card") else os.path.join(a.dir, "voice-card.md")
        if os.path.exists(p):
            check_card(rep, p)
        elif a.cmd == "card":
            c.die("not found: %s" % p)
    if a.cmd in ("inconsistencies", "all"):
        p = os.path.join(a.dir, "inconsistencies.md")
        if os.path.exists(p):
            check_inconsistencies(rep, p, a.dir)
        elif a.cmd == "inconsistencies":
            c.die("not found: %s" % p)
    if a.cmd in ("decisions", "all"):
        if os.path.exists(os.path.join(a.dir, "decisions.json")) or os.path.exists(os.path.join(a.dir, "decisions.md")):
            check_decisions(rep, a.dir)
        elif a.cmd == "decisions":
            c.die("not found: decisions.json in %s" % a.dir)
    if a.cmd in ("gaps", "all"):
        p = a.file if (a.file and a.cmd == "gaps") else os.path.join(a.dir, "best-practice-gaps.md")
        if os.path.exists(p):
            check_gaps(rep, p, a.dir)
        elif a.cmd == "gaps":
            c.die("not found: %s" % p)
    if a.cmd in ("holdout", "all"):
        if os.path.exists(os.path.join(a.dir, "holdout-questions.json")) or a.cmd == "holdout":
            check_holdout(rep, a.dir)
    sys.exit(rep.emit(a.json, a.cmd))


if __name__ == "__main__":
    main()
