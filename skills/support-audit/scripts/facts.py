#!/usr/bin/env python3
"""Find places where agent replies state different facts on the same question.

Reads tickets.redacted.jsonl, pulls stated facts (return window, delivery time,
who pays return shipping, and so on) sentence by sentence, and reports every
topic where two or more different values were given. With --profile it also
compares the return window against a refund-policy profile.json.

The script reads words, not meaning. Two delivery times can both be right
(different products, different countries), so each conflict is for a person to
read and decide.

Usage:
  python3 facts.py support-audit-out/tickets.redacted.jsonl --out support-audit-out [--profile refund-policy-pack/profile.json]

Standard library only. No network.
"""

import argparse
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sv_common as c  # noqa: E402

CLOSING_NOTE = ("A voice guide and macros keep replies consistent while a person is choosing the macro. "
                "When volume means nobody has time to choose, that is the job an AI support agent does. "
                "This guide and these macros are the input it needs.")


def norm_value(groups):
    g = [x for x in groups if x is not None]
    if not g:
        return ""
    num = re.sub(r"\s*(?:-|–|to)\s*", "-", g[0].strip())
    unit = (g[1] if len(g) > 1 else "").strip().lower()
    tail = (g[2] if len(g) > 2 else "").strip().lower()
    if tail in ("%", "percent"):
        return "%s%%" % num
    if not unit:
        return num
    unit = re.sub(r"s$", "", unit).replace("working ", "business ")
    if unit == "week" and num.isdigit():
        num, unit = str(int(num) * 7), "day"
    plural = "" if num == "1" else "s"
    return "%s %s%s" % (num, unit, plural)


def topic_of(sentence, topic):
    low = sentence.lower()
    for p in topic.get("all", []):
        if not re.search(p, low):
            return None
    for p in topic.get("none", []):
        if re.search(p, low):
            return None
    for label, p in (topic.get("categories") or {}).items():
        if re.search(p, low):
            return label
    if topic.get("value"):
        m = re.search(topic["value"], low)
        if m:
            return norm_value(m.groups())
    return None


def qualifier_of(sentence, topic):
    for q, p in (topic.get("qualifiers") or {}).items():
        if re.search(p, sentence.lower()):
            return q
    return ""


def extract(tickets):
    topics = c.rules()["fact_topics"]
    found = collections.OrderedDict()
    for t, i, m in c.agent_replies(tickets):
        for s in c.sentences(m["text"]):
            for tp in topics:
                val = topic_of(s, tp)
                if not val:
                    continue
                q = qualifier_of(s, tp)
                if q == "_skip":  # a statement about one order, not a general rule
                    continue
                key = (tp["id"], q)
                found.setdefault(key, {"topic": tp, "qualifier": q, "values": collections.OrderedDict()})
                v = found[key]["values"].setdefault(val, {"value": val, "refs": [], "agents": collections.Counter(), "examples": []})
                if t["id"] not in v["refs"]:
                    v["refs"].append(t["id"])
                    v["agents"][m.get("agent") or "unknown"] += 1
                    if len(v["examples"]) < 3:
                        v["examples"].append({"ref": t["id"], "quote": c.norm_ws(s)[:260], "agent": m.get("agent") or ""})
    return found


def build(tickets, profile=None):
    found = extract(tickets)
    out = []
    for (tid, q), f in found.items():
        vals = sorted(f["values"].values(), key=lambda v: -len(v["refs"]))
        item = {"id": tid + ("." + q if q else ""), "topic": tid, "label": f["topic"]["label"] + (" (%s)" % q if q else ""),
                "values": [{"value": v["value"], "n": len(v["refs"]), "refs": v["refs"], "agents": dict(v["agents"]),
                            "examples": v["examples"]} for v in vals],
                "conflict": len(vals) > 1}
        pk = f["topic"].get("profile_key")
        if profile and pk and profile.get(pk) is not None and not q:
            want = "%s days" % profile[pk] if str(profile[pk]) != "1" else "1 day"
            item["policy_on_file"] = want
            item["differs_from_policy"] = [v["value"] for v in vals if v["value"] != want]
            if item["differs_from_policy"]:
                item["conflict"] = True
        out.append(item)
    out.sort(key=lambda x: (not x["conflict"], -sum(v["n"] for v in x["values"])))
    return {"conflicts": sum(1 for x in out if x["conflict"]), "topics": out,
            "replies_read": sum(1 for _ in c.agent_replies(tickets))}


def to_md(data, draft=True):
    L = ["# Inconsistencies", ""]
    L.append("Places where replies state different facts on the same question, from %d agent replies. "
             "The script matches words, so read each one: two values can both be right when they apply to different cases." % data["replies_read"])
    L.append("")
    conflicts = [t for t in data["topics"] if t["conflict"]]
    if not conflicts:
        L.append("No conflicting facts were found in the topics this script reads.")
        L.append("")
    for n, t in enumerate(conflicts, 1):
        L.append("## %d. %s" % (n, t["label"]))
        L.append("")
        if t.get("policy_on_file"):
            L.append("Policy on file (refund-policy `profile.json`): **%s**." % t["policy_on_file"])
            L.append("")
        L.append("| Stated | Replies | By agent |")
        L.append("|---|---|---|")
        for v in t["values"]:
            mark = " (differs from the policy on file)" if v["value"] in (t.get("differs_from_policy") or []) else ""
            L.append("| %s%s | %d | %s |" % (v["value"], mark, v["n"], ", ".join("%s %d" % (a, k) for a, k in sorted(v["agents"].items()))))
        L.append("")
        for v in t["values"]:
            for e in v["examples"][:2]:
                L.append("> %s (%s)" % (e["quote"], e["ref"]))
        L.append("")
        if draft:
            L.append("Reading: [DRAFT: say whether this is a real conflict or depends on the case, in one or two sentences]")
            L.append("")
        L.append("Owner decides: which answer is right. Until then, macros write this as `[CONFIRM: %s]`." % t["label"].lower())
        L.append("")
    same = [t for t in data["topics"] if not t["conflict"]]
    if same:
        L.append("## Stated the same way every time")
        L.append("")
        L.append("| Topic | Stated | Replies |")
        L.append("|---|---|---|")
        for t in same:
            v = t["values"][0]
            L.append("| %s | %s | %d |" % (t["label"], v["value"], v["n"]))
        L.append("")
    L.append("## What this does not check")
    L.append("")
    L.append("Only the topics above are read, in English, and only when the reply states a number or a clear yes or no. "
             "A wrong answer that every agent gives the same way is not a conflict and is not listed.")
    L.append("")
    if conflicts:
        L.append(CLOSING_NOTE)
        L.append("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Find facts that replies state differently.")
    ap.add_argument("redacted")
    ap.add_argument("--out", required=True)
    ap.add_argument("--profile", default=None, help="refund-policy profile.json")
    a = ap.parse_args(argv)
    tickets = [t for t in c.read_jsonl(a.redacted)]
    profile = c.load_json(a.profile) if a.profile else None
    data = build(tickets, profile)
    os.makedirs(a.out, exist_ok=True)
    c.write_json(os.path.join(a.out, "inconsistencies.json"), data)
    with open(os.path.join(a.out, "inconsistencies.draft.md"), "w", encoding="utf-8") as f:
        f.write(to_md(data))
    print("%d topics read, %d with conflicting answers." % (len(data["topics"]), data["conflicts"]))


if __name__ == "__main__":
    main()
