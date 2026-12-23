#!/usr/bin/env python3
"""One command from export to redacted, measured tickets.

Reads the export, masks personal data in memory, and only then writes anything:
tickets.redacted.jsonl, redaction-report.md, metrics.json, a voice-guide draft
with the evidence filled in, inconsistencies and a list of macro candidates.
The raw export is never copied and the unredacted text is never written.

Usage:
  python3 prepare.py export.json --out support-audit-out --keep "Brand,Product One" [--keep-domain brand.example]
  python3 prepare.py export.csv --map agent_reply=Answer --map customer_message=Question --out support-audit-out
  python3 prepare.py mail.mbox --agent-domain brand.example --out support-audit-out

Exit codes: 0 ready, 1 nothing usable, 2 usage or format problem, 3 the export has no reply text.

Standard library only. No network.
"""

import argparse
import hashlib
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sv_common as c  # noqa: E402
import audit  # noqa: E402
import bestpractice  # noqa: E402
import clean  # noqa: E402
import facts  # noqa: E402
import ingest  # noqa: E402
import macros  # noqa: E402
import metrics  # noqa: E402
import redact  # noqa: E402


def _source_key(raw, t):
    """A key from the export itself, before any masking: the source ticket id, else the first customer message."""
    if raw is not None:
        sid = str(raw.get("ticket_id") or "").strip()
        if sid:
            return "id:" + sid
        first = next((m.get("text") or "" for m in raw.get("messages", []) if m.get("role") == "customer"), "")
        return "text:" + re.sub(r"\s+", " ", first).strip()
    return "id:" + t["id"]


def pick_holdout(tickets, k, raw=None):
    """Set k tickets aside, chosen by a hash of the source ticket id.

    Masking choices (--keep, --no-keep, a new rules.json) never change the set: eligibility is read from the raw
    text and the order from the raw id. raw, when given, is the list of tickets before masking, in the same order.
    """
    if raw is not None and len(raw) != len(tickets):
        raw = None
    ok = []
    for i, t in enumerate(tickets):
        src = raw[i] if raw is not None else t
        roles = [m["role"] for m in t["messages"] if not m.get("withheld")]
        if "customer" in roles and "agent" in roles and roles.index("customer") < len(roles) - 1:
            sroles = [m.get("role") for m in src.get("messages", [])]
            if "customer" not in sroles or "agent" not in sroles[sroles.index("customer"):]:
                continue
            first_agent = sroles.index("agent", sroles.index("customer"))
            asked = " ".join(m.get("text") or "" for m in src["messages"][:first_agent] if m.get("role") == "customer")
            if len(re.findall(r"[A-Za-z]{2,}", re.sub(r"\[[A-Z_]+\]", " ", asked))) >= 5:
                ok.append((hashlib.sha256(_source_key(raw[i] if raw is not None else None, t).encode("utf-8")).hexdigest(), t))
    if len(ok) < k * 4:
        return []
    return sorted((t for _, t in sorted(ok, key=lambda x: x[0])[:k]), key=lambda t: t["id"])


def main(argv=None):
    ap = argparse.ArgumentParser(description="Export in, redacted and measured tickets out.")
    ap.add_argument("export")
    ingest.add_args(ap)
    ap.add_argument("--out", default="support-audit-out")
    ap.add_argument("--keep", default="", help="comma-separated brand and product names to leave unmasked")
    ap.add_argument("--keep-domain", default="", help="comma-separated domains of the business whose links may stay")
    ap.add_argument("--no-auto-keep", action="store_true", help="do not keep recurring product and plan names automatically")
    ap.add_argument("--no-keep", default="", help="comma-separated terms the automatic keep must leave masked")
    ap.add_argument("--mask-agents", action="store_true", help="mask agent first names too")
    ap.add_argument("--profile", default=None, help="refund-policy profile.json, to compare the return window against")
    ap.add_argument("--business", default="", help="business name for headings (also kept unmasked)")
    ap.add_argument("--max-tickets", type=int, default=2000, help="read at most this many tickets, spread evenly over the export (default 2000)")
    ap.add_argument("--holdout", action="store_true", help="voice mode only: set five tickets aside for the side-by-side test. "
                                                           "The audit reads every ticket, so this is off unless asked for")
    ap.add_argument("--no-holdout", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)

    try:
        fmt, tickets = ingest.from_args(a)
    except ingest.IngestError as e:
        c.die(str(e))
    if not tickets:
        c.die("no tickets found in the file", 1)
    total_in_file = len(tickets)
    if a.max_tickets and len(tickets) > a.max_tickets:
        step = len(tickets) / float(a.max_tickets)
        tickets = [tickets[int(i * step)] for i in range(a.max_tickets)]
    info = ingest.summary(fmt, tickets)
    keep = [x for x in a.keep.split(",") if x.strip()] + ([a.business] if a.business else [])
    R = c.rules()

    has_text = info["agent_replies"] + info["customer_messages"] + info["sender_unknown"] > 0
    if not has_text:
        # ticket-level export: mask the metadata, report the mix, stop
        out, r, ctx, stats, id_map = redact.redact_tickets(tickets, keep, a.keep_domain.split(","), a.mask_agents)
        os.makedirs(os.path.join(a.out, ".local"), exist_ok=True)
        c.write_jsonl(os.path.join(a.out, "tickets.redacted.jsonl"), out)
        c.write_json(os.path.join(a.out, ".local", "id-map.json"), id_map)
        with open(os.path.join(a.out, "redaction-report.md"), "w", encoding="utf-8") as f:
            f.write(redact.report_md(r, ctx, stats))
        data = metrics.compute(out)
        with open(os.path.join(a.out, "ticket-mix.md"), "w", encoding="utf-8") as f:
            f.write(metrics.mix_md(data))
        _gitignore(a.out)
        print(json.dumps({"status": "no_reply_text", "format": fmt, "tickets": len(tickets),
                          "wrote": ["redaction-report.md", "ticket-mix.md", "tickets.redacted.jsonl"],
                          "next": "This export has ticket-level data only. A voice guide needs reply text: see "
                                  "references/export-formats.md, then run again with that file and --meta this file."}, indent=2))
        sys.exit(3)
    if info["agent_replies"] == 0:
        c.die("the file has message text but no message could be identified as an agent reply. "
              "Use --map role=<column>, --agent-names, --agent-email or --agent-domain so replies can be told apart.", 3)

    cleaned = clean.clean_tickets(tickets)
    tickets = [t for t in tickets if t.get("messages")]
    out, stats = redact.run(tickets, a.out, keep, a.keep_domain.split(","), a.mask_agents, quiet=True,
                            auto_keep=not a.no_auto_keep, veto=a.no_keep.split(","))
    if any(cleaned.values()):
        with open(os.path.join(a.out, "redaction-report.md"), "a", encoding="utf-8") as f:
            f.write(CLEAN_MD % cleaned)
    n_replies = sum(1 for _ in c.agent_replies(out))
    if n_replies == 0:
        c.die("every agent reply was withheld by the redaction check. Nothing to measure.", 1)

    hold = []
    for name in ("holdout.json", "holdout-questions.json", os.path.join(".local", "holdout-answers.json")):
        if os.path.exists(os.path.join(a.out, name)):
            os.remove(os.path.join(a.out, name))
    if a.holdout and not a.no_holdout and n_replies >= R["limits"]["small_sample"]:
        hold = pick_holdout(out, R["limits"]["holdout"], raw=tickets)
        if hold:
            # the held-out tickets leave tickets.redacted.jsonl. Their questions go to holdout-questions.json and the
            # real replies to .local/, which the assistant never opens. holdout.py reveal joins them after the
            # assistant has written its own replies.
            hold_ids = set(t["id"] for t in hold)
            out = [t for t in out if t["id"] not in hold_ids]
            c.write_jsonl(os.path.join(a.out, "tickets.redacted.jsonl"), out)
            questions = []
            for t in hold:
                first_agent = next(i for i, m in enumerate(t["messages"]) if m["role"] == "agent" and i > 0
                                   and any(x["role"] == "customer" for x in t["messages"][:i]))
                questions.append({"id": t["id"], "subject": t.get("subject") or "",
                                  "customer": "\n\n".join(m["text"] for m in t["messages"][:first_agent] if m["role"] == "customer")})
            answers = [{"id": t["id"], "reply": next(m["text"] for i, m in enumerate(t["messages"]) if m["role"] == "agent"
                                                     and any(x["role"] == "customer" for x in t["messages"][:i]))} for t in hold]
            c.write_json(os.path.join(a.out, "holdout-questions.json"), {
                "how": "Write a reply to each customer message using the voice guide and save them to holdout-replies.json as "
                       "{\"replies\": [{\"id\": ..., \"reply\": ...}]}. Then run holdout.py reveal, which adds the real replies.",
                "questions": questions})
            c.write_json(os.path.join(a.out, ".local", "holdout-answers.json"), {
                "questions_sha256": hashlib.sha256(json.dumps(questions, sort_keys=True).encode("utf-8")).hexdigest(),
                "answers": answers})

    data = metrics.compute(out, held=len(hold))
    c.write_json(os.path.join(a.out, "metrics.json"), data)
    with open(os.path.join(a.out, "voice-guide.draft.md"), "w", encoding="utf-8") as f:
        f.write(metrics.skeleton(data, a.business or "[business name]"))
    with open(os.path.join(a.out, "ticket-mix.md"), "w", encoding="utf-8") as f:
        f.write(metrics.mix_md(data))
    with open(os.path.join(a.out, "best-practice-gaps.draft.md"), "w", encoding="utf-8") as f:
        f.write(bestpractice.draft_md(data, a.business or "[business name]"))
    profile = c.load_json(a.profile) if a.profile else None
    fdata = facts.build(out, profile)
    c.write_json(os.path.join(a.out, "inconsistencies.json"), fdata)
    with open(os.path.join(a.out, "inconsistencies.draft.md"), "w", encoding="utf-8") as f:
        f.write(facts.to_md(fdata))
    mdraft = macros.skeleton(a.out)
    mdraft["business"] = a.business
    c.write_json(os.path.join(a.out, "macros.draft.json"), mdraft)
    adraft = audit.draft([t for t in out if not t.get("holdout")], a.business)
    c.write_json(os.path.join(a.out, "audit.draft.json"), adraft)
    if not os.path.exists(os.path.join(a.out, "audit.coding.json")):
        c.write_json(os.path.join(a.out, "audit.coding.json"), audit.coding_skeleton(adraft))
    _gitignore(a.out)

    rj = c.load_json(os.path.join(a.out, "redaction-report.json"))
    print(json.dumps({
        "status": "ready",
        "format": fmt,
        "tickets": stats["tickets"],
        "tickets_in_file": total_in_file,
        "agent_replies_measured": data["replies"],
        "customer_messages": stats["customer_messages"],
        "internal_notes_dropped": stats["internal_dropped"],
        "sender_unknown_treated_as_customer": info["sender_unknown"],
        "masked_total": sum(rj["masked"].values()),
        "masked": rj["masked"],
        "messages_withheld": stats["withheld"],
        "small_sample": data["small_sample"],
        "holdout_tickets": len(hold),
        "removed_before_masking": cleaned,
        "ticket_types": dict((t["id"], t["tickets"]) for t in data["ticket_types"]),
        "macro_candidates": [m["id"] for m in mdraft["macros"]],
        "conflicting_facts": fdata["conflicts"],
        "best_practice_gaps": [bp["id"] for bp, _, _ in bestpractice.ranked(data)],
        "out": a.out,
        "audit": {"replies_reused": adraft["reused"]["replies_reused"], "reused_paragraphs": adraft["reused"]["paragraphs"],
                  "types_unsure": len(adraft["types"]["unsure"]), "period": adraft["period"]["text"],
                  "enough_tickets": len(adraft["types"]["of"]) >= audit.MIN_TICKETS},
        "read_next": ["redaction-report.md", "audit.draft.json", "tickets.redacted.jsonl"],
        "read_next_voice_mode": ["metrics.json", "voice-guide.draft.md", "inconsistencies.draft.md", "best-practice-gaps.draft.md",
                                 "macros.draft.json"] + (["holdout-questions.json"] if hold else []),
        "never_read": ["the export file", ".local/"],
    }, indent=2))


CLEAN_MD = """
## Removed before masking

Text the customer or agent did not write is removed first, so it is not measured as their words.

| What | Messages |
|---|---|
| Store contact-form wrapper (name, email and country fields dropped, the message kept) | %(contact_form)d |
| Review-app notification (the review text kept) | %(review_notification)d |
| Platform forward (the customer's message kept) | %(platform_forward)d |
| Quoted earlier email cut | %(quoted_text_cut)d |
| Same message sent twice in a row | %(duplicate_messages)d |
| Message empty after removal | %(emptied)d |
"""


def _gitignore(out):
    gi = os.path.join(out, ".gitignore")
    if not os.path.exists(gi):
        with open(gi, "w", encoding="utf-8") as f:
            f.write("# ticket data: never commit\n*\n")


if __name__ == "__main__":
    main()
