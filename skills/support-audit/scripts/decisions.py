#!/usr/bin/env python3
"""How the team decides: refunds, replacements, credit, exceptions, escalations.

Two steps, with the model in between:

  candidates  finds tickets whose agent replies use decision words (refund,
              replacement, store credit, exception, unfortunately we can't,
              manager, discount) and writes decisions.draft.json: one record per
              ticket for the model to fill in, plus the allowed vocabularies.
  tally       reads decisions.json (the filled-in copy), checks every record
              against the redacted tickets, and writes decisions.md: decisions
              by condition, the reasons agents stated, and every situation that
              ended in different decisions.

The model reads each ticket and records what it shows. Every count comes from
this script. Every quote must be in the named ticket. A record that breaks a
rule stops the tally with a message, and nothing is written.

Usage:
  python3 decisions.py candidates support-audit-out/tickets.redacted.jsonl --out support-audit-out
  python3 decisions.py tally --dir support-audit-out

Exit codes: 0 done, 1 a record failed the checks, 2 usage problem.

Standard library only. No network.
"""

import argparse
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sv_common as c  # noqa: E402

# The vocabularies. references/decision-vocabulary.md explains each one.
DECISIONS = [
    ("refund_full", "Full refund"),
    ("refund_partial", "Partial refund"),
    ("refund_refused", "Refund refused"),
    ("replacement", "Replacement sent"),
    ("exchange", "Exchange"),
    ("store_credit", "Store credit"),
    ("discount", "Discount or goodwill code"),
    ("order_cancelled", "Order cancelled"),
    ("cancellation_refused", "Cancellation refused"),
    ("subscription_cancelled", "Subscription or membership cancelled"),
    ("partial_refund_offered_to_keep", "Partial refund offered to keep the item"),
    ("return_offered", "Return offered"),
    ("evidence_requested", "Photo, video or proof asked for before deciding"),
    ("access_restored", "Access restored or login sent"),
    ("call_booked", "Call booked or rescheduled"),
    ("escalated", "Passed to a manager or another team"),
    ("request_refused", "Other request refused"),
    ("none", "No decision in this ticket"),
]
CONDITIONS = [
    ("within_window", "Inside the return window"),
    ("outside_window", "Outside the return window"),
    ("item_unopened", "Item unopened"),
    ("item_opened", "Item opened"),
    ("item_used", "Item used"),
    ("item_damaged", "Item arrived damaged"),
    ("item_faulty", "Item faulty or stopped working"),
    ("wrong_item", "Wrong item sent"),
    ("item_missing", "Parcel lost or never arrived"),
    ("late_delivery", "Delivery late"),
    ("not_as_described", "Not as described"),
    ("changed_mind", "Customer changed their mind"),
    ("did_not_suit", "Did not suit or fit the customer"),
    ("reaction", "Customer reports a reaction to the product"),
    ("duplicate_charge", "Charged twice"),
    ("forgot_to_cancel", "Forgot to cancel a subscription"),
    ("subscription", "Subscription order"),
    ("one_off", "One-off order"),
    ("digital_product", "Digital product or course"),
    ("cancel_request", "Customer asks to cancel"),
    ("refund_request", "Customer asks for a refund"),
    ("order_not_shipped", "Order not yet shipped"),
    ("order_processed", "Order already processed or packed"),
    ("order_in_transit", "Order already shipped or in transit"),
    ("price_or_delivery_promise", "Customer cites a price or delivery promise"),
    ("gift_or_deadline", "Customer needs it by a date"),
    ("expected_service_not_included", "Customer expected something the purchase does not include"),
    ("purchase_not_found", "Purchase or account not found"),
    ("course_not_started", "Course or programme not started"),
    ("course_used", "Course or programme already used"),
    ("payment_plan", "Bought on a payment plan or instalments"),
    ("financial_hardship", "Customer cites money trouble"),
    ("repeat_contact", "Customer has written in before about this"),
    ("loyal_customer", "Customer says they have ordered before"),
    ("first_order", "Customer says it is their first order"),
    ("mentions_bank", "Customer mentions their bank, a chargeback or a dispute"),
    ("legal_threat", "Customer mentions a lawyer or legal action"),
    ("regulator_complaint", "Customer mentions a complaint to a regulator or consumer agency"),
]
EXCLUSIVE = [("within_window", "outside_window"), ("subscription", "one_off"), ("item_unopened", "item_opened"),
             ("item_unopened", "item_used"), ("loyal_customer", "first_order"), ("order_not_shipped", "order_in_transit"),
             ("order_processed", "order_in_transit"), ("course_not_started", "course_used")]

# A customer who raises one of these can change the business's costs: a dispute carries a fee whether it is won or lost,
# and card networks act on a high dispute rate. Teams often decide these tickets by a rule of their own, so the tally
# reports them as risk rules for the owner to confirm, apart from the other situations.
RISK_CONDITIONS = ("mentions_bank", "legal_threat", "regulator_complaint")
RISK_REASON = ("The usual business reason: every card dispute costs a fee whether it is won or lost, and the card networks "
               "treat a dispute rate above 0.75%% of payments as excessive and can fine the business (Stripe, read %s). "
               "Legal and regulator complaints carry their own cost in time and fees.")
RISK_CHECKED = "2026-12-23"
GIVING = ("refund_full", "refund_partial", "replacement", "exchange", "store_credit", "discount", "order_cancelled",
          "subscription_cancelled", "partial_refund_offered_to_keep", "return_offered", "access_restored")
RISK_WHEN = {"mentions_bank": "a customer mentions their bank, a chargeback or a dispute",
             "legal_threat": "a customer mentions a lawyer or legal action",
             "regulator_complaint": "a customer mentions a complaint to a regulator"}

# Words in an agent reply that suggest a decision was made. Lower case.
DECISION_WORDS = [
    ("refund", r"\brefund"),
    ("replacement", r"\breplace(?:ment|d)?\b|\bre-?ship"),
    ("exchange", r"\bexchange\b"),
    ("store credit", r"\bstore credit\b|\baccount credit\b|\bcredit (?:to|on) your account\b|\bgift card\b"),
    ("exception", r"\bexception\b|\bone[- ]time\b|\bgoodwill\b|\bjust this once\b|\bon this occasion\b"),
    ("refusal", r"\bunfortunately\b|\b(?:we|i) (?:can't|can’t|cannot|can not|are unable to|am unable to|won't be able to)\b"
                r"|\bnot able to\b|\bnot eligible\b"),
    ("escalation", r"\bescalat|\bmanager\b|\bsupervisor\b|\bteam lead\b|\breferred (you|your)|\bforwarded (your|this|the)\b|\bpassed (this|your|it) (on|over|to)\b"
                   r"|\binternal team\b|\bsubmitted (your|a|the) [a-z ]{0,20}request\b"),
    ("not included", r"\b(?:does not|doesn't|doesn’t|did not) include\b|\bnot included\b|\bnot the one who\b"),
    ("discount", r"\bdiscount\b|\b\d+ ?% off\b|\bvoucher\b|\bcoupon\b"),
    ("cancellation", r"\bcancel"),
    ("evidence", r"\b(?:photo|picture|video|image|screenshot)s?\b"),
]
REASON_WORDS = r"(?i)\b(?:because|since|as a one[- ]time|as a goodwill|due to|given that|as it|as the|as your|so that)\b"

DEC_LABEL = dict(DECISIONS)
COND_LABEL = dict(CONDITIONS)
DEC_ORDER = dict((k, i) for i, (k, _) in enumerate(DECISIONS))
COND_ORDER = dict((k, i) for i, (k, _) in enumerate(CONDITIONS))
KEYS = ("ticket", "decision", "conditions", "exception", "agent_reason_quote", "customer_quote", "matched", "reason_sentences")
MIN_QUOTE_WORDS = 3
OTHER_RE = re.compile(r"^other:\s*(\S.{0,59})$")
TID_RE = re.compile(r"\bT-\d{4,}\b")
NOTE_PREFIX = "Note: "


# --------------------------------------------------------------- text

def agent_texts(t):
    return [c.norm_ws(m["text"]) for m in t.get("messages", [])
            if m.get("role") == "agent" and m.get("public", True) and not m.get("withheld") and (m.get("text") or "").strip()]


def customer_texts(t):
    return [c.norm_ws(m["text"]) for m in t.get("messages", [])
            if m.get("role") == "customer" and not m.get("withheld") and (m.get("text") or "").strip()]


def found_in(quote, texts):
    q = c.norm_ws(c.norm_ws(quote).strip("\"“”"))
    return bool(q) and any(q in x for x in texts)


def label(value, table):
    m = OTHER_RE.match(value or "")
    if m:
        return "Other: %s" % m.group(1).strip()
    return table.get(value, value)


def sort_key(value, order):
    return (order.get(value, len(order)), value)


def review_change(t):
    """True when the ticket talks about changing or removing a public review. Such tickets are left out."""
    rx = re.compile(c.rules()["review_change"])
    return any(rx.search(c.straight(m.get("text") or "")) for m in t.get("messages", []) if not m.get("withheld"))


def holdout_ids(dirpath):
    p = os.path.join(dirpath, "holdout-questions.json")
    if not os.path.exists(p):
        return set()
    return set(q["id"] for q in c.load_json(p).get("questions", []))


# --------------------------------------------------------- candidates

def candidates(tickets):
    out = []
    for t in tickets:
        if t.get("holdout") or review_change(t):
            continue
        texts = agent_texts(t)
        low = "\n".join(texts).lower()
        hits = [name for name, p in DECISION_WORDS if re.search(p, low)]
        # "send us a photo" asks for evidence. It is a decision only next to a decision word.
        if not hits or hits == ["evidence"]:
            continue
        reasons = []
        for m in t.get("messages", []):
            if m.get("role") != "agent" or m.get("withheld") or not m.get("public", True):
                continue
            for s in c.sentences(m.get("text") or ""):
                if re.search(REASON_WORDS, s) and c.norm_ws(s) not in reasons:
                    reasons.append(c.norm_ws(s))
        out.append({"ticket": t["id"], "decision": "[DRAFT]", "conditions": [], "exception": False,
                    "agent_reason_quote": "", "customer_quote": "", "matched": hits, "reason_sentences": reasons[:4]})
    return out


def draft(tickets):
    recs = candidates(tickets)
    return {
        "how": ("Read each ticket in full. Set decision to one value from decisions_vocabulary, or \"other: what\". "
                "List only conditions the ticket text shows, from conditions_vocabulary or \"other: what\". "
                "agent_reason_quote is the agent's stated reason, copied exactly from that ticket's agent reply, or \"\" if none was given. "
                "customer_quote is the customer's words that show the situation, copied exactly, or \"\". "
                "exception is true only when the agent says this is an exception. "
                "A ticket with two decisions gets two records. A ticket with none gets decision \"none\". "
                "matched and reason_sentences are hints from the script. Save as decisions.json, then run decisions.py tally."),
        "decisions_vocabulary": dict(DECISIONS),
        "conditions_vocabulary": dict(CONDITIONS),
        "records": recs,
    }


# ----------------------------------------------------------- validate

def records_of(data):
    if isinstance(data, dict):
        return data.get("records")
    return data


def validate(data, tickets, held=()):
    """Return a list of (rule, where, message, quote). Empty means valid."""
    errs = []
    held = set(held)
    recs = records_of(data)
    if not isinstance(recs, list):
        return [("decisions.bad_shape", "decisions.json", "Expected {\"records\": [...]} or a list of records.", "")]
    by = dict((t["id"], t) for t in tickets)
    seen = set()
    for i, r in enumerate(recs, 1):
        where = "record %d" % i
        if not isinstance(r, dict):
            errs.append(("decisions.bad_shape", where, "A record must be an object.", ""))
            continue
        tid = r.get("ticket")
        if tid:
            where = "record %d (%s)" % (i, tid)
        for k in sorted(r):
            if k not in KEYS:
                errs.append(("decisions.unknown_key", where, "Unknown key \"%s\". Allowed: %s." % (k, ", ".join(KEYS)), ""))
        t = by.get(tid)
        if tid in held:
            errs.append(("decisions.holdout_ticket", where, "%s is held out for the side-by-side test. Do not record it." % tid, ""))
            continue
        if t is not None and review_change(t):
            errs.append(("decisions.review_excluded", where, "%s is left out of the decision records. Remove this record." % tid, ""))
            continue
        if not tid or t is None:
            errs.append(("decisions.unknown_ticket", where, "Ticket %s is not in tickets.redacted.jsonl." % (tid or "(missing)"), ""))
            continue
        if t.get("holdout"):
            errs.append(("decisions.holdout_ticket", where, "%s is held out for the side-by-side test. Do not record it." % tid, ""))
        dec = r.get("decision")
        if not isinstance(dec, str) or not dec.strip():
            errs.append(("decisions.no_decision", where, "decision is missing.", ""))
        elif "[DRAFT" in dec:
            errs.append(("decisions.draft_left", where, "decision is still [DRAFT].", ""))
        elif dec not in DEC_LABEL and not OTHER_RE.match(dec):
            errs.append(("decisions.unknown_decision", where, "\"%s\" is not in the decision vocabulary. Use one of the listed values or \"other: what\"." % dec, dec))
        if (tid, dec) in seen:
            errs.append(("decisions.duplicate", where, "%s already has a record with decision \"%s\"." % (tid, dec), ""))
        seen.add((tid, dec))
        conds = r.get("conditions", [])
        if not isinstance(conds, list) or not all(isinstance(x, str) for x in conds):
            errs.append(("decisions.bad_shape", where, "conditions must be a list of strings.", ""))
            conds = []
        for x in conds:
            if x not in COND_LABEL and not OTHER_RE.match(x):
                errs.append(("decisions.unknown_condition", where, "\"%s\" is not in the condition vocabulary. Use one of the listed values or \"other: what\"." % x, x))
        if len(set(conds)) != len(conds):
            errs.append(("decisions.duplicate_condition", where, "A condition is listed twice.", ""))
        for a, b in EXCLUSIVE:
            if a in conds and b in conds:
                errs.append(("decisions.conflicting_conditions", where, "%s and %s cannot both be true." % (a, b), ""))
        if dec == "none" and conds:
            errs.append(("decisions.none_with_conditions", where, "A ticket with no decision has no conditions to record.", ""))
        exc = r.get("exception", False)
        if not isinstance(exc, bool):
            errs.append(("decisions.bad_shape", where, "exception must be true or false.", ""))
        for key, texts, whose in (("agent_reason_quote", agent_texts(t), "agent replies"), ("customer_quote", customer_texts(t), "customer messages")):
            q = r.get(key, "")
            if not isinstance(q, str):
                errs.append(("decisions.bad_shape", where, "%s must be a string." % key, ""))
                continue
            if not q.strip():
                continue
            if "[DRAFT" in q:
                errs.append(("decisions.draft_left", where, "%s is still a draft." % key, q))
            elif len(c.words(q)) < MIN_QUOTE_WORDS:
                errs.append(("decisions.quote_too_short", where, "%s needs at least %d words to be checked." % (key, MIN_QUOTE_WORDS), q))
            elif not found_in(q, texts):
                errs.append(("decisions.quote_not_found", where, "%s is not in the %s of %s. Quotes must be copied exactly." % (key, whose, tid), q))
        if exc is True and not (r.get("agent_reason_quote") or "").strip():
            errs.append(("decisions.exception_unquoted", where, "exception is true, so quote where the agent says it is an exception.", ""))
    return errs


# --------------------------------------------------------------- tally

def norm_records(data):
    out = []
    for r in records_of(data):
        out.append({"ticket": r["ticket"], "decision": r["decision"], "conditions": sorted(set(r.get("conditions") or []), key=lambda x: sort_key(x, COND_ORDER)),
                    "exception": bool(r.get("exception")), "reason": c.norm_ws(r.get("agent_reason_quote") or "").strip("\"“”"),
                    "customer": c.norm_ws(r.get("customer_quote") or "").strip("\"“”")})
    return out


def situation(conds):
    return " + ".join(label(x, COND_LABEL) for x in conds)


def render(data, tickets):
    order = dict((t["id"], i) for i, t in enumerate(tickets))
    recs = sorted(norm_records(data), key=lambda r: (order.get(r["ticket"], 0), sort_key(r["decision"], DEC_ORDER)))
    none = [r for r in recs if r["decision"] == "none"]
    recs = [r for r in recs if r["decision"] != "none"]
    cand = [x["ticket"] for x in candidates(tickets)]
    recorded = set(r["ticket"] for r in recs) | set(r["ticket"] for r in none)
    missing = [x for x in cand if x not in recorded]
    by_dec = collections.OrderedDict()
    for d in sorted(set(r["decision"] for r in recs), key=lambda x: sort_key(x, DEC_ORDER)):
        by_dec[d] = [r for r in recs if r["decision"] == d]

    L = ["# How the team decides", ""]
    rec_t = set(r["ticket"] for r in recs)
    extra = len(rec_t - set(cand))
    L.append("%d decisions recorded in %d tickets. The script flagged %d tickets by their wording%s. Held-out tickets are not read." % (
        len(recs), len(rec_t), len(cand), (", and %d more were found by reading" % extra) if extra else ""))
    L.append("")
    L.append("Every count here comes from `decisions.py tally`. Conditions are what the ticket text shows. "
             "Reasons are the agents' own words, quoted exactly from the named ticket.")
    L.append("")
    if not recs:
        L.append("No decisions were recorded.")
        L.append("")
    else:
        L.append("## Decisions")
        L.append("")
        L.append("| Decision | Tickets | Reason stated | Stated as an exception |")
        L.append("|---|---|---|---|")
        for d, rs in by_dec.items():
            n = len(rs)
            L.append("| %s | %d | %d of %d | %d of %d |" % (label(d, DEC_LABEL), n, sum(1 for r in rs if r["reason"]), n,
                                                          sum(1 for r in rs if r["exception"]), n))
        L.append("")
        for d, rs in by_dec.items():
            n = len(rs)
            L.append("## %s: %d %s" % (label(d, DEC_LABEL), n, "ticket" if n == 1 else "tickets"))
            L.append("")
            cc = collections.Counter(x for r in rs for x in r["conditions"])
            L.append("| Condition | Tickets |")
            L.append("|---|---|")
            for x in sorted(cc, key=lambda k: (-cc[k], sort_key(k, COND_ORDER))):
                L.append("| %s | %d of %d |" % (label(x, COND_LABEL), cc[x], n))
            nc = sum(1 for r in rs if not r["conditions"])
            if nc:
                L.append("| No condition recorded | %d of %d |" % (nc, n))
            L.append("")
            stated = [r for r in rs if r["reason"]]
            if stated:
                L.append("Reasons stated:")
                L.append("")
                for r in stated:
                    L.append("> %s (%s%s)" % (r["reason"], r["ticket"], ", stated as an exception" if r["exception"] else ""))
                L.append("")
            silent = [r["ticket"] for r in rs if not r["reason"]]
            if silent:
                L.append("No reason stated: %s." % ", ".join(silent))
                L.append("")
        # by condition
        conds = sorted(set(x for r in recs for x in r["conditions"]), key=lambda x: sort_key(x, COND_ORDER))
        if conds:
            L.append("## By condition")
            L.append("")
            L.append("| Condition | Tickets | Decisions |")
            L.append("|---|---|---|")
            for x in conds:
                rs = [r for r in recs if x in r["conditions"]]
                dc = collections.Counter(r["decision"] for r in rs)
                parts = ["%s %d" % (label(d, DEC_LABEL), dc[d]) for d in sorted(dc, key=lambda k: (-dc[k], sort_key(k, DEC_ORDER)))]
                L.append("| %s | %d | %s |" % (label(x, COND_LABEL), len(set(r["ticket"] for r in rs)), ", ".join(parts)))
            L.append("")
        # risk rules: tickets where the customer raised a dispute, a lawyer or a regulator
        risk_t = set(r["ticket"] for r in recs if any(x in RISK_CONDITIONS for x in r["conditions"]))
        L.extend(render_risk(recs, risk_t, order))
        # same situation: one outcome per ticket (a ticket can hold two decisions, such as a refusal and a credit)
        groups = collections.OrderedDict()
        for r in sorted(recs, key=lambda r: [sort_key(x, COND_ORDER) for x in r["conditions"]]):
            if r["conditions"] and r["ticket"] not in risk_t:
                groups.setdefault(tuple(r["conditions"]), collections.OrderedDict()).setdefault(r["ticket"], []).append(r)
        groups = collections.OrderedDict(
            (k, sorted(v.items(), key=lambda kv: order.get(kv[0], 0))) for k, v in groups.items())

        def outcome(rs):
            return tuple(sorted(set(r["decision"] for r in rs), key=lambda d: sort_key(d, DEC_ORDER)))

        def outcome_label(o):
            return " + ".join(label(d, DEC_LABEL) for d in o)

        split = [(k, v) for k, v in groups.items() if len(set(outcome(rs) for _, rs in v)) > 1]
        same = [(k, v) for k, v in groups.items() if len(set(outcome(rs) for _, rs in v)) == 1 and len(v) >= 2]
        L.append("## Same situation, different decision")
        L.append("")
        if risk_t:
            L.append("Tickets in the risk rules above are left out of this section and the next.")
            L.append("")
        if not split:
            L.append("No two tickets with the same conditions ended in different decisions.")
            L.append("")
        else:
            L.append("Tickets with exactly the same conditions that ended in different decisions. The owner decides which is right. "
                     "Until then, no macro states a rule for these, and the voice card says to ask a person.")
            L.append("")
            for i, (k, v) in enumerate(split, 1):
                L.append("### %d. %s: %d %s" % (i, situation(k), len(v), "ticket" if len(v) == 1 else "tickets"))
                L.append("")
                L.append("| Decision | Tickets | Reason stated |")
                L.append("|---|---|---|")
                oc = collections.OrderedDict()
                for o in sorted(set(outcome(rs) for _, rs in v),
                                key=lambda o: (-sum(1 for _, rs in v if outcome(rs) == o), [sort_key(d, DEC_ORDER) for d in o])):
                    oc[o] = [(tid, rs) for tid, rs in v if outcome(rs) == o]
                for o, items in oc.items():
                    L.append("| %s | %s | %d of %d |" % (outcome_label(o), ", ".join(tid for tid, _ in items),
                                                        sum(1 for _, rs in items if any(r["reason"] for r in rs)), len(items)))
                L.append("")
                for o, items in oc.items():
                    for tid, rs in items:
                        bits = ["- %s, %s." % (tid, outcome_label(o))]
                        cust = [r["customer"] for r in rs if r["customer"]]
                        if cust:
                            bits.append("Customer: \"%s\"." % cust[0].rstrip("."))
                        reasons = [r["reason"] for r in rs if r["reason"]]
                        bits.append(" ".join("Agent: \"%s\"." % x.rstrip(".") for x in reasons) if reasons else "Agent gave no reason.")
                        L.append(" ".join(bits))
                L.append("")
                L.append("Owner decides: which decision fits this situation.")
                L.append("")
        L.append("## Same situation, same decision")
        L.append("")
        if not same:
            L.append("No situation was seen in two or more tickets with one decision every time.")
            L.append("")
        else:
            L.append("Situations seen in two or more tickets where every ticket got the same decision. "
                     "Only these may go in the voice card or a macro as a rule.")
            L.append("")
            L.append("| Situation | Decision | Tickets |")
            L.append("|---|---|---|")
            for k, v in same:
                L.append("| %s | %s | %d of %d (%s) |" % (situation(k), outcome_label(outcome(v[0][1])), len(v), len(v),
                                                         ", ".join(tid for tid, _ in v)))
            L.append("")
    L.append("## Not counted")
    L.append("")
    L.append("- Read, no decision: %s." % (", ".join(r["ticket"] for r in none) if none else "none"))
    L.append("- Candidates with no record in decisions.json: %s." % (", ".join(missing) if missing else "none"))
    nocond = [r["ticket"] for r in recs if not r["conditions"]]
    L.append("- No condition recorded, so left out of the situation sections: %s." % (", ".join(nocond) if nocond else "none"))
    L.append("")
    L.append("## What this does not check")
    L.append("")
    L.append("The script checks that each record names a real ticket, uses the vocabulary, and quotes that ticket exactly. "
             "It does not check that the conditions are right: a person who reads the ticket can. "
             "Two tickets count as the same situation only when every condition matches.")
    L.append("")
    return "\n".join(L)


def _outcomes(recs, order):
    """ticket -> (sorted decisions), in ticket order."""
    by_t = collections.OrderedDict()
    for r in sorted(recs, key=lambda r: order.get(r["ticket"], 0)):
        by_t.setdefault(r["ticket"], set()).add(r["decision"])
    return collections.OrderedDict((t, tuple(sorted(d, key=lambda x: sort_key(x, DEC_ORDER)))) for t, d in by_t.items())


def _conds_by_ticket(recs):
    out = {}
    for r in recs:
        out.setdefault(r["ticket"], set()).update(r["conditions"])
    return out


def render_risk(recs, risk_t, order):
    if not risk_t:
        return []
    L = ["## Risk rules", "",
         "What the team does when a customer mentions a chargeback, a bank or payment-provider dispute, a lawyer or a regulator. "
         "Each one is reported as the team's rule, with its count, next to the same request without that mention. " + (RISK_REASON % RISK_CHECKED), ""]
    conds = _conds_by_ticket(recs)
    outs = _outcomes(recs, order)
    groups = collections.OrderedDict()
    for t in outs:
        if t not in risk_t:
            continue
        key = tuple(sorted(conds[t], key=lambda x: sort_key(x, COND_ORDER)))
        groups.setdefault(key, []).append(t)

    def ol(o):
        return " + ".join(label(d, DEC_LABEL) for d in o)

    for i, (key, tids) in enumerate(groups.items(), 1):
        risk = [x for x in key if x in RISK_CONDITIONS]
        rest = [x for x in key if x not in RISK_CONDITIONS]
        oc = collections.Counter(outs[t] for t in tids)
        L.append("### %d. %s%s" % (i, situation(risk), (", with " + situation(rest)) if rest else ""))
        L.append("")
        for o in sorted(oc, key=lambda o: (-oc[o], [sort_key(d, DEC_ORDER) for d in o])):
            these = [t for t in tids if outs[t] == o]
            when = " and ".join(RISK_WHEN[x] for x in risk)
            if rest:
                when += " (%s)" % situation(rest)
            L.append("Risk rule: when %s, the team does this: %s. %d of %d %s (%s)." % (
                when, ol(o), len(these), len(tids), "ticket" if len(tids) == 1 else "tickets", ", ".join(these)))
        if rest:
            same = [t for t in outs if t not in risk_t and set(x for x in conds.get(t, set()) if x not in RISK_CONDITIONS) == set(rest)]
            if same:
                sc = collections.Counter(outs[t] for t in same)
                parts = ["%s %d (%s)" % (ol(o), sc[o], ", ".join(t for t in same if outs[t] == o))
                         for o in sorted(sc, key=lambda o: (-sc[o], [sort_key(d, DEC_ORDER) for d in o]))]
                L.append("Same request without that mention: %s." % "; ".join(parts))
            else:
                main = [x for x in rest if x.endswith("_request")] or rest[:1]
                close = [t for t in outs if t not in risk_t and set(main) <= conds.get(t, set())]
                if close:
                    sc = collections.Counter(outs[t] for t in close)
                    parts = ["%s %d (%s)" % (ol(o), sc[o], ", ".join(t for t in close if outs[t] == o))
                             for o in sorted(sc, key=lambda o: (-sc[o], [sort_key(d, DEC_ORDER) for d in o]))]
                    L.append("Same request without that mention: no other ticket has exactly these conditions. "
                             "Closest comparison, tickets that share \"%s\" but differ in other conditions: %s." % (situation(main), "; ".join(parts)))
                else:
                    L.append("Same request without that mention: no other ticket has exactly these conditions (%s)." % situation(rest))
        L.append("")
        gives = any(d in GIVING for o in oc for d in o)
        if gives:
            L.append("Owner decides: confirm this as the team's rule. If it is, the same outcome can also be offered earlier, "
                     "to customers who ask without mentioning it.")
        else:
            L.append("Owner decides: confirm this as the team's rule, or set a different one for these tickets.")
        L.append("")
    return L


def strip_notes(text):
    """The script's lines only: drop the model's Note lines and repeated blank lines."""
    out = []
    for line in text.replace("\r\n", "\n").split("\n"):
        line = line.rstrip()
        if line.startswith(NOTE_PREFIX):
            continue
        if not line and out and not out[-1]:
            continue
        out.append(line)
    while out and not out[-1]:
        out.pop()
    return out


def _heading_key(line):
    return re.sub(r"^#+\s*(\d+\.\s*)?", "", line).strip().lower()


def keep_notes(old, new):
    """Put the model's Note lines from the last decisions.md back under the same headings in the new one.

    A note whose heading is gone goes to the end, so nothing the model wrote is lost silently.
    """
    by_head, head = collections.OrderedDict(), ""
    for line in old.replace("\r\n", "\n").split("\n"):
        if line.startswith("#"):
            head = _heading_key(line)
        elif line.startswith(NOTE_PREFIX):
            by_head.setdefault(head, []).append(line.rstrip())
    if not by_head:
        return new
    lines = new.rstrip("\n").split("\n")
    heads = [i for i, l in enumerate(lines) if l.startswith("#")]
    placed = set()
    for j in reversed(range(len(heads))):
        key = _heading_key(lines[heads[j]])
        if key not in by_head or key in placed:
            continue
        placed.add(key)
        end = heads[j + 1] if j + 1 < len(heads) else len(lines)
        k = end
        while k > heads[j] + 1 and not lines[k - 1].strip():
            k -= 1
        lines[k:k] = [""] + by_head[key]
    rest = [n for h, ns in by_head.items() if h not in placed for n in ns]
    if rest:
        lines += [""] + rest
    return "\n".join(lines) + "\n"


def notes(text):
    return [l for l in text.split("\n") if l.startswith(NOTE_PREFIX)]


def note_problems(line):
    """(rule, message) for a Note line the model added, or None."""
    if "[DRAFT" in line:
        return ("decisions.draft_left", "A [DRAFT] note is still in the file.")
    if re.search(r"\d", TID_RE.sub(" ", line)):
        return ("decisions.note_has_number", "A note may not contain a number. Counts come from the tally only.")
    return None


# ---------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(description="How the team decides: candidates for the model, then a checked tally.")
    sub = ap.add_subparsers(dest="cmd")
    p1 = sub.add_parser("candidates")
    p1.add_argument("redacted")
    p1.add_argument("--out", required=True)
    p2 = sub.add_parser("tally")
    p2.add_argument("--dir", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "candidates":
        tickets = c.read_jsonl(a.redacted)
        d = draft(tickets)
        os.makedirs(a.out, exist_ok=True)
        c.write_json(os.path.join(a.out, "decisions.draft.json"), d)
        print("%d candidate tickets written to decisions.draft.json. Fill them in, save as decisions.json, then run tally." % len(d["records"]))
        return
    if a.cmd == "tally":
        tp = os.path.join(a.dir, "tickets.redacted.jsonl")
        jp = os.path.join(a.dir, "decisions.json")
        if not os.path.exists(tp):
            c.die("not found: %s" % tp)
        if not os.path.exists(jp):
            c.die("not found: %s. Copy decisions.draft.json to decisions.json and fill it in first." % jp)
        tickets = c.read_jsonl(tp)
        try:
            data = c.load_json(jp)
        except ValueError as e:
            c.die("decisions.json is not valid JSON: %s" % e, 1)
        errs = validate(data, tickets, holdout_ids(a.dir))
        if errs:
            for rule, where, msg, q in errs:
                sys.stderr.write("error %s [%s]: %s%s\n" % (rule, where, msg, (' "%s"' % q[:160]) if q else ""))
            sys.stderr.write("%d errors. decisions.md was not written. Fix decisions.json and run tally again.\n" % len(errs))
            sys.exit(1)
        mp = os.path.join(a.dir, "decisions.md")
        text = render(data, tickets)
        if os.path.exists(mp):
            with open(mp, encoding="utf-8") as f:
                text = keep_notes(f.read(), text)
        with open(mp, "w", encoding="utf-8") as f:
            f.write(text)
        recs = [r for r in records_of(data) if r["decision"] != "none"]
        print("%d decisions tallied. decisions.md written." % len(recs))
        return
    ap.print_help()
    sys.exit(2)


if __name__ == "__main__":
    main()
