#!/usr/bin/env python3
"""Best-practice gaps: where the team's replies differ from a sourced practice, ranked by impact.

The practices, their metrics, weights and sources are in references/rules.json
("best_practices", "bp_sources"), generated from scripts/make_rules.py. Every
source is described in references/best-practices.md with its URL and the date
it was read. A practice whose sources are all UNVERIFIED is never ranked.

These are about how a reply reads to the customer: sign-off, time on a promise,
an alternative with a no, stock phrases, repeated questions, clarity. They are
not about refund or cancellation policy, which belongs to the owner.

prepare.py writes best-practice-gaps.draft.md. The assistant replaces each
[DRAFT] with a rewrite of the one real sentence shown, keeping its facts, and
saves best-practice-gaps.md. check.py then checks that file:

  - every gap the script ranked is there, in the same order, with the same counts
  - each source id exists and is not UNVERIFIED
  - each "Before (T-xxxx):" sentence is in an agent reply of that ticket
  - each "After:" keeps every number, date, link, amount and variable of its Before
  - every quote is in an agent reply of the ticket it names

Standard library only. No network.
"""

import os
import re

import sv_common as c

GAP_HEAD_RE = re.compile(r"^### (\d+)\. (.+)$")
BEFORE_RE = re.compile(r"^Before \((T-\d{4,})\): (.+)$")
AFTER_RE = re.compile(r"^After: (.+)$", re.S)
SOURCE_RE = re.compile(r"^Source: (.+)$")
PRACTICE_RE = re.compile(r"^Practice \(`([\w]+)`\): (.+)$")


def ranked(data):
    """Gaps the script will report, highest impact first: (practice, metric json, score)."""
    R = c.rules()
    ms = data["metrics"]
    srcs = R["bp_sources"]
    out = []
    for i, bp in enumerate(R["best_practices"]):
        if not any(srcs.get(s, {}).get("status") == "verified" for s in bp["sources"]):
            continue
        m = ms.get(bp["metric"])
        if not m or not m["N"]:
            continue
        if m["n"] < bp.get("min_n", R["limits"]["bp_min_n"]) or m["share"] < bp["min_share"]:
            continue
        out.append((bp, m, round(bp["weight"] * m["share"], 3), i))
    out.sort(key=lambda x: (-x[2], x[3]))
    return [(bp, m, s) for bp, m, s, _ in out]


def in_line(data):
    """Practices the replies already follow, for the short "Already in line" list."""
    R = c.rules()
    ms = data["metrics"]
    gaps = set(bp["id"] for bp, _, _ in ranked(data))
    out = []
    for bp in R["best_practices"]:
        m = ms.get(bp["metric"])
        if bp["id"] in gaps or not m or not m["N"]:
            continue
        out.append((bp, m))
    return out


def source_line(bp):
    R = c.rules()
    parts = ["%s (%s)" % (s, R["bp_sources"][s]["cite"]) for s in bp["sources"] if s in R["bp_sources"]]
    return "Source: %s. Read %s. Details in references/best-practices.md." % ("; ".join(parts), R["bp_checked"])


def evidence(m):
    return "Evidence: %d of %d replies. Metric: `%s`. Confidence: %s." % (m["n"], m["N"], m["id"], m["confidence"])


def draft_md(data, business="[business name]"):
    gaps = ranked(data)
    L = ["# Best-practice gaps: %s" % business, "",
         "How the replies read to a customer, measured against practices with a public source. "
         "This is about wording and service steps only. Refund and cancellation rules are the owner's and are in decisions.md.", "",
         "Ranked by impact: the tool's weight for each practice (3 high, 1 low) times the share of replies with the gap. "
         "Each gap shows one real sentence and a rewrite that keeps its facts.", "",
         "The macros and the voice card keep the team's current voice. To use a practice in them, add its id "
         "(shown in brackets after \"Practice\") to \"best_practices\" in macros.json.", ""]
    if data.get("small_sample"):
        L += ["**Small sample.** Under %d replies, so every count here is low confidence." % c.rules()["limits"]["small_sample"], ""]
    if not gaps:
        L += ["No gap passed the threshold. Nothing to change here.", ""]
    for k, (bp, m, score) in enumerate(gaps, 1):
        L.append("### %d. %s" % (k, bp["gap"]))
        L.append(evidence(m))
        L.append("Practice (`%s`): %s" % (bp["id"], bp["practice"]))
        L.append(source_line(bp))
        L.append("")
        for e in m["examples"][:2]:
            L.append("> %s (%s)" % (e["quote"], e["ref"]))
        L.append("")
        ex = m["examples"][0] if m["examples"] else None
        if ex:
            L.append("Before (%s): %s" % (ex["ref"], ex["quote"]))
        else:
            L.append("Before (T-0000): [DRAFT: one real sentence from a reply with this gap]")
        L.append("After: [DRAFT: the same sentence following the practice, with the same facts. Use [CONFIRM: ...] for anything the team must fill in]")
        L.append("")
    ok = in_line(data)
    zero = [(bp, m) for bp, m in ok if m["n"] == 0]
    low = [(bp, m) for bp, m in ok if m["n"] > 0]
    if zero:
        L += ["## Already in line", ""]
        for bp, m in zero:
            L.append("- %s. %s" % (bp["practice"].split(". ")[0].rstrip("."), evidence(m)))
        L.append("")
    if low:
        L += ["## Seen, below the ranking threshold", ""]
        for bp, m in low:
            L.append("- %s. %s" % (bp["gap"], evidence(m)))
        L.append("")
    return "\n".join(L)


def _placeholders(s):
    return re.sub(r"\[(?:CONFIRM|FILL): [^\]]*\]|\{[a-z_]+\}", " ", s)


def check(rep, path, dirpath, facts_in, quote_found, by, check_pii):
    """Check best-practice-gaps.md. facts_in, quote_found and check_pii come from check.py."""
    R = c.rules()
    data = c.load_json(os.path.join(dirpath, "metrics.json"))
    text = open(path, encoding="utf-8").read()
    where = os.path.basename(path)
    if "[DRAFT" in text:
        rep.error("bp.draft_left", where, "A [DRAFT: ...] note is still in the file.")
    check_pii(rep, text, where, "bp.pii")
    want = ranked(data)
    blocks, cur = [], None
    for line in text.split("\n"):
        h = GAP_HEAD_RE.match(line)
        if h:
            cur = {"n": int(h.group(1)), "title": h.group(2).strip(), "lines": []}
            blocks.append(cur)
            continue
        if line.startswith("## "):
            cur = None
            continue
        if cur is not None:
            cur["lines"].append(line)
    if len(blocks) < len(want):
        missing = [bp["gap"] for bp, _, _ in want[len(blocks):]]
        rep.error("bp.gap_missing", where, "The script ranked %d gaps and the file has %d. Missing: %s." % (len(want), len(blocks), "; ".join(missing)))
    by_practice = dict((bp["id"], bp) for bp in R["best_practices"])
    for k, b in enumerate(blocks):
        body = "\n".join(b["lines"])
        pr = next((PRACTICE_RE.match(l) for l in b["lines"] if PRACTICE_RE.match(l)), None)
        if not pr or pr.group(1) not in by_practice:
            rep.error("bp.unknown_practice", b["title"], "Gap has no \"Practice (`id`): ...\" line with a known practice id.")
            continue
        bp = by_practice[pr.group(1)]
        if k < len(want) and want[k][0]["id"] != bp["id"]:
            rep.error("bp.order", b["title"], "Gap %d should be \"%s\". Keep the script's order: it is ranked by impact." % (k + 1, want[k][0]["gap"]))
        if k >= len(want):
            rep.error("bp.not_ranked", b["title"], "This practice did not pass the threshold, so it is not a ranked gap.")
        ev = re.search(r"Evidence: (\d+) of (\d+) replies\. Metric: `([\w.\-]+)`\. Confidence: (high|medium|low)\.", body)
        m = data["metrics"].get(bp["metric"])
        if not ev:
            rep.error("bp.no_evidence", b["title"], "Gap has no evidence line.")
        elif not m or ev.group(3) != bp["metric"] or (int(ev.group(1)), int(ev.group(2))) != (m["n"], m["N"]) or ev.group(4) != m["confidence"]:
            rep.error("bp.count_mismatch", b["title"], "Evidence line does not match metrics.json for `%s`%s." % (
                bp["metric"], (": %d of %d, %s" % (m["n"], m["N"], m["confidence"])) if m else ""))
        src = next((SOURCE_RE.match(l) for l in b["lines"] if SOURCE_RE.match(l)), None)
        if not src:
            rep.error("bp.no_source", b["title"], "Gap has no \"Source: ...\" line.")
        else:
            ids = re.findall(r"\b(B\d+|U\d+)\b", src.group(1))
            for sid in ids:
                s = R["bp_sources"].get(sid)
                if not s:
                    rep.error("bp.unknown_source", b["title"], "Source %s is not in references/best-practices.md." % sid)
                elif s.get("status") != "verified":
                    rep.error("bp.unverified_source", b["title"], "Source %s is UNVERIFIED and cannot back a gap." % sid)
            if not ids:
                rep.error("bp.no_source", b["title"], "The Source line names no source id such as B3.")
        quotes = [re.match(r"^>\s?(.*?)\s*\((T-\d{4,})\)\s*$", l) for l in b["lines"] if l.startswith(">")]
        for q in quotes:
            if not q:
                rep.error("bp.quote_no_ticket", b["title"], "Quote has no ticket ID at the end, like (T-0012).")
            elif not quote_found(q.group(1), q.group(2), by):
                rep.error("bp.quote_not_found", b["title"], "Quote is not in an agent reply in %s." % q.group(2), q.group(1))
        before = next((BEFORE_RE.match(l) for l in b["lines"] if BEFORE_RE.match(l)), None)
        after = None
        for j, l in enumerate(b["lines"]):
            am = AFTER_RE.match(l)
            if am:
                more = []
                for l2 in b["lines"][j + 1:]:
                    if not l2.strip() or l2.startswith((">", "Before", "#")):
                        break
                    more.append(l2)
                after = AFTER_RE.match("After: " + "\n".join([am.group(1)] + more)) if more else am
                break
        if not before or not after:
            rep.error("bp.no_rewrite", b["title"], "Gap needs a \"Before (T-xxxx): ...\" line with a real sentence and an \"After: ...\" line.")
            continue
        if not quote_found(before.group(2), before.group(1), by):
            rep.error("bp.before_not_found", b["title"], "The Before sentence is not in an agent reply in %s." % before.group(1), before.group(2))
        a_text = after.group(1)
        if c.norm_ws(a_text) == c.norm_ws(before.group(2)):
            rep.error("bp.rewrite_unchanged", b["title"], "After is the same as Before.")
        fb = set(v for _, v, _ in facts_in(before.group(2)))
        fa_all = facts_in(_placeholders(a_text))
        fa = set(v for _, v, _ in fa_all)
        for kind, val, raw in facts_in(before.group(2)):
            if val not in fa and kind != "variable":
                rep.error("bp.fact_dropped", b["title"], "The Before sentence has this %s and the After does not." % kind, raw)
        for kind, val, raw in fa_all:
            if val not in fb:
                rep.error("bp.fact_added", b["title"], "The After adds this %s. Write a number the team has not confirmed as [CONFIRM: ...]." % kind, raw)
    # quotes anywhere else (for example a "Found by reading" section) must be real too
    for line in text.split("\n"):
        q = re.match(r"^>\s?(.*?)\s*\((T-\d{4,})\)\s*$", line)
        if q and not quote_found(q.group(1), q.group(2), by) and not any(line in bl["lines"] for bl in blocks):
            rep.error("bp.quote_not_found", where, "Quote is not in an agent reply in %s." % q.group(2), q.group(1))
    return len(blocks)


# practice ids an owner can switch on for macros, and what check.py then enforces
MACRO_OPT_IN = {
    "sign_name": "every macro ends with {agent_first_name}",
    "plain_phrases": "no macro says \"unfortunately\" or \"apologize for any inconvenience\"",
    "time_on_promise": "a macro that promises something says when, or holds a [CONFIRM: ...] for the time",
    "first_person": "a macro that says what will happen uses \"I\" at least once",
    "alternative_on_refusal": "a macro that says no also says what the customer can do instead",
}


def check_macro(rep, where, body, opted):
    R = c.rules()
    BP = R["bp_phrases"]
    low = c.straight(body).lower()
    for pid in opted:
        if pid not in MACRO_OPT_IN and pid not in [b["id"] for b in R["best_practices"]]:
            rep.error("macro.unknown_best_practice", where, "\"%s\" is not a best-practice id. Use one of: %s." % (pid, ", ".join(sorted(MACRO_OPT_IN))))
    if "sign_name" in opted and not re.search(r"\{agent_first_name\}\s*$", body.strip()):
        rep.error("macro.bp.sign_name", where, "The owner opted in to sign_name: end the macro with {agent_first_name}.")
    if "plain_phrases" in opted:
        for p in BP["stock_service"]:
            hit = re.search(p, low)
            if hit:
                rep.error("macro.bp.plain_phrases", where, "The owner opted in to plain_phrases.", hit.group(0))
    if "time_on_promise" in opted and any(re.search(p, low) for p in BP["promise"]):
        if not (any(re.search(p, low) for p in BP["when"]) or "[confirm:" in low):
            rep.error("macro.bp.time_on_promise", where, "The owner opted in to time_on_promise: say when, or add a [CONFIRM: ...] for the time.")
    if "first_person" in opted and not re.search(r"\bi\b|\bi'(ll|ve|m|d)\b", low):
        rep.error("macro.bp.first_person", where, "The owner opted in to first_person: the agent says \"I\" at least once.")
    if "alternative_on_refusal" in opted and any(re.search(p, low) for p in BP["refusal"]) and \
            not any(re.search(p, low) for p in BP["alternative"]):
        rep.error("macro.bp.alternative_on_refusal", where, "The owner opted in to alternative_on_refusal: say what the customer can do instead.")
