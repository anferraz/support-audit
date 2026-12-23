#!/usr/bin/env python3
"""Turn platform-neutral macros into each helpdesk's variable syntax.

  skeleton  list the ticket types that have enough replies for a macro
  build     write macros.md and macros.<platform>.json from macros.json

macros.json is written by the assistant from the team's own replies. Bodies use
neutral tokens such as {customer_first_name}. This script swaps each token for
the platform's variable, or for a [FILL: ...] note where the platform's
documentation prints no variable for it.

Usage:
  python3 macros.py skeleton --dir support-voice-out
  python3 macros.py build --dir support-voice-out --platform gorgias[,zendesk,...|all]

Standard library only. Nothing is sent to any helpdesk.
"""

import argparse
import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sv_common as c  # noqa: E402

TOKEN_RE = re.compile(r"\{([a-z_]{3,40})\}")
DISPUTE_POINTER = ("If the bank has already opened a dispute or chargeback, do not answer it with a macro. "
                   "That is a different job with its own deadlines: use the `chargeback-reply` skill.")
REFUND_POINTER = ("Refund macros state the policy on file and nothing more. If a `refund-policy` pack exists, its "
                  "`profile.json` is the source for the window and conditions, and its `macros.md` covers the refund "
                  "decisions in full.")
USE_NOTE = ("A macro with a `[FILL: ...]` or `[CONFIRM: ...]` left in must never be sent. `[FILL]` is for the agent, "
            "each time. `[CONFIRM]` is for the owner, once: decide the answer, then edit the macro.")


def skeleton(dirpath):
    R = c.rules()
    lim = R["limits"]
    metrics = c.load_json(os.path.join(dirpath, "metrics.json"))
    tickets = c.read_jsonl(os.path.join(dirpath, "tickets.redacted.jsonl"))
    type_of = metrics["ticket_type_of"]
    med = dict((k, v["median_words"]) for k, v in metrics["type_stats"].items())
    notes = dict((t["id"], t.get("note", "")) for t in R["ticket_types"])
    out = []
    for ty in metrics["ticket_types"]:
        if ty["id"] == "other" or ty["replies"] < lim["min_replies_for_macro"]:
            continue
        cands = []
        for t, i, m in c.agent_replies([t for t in tickets if not t.get("holdout")]):
            if type_of.get(t["id"]) == ty["id"]:
                cands.append((abs(len(c.words(m["text"])) - med.get(ty["id"], 60)), t["id"]))
        refs = []
        for _, ref in sorted(cands):
            if ref not in refs:
                refs.append(ref)
        entry = {"id": ty["id"], "type": ty["id"], "title": ty["label"], "tickets": ty["tickets"], "replies": ty["replies"],
                 "source_refs": refs[:4], "body": "", "confirm": []}
        if notes.get(ty["id"]):
            entry["note"] = notes[ty["id"]]
        out.append(entry)
        if len(out) >= lim["max_macros"]:
            break
    skipped = [{"type": ty["id"], "tickets": ty["tickets"], "replies": ty["replies"]} for ty in metrics["ticket_types"]
               if ty["id"] != "other" and ty["replies"] < lim["min_replies_for_macro"]]
    return {"business": "", "tokens": sorted(R["tokens"]), "macros": out, "skipped_under_%d_replies" % lim["min_replies_for_macro"]: skipped}


def render(body, platform):
    """Swap neutral tokens for the platform's variables. Returns (text, fills, unknown tokens)."""
    R = c.rules()
    pf = R["platforms"][platform]
    fills, unknown = [], []

    def rep(m):
        tok = m.group(1)
        if tok not in R["tokens"]:
            unknown.append(tok)
            return m.group(0)
        var = pf["tokens"].get(tok)
        if var is None:
            label = R["tokens"][tok]
            if label not in fills:
                fills.append(label)
            return "[FILL: %s]" % label
        return var
    return TOKEN_RE.sub(rep, body), fills, unknown


def to_html(text, br="<br>"):
    paras = [p for p in re.split(r"\n{2,}", text.strip())]
    return "".join("<div>%s</div>" % html.escape(p, quote=False).replace("\n", br) for p in paras) if br == "<br>" \
        else (br + br).join(html.escape(p, quote=False).replace("\n", br) for p in paras)


def platform_json(data, platform):
    R = c.rules()
    pf = R["platforms"][platform]
    items = []
    for m in data["macros"]:
        text, fills, _ = render(m["body"], platform)
        if platform == "gorgias":
            body = {"name": m["title"], "language": data.get("language", "en"),
                    "actions": [{"name": "setResponseText", "title": "Set response text", "type": "user",
                                 "arguments": {"body_text": text, "body_html": to_html(text)}}]}
        elif platform == "zendesk":
            body = {"macro": {"title": m["title"], "active": False,
                              "description": "Written from %d past replies. Review before activating." % m.get("replies", 0),
                              "actions": [{"field": "comment_value", "value": text},
                                          {"field": "comment_mode_is_public", "value": True}]}}
        elif platform == "helpscout":
            body = {"name": m["title"], "text": to_html(text, "<br />"), "chatText": text}
        else:
            body = {"name": m["title"], "body_text": text}
        items.append(body)
    return {"platform": pf["name"], "checked": R["checked"], "import": pf["import"], "endpoint": pf["endpoint"],
            "before_import": "Resolve every [FILL] and [CONFIRM] first." + ((" Not confirmed: " + pf["unverified"]) if pf["unverified"] else ""),
            "macros": items}


def to_md(data, platform, metrics=None):
    R = c.rules()
    pf = R["platforms"][platform]
    total = metrics["tickets"] if metrics else None
    L = ["# Saved replies%s" % (": " + data["business"] if data.get("business") else ""), ""]
    L.append("Written from this team's own past replies. Variables are in %s syntax (`%s`), checked against the vendor's documentation on %s."
             % (pf["name"], pf["syntax"], R["checked"]))
    L.append("")
    L.append(USE_NOTE)
    L.append("")
    if pf.get("missing_data"):
        L.append("**When a variable has no data.** " + pf["missing_data"])
        L.append("")
    if pf.get("unverified"):
        L.append("**Not confirmed.** " + pf["unverified"])
        L.append("")
    for n, m in enumerate(data["macros"], 1):
        text, fills, _ = render(m["body"], platform)
        L.append("## %d. %s" % (n, m["title"]))
        L.append("")
        seen = "Seen in %d%s tickets, %d replies." % (m.get("tickets", 0), (" of %d" % total) if total else "", m.get("replies", 0))
        L.append("%s Written from: %s." % (seen, ", ".join(m.get("source_refs") or []) or "n/a"))
        if fills:
            L.append("Fill each time: %s." % ", ".join("`[FILL: %s]`" % f for f in fills))
        confirms = re.findall(r"\[CONFIRM: [^\]]+\]", text)
        if confirms:
            L.append("Owner to confirm once: %s." % ", ".join("`%s`" % x for x in dict.fromkeys(confirms)))
        if m.get("note"):
            L.append(m["note"])
        L.append("")
        L.append("```text")
        L.append(text)
        L.append("```")
        L.append("")
    L.append("## Not covered by a macro")
    L.append("")
    key = [k for k in data if k.startswith("skipped_under_")]
    skipped = data.get(key[0]) if key else []
    if skipped:
        L.append("Ticket types with too few replies to write a macro from: %s." % ", ".join(
            "%s (%d)" % (s["type"].replace("_", " "), s["replies"]) for s in skipped))
        L.append("")
    L.append(DISPUTE_POINTER)
    L.append("")
    L.append(REFUND_POINTER)
    L.append("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build saved replies in each helpdesk's variable syntax.")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("skeleton")
    s.add_argument("--dir", required=True)
    b = sub.add_parser("build")
    b.add_argument("--dir", required=True)
    b.add_argument("--platform", default="plain", help="gorgias, zendesk, helpscout, intercom, plain, a comma list, or all")
    b.add_argument("--in", dest="infile", default=None, help="macros.json (default: <dir>/macros.json)")
    a = ap.parse_args(argv)
    R = c.rules()
    if a.cmd == "skeleton":
        data = skeleton(a.dir)
        c.write_json(os.path.join(a.dir, "macros.draft.json"), data)
        print("%d ticket types have enough replies for a macro: %s" % (len(data["macros"]), ", ".join(m["id"] for m in data["macros"])))
        return
    if a.cmd != "build":
        ap.print_help()
        sys.exit(2)
    plats = list(R["platforms"]) if a.platform == "all" else [p.strip() for p in a.platform.split(",") if p.strip()]
    for p in plats:
        if p not in R["platforms"]:
            c.die("unknown platform: %s. Platforms: %s" % (p, ", ".join(sorted(R["platforms"]))))
    data = c.load_json(a.infile or os.path.join(a.dir, "macros.json"))
    bad = []
    for m in data["macros"]:
        _, _, unknown = render(m.get("body", ""), plats[0])
        bad += ["%s: {%s}" % (m.get("id"), u) for u in unknown]
        if not (m.get("body") or "").strip():
            bad.append("%s: empty body" % m.get("id"))
    if bad:
        c.die("macros.json has problems, nothing written:\n  " + "\n  ".join(bad) + "\nTokens: " + ", ".join(sorted(R["tokens"])), 1)
    mpath = os.path.join(a.dir, "metrics.json")
    metrics = c.load_json(mpath) if os.path.exists(mpath) else None
    if metrics and not data.get("language"):
        data["language"] = metrics.get("language", "en")
    with open(os.path.join(a.dir, "macros.md"), "w", encoding="utf-8") as f:
        f.write(to_md(data, plats[0], metrics))
    for p in plats:
        c.write_json(os.path.join(a.dir, "macros.%s.json" % p), platform_json(data, p))
    print("Wrote macros.md (%s syntax) and %s" % (R["platforms"][plats[0]]["name"], ", ".join("macros.%s.json" % p for p in plats)))


if __name__ == "__main__":
    main()
