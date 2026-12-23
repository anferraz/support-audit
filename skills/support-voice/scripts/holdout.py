#!/usr/bin/env python3
"""The side-by-side test, with the real replies kept out of reach until the assistant has written its own.

prepare.py sets a few tickets aside. They are not in tickets.redacted.jsonl, so
nothing the assistant reads can leak their replies into the guide, the macros
or the card. Their customer messages are in holdout-questions.json. The real
replies are in .local/holdout-answers.json, which the assistant never opens.

  1. The assistant writes holdout-replies.json: {"replies": [{"id": "T-0007", "reply": "..."}]}
  2. python3 holdout.py reveal --dir OUT
     refuses unless every question has a reply, then writes side-by-side.md with
     both replies and a few measured differences. It records a fingerprint of the
     replies, so a reply changed after the reveal is caught by check.py.
  3. The assistant may add its reading of the result under the line "## Reading".

Usage:
  python3 holdout.py reveal --dir support-voice-out

Standard library only. No network.
"""

import argparse
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sv_common as c  # noqa: E402
import metrics as metrics_mod  # noqa: E402

READING = "## Reading"


def _sha(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _load(dirpath):
    q = os.path.join(dirpath, "holdout-questions.json")
    r = os.path.join(dirpath, "holdout-replies.json")
    a = os.path.join(dirpath, ".local", "holdout-answers.json")
    return (c.load_json(q) if os.path.exists(q) else None,
            c.load_json(r) if os.path.exists(r) else None,
            c.load_json(a) if os.path.exists(a) else None)


def problems(questions, replies):
    out = []
    if not replies or not isinstance(replies.get("replies"), list):
        return [("holdout.no_replies", "holdout-replies.json is missing or has no \"replies\" list. Write a reply to every question first.")]
    got = dict((r.get("id"), (r.get("reply") or "").strip()) for r in replies["replies"] if isinstance(r, dict))
    for qq in questions["questions"]:
        if not got.get(qq["id"]):
            out.append(("holdout.reply_missing", "No reply for %s. Write every reply before the reveal." % qq["id"]))
    for k in got:
        if k not in [qq["id"] for qq in questions["questions"]]:
            out.append(("holdout.unknown_ticket", "%s is not a holdout question." % k))
    for k, v in got.items():
        if "[DRAFT" in v:
            out.append(("holdout.draft_left", "The reply for %s still has a [DRAFT] note." % k))
    return out


def _measure(text):
    P = c.rules()["phrases"]
    g = metrics_mod.greeting_of(text, P["greetings"])[1]
    s = metrics_mod.signoff_of(text, P["closings"])
    return {"words": len(c.words(text)), "greeting": g, "closing": s[1], "signature": metrics_mod.SIG_LABEL[s[3]].lower()}


def render(questions, replies, answers):
    got = dict((r["id"], r["reply"].strip()) for r in replies["replies"])
    real = dict((x["id"], x["reply"]) for x in answers["answers"])
    L = ["# Side-by-side test", "",
         "These %d tickets were set aside before anything was read. The replies marked \"Ours\" were written from the voice guide "
         "before the real replies were opened. Replies fingerprint: %s." % (len(questions["questions"]), _sha(replies)[:16]), "",
         "| Ticket | Words (ours / real) | Greeting (ours / real) | Sign-off (ours / real) |", "|---|---|---|---|"]
    for qq in questions["questions"]:
        a, b = _measure(got[qq["id"]]), _measure(real.get(qq["id"], ""))
        L.append("| %s | %d / %d | %s / %s | %s (%s) / %s (%s) |" % (qq["id"], a["words"], b["words"], a["greeting"], b["greeting"],
                                                                 a["closing"], a["signature"], b["closing"], b["signature"]))
    L.append("")
    for qq in questions["questions"]:
        L += ["## %s%s" % (qq["id"], (": " + qq["subject"]) if qq.get("subject") else ""), "", "**Customer**", ""]
        L += ["> " + l if l.strip() else ">" for l in qq["customer"].split("\n")]
        L += ["", "**Ours**", ""]
        L += ["> " + l if l.strip() else ">" for l in got[qq["id"]].split("\n")]
        L += ["", "**Real**", ""]
        L += ["> " + l if l.strip() else ">" for l in real.get(qq["id"], "").split("\n")]
        L.append("")
    return "\n".join(L)


def _real_from(text, questions):
    out = []
    for qq in questions["questions"]:
        part = text.split("\n## %s" % qq["id"], 1)
        block = part[1].split("**Real**\n\n", 1)[1] if len(part) > 1 and "**Real**\n\n" in part[1] else ""
        lines = []
        for l in block.split("\n"):
            if not l.startswith(">"):
                break
            lines.append(l[2:] if l.startswith("> ") else "")
        out.append({"id": qq["id"], "reply": "\n".join(lines)})
    return out


def verify(dirpath):
    """Problems with side-by-side.md, for check.py."""
    questions, replies, answers = _load(dirpath)
    if not questions:
        return []
    path = os.path.join(dirpath, "side-by-side.md")
    if not os.path.exists(path):
        return [("holdout.not_revealed", "holdout-questions.json exists but side-by-side.md does not. Write holdout-replies.json, then run holdout.py reveal.")]
    p = problems(questions, replies)
    if p:
        return p
    text = open(path, encoding="utf-8").read()
    if not answers:
        # a copied folder without .local/: the real replies can only be read back from the file itself
        answers = {"answers": _real_from(text, questions)}
    head = text.split("\n" + READING)[0].rstrip("\n")
    if head != render(questions, replies, answers).rstrip("\n"):
        return [("holdout.changed", "side-by-side.md does not match holdout-replies.json and the real replies. "
                                    "A reply was changed after the reveal, or the file was edited above \"## Reading\". Run holdout.py reveal again.")]
    return []


def main(argv=None):
    ap = argparse.ArgumentParser(description="Reveal the real replies next to the assistant's, once all are written.")
    ap.add_argument("cmd", choices=["reveal"])
    ap.add_argument("--dir", required=True)
    a = ap.parse_args(argv)
    questions, replies, answers = _load(a.dir)
    if not questions:
        c.die("no holdout-questions.json in %s. The export was too small for a holdout, or prepare.py ran with --no-holdout." % a.dir, 1)
    p = problems(questions, replies)
    if p:
        for rule, msg in p:
            sys.stderr.write("%s: %s\n" % (rule, msg))
        sys.exit(1)
    if not answers:
        c.die("the real replies are missing from .local/. Run prepare.py again.", 1)
    if answers.get("questions_sha256") and answers["questions_sha256"] != hashlib.sha256(
            json.dumps(questions["questions"], sort_keys=True).encode("utf-8")).hexdigest():
        c.die("holdout-questions.json was edited after prepare.py wrote it. Run prepare.py again.", 1)
    path = os.path.join(a.dir, "side-by-side.md")
    reading = ""
    if os.path.exists(path):
        # a second reveal keeps what the assistant already wrote under "## Reading"
        with open(path, encoding="utf-8") as f:
            old = f.read()
        if READING in old:
            reading = old.split(READING, 1)[1].strip()
    with open(path, "w", encoding="utf-8") as f:
        f.write(render(questions, replies, answers) + "\n\n" + READING + "\n\n" + (reading + "\n" if reading else ""))
    print("Wrote %s. Read it and add what it shows under \"## Reading\"." % path)


if __name__ == "__main__":
    main()
