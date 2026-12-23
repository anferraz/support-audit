#!/usr/bin/env python3
"""Run the deterministic checks for the scripts against invented tickets.

1. rules.json matches what scripts/make_rules.py generates.
2. Every input format parses to the same tickets, with internal notes kept out.
3. Gorgias ticket CSV: four header layouts with different custom-field columns.
4. Planted personal data is masked, and ordinary text (prices, day counts, product names) is not.
5. Fail closed: a message that still shows a pattern after masking is withheld whole.
6. Macro variables: only each platform's documented syntax passes, planted bad macros fail for the right reason.
7. Voice guide: every rule has counts and quotes that match the data, and a tampered guide fails.
8. Inconsistencies, small-sample behaviour, check mode, rewrite mode.
8b. How the team decides: candidates, an exact tally, and tampered records or counts that fail.
9. The two worked examples reproduce byte for byte and pass their own checks.
10. Repo hygiene: no absolute paths, no middle dots, no real-looking email domains.

Every ticket is invented. This tests the scripts. It does not test what a model
writes, only that a guide or macro that breaks the rules cannot pass the check.

Usage: python3 evals/run_evals.py
"""

import filecmp
import html as html_mod
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
SKILL = os.path.join(ROOT, "skills", "support-audit")
SCRIPTS = os.path.join(SKILL, "scripts")
FIX = os.path.join(HERE, "fixtures")
sys.path.insert(0, SCRIPTS)

import audit as audit_mod  # noqa: E402
import bestpractice as bp_mod  # noqa: E402
import check as check_mod  # noqa: E402
import clean as clean_mod  # noqa: E402
import holdout as holdout_mod  # noqa: E402
import metrics as metrics_mod  # noqa: E402
import decisions as decisions_mod  # noqa: E402
import facts as facts_mod  # noqa: E402
import ingest as ingest_mod  # noqa: E402
import macros as macros_mod  # noqa: E402
import redact as redact_mod  # noqa: E402
import render as render_mod  # noqa: E402
import sv_common as c  # noqa: E402

EXAMPLES = {
    "store": ["input/gorgias-messages.json", "--meta", "input/gorgias-tickets.csv", "--profile", "input/profile.json",
                           "--holdout", "--business", "Your Store",
                           "--keep", "Kelp Cleanser,Sea Fennel Serum,Tidewater Moisturiser,Samphire Eye Balm,Support Team"],
    "academy": ["input/helpscout-conversations.json", "--holdout", "--business", "Your Academy",
                          "--keep", "Rigid Heddle Basics,Tapestry Weaving Foundations,Loom Setup Masterclass"],
}


def run(script, args, cwd=None, base=SCRIPTS):
    p = subprocess.run([sys.executable, os.path.join(base, script)] + args, capture_output=True, text=True, cwd=cwd)
    return p.returncode, p.stdout, p.stderr


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class T(object):
    def __init__(self):
        self.failures = []
        self.total = 0

    def check(self, name, cond, detail=""):
        self.total += 1
        if not cond:
            self.failures.append("%s: %s" % (name, detail))


def rules_of(rep):
    return sorted(set(i["rule"] for i in rep.errors))


# ------------------------------------------------------------------ 1
def rules_in_sync(t):
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "rules.json")
        code, _, err = run("make_rules.py", [out], base=os.path.join(ROOT, "scripts"))
        t.check("rules.json", code == 0, err)
        t.check("rules.json", code == 0 and filecmp.cmp(out, os.path.join(SKILL, "references", "rules.json"), shallow=False),
                "references/rules.json differs from scripts/make_rules.py output. Run make_rules.py.")
    md = open(os.path.join(SKILL, "references", "macro-variables.md"), encoding="utf-8").read()
    R = c.rules()
    for pid, pf in sorted(R["platforms"].items()):
        for tok, var in sorted(pf["tokens"].items()):
            if var and pid != "plain":
                t.check("macro-variables.md", var in md, "%s variable %s is in rules.json but not in macro-variables.md" % (pid, var))


# ------------------------------------------------------------------ 2
def formats(t):
    exp = load(os.path.join(FIX, "formats", "expected.json"))
    for case in exp["cases"]:
        path = os.path.join(FIX, "formats", case["file"])
        code, out, err = run("ingest.py", [path] + case.get("args", []))
        name = "format " + case["file"]
        t.check(name, code == 0, "exit %d %s" % (code, err))
        if code != 0:
            continue
        got = json.loads(out)
        t.check(name, got["format"] == case["format"], "detected %s, expected %s" % (got["format"], case["format"]))
        for k, v in case["expect"].items():
            t.check(name, got[k] == v, "%s: got %s, expected %s" % (k, got[k], v))
        t.check(name, got["sender_unknown"] == 0, "%d messages with unknown sender" % got["sender_unknown"])
        t.check(name, not re.search(r"@|Whitlock|Carvalho", out), "the summary printed ticket content")
        # the text itself: the first agent reply must carry the same sentence in every format
        fmt, tickets = _ingest(path, case.get("args", []))
        replies = [m["text"] for tk in tickets for m in tk["messages"] if m["role"] == "agent" and m["public"]]
        t.check(name, any(exp["first_reply_contains"] in r for r in replies), "reply text did not survive parsing")
        t.check(name, not any("<" in r and ">" in r and re.search(r"</?(p|div|br)", r) for r in replies), "HTML left in reply text")
        t.check(name, not any("earlier message quoted here" in r for r in replies), "quoted earlier email was not stripped")
        t.check(name, not any("Checked with the warehouse" in m["text"] for tk in tickets for m in tk["messages"] if m["public"]),
                "an internal note was treated as public")
        t.check(name, not any("Was this helpful?" in m["text"] for tk in tickets for m in tk["messages"]), "a bot message was kept")
    # errors that must be clear
    code, _, err = run("ingest.py", [os.path.join(FIX, "formats", "mailbox.mbox")])
    t.check("mbox without agent address", code == 2 and "--agent-domain" in err, "exit %d %s" % (code, err))
    code, _, err = run("ingest.py", [os.path.join(FIX, "formats", "generic-wide.csv")])
    t.check("csv auto-map", code == 0, "wide CSV with Question/Answer headers should map by itself: %s" % err)
    code, _, err = run("ingest.py", [os.path.join(FIX, "formats", "generic-wide.csv"), "--map", "agent_reply=Nope"])
    t.check("csv bad map", code == 2 and "no such column" in err, "exit %d %s" % (code, err))
    code, out, _ = run("ingest.py", [os.path.join(FIX, "formats", "generic-wide.csv"), "--columns"])
    t.check("csv --columns", code == 0 and json.loads(out)["columns"][:2] == ["Case", "Opened"] and "Whitlock" not in out, out[:200])


def _ingest(path, args):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("export")
    ingest_mod.add_args(ap)
    return ingest_mod.from_args(ap.parse_args([path] + args))


# ------------------------------------------------------------------ 3
def gorgias_csv(t):
    exp = load(os.path.join(FIX, "formats", "expected.json"))
    for g in exp["gorgias_ticket_csv"]:
        path = os.path.join(FIX, "formats", g["file"])
        name = "gorgias csv " + g["file"]
        fmt, tickets = ingest_mod.ingest(path)
        t.check(name, fmt == "gorgias_tickets_csv", "detected " + fmt)
        t.check(name, len(tickets) == g["tickets"], "%d tickets" % len(tickets))
        t.check(name, all(not tk["messages"] for tk in tickets), "a ticket-level export has no messages")
        header, _ = ingest_mod.read_csv_rows(path)
        n_custom = sum(1 for h in header if re.match(r"(?i)^(ticket|customer) field:", h))
        t.check(name, n_custom == g["custom_fields"], "%d custom-field columns, expected %d" % (n_custom, g["custom_fields"]))
        t.check(name, ("Contact reason" in tickets[0]["fields"]) == g["has_contact_reason"], "contact reason field")
        t.check(name, tickets[0]["fields"].get("Customer Type") in ("New", "Returning"), "customer field not read by name")
        t.check(name, tickets[0]["stats"]["agent_messages"] == 1 and tickets[0]["agent"]["name"], "stats or assignee missing")
        t.check(name, tickets[0]["channel"] == "email" and tickets[0]["subject"], "channel or subject missing")
        with tempfile.TemporaryDirectory() as d:
            code, out, err = run("prepare.py", [path, "--out", d])
            t.check(name, code == 3 and json.loads(out)["status"] == "no_reply_text", "exit %d %s" % (code, err))
            t.check(name, os.path.exists(os.path.join(d, "ticket-mix.md")), "ticket-mix.md not written")
            blob = "".join(open(os.path.join(d, f), encoding="utf-8").read() for f in os.listdir(d) if os.path.isfile(os.path.join(d, f)))
            t.check(name, "@" not in blob and "Whitlock" not in blob and "helpdesk.example" not in blob, "personal data in the ticket-level output")
            if g["has_contact_reason"]:
                mix = open(os.path.join(d, "ticket-mix.md"), encoding="utf-8").read()
                t.check(name, "Where is my order" in mix, "ticket mix did not use the contact reason field")
    # join: message JSON + ticket CSV
    fmt, tickets = ingest_mod.ingest(os.path.join(FIX, "formats", "gorgias-tickets-with-messages.json"),
                                     meta=os.path.join(FIX, "formats", "gorgias-ticket-export-c.csv"))
    t.check("gorgias join", all(tk.get("fields", {}).get("Contact reason") for tk in tickets), "--meta did not join fields by ticket ID")


# ------------------------------------------------------------------ 4
def pii(t):
    planted = load(os.path.join(FIX, "pii", "planted.json"))
    with tempfile.TemporaryDirectory() as d:
        code, out, err = run("redact.py", [os.path.join(FIX, "pii", "tickets.raw.jsonl"), "--out", d, "--keep", planted["keep"]])
        t.check("pii", code == 0, err)
        if code != 0:
            return
        red = open(os.path.join(d, "tickets.redacted.jsonl"), encoding="utf-8").read()
        report = open(os.path.join(d, "redaction-report.md"), encoding="utf-8").read()
        rj = load(os.path.join(d, "redaction-report.json"))
        for s in planted["must_not_survive"]:
            t.check("pii caught", s not in red, "still in the redacted file: %s" % s)
            t.check("pii caught", s not in report and s not in out, "printed in the report or the console: %s" % s)
        for s in planted["must_survive"]:
            t.check("pii false positive", s in red, "masked but should have been kept: %s" % s)
        for k, n in planted["expect_masked_at_least"].items():
            t.check("pii report", rj["masked"].get(k, 0) >= n, "%s: %d masked, expected at least %d" % (k, rj["masked"].get(k, 0), n))
            t.check("pii report", ("`[%s]`" % k) in report, "%s missing from redaction-report.md" % k)
        t.check("pii report", rj["stats"]["internal_dropped"] == 1, "internal note not dropped")
        t.check("pii local files", os.path.exists(os.path.join(d, ".local", "unsure-words.txt")) and os.path.exists(os.path.join(d, ".gitignore")),
                ".local/unsure-words.txt or .gitignore missing")
        t.check("pii ids", '"T-0001"' in red and '"ticket_id"' not in red and '"customer"' in red and '"email"' not in red,
                "ticket IDs or contact fields were not replaced")
        unsure = open(os.path.join(d, ".local", "unsure-words.txt"), encoding="utf-8").read()
        t.check("pii unsure", "Perpetua" in unsure and "Clementine" in unsure, "names with no name field should be masked as unsure and listed for the owner")
    with tempfile.TemporaryDirectory() as d:
        code, _, err = run("redact.py", [os.path.join(FIX, "pii", "tickets.raw.jsonl"), "--out", d, "--mask-agents"])
        red = open(os.path.join(d, "tickets.redacted.jsonl"), encoding="utf-8").read()
        t.check("pii --mask-agents", code == 0 and "Hollis" not in red and "Agent A" in red, "agent first name still present with --mask-agents")
    # single-line probes: (text, must be gone, must stay)
    probes = [
        ("Call me at 503.555.0199 after 5pm.", ["503.555.0199"], ["5pm"]),
        ("It cost $1,249.00 and took 10-14 business days.", [], ["$1,249.00", "10-14 business days"]),
        ("We open 9:30 to 17:00, 7 days a week, since 2019.", [], ["9:30", "17:00", "7 days", "2019"]),
        ("Use SPF 30 and the 50 ml size, 2 times a day.", [], ["SPF 30", "50 ml", "2 times"]),
        ("My card 5500-0000-0000-0004 was charged.", ["5500-0000-0000-0004", "0004"], ["charged"]),
        ("Send it to 88 Quarry Lane, Duluth, MN 55802 please.", ["88 Quarry Lane", "55802", "Duluth"], ["please"]),
        ("my email is tobias (at) mail (dot) example ok", ["tobias"], ["ok"]),
        ("Reference AB-77120-X and invoice INV20418.", ["77120", "INV20418"], ["Reference"]),
        ("The link https://shop.example/reset?token=abc123def456 expired.", ["token=abc123def456", "shop.example"], ["expired"]),
        ("Account number 00412233 and PIN 4471.", ["00412233", "4471"], ["Account"]),
        ("I ordered 3 items for 2 people on 11/04/2026.", [], ["3 items", "11/04/2026"]),
        ("You get 20% off orders over $50.", [], ["20%", "$50"]),
    ]
    ctx = redact_mod.Context([])
    r = redact_mod.Redactor(ctx)
    for text, gone, stay in probes:
        out = r.redact(text, "customer")
        for g in gone:
            t.check("pii probe", g not in out, "%r survived in %r" % (g, out))
        for s in stay:
            t.check("pii probe", s in out, "%r was masked in %r" % (s, out))
        t.check("pii probe", not r.residue(out), "residue %s in %r" % (r.residue(out), out))


# ------------------------------------------------------------------ 5
def fail_closed(t):
    tickets = [json.loads(l) for l in open(os.path.join(FIX, "pii", "tickets.raw.jsonl"), encoding="utf-8")]
    orig = redact_mod.Redactor.redact

    def leaky(self, text, role="field", signature_role=None):
        if "IBAN" in text:  # pretend the masking step missed this message
            return text
        return orig(self, text, role, signature_role)
    redact_mod.Redactor.redact = leaky
    try:
        out, r, ctx, stats, _ = redact_mod.redact_tickets(tickets)
    finally:
        redact_mod.Redactor.redact = orig
    blob = json.dumps(out)
    t.check("fail closed", stats["withheld"] == 1, "%d messages withheld, expected 1" % stats["withheld"])
    t.check("fail closed", "Etxeberria" not in blob and "NWBK" not in blob and "[MESSAGE WITHHELD]" in blob, "a message that failed the check was written out")
    t.check("fail closed", sum(1 for _ in c.agent_replies(out)) == 3, "withheld messages must not count as replies")
    r2 = redact_mod.Redactor(redact_mod.Context([]))
    for text, kind in (("mail me at x@y.example", "EMAIL"), ("see https://a.example/b", "URL"), ("id 123456", "NUMBER"), ("4 1 5 5 5 5 0 1 4 2", "NUMBER")):
        t.check("fail closed residue", kind in r2.residue(text), "%s not seen in %r" % (kind, text))
    with tempfile.TemporaryDirectory() as d:
        empty = os.path.join(d, "empty.txt")
        open(empty, "w").write("\n")
        code, _, _ = run("prepare.py", [empty, "--out", os.path.join(d, "o")])
        t.check("empty input", code != 0 and not os.path.exists(os.path.join(d, "o", "tickets.redacted.jsonl")), "empty input must write nothing")
        bad = os.path.join(d, "x.json")
        open(bad, "w").write('{"hello": 1}')
        code, _, err = run("prepare.py", [bad, "--out", os.path.join(d, "o")])
        t.check("unknown json", code == 2 and not os.path.exists(os.path.join(d, "o")), "exit %d" % code)
        # customer-only text: nothing can be measured, and nothing raw is written
        cust = os.path.join(d, "c.txt")
        open(cust, "w").write("Customer: where is my order 55512, I am Dana Whitlock\n")
        code, _, err = run("prepare.py", [cust, "--out", os.path.join(d, "o2")])
        t.check("no agent replies", code == 3 and not os.path.exists(os.path.join(d, "o2", "tickets.redacted.jsonl")), "exit %d" % code)


# ------------------------------------------------------------------ 6
def macro_checks(t):
    R = c.rules()
    exp = load(os.path.join(FIX, "macros-planted", "expected.json"))
    for case in exp["platform_text"]:
        rep = check_mod.Report()
        check_mod.check_platform_text(rep, case["text"], case["platform"], "probe")
        t.check("macro syntax %s" % case["platform"], rules_of(rep) == case["rules"], "%r: got %s, expected %s" % (case["text"], rules_of(rep), case["rules"]))
    with tempfile.TemporaryDirectory() as d:
        work = os.path.join(d, "o")
        shutil.copytree(os.path.join(ROOT, exp["dir"]), work)
        for fn in os.listdir(work):
            if re.match(r"macros\..*", fn):
                os.remove(os.path.join(work, fn))
        planted = load(os.path.join(FIX, "macros-planted", "macros.json"))
        profile = load(os.path.join(ROOT, exp["profile"]))
        for m in planted["macros"]:
            c.write_json(os.path.join(work, "macros.json"), {"business": "x", "macros": [m]})
            rep = check_mod.Report()
            check_mod.check_macros(rep, work, profile)
            t.check("planted macro " + m["id"], rules_of(rep) == exp["errors"][m["id"]], "got %s, expected %s" % (rules_of(rep), exp["errors"][m["id"]]))
        # the builder refuses unknown tokens and empty bodies
        c.write_json(os.path.join(work, "macros.json"), planted)
        code, _, err = run("macros.py", ["build", "--dir", work, "--platform", "gorgias"])
        t.check("macros build refuses", code == 1 and "customer_firstname" in err and not os.path.exists(os.path.join(work, "macros.gorgias.json")), "exit %d" % code)
    # every platform, from each example: built files pass, and only documented variables appear
    must = {"gorgias": ["{{ticket.customer.firstname}}", "{{current_user.firstname}}"],
            "zendesk": ["{{ticket.requester.first_name}}", "{{current_user.first_name}}"],
            "helpscout": ["{%customer.firstName,fallback=there%}", "{%user.firstName%}"],
            "intercom": ['{{first_name|fallback:"there"}}', "[FILL: agent's first name]"],
            "plain": ["[first name]", "[your first name]"]}
    for ex in sorted(EXAMPLES):
        with tempfile.TemporaryDirectory() as d:
            work = os.path.join(d, "o")
            shutil.copytree(os.path.join(FIX, "voice-examples", ex, "output"), work)
            code, out, err = run("macros.py", ["build", "--dir", work, "--platform", "all"])
            t.check("macros build " + ex, code == 0, err)
            for pid, pf in sorted(R["platforms"].items()):
                data = load(os.path.join(work, "macros.%s.json" % pid))
                text = "\n".join(check_mod.platform_strings(data["macros"]))
                allowed = set(v for v in pf["tokens"].values() if v) | set(pf["also_allowed"])
                found = re.findall(pf["variable_regex"], text)
                t.check("macro vars %s %s" % (ex, pid), found and all(v in allowed for v in found), "undocumented variable in %s" % sorted(set(found) - allowed))
                for s in must[pid]:
                    t.check("macro vars %s %s" % (ex, pid), s in text, "missing %s" % s)
                t.check("macro vars %s %s" % (ex, pid), not macros_mod.TOKEN_RE.search(re.sub(r"\{mailboxId\}", "", text)), "neutral token left")
                t.check("macro vars %s %s" % (ex, pid), len(data["macros"]) == len(load(os.path.join(work, "macros.json"))["macros"]), "macro count")
            g = load(os.path.join(work, "macros.gorgias.json"))["macros"][0]
            t.check("gorgias shape", g["actions"][0]["name"] == "setResponseText" and set(g["actions"][0]["arguments"]) == {"body_text", "body_html"} and g["name"], "create-macro body shape")
            z = load(os.path.join(work, "macros.zendesk.json"))["macros"][0]["macro"]
            t.check("zendesk shape", z["title"] and z["actions"][0]["field"] == "comment_value" and z["active"] is False, "macro body shape")
            h = load(os.path.join(work, "macros.helpscout.json"))["macros"][0]
            t.check("helpscout shape", set(h) == {"name", "text", "chatText"} and "<br />" in h["text"], "saved-reply body shape")
            t.check("intercom is copy and paste", load(os.path.join(work, "macros.intercom.json"))["import"] == "copy_paste", "intercom must not claim an import route")
            md = open(os.path.join(work, "macros.md"), encoding="utf-8").read()
            t.check("macros.md pointers", "chargeback-reply" in md and "refund-policy" in md and "must never be sent" in md, "pointer or use note missing")
    # the refund macro in example 1 states the window of the policy on file
    sm = load(os.path.join(FIX, "voice-examples", "store", "output", "macros.json"))
    prof = load(os.path.join(FIX, "voice-examples", "store", "input", "profile.json"))
    body = [m["body"] for m in sm["macros"] if m["type"] == "return_refund"][0]
    t.check("refund macro matches policy", ("within %d days" % prof["refund_window_days"]) in body, "refund macro does not state the profile's window")


# ------------------------------------------------------------------ 7
def guide_checks(t):
    for ex in sorted(EXAMPLES):
        d = os.path.join(FIX, "voice-examples", ex, "output")
        rep = check_mod.Report()
        n = check_mod.check_guide(rep, os.path.join(d, "voice-guide.md"), d)
        t.check("guide " + ex, not rep.errors, "; ".join(i["rule"] + " " + i["where"] for i in rep.errors))
        t.check("guide " + ex, n >= 12, "only %d rules" % n)
        text = open(os.path.join(d, "voice-guide.md"), encoding="utf-8").read()
        ev = check_mod.EVID_RE.findall(text)
        t.check("guide " + ex, len(ev) >= n, "%d evidence lines for %d rules" % (len(ev), n))
        t.check("guide " + ex, "We are / We are not" in text and "Open questions" in text and "Worth reconsidering" in text, "a section is missing")
    d = os.path.join(FIX, "voice-examples", "store", "output")
    good = open(os.path.join(d, "voice-guide.md"), encoding="utf-8").read()
    tickets_by_id = dict((x["id"], x) for x in c.read_jsonl(os.path.join(d, "tickets.redacted.jsonl")))
    mutations = [
        ("count changed", lambda s: re.sub(r"Evidence: (\d+) of (\d+) replies\. Metric: `greeting\.hi_name_comma`", lambda m: "Evidence: %d of %d replies. Metric: `greeting.hi_name_comma`" % (int(m.group(1)) - 1, int(m.group(2))), s, 1), "guide.count_mismatch"),
        ("confidence raised", lambda s: s.replace("Metric: `closing_offer.present`. Confidence: medium.", "Metric: `closing_offer.present`. Confidence: high."), "guide.confidence_mismatch"),
        ("quote altered", lambda s: s.replace("> I've attached a prepaid return label, so there's no cost to you. (T-0001)", "> I've attached a free return label, so there's no cost to you. (T-0001)"), "guide.quote_not_found"),
        ("quote from the wrong ticket", lambda s: s.replace("> Just reply here if you spot anything else. (T-0006)", "> Just reply here if you spot anything else. (T-0007)"), "guide.quote_not_found"),
        ("customer text quoted as a rule", lambda s: re.sub(r"(?m)^> .+ \((T-\d{4})\)$", lambda m: "> " + next(x["text"].split("\n")[0] for x in tickets_by_id[m.group(1)]["messages"] if x["role"] == "customer") + " (%s)" % m.group(1), s, 1), "guide.quote_not_found"),
        ("quotes removed", lambda s: re.sub(r"(### Open with[^\n]*\nEvidence:[^\n]*\n)(?:> [^\n]*\n)+", r"\1", s, 1), "guide.too_few_quotes"),
        ("rule with no evidence", lambda s: s.replace("## Tone by situation", "### Always sound friendly and professional\nBe warm.\n\n## Tone by situation"), "guide.no_evidence"),
        ("invented metric", lambda s: s.replace("Metric: `emoji.none`", "Metric: `emoji.never_ever`"), "guide.unknown_metric"),
        ("table row with no metric", lambda s: re.sub(r"(?m)^\| (?!We are |---)[^\n]*\|$", "| Friendly | Rude | |", s, 1), "guide.table_row_unsourced"),
        ("draft note left", lambda s: s + "\n- [DRAFT: decide]\n", "guide.draft_left"),
        ("quote without a ticket", lambda s: s.replace("> No problem at all. (T-0001)", "> No problem at all.", 1), "guide.quote_no_ticket"),
        ("personal data", lambda s: s + "\nAsk dana.whitlock10@mail.example about order #SM48213.\n", "guide.pii"),
    ]
    for name, fn, rule in mutations:
        bad = fn(good)
        t.check("guide mutation " + name, bad != good, "mutation did not change the guide")
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write(bad)
        rep = check_mod.Report()
        check_mod.check_guide(rep, f.name, d)
        os.unlink(f.name)
        t.check("guide mutation " + name, rule in rules_of(rep), "expected %s, got %s" % (rule, rules_of(rep)))
    # every example quote in metrics.json is itself verbatim in the corpus
    for ex in sorted(EXAMPLES):
        d = os.path.join(FIX, "voice-examples", ex, "output")
        _, by = check_mod.corpus(d)
        ms = load(os.path.join(d, "metrics.json"))["metrics"]
        bad = [(k, e["ref"]) for k, m in ms.items() for e in m["examples"] if not check_mod.quote_found(e["quote"], e["ref"], by)]
        t.check("metrics quotes " + ex, not bad, "quotes not found in the corpus: %s" % bad[:3])
        short = [k for k, m in ms.items() if m["n"] >= 2 and len(m["examples"]) < 2]
        t.check("metrics quotes " + ex, not short, "metrics with fewer than two quotes: %s" % short[:5])
        t.check("metrics counts " + ex, all(0 <= m["n"] <= m["N"] for m in ms.values()), "n above N")
        for fn in ("voice-card.md", "inconsistencies.md"):
            rep = check_mod.Report()
            (check_mod.check_card(rep, os.path.join(d, fn)) if fn == "voice-card.md" else check_mod.check_inconsistencies(rep, os.path.join(d, fn), d))
            t.check("%s %s" % (fn, ex), not rep.errors, "; ".join(i["rule"] for i in rep.errors))
    rep = check_mod.Report()
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write("# Voice card\n\n" + ("Write warmly and clearly to every customer. " * 40))
    check_mod.check_card(rep, f.name)
    os.unlink(f.name)
    t.check("card too long", "card.too_long" in rules_of(rep), str(rules_of(rep)))


# ------------------------------------------------------------------ 8
def inconsistency_checks(t):
    d = os.path.join(FIX, "voice-examples", "store", "output")
    data = load(os.path.join(d, "inconsistencies.json"))
    by = dict((x["id"], x) for x in data["topics"])
    want = {"return_window": {"30 days", "14 days"}, "shipping_time": {"3-5 business days", "5-7 business days"},
            "refund_processing_time": {"5 business days", "10 business days"}, "return_shipping_cost": {"business pays", "customer pays"}}
    for k, vals in want.items():
        t.check("conflict " + k, k in by and by[k]["conflict"] and set(v["value"] for v in by[k]["values"]) == vals,
                "got %s" % (by.get(k) and [v["value"] for v in by[k]["values"]]))
    t.check("policy on file", by["return_window"].get("policy_on_file") == "30 days" and by["return_window"]["differs_from_policy"] == ["14 days"], "profile comparison")
    t.check("conflict count", data["conflicts"] == 4, "%d conflicts" % data["conflicts"])
    la = load(os.path.join(FIX, "voice-examples", "academy", "output", "inconsistencies.json"))
    lb = dict((x["id"], x) for x in la["topics"])
    t.check("conflict creator", lb["return_window"]["conflict"] and lb["access_length"]["conflict"] and la["conflicts"] == 2, "youracademy conflicts")
    t.check("conflict creator", set(v["value"] for v in lb["access_length"]["values"]) == {"12 months", "lifetime"}, "access values")
    # one agent's replies only: no conflict may be reported
    tickets = c.read_jsonl(os.path.join(d, "tickets.redacted.jsonl"))
    solo = [tk for tk in tickets if all(m.get("agent") in (None, "Maya") for m in tk["messages"])]
    res = facts_mod.build(solo)
    t.check("no false conflict", res["conflicts"] == 0 and len(res["topics"]) >= 3, "%d conflicts among one agent's replies: %s" % (
        res["conflicts"], [(x["id"], [v["value"] for v in x["values"]]) for x in res["topics"] if x["conflict"]]))
    # a policy on file that every reply matches is not a conflict; one that none match is
    res = facts_mod.build(solo, {"refund_window_days": 30})
    t.check("policy match", not [x for x in res["topics"] if x["id"] == "return_window"][0]["conflict"], "matching policy flagged")
    res = facts_mod.build(solo, {"refund_window_days": 60})
    t.check("policy mismatch", [x for x in res["topics"] if x["id"] == "return_window"][0]["conflict"], "policy mismatch not flagged")
    probes = [("You have 2 weeks to return it.", "return_window", "14 days"), ("We offer a 30-day money-back guarantee.", "return_window", "30 days"),
              ("Your refund will appear within 5-10 business days.", "refund_processing_time", "5-10 business days"),
              ("Returns are accepted within 30 days.", "shipping_time", None), ("There is a 15% restocking fee.", "restocking_fee", "15%"),
              ("We don't charge a restocking fee.", "restocking_fee", "no fee"), ("Free shipping on orders over $50.", "free_shipping_threshold", "$50")]
    topics = dict((x["id"], x) for x in c.rules()["fact_topics"])
    for text, topic, val in probes:
        got = facts_mod.topic_of(text, topics[topic])
        t.check("fact probe", got == val, "%r in %s: got %r, expected %r" % (text, topic, got, val))
    md = open(os.path.join(d, "inconsistencies.md"), encoding="utf-8").read()
    t.check("closing note", facts_mod.CLOSING_NOTE in md, "closing note missing")


def small_sample(t):
    exp = load(os.path.join(FIX, "small-sample", "expected.json"))
    with tempfile.TemporaryDirectory() as d:
        code, out, err = run("prepare.py", [os.path.join(FIX, "small-sample", "replies.txt"), "--out", d])
        t.check("small sample", code == 0, err)
        if code != 0:
            return
        res = json.loads(out)
        t.check("small sample", res["format"] == "paste" and res["agent_replies_measured"] == exp["replies"], str(res)[:200])
        t.check("small sample", res["small_sample"] is True and res["holdout_tickets"] == 0 and res["macro_candidates"] == exp["macro_candidates"], "flags")
        t.check("small sample", not os.path.exists(os.path.join(d, "holdout-questions.json")), "no holdout under 20 replies")
        red = open(os.path.join(d, "tickets.redacted.jsonl"), encoding="utf-8").read()
        for s in exp["must_not_survive"]:
            t.check("small sample pii", s not in red and s not in out, "survived: %s" % s)
        for s in exp["must_survive"]:
            t.check("small sample pii", s in red, "masked: %s" % s)
        ms = load(os.path.join(d, "metrics.json"))["metrics"]
        t.check("small sample", all(m["confidence"] == "low" for m in ms.values()), "a metric above low confidence under 20 replies")
        draft = open(os.path.join(d, "voice-guide.draft.md"), encoding="utf-8").read()
        t.check("small sample", "Small sample" in draft, "draft does not say the sample is small")
        guide = os.path.join(d, "voice-guide.md")
        open(guide, "w", encoding="utf-8").write(re.sub(r"\*\*Small sample\.\*\*[^\n]*\n", "", draft).replace("[DRAFT", "[TODO"))
        rep = check_mod.Report()
        check_mod.check_guide(rep, guide, d)
        t.check("small sample", "guide.small_sample_not_stated" in rules_of(rep), str(rules_of(rep)))


def draft_and_rewrite(t):
    exp = load(os.path.join(FIX, "drafts", "expected.json"))
    d = os.path.join(ROOT, exp["dir"])
    for case in exp["cases"]:
        code, out, err = run("check.py", ["draft", "--dir", d, "--file", os.path.join(FIX, "drafts", case["file"]), "--json"])
        res = json.loads(out)
        got = sorted(set(i["rule"] for i in res["findings"] if i["level"] == "error"))
        t.check("check mode " + case["file"], res["status"] == case["status"] and got == case["rules"] and code == (1 if case["status"] == "fail" else 0),
                "got %s %s" % (res["status"], got))
        t.check("check mode " + case["file"], all(re.search(r"\d+ of \d+ replies", i["message"]) or i["rule"] in ("draft.exclamation",) for i in res["findings"] if i["level"] == "error"),
                "a finding does not cite its count")
    for case in exp["rewrite"]:
        code, out, _ = run("check.py", ["rewrite", "--original", os.path.join(FIX, "drafts", case["original"]),
                                        "--rewrite", os.path.join(FIX, "drafts", case["rewrite"]), "--json"])
        t.check("rewrite pair", json.loads(out)["status"] == case["status"], out[:300])
    for case in load(os.path.join(FIX, "rewrite", "cases.json"))["cases"]:
        rep = check_mod.Report()
        check_mod.check_rewrite(rep, case["original"], case["rewrite"])
        t.check("rewrite " + case["name"], rules_of(rep) == case["rules"], "got %s, expected %s" % (rules_of(rep), case["rules"]))
    code, _, _ = run("check.py", ["draft", "--dir", d])
    t.check("check mode usage", code == 2, "missing text should be a usage error")


# ----------------------------------------------------------------- 8b
def decision_checks(t):
    fx = os.path.join(FIX, "decisions")
    exp = load(os.path.join(fx, "expected.json"))
    good = load(os.path.join(fx, "decisions.json"))
    want_md = open(os.path.join(fx, "decisions.expected.md"), encoding="utf-8").read()
    with tempfile.TemporaryDirectory() as d:
        shutil.copy(os.path.join(fx, "tickets.redacted.jsonl"), d)
        # candidates: decision words found, holdout and plain tickets skipped
        code, out, err = run("decisions.py", ["candidates", os.path.join(d, "tickets.redacted.jsonl"), "--out", d])
        t.check("decisions candidates", code == 0, err)
        dr = load(os.path.join(d, "decisions.draft.json"))
        got = [r["ticket"] for r in dr["records"]]
        t.check("decisions candidates", got == exp["candidates"], "got %s" % got)
        t.check("decisions candidates", all(r["decision"] == "[DRAFT]" and r["conditions"] == [] for r in dr["records"]), "draft records not blank")
        t.check("decisions candidates", set(dr["decisions_vocabulary"]) == set(k for k, _ in decisions_mod.DECISIONS)
                and set(dr["conditions_vocabulary"]) == set(k for k, _ in decisions_mod.CONDITIONS), "vocabularies missing from the draft")
        _, by = check_mod.corpus(d)
        t.check("decisions candidates", all(check_mod.quote_found(q, r["ticket"], by) for r in dr["records"] for q in r["reason_sentences"]),
                "a reason sentence hint is not verbatim")
        # the draft itself must not tally
        shutil.copy(os.path.join(d, "decisions.draft.json"), os.path.join(d, "decisions.json"))
        code, _, err = run("decisions.py", ["tally", "--dir", d])
        t.check("decisions draft refused", code == 1 and "decisions.draft_left" in err and not os.path.exists(os.path.join(d, "decisions.md")), "exit %d" % code)
        # exact tally
        c.write_json(os.path.join(d, "decisions.json"), good)
        code, out, err = run("decisions.py", ["tally", "--dir", d])
        t.check("decisions tally", code == 0, err)
        got_md = open(os.path.join(d, "decisions.md"), encoding="utf-8").read() if code == 0 else ""
        t.check("decisions tally exact", got_md == want_md, "decisions.md differs from evals/fixtures/decisions/decisions.expected.md")
        t.check("decisions planted conflict", ("### 1. %s: 4 tickets" % exp["planted_conflict"]) in got_md
                and all(("| %s |" % x) in got_md.split("## Same situation, different decision")[1].split("## Same situation, same decision")[0]
                        for x in exp["planted_conflict_decisions"]), "the planted conflict is not reported")
        same = got_md.split("## Same situation, same decision")[1].split("## Not counted")[0]
        t.check("decisions unanimous", all(("| %s |" % x) in same for x in exp["unanimous"]) and exp["planted_conflict"] not in same, same[:300])
        t.check("decisions none", "Read, no decision: T-0011." in got_md and "T-0013" not in got_md, "no-decision or holdout ticket handling")
        code, out, _ = run("check.py", ["all", "--dir", d])
        t.check("decisions check pass", code == 0 and out.startswith("PASS"), out[:300])
        # the model may add plain Note lines, without numbers
        open(os.path.join(d, "decisions.md"), "w", encoding="utf-8").write(want_md.replace(
            "## Full refund: 3 tickets\n", "## Full refund: 3 tickets\n\nNote: Damage decides it, not the order's age.\n"))
        code, out, _ = run("check.py", ["decisions", "--dir", d])
        t.check("decisions note allowed", code == 0, out[:300])
        md_mut = [
            ("count tampered", lambda s: s.replace("| Full refund | 3 | 2 of 3 | 0 of 3 |", "| Full refund | 4 | 2 of 3 | 0 of 3 |"), "decisions.md_differs"),
            ("conflict removed", lambda s: s.replace("| Store credit | T-0003 | 1 of 1 |\n", ""), "decisions.md_differs"),
            ("unanimous claimed", lambda s: s.replace("| Inside the return window + Item arrived damaged | Replacement sent | 2 of 2",
                                                      "| Inside the return window + Item arrived damaged | Replacement sent | 5 of 5"), "decisions.md_differs"),
            ("note with a count", lambda s: s + "\nNote: Refunds were granted 3 times.\n", "decisions.note_has_number"),
            ("draft left", lambda s: s + "\nNote: [DRAFT: say what this means]\n", "decisions.draft_left"),
            ("personal data", lambda s: s + "\nNote: Ask dana.whitlock10@mail.example about it.\n", "decisions.pii"),
        ]
        for name, fn, rule in md_mut:
            bad = fn(want_md)
            t.check("decisions mutation " + name, bad != want_md, "mutation did not change the file")
            open(os.path.join(d, "decisions.md"), "w", encoding="utf-8").write(bad)
            rep = check_mod.Report()
            check_mod.check_decisions(rep, d)
            t.check("decisions mutation " + name, rule in rules_of(rep), "expected %s, got %s" % (rule, rules_of(rep)))
        open(os.path.join(d, "decisions.md"), "w", encoding="utf-8").write(want_md)

        def rec(g, tid):
            return [r for r in g["records"] if r["ticket"] == tid][0]
        rec_mut = [
            ("reason not in the ticket", lambda g: rec(g, "T-0001").update(agent_reason_quote="because it is past our return window"), "decisions.quote_not_found"),
            ("reason from another ticket", lambda g: rec(g, "T-0002").update(agent_reason_quote="because it's outside our 30-day return window"), "decisions.quote_not_found"),
            ("customer quote from the agent", lambda g: rec(g, "T-0005").update(customer_quote="because it arrived damaged"), "decisions.quote_not_found"),
            ("off-vocabulary condition", lambda g: rec(g, "T-0001").update(conditions=["outside_window", "customer_was_rude"]), "decisions.unknown_condition"),
            ("off-vocabulary decision", lambda g: rec(g, "T-0004").update(decision="refund_approved"), "decisions.unknown_decision"),
            ("holdout ticket", lambda g: g["records"].append({"ticket": "T-0013", "decision": "refund_full", "conditions": ["changed_mind"]}), "decisions.holdout_ticket"),
            ("unknown ticket", lambda g: g["records"].append({"ticket": "T-0999", "decision": "refund_full", "conditions": []}), "decisions.unknown_ticket"),
            ("both windows", lambda g: rec(g, "T-0007").update(conditions=["within_window", "outside_window", "item_damaged"]), "decisions.conflicting_conditions"),
            ("exception with no quote", lambda g: rec(g, "T-0004").update(exception=True), "decisions.exception_unquoted"),
            ("one-word quote", lambda g: rec(g, "T-0006").update(agent_reason_quote="since"), "decisions.quote_too_short"),
            ("unknown key", lambda g: rec(g, "T-0006").update(confidence="high"), "decisions.unknown_key"),
        ]
        for name, fn, rule in rec_mut:
            g = json.loads(json.dumps(good))
            fn(g)
            c.write_json(os.path.join(d, "decisions.json"), g)
            rep = check_mod.Report()
            check_mod.check_decisions(rep, d)
            t.check("decisions record " + name, rule in rules_of(rep), "expected %s, got %s" % (rule, rules_of(rep)))
            code, _, err = run("decisions.py", ["tally", "--dir", d])
            t.check("decisions record " + name, code == 1 and rule in err, "tally exit %d: %s" % (code, err[:200]))
        # "other:" values pass, and empty reasons count as "no reason stated"
        g = json.loads(json.dumps(good))
        [r for r in g["records"] if r["ticket"] == "T-0014"][0].update(conditions=["late_delivery", "other: gift for a birthday"], agent_reason_quote="")
        c.write_json(os.path.join(d, "decisions.json"), g)
        code, _, err = run("decisions.py", ["tally", "--dir", d])
        md = open(os.path.join(d, "decisions.md"), encoding="utf-8").read() if code == 0 else ""
        t.check("decisions other", code == 0 and "| Other: gift for a birthday | 1 of 1 |" in md and "No reason stated: T-0014." in md, err[:200])
        # decisions.md with no decisions.json cannot pass
        os.remove(os.path.join(d, "decisions.json"))
        rep = check_mod.Report()
        check_mod.check_decisions(rep, d)
        t.check("decisions unverifiable", "decisions.no_records" in rules_of(rep), str(rules_of(rep)))
    # every vocabulary value is documented
    voc = open(os.path.join(SKILL, "references", "decision-vocabulary.md"), encoding="utf-8").read()
    for k, _ in decisions_mod.DECISIONS + decisions_mod.CONDITIONS:
        t.check("decision-vocabulary.md", ("`%s`" % k) in voc, "%s is not documented" % k)



# ----------------------------------------------------------------- 8c
def risk_and_reviews(t):
    fx = os.path.join(FIX, "risk")
    want = open(os.path.join(fx, "decisions.expected.md"), encoding="utf-8").read()
    with tempfile.TemporaryDirectory() as d:
        for fn in ("tickets.redacted.jsonl", "decisions.json", "holdout-questions.json"):
            shutil.copy(os.path.join(fx, fn), d)
        code, _, err = run("decisions.py", ["candidates", os.path.join(d, "tickets.redacted.jsonl"), "--out", d])
        got = [r["ticket"] for r in load(os.path.join(d, "decisions.draft.json"))["records"]]
        t.check("review exclusion candidates", code == 0 and "T-0005" not in got and "T-0009" in got, "got %s" % got)
        code, _, err = run("decisions.py", ["tally", "--dir", d])
        md = open(os.path.join(d, "decisions.md"), encoding="utf-8").read() if code == 0 else ""
        t.check("risk tally exact", md == want, "decisions.md differs from evals/fixtures/risk/decisions.expected.md " + err[:200])
        risk = md.split("## Risk rules")[1].split("## Same situation, different decision")[0] if "## Risk rules" in md else ""
        t.check("risk rule line", "Risk rule: when a customer mentions their bank, a chargeback or a dispute (Customer asks to cancel + Order already shipped or in transit), "
                "the team does this: Full refund + Order cancelled. 2 of 2 tickets (T-0003, T-0004)." in risk, risk[:300])
        t.check("risk comparison", "Same request without that mention: Cancellation refused 1 (T-0002); Cancellation refused + Return offered 1 (T-0001)." in risk, risk[:400])
        t.check("risk legal threat", "the team does this: Full refund. 1 of 1 ticket (T-0006)." in risk and "no other ticket has exactly these conditions. Closest comparison, tickets that share \"Customer asks for a refund\" but differ in other conditions: Refund refused 1 (T-0007)." in risk, risk[:400])
        t.check("risk business reason", "fee whether it is won or lost" in risk and "0.75%" in risk and "Owner decides: confirm this as the team's rule." in risk, "reason or owner choice missing")
        rest = md.split("## Same situation, different decision")[1]
        t.check("risk tickets out of situations", "T-0003" not in rest and "T-0004" not in rest and "T-0006" not in rest, "a risk ticket is in the situation sections")
        t.check("risk tone", not re.search(r"(?i)\b(should not|shouldn't|reward|threat works|unfair|caves?|gives in)\b", md), "the tally judges the rule")
        t.check("review exclusion silent", "T-0005" not in md and not re.search(r"(?i)review", md), "an excluded ticket or the word review is in decisions.md")
        t.check("review reply kept", "T-0009" in md, "a polite reply to a review complaint must count like any ticket")
        code, out, _ = run("check.py", ["decisions", "--dir", d])
        t.check("risk check pass", code == 0, out[:300])
        good = load(os.path.join(fx, "decisions.json"))
        for name, extra, rule in (("review change ticket", {"ticket": "T-0005", "decision": "refund_full", "conditions": ["item_faulty"]}, "decisions.review_excluded"),
                                  ("holdout from questions file", {"ticket": "T-0008", "decision": "refund_full", "conditions": []}, "decisions.holdout_ticket")):
            g = json.loads(json.dumps(good))
            g["records"].append(extra)
            c.write_json(os.path.join(d, "decisions.json"), g)
            code, _, err = run("decisions.py", ["tally", "--dir", d])
            t.check("decisions record " + name, code == 1 and rule in err, "tally exit %d: %s" % (code, err[:200]))
    rc = re.compile(c.rules()["review_change"])
    for txt, hit in (("Could you update your review once it arrives?", True), ("would you consider removing the 1-star review", True),
                     ("if you change your rating to 5 stars", True), ("your review has been removed", True),
                     ("We'll update you once we review your request.", False), ("I left a bad review", False),
                     ("We're sorry to read your review.", False)):
        t.check("review change pattern", bool(rc.search(txt)) == hit, txt)
    # macros and card never carry a review change
    for kind in ("review change", "password"):
        t.check("banned " + kind, kind in c.rules()["macro_banned"], "missing from macro_banned")
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write("# Voice card\n\n" + "Write short, warm replies with the answer first and a clear next step. " * 4 +
                "\nIf they update their review, add a code.\n")
    rep = check_mod.Report()
    check_mod.check_card(rep, f.name)
    os.remove(f.name)
    t.check("card review change", "card.banned.review-change" in rules_of(rep) or "card.banned.review_change" in rules_of(rep), str(rules_of(rep)))


# ----------------------------------------------------------------- 8d
def cleaning_and_measuring(t):
    cases = [
        ("contact form", "You received a new message from your online store's contact form.\nCountry Code: CA\nFirst Name: Dana\nLast Name: Slack\n"
         "Email: dana@mail.example\nWhat Is Your Inquiry About?: Cancel order\nBody?: Please cancel my order, it was a mistake.\n"
         "You can enable spam filtering for contact forms in online store preferences.", "customer",
         "Please cancel my order, it was a mistake.", ["Slack", "Dana", "Country Code", "spam filtering"]),
        ("inline quote", "Thanks, that worked. On Tue, 22 Dec 2026 at 10:02, Support <help@shop.example> wrote: > Hi, try this link", "customer",
         "Thanks, that worked.", ["wrote:", "try this link"]),
        ("other language quote", "Спасибо!\n\nвт, 22 дек. 2026 г. в 21:56, Shop <help@shop.example>:\n> old text", "customer", "Спасибо!", ["old text"]),
        ("forwarded", "See below.\n\n---------- Forwarded message ---------\nFrom: someone", "customer", "See below.", ["Forwarded", "someone"]),
        ("glued device line", "Thanks so much\nBrendanSent from my iPhone", "customer", "Thanks so much\nBrendan", ["iPhone"]),
        ("outlook footer", "All good now.\n\nGet Outlook for iOS", "customer", "All good now.", ["Outlook"]),
        ("helpdesk footer", "Hi there,\n\nYour refund is done.\n\nSent by Your Academy. Reply to this email and it comes straight back to us.", "agent",
         "Hi there,\n\nYour refund is done.", ["Sent by", "straight back"]),
        ("survey", "Your refund is done. We'd love to hear your feedback! Please rate your experience. [Open the survey](link)", "agent",
         "Your refund is done.", ["feedback", "survey"]),
        ("zero width", "Hel\u200blo\ufeff there [Image]", "customer", "Hello there", ["\u200b", "\ufeff", "[Image]"]),
        ("review notification", "Dana left the following 1 star review for the product Alarm Clock: It broke in a week. This is a web review. To curate this review, click here.",
         "customer", "Review notification (1 stars): It broke in a week.", ["curate", "web review"]),
    ]
    for name, raw, role, want, gone in cases:
        got, _ = clean_mod.clean_message(raw, role)
        t.check("clean " + name, c.norm_ws(got) == c.norm_ws(want) and not any(g in got for g in gone), repr(got))
    tk = [{"id": "T-0001", "messages": [{"role": "customer", "text": "You received a new message from your online store's contact form.\nFirst Name: A\nWhat Is Your Inquiry About?: Cancel order\nBody?: Please cancel it."},
                                        {"role": "agent", "text": "Done, I've cancelled it."}, {"role": "agent", "text": "Done, I've cancelled it."}]}]
    st = clean_mod.clean_tickets(tk)
    t.check("clean ticket", st["contact_form"] == 1 and st["duplicate_messages"] == 1 and len(tk[0]["messages"]) == 2
            and tk[0]["fields"].get("Contact reason") == "Cancel order", str(st))
    # redaction of the new kinds
    probes = [("Canadian postcode", "Ship to K2P 2L8 please", "K2P"), ("handle", "my tiktok is @josephplugs", "josephplugs"),
              ("password", "Your login is below. Password: Welcome@123", "Welcome@123"), ("payment id", "Payment pay_aTytsfxwTuUqZi failed", "aTytsfx"),
              ("member id", "member mem\\_MmZjGlSyuz77Vq", "MmZjGl"), ("username", "my username is luisjr65", "luisjr65")]
    for name, text, secret in probes:
        tickets = [{"id": "T-0001", "messages": [{"role": "customer", "text": text}]}]
        out = redact_mod.redact_tickets(tickets)[0]
        got = out[0]["messages"][0]["text"]
        t.check("redact " + name, secret not in got, got)
    out = redact_mod.redact_tickets([{"id": "T-0001", "messages": [{"role": "customer", "text": "tags return_refund and order_change stay"}]}])[0]
    t.check("redact keeps plain words", "return_refund" in out[0]["messages"][0]["text"], out[0]["messages"][0]["text"])
    # greeting typo, curly apostrophes, classification
    P = c.rules()["phrases"]
    g = metrics_mod.greeting_of("Hi [NAME]., \n\nThanks for waiting.", P["greetings"])
    t.check("greeting typo", g[0] == metrics_mod.greeting_of("Hi [NAME],\n\nThanks.", P["greetings"])[0], str(g))
    tks = [{"id": "T-%04d" % i, "messages": [{"role": "customer", "text": "Where is my order?"},
                                            {"role": "agent", "text": "Hi [NAME],\n\nI\u2019m checking now and I\u2019ll reply by Friday.\n\nBest,\nNoor", "agent": "Noor"}]} for i in range(1, 4)]
    m = metrics_mod.compute(tks)["metrics"]
    t.check("curly apostrophe", m.get("contractions.used", {}).get("n") == 3 and not m.get("contractions.none", {}).get("n"), "contractions with \u2019 missed")
    types = c.rules()["ticket_types"]
    for text, want in (("Hi, I need to cancel my order, I ordered the wrong size", "cancel_order"),
                       ("Can I cancel this order before it ships?", "cancel_order"),
                       ("I want to cancel my subscription", "cancel_subscription"),
                       ("The site is not letting me log in", "access_login"),
                       ("I booked a call but nobody showed up", "call_booking"),
                       ("Please call me on [PHONE]. Where is my order?", "wismo")):
        got = metrics_mod.classify_ticket({"messages": [{"role": "customer", "text": text}]}, types)
        t.check("classify " + want, got == want, "%r -> %s" % (text, got))
    # sign-off and signature edge cases seen in real exports
    C = P["closings"]
    for text, want_close, want_sig in (
            ("Hi [NAME],\n\nDone.\n\nThank you for reaching out.", "none", "none"),
            ("Hi [NAME],\n\nDone.\n\nThank you! Best regards,\nJustine", "best_regards", "first_name_only"),
            ("Hi [NAME],\n\nDone.\n\nKind regards,\nYour Academy Support Team", "kind_regards", "team_only"),
            ("Hi [NAME],\n\nDone.\n\nKind regards,\nAllen\nCustomer Support", "kind_regards", "name_and_team"),
            ("Hi [NAME],\n\nHere is the guide.\n\n[URL]", "none", "none")):
        got = metrics_mod.signoff_of(text, C)
        t.check("sign-off " + repr(text[-30:]), (got[0], got[3]) == (want_close, want_sig), str(got))
    tks = [{"id": "T-%04d" % i, "messages": [{"role": "customer", "text": "Can I get help with the course?"},
                                            {"role": "agent", "text": "Hi [NAME],\n\nThe A.I. module is in week two. We'll be happy to help.\n\nPlease allow 5\u201310 business days for the refund.\n\nBest,\nNoor", "agent": "Noor"}]} for i in range(1, 4)]
    m = metrics_mod.compute(tks)["metrics"]
    t.check("person A.I.", not m.get("person.i", {}).get("n"), "\"A.I.\" counted as I")
    t.check("happy to help is not a promise", not m.get("bp.promise_without_time", {}).get("n"), str(m.get("bp.promise_without_time")))
    t.check("allow 5-10 days is dated", m.get("next_step.dated", {}).get("n") == 3, str(m.get("next_step.dated", {}).get("n")))
    got, _ = clean_mod.clean_message("Thanks\nPhone: 504.650.1234Email: [EMAIL]\n[Attachment: \"guide (1).pdf\"]", "customer")
    t.check("clean glued label and attachment", "1234 Email" in got and "Attachment" not in got, repr(got))
    out = redact_mod.redact_tickets([{"id": "T-0001", "messages": [{"role": "customer", "text": "Phone: 504.650.1234 Email: x"}, {"role": "agent", "text": "Hi Dana. J, thanks"}]}])[0]
    for addr in ("I live at beatrixlaan 4 in Utrecht.", "Ship to Hauptstraße 12b please.", "Adress: Storgatan 7"):
        o_a = redact_mod.redact_tickets([{"ticket_id": "1", "messages": [{"role": "customer", "text": addr}]}])[0][0]["messages"][0]["text"]
        t.check("redact street " + addr[:20], "[ADDRESS]" in o_a and not re.search(r"\d", o_a), o_a)
    o_w = redact_mod.redact_tickets([{"ticket_id": "1", "messages": [{"role": "agent", "text": "It takes 3 days by weg of the park 2 times."}]}])[0][0]["messages"][0]["text"]
    t.check("street rule leaves plain words", "park 2 times" in o_w or "[ADDRESS]" not in o_w, o_w)
    t.check("redact dotted phone", "1234" not in out[0]["messages"][0]["text"], out[0]["messages"][0]["text"])
    t.check("redact initial after name", " J," not in out[0]["messages"][1]["text"], out[0]["messages"][1]["text"])
    topic = [x for x in c.rules()["fact_topics"] if x["id"] == "return_window"][0]
    for sent, want in (("We have a 30-day money back guarantee on the course.", "30 days"),
                       ("You asked for a refund 2 days ago, within the guarantee.", None),
                       ("The 30-Day Client Accelerator is outside the refund guarantee window.", None)):
        got = facts_mod.topic_of(sent, topic)
        t.check("fact " + sent[:30], got == want, "got %r" % got)
    late = metrics_mod.classify_ticket({"messages": [{"role": "customer", "text": "I want a refund for the coaching."},
                                                     {"role": "agent", "text": "We can't."},
                                                     {"role": "customer", "text": "ClarityPay is opening a formal case."}]}, types)
    t.check("classify dispute in a later message", late == "dispute", late)
    import prepare as prepare_mod
    short = [{"id": "T-%04d" % i, "messages": [{"role": "customer", "text": "ready" if i % 2 else "Where is my order, it has not arrived yet?"},
                                              {"role": "agent", "text": "Hi"}]} for i in range(1, 41)]
    picked = prepare_mod.pick_holdout(short, 5)
    t.check("holdout skips near-empty questions", picked and all(int(x["id"][2:]) % 2 == 0 for x in picked), str([x["id"] for x in picked]))

    # ticket types: invented cases shaped like the misses seen in real exports
    for text, later, want in (
            ("My watch band is starting to break, can I buy a replacement band so I can keep using the watch?", None, "presale_question"),
            ("I bought the Launch Kit and would like to request a full refund under your 30-day money-back guarantee. Please confirm there are no additional charges.", None, "return_refund"),
            ("I want a full refund to my original payment method and the cancellation of any recurring charges.", None, "return_refund"),
            ("Here is my receipt.", "Can I get access to the upgrade, a link to the product or login credentials?", "access_login"),
            ("Unknown numbers go to voicemail, you will have to call me back twice.", None, "call_booking"),
            ("Please refund the coaching fee.", "If I hear nothing in 3 days I will dispute the\ncharges with my card issuer.", "dispute"),
            ("Can we write to each other in another language?", "Is this the right channel?", "other"),
            ("I need an invoice\nwith my company details, please send a copy.", None, "billing")):
        msgs = [{"role": "customer", "text": text}, {"role": "agent", "text": "Thanks."}]
        if later:
            msgs.append({"role": "customer", "text": later})
        got = metrics_mod.classify_ticket({"messages": msgs}, types)
        t.check("classify " + text[:40], got == want, "got %s, want %s" % (got, want))

    # stated timeframes
    tc = P["time_commitment"]
    for sent, want in (("The refund will reach you within approximately 7\u201310 business days.", True),
                       ("It usually lands in 7-10 business days.", True), ("Expect it in 3 to 5 days.", True),
                       ("You will hear from us within 48 hours.", True), ("We will ship it by Friday.", True),
                       ("The code is valid for 7 days.", False), ("We are closed on Sunday.", False),
                       ("We will be in touch soon.", False), ("Leave the lamp on the charger for 2\u20133 hours.", False)):
        t.check("timeframe " + sent[:30], any(re.search(x, sent.lower()) for x in tc) == want, sent)

    # summary fields: held-out count, no false other-language flag, agents from signatures
    tks = []
    for i in range(1, 13):
        sign = ("Best,\nHannah\nSupport Team" if i % 2 else "Warm regards,\nJustine")
        body = "Hi [NAME],\n\nThanks for writing in. We could not locate an order under that email, so could you send the order number?\n\nThank you!\n\n" + sign
        tks.append({"id": "T-%04d" % i, "messages": [{"role": "customer", "text": "Where is my order? It has not arrived yet."},
                                                     {"role": "agent", "text": body}]})
    data = metrics_mod.compute(tks, held=5)
    t.check("holdout count", data["holdout_tickets"] == 5, str(data["holdout_tickets"]))
    t.check("no other-language flag", data["other_language_replies"] == 0, str(data["other_language_replies"]))
    t.check("agents from signatures", data["agents"] == {"Hannah": 6, "Justine": 6}, str(data["agents"]))
    t.check("thank you then closing", "signoff.closing.thank_you" not in data["metrics"], str([k for k in data["metrics"] if k.startswith("signoff.closing")]))
    t.check("lookup is not a refusal", not data["metrics"].get("bp.refusal_without_alternative", {}).get("n"),
            str(data["metrics"].get("bp.refusal_without_alternative")))
    ends = [{"id": "T-%04d" % i, "messages": [{"role": "customer", "text": "Can I still join the course?"},
                                              {"role": "agent", "text": "Hi [NAME],\n\nUnfortunately the course is full. We are unable to add more students this month. It starts again in May.\n\nEnrolment opens on the first."}]}
            for i in range(1, 4)]
    m = metrics_mod.compute(ends)["metrics"]
    t.check("no-closing example is the last line", all(e["quote"] == "Enrolment opens on the first." for e in m["signoff.closing.none"]["examples"]),
            str(m["signoff.closing.none"]["examples"][:1]))
    t.check("refusal example is the refusal", all("unable to add" in e["quote"] for e in m["bp.refusal_with_alternative"]["examples"] + m.get("bp.refusal_without_alternative", {"examples": []})["examples"]),
            str(m.get("bp.refusal_with_alternative")))

    # automatic keep of product names, with planted names that must stay masked
    plant = []
    lines = ["The Tidewater Glow Serum is back in stock.", "Coach Marcus Bell will call you.", "Marcus Bell runs the session.",
             "Dana Whitfield asked about this too.", "Your Heddle Starter Pack ships today.", "Grace Kelp Bundle is new."]
    for i in range(1, 5):
        plant.append({"ticket_id": str(i), "customer": {"name": "Dana Whitfield" if i == 1 else "Sam Ortiz", "email": "x%d@example.com" % i},
                      "messages": [{"role": "customer", "text": "Hello, is it in stock?", "author_name": "Dana Whitfield" if i == 1 else "Sam Ortiz"},
                                   {"role": "agent", "text": "Hi there,\n\n" + " ".join(lines) + "\n\nBest,\nNoor", "author_name": "Noor"}]})
    out, r_, ctx, _, _ = redact_mod.redact_tickets(plant, auto_keep=True)
    kept = [x for x, _ in ctx.auto_kept]
    txt = out[1]["messages"][1]["text"]
    t.check("auto-keep product names", "Tidewater Glow Serum" in kept and "Heddle Starter Pack" in kept and "Tidewater Glow Serum" in txt, str(kept))
    for nm in ("Marcus", "Bell", "Dana", "Whitfield", "Grace"):
        t.check("auto-keep leaves %s masked" % nm, nm not in txt and not any(nm in x for x in kept), txt)
    out2, _, ctx2, _, _ = redact_mod.redact_tickets(plant, auto_keep=True, veto=["Heddle Starter Pack"])
    t.check("auto-keep veto", "Heddle Starter Pack" not in [x for x, _ in ctx2.auto_kept] and "Heddle" not in out2[1]["messages"][1]["text"],
            out2[1]["messages"][1]["text"])
    t.check("auto-keep reported", "## Kept automatically" in redact_mod.report_md(r_, ctx, {"tickets": 4, "customer_messages": 4, "agent_messages": 4, "internal_dropped": 0, "withheld": 0})
            and "Tidewater Glow Serum (4 tickets)" in redact_mod.report_md(r_, ctx, {"tickets": 4, "customer_messages": 4, "agent_messages": 4, "internal_dropped": 0, "withheld": 0}), "report")

    o_ = redact_mod.redact_tickets([{"ticket_id": "1", "messages": [{"role": "agent", "text": "Welcome to Ecom with Harbor."}]}], keep=["E-Com", "Harbor"])[0]
    o_d = redact_mod.redact_tickets([{"ticket_id": "1", "customer": {"name": "Don Will"}, "messages": [
        {"role": "agent", "text": "Hi Don,\n\nPlease don't hesitate to write. Don't worry, Will, we'll sort it. Don\u2019t forget the link."}]}])[0]
    t.check("a contraction is not a name", o_d[0]["messages"][0]["text"].count("[NAME]") == 2 and "[NAME]'t" not in o_d[0]["messages"][0]["text"]
            and "[NAME]\u2019t" not in o_d[0]["messages"][0]["text"] and "Don't worry" in o_d[0]["messages"][0]["text"], o_d[0]["messages"][0]["text"])
    # ---- misses found on real exports, rebuilt here with invented text
    def red(tickets, keep=()):
        clean_mod.clean_tickets(tickets)
        out = redact_mod.redact_tickets(tickets, keep, auto_keep=True)[0]
        return [[m["text"] for m in x["messages"]] for x in out]

    reply = {"role": "agent", "text": "Hi Robin,\n\nSure.\n\nAll the best,"}
    # a first name that is also an ordinary word, known only from the agent's greeting
    r1 = red([{"ticket_id": "1", "customer": {"name": ""}, "messages": [
        {"role": "customer", "text": "Could we meet at noon on Saturday instead. Thank you Mark Halloway. Yes\nthis matters to me. is noon cool thx Mark H."},
        {"role": "agent", "text": "Hi Mark,\n\nThank you for reaching out! Please mark the email as read.\n\nAll the best,"}]},
        {"ticket_id": "2", "customer": {"name": ""}, "messages": [{"role": "agent", "text": "Hi there,\n\nHello again, and thanks.\n\nBest,"}]}])
    t.check("name that is also a word, from the greeting", "Mark" not in " ".join(r1[0]) and "Halloway" not in r1[0][0] and r1[0][1].startswith("Hi [NAME],")
            and "mark the email" in r1[0][1] and not re.search(r"\bH\.", r1[0][0]), str(r1[0]))
    t.check("greeting words are not names", r1[1][0].startswith("Hi there,") and "Hello again," in r1[1][0], str(r1[1]))
    # a surname with a capital inside it
    r2 = red([{"ticket_id": "1", "customer": {"name": "Dana"}, "messages": [
        {"role": "customer", "text": "Please help me with YouTube and PayPal. Thank you for your time.\n\nDana LeMon\ndana@mail.example"},
        {"role": "agent", "text": "Hi Dana,\n\nPlease ask for Dr McAllister on the call.\n\nAll the best,"}]}])
    t.check("capital inside a surname", "LeMon" not in r2[0][0] and "McAllister" not in r2[0][1] and "YouTube and PayPal" in r2[0][0], str(r2[0]))
    # a name typed straight onto the previous word
    r3 = red([{"ticket_id": "1", "customer": {"name": "Ashley Brookfield"}, "messages": [
        {"role": "customer", "text": "Please send another link.\nThank youAshley Brookfield. also thanksQuentin, sent from my iPhone"},
        {"role": "agent", "text": "Hi Ashley,\n\nSure.\n\nAll the best,"}]}])
    t.check("name glued to a word", "Ashley" not in r3[0][0] and "Brookfield" not in r3[0][0] and "Quentin" not in r3[0][0] and "iPhone" in r3[0][0], str(r3[0]))
    # a third person, named once with a surname and once in lower case
    r4 = red([{"ticket_id": "1", "customer": {"name": "Robin"}, "messages": [
        {"role": "customer", "text": "I paid through an email link Jayson Whitlock sent but it does not show as paid."},
        {"role": "customer", "text": "I purchased through the link jayson sent me and had trouble paying."}, reply]}])
    t.check("third person in lower case", not re.search(r"(?i)jayson|whitlock", " ".join(r4[0])) and "link [NAME] sent" in r4[0][1], str(r4[0]))
    r4b = red([{"ticket_id": "1", "customer": {"name": "Robin"}, "messages": [
        {"role": "customer", "text": "The Starter Zenith plan is what I bought. Is the starter plan a monthly plan? I think the starter one. starter, yes."}, reply]}])
    t.check("a common lower-case word is not learned as a name", "starter plan" in r4b[0][0], str(r4b[0]))
    # a payment identifier with few digits
    r5 = red([{"ticket_id": "1", "customer": {"name": "Robin"}, "messages": [
        {"role": "customer", "text": "I paid $197 (payment ID K3WB4NUOVCAMN8). Case number ABCDEFG, member id qwe-77x. My code THANKYOU10 and the USB cable are fine."}, reply]}])
    t.check("payment identifier", not re.search(r"K3WB4NUOVCAMN8|ABCDEFG|qwe-77x", r5[0][0]) and r5[0][0].count("[REF]") == 3
            and "THANKYOU10" in r5[0][0] and "USB" in r5[0][0] and "$197" in r5[0][0], str(r5[0]))
    # an email address with the kept brand name inside it, and a quoted-reply header in another language
    r6 = red([{"ticket_id": "1", "customer": {"name": "Robin"}, "messages": [
        {"role": "customer", "text": "Thank you. Write to pat.agent@brand.mail-desk.example please. Brand is great.\nKind regards,\nRobin"}, reply]}], keep=("Brand",))
    t.check("email with a kept brand inside", "@" not in r6[0][0] and "pat.agent" not in r6[0][0] and "[EMAIL]" in r6[0][0] and "Brand is great" in r6[0][0], str(r6[0]))
    r7 = red([{"ticket_id": "1", "customer": {"name": "Robin"}, "messages": [
        {"role": "customer", "text": "Thank you for your reply.\nKind regards,\nRobin\nPat from Brand <pat.agent@brand.mail-desk.example> schrieb am Di. 22. Dez. 2026 um 22:53:"}, reply]}], keep=("Brand",))
    t.check("quoted-reply header in German", "schrieb" not in r7[0][0] and "@" not in r7[0][0] and "pat.agent" not in r7[0][0], str(r7[0]))
    # a surname that is also in an email address, a middle initial, an address with no ending, a header in any language
    r8 = red([{"ticket_id": "1", "customer": {"name": "Robin"}, "messages": [
        {"role": "customer", "text": "Can you cancel? Thank you!\nRobin\n--\nRobin Boyer MS, LAT\nrobin.boyer@mail.example\nWith Gratitude\nRobin C. Halloway"}, reply,
        {"role": "customer", "text": "The link from support@startabrandpage would not go through. I am reading Quillon's lessons, see brand.example/quillon"},
        {"role": "customer", "text": "I cannot make the call.\n\nne 6. 12. 2026 o 15:00 Brand Quillon <help@brand.example>\nnapísal(a):\n> the old message"}]}], keep=("Brand",))
    t.check("surname also in an address", "Boyer" not in r8[0][0] and "Halloway" not in r8[0][0] and not re.search(r"\bC\.", r8[0][0]), r8[0][0])
    t.check("address with no ending", "@" not in r8[0][2] and "[EMAIL]" in r8[0][2], r8[0][2])
    t.check("a word seen only in a link is not ordinary", "Quillon" not in r8[0][2], r8[0][2])
    t.check("quoted-reply header in any language", r8[0][3] == "I cannot make the call.", r8[0][3])
    r9 = red([{"ticket_id": "1", "customer": {"name": "Robin"}, "messages": [
        {"role": "customer", "text": "I WANT MY HARD EARNED MONEY BACK ASAP. I did earn it, it was hard and it is my money. QUILLON promised a refund.\nThanks\nRobin N Rees"}, reply]}])
    t.check("a name in capitals", "QUILLON" not in r9[0][0] and "HARD EARNED MONEY BACK ASAP" in r9[0][0] and "Rees" not in r9[0][0], r9[0][0])
    r10 = red([{"ticket_id": "1", "customer": {"name": ""}, "messages": [
        {"role": "customer", "text": "Not received yet, was hoping it would be here by now Quentin N Rees"},
        {"role": "customer", "text": "Yes the address is:\n14 Alder Street Linden Park WA 98001\nthanks"}, reply]}])
    t.check("surname that ends like a plural", "Rees" not in r10[0][0] and "Quentin" not in r10[0][0], r10[0][0])
    t.check("rest of an address line", "Park" not in r10[0][1] and "WA" not in r10[0][1], r10[0][1])
    rr = redact_mod.Redactor(redact_mod.Context([], keep=("Brand",)))
    t.check("residue sees an address behind a kept term", "EMAIL" in rr.residue("write to pat.agent@brand.example-[URL]>") and not rr.residue("Brand is great"), "residue")
    o_c = redact_mod.redact_tickets([{"ticket_id": "1", "messages": [{"role": "agent", "text": "Thanks. They'll call. We'll write. You're set."}]}])[0]
    t.check("contractions at sentence start stay", "[UNSURE]" not in o_c[0]["messages"][0]["text"], o_c[0]["messages"][0]["text"])
    ref_ = P_bp = c.rules()["bp_phrases"]["refusal"]
    for sent, want in (("Our team is offline on weekends, so we were not able to get back to you sooner.", False),
                       ("This is a one-time purchase and does not include any recurring subscriptions.", False),
                       ("Unfortunately the course does not include store setup.", True), ("We are unable to refund this order.", True)):
        t.check("refusal " + sent[:30], any(re.search(x, sent.lower()) for x in ref_) == want, sent)
    t.check("keep matches hyphen variants", "Ecom" in o_[0]["messages"][0]["text"], o_[0]["messages"][0]["text"])
    # holdout set comes from the source ticket id: masking choices never change it
    import prepare as prep2
    raw_ = [{"ticket_id": "SRC-%d" % i, "messages": [{"role": "customer", "text": "Hello, where is my parcel from Tidewater, it has not arrived yet?"},
                                                   {"role": "agent", "text": "Hi, it ships today."}, {"role": "customer", "text": "Thanks"}]} for i in range(1, 41)]
    a_ = redact_mod.redact_tickets(raw_)[0]
    b_ = redact_mod.redact_tickets(raw_, keep=["Tidewater"])[0]
    pa = [x["id"] for x in prep2.pick_holdout(a_, 5, raw=raw_)]
    pa_t = [x for x in pa]
    pb = [x["id"] for x in prep2.pick_holdout(b_, 5, raw=raw_)]
    t.check("holdout stable across masking", pa and pa == pb, "%s %s" % (pa, pb))
    raw2 = list(reversed(raw_))
    pc = sorted(raw2[int(x["id"][2:]) - 1]["ticket_id"] for x in prep2.pick_holdout(redact_mod.redact_tickets(raw2)[0], 5, raw=raw2))
    t.check("holdout follows the source id, not the file order", pc == sorted(raw_[int(x[2:]) - 1]["ticket_id"] for x in pa), str(pc))

    # next step denominator, questions are not timeframes, quotes stay on one line
    ns = [{"id": "T-%04d" % i, "messages": [{"role": "customer", "text": "Hello, I have a question about the course."},
                                            {"role": "agent", "text": ["Hi [NAME],\n\nCongrats on joining! What will you make today?\n\nBest,\nNoor",
                                                                       "Hi [NAME],\n\nI'll check with the team and get back to you.\n\nBest,\nNoor",
                                                                       "Hi [NAME],\n\nYour refund will be issued today.\n\nKind regards,\nNoor"][i % 3]}]} for i in range(1, 7)]
    m = metrics_mod.compute(ns)["metrics"]
    t.check("next step denominator", m["next_step.undated"]["N"] == 4 and m["next_step.undated"]["n"] == 2 and m["next_step.dated"]["n"] == 2,
            "%s %s" % (m.get("next_step.undated"), m.get("next_step.dated", {}).get("n")))
    allq = [e["quote"] for v in m.values() for e in v["examples"]]
    t.check("quotes on one line", allq and not any("\n" in q for q in allq), str([q for q in allq if "\n" in q][:2]))
    t.check("signature quote is one line", all("\n" not in e["quote"] for e in m.get("signoff.agent_name", {"examples": []})["examples"]), "")

    rx_ = re.compile(c.rules()["review_change"])
    for sent, want in (("Please keep me updated on the outcome of the review.", False), ("Your account review has been updated.", False),
                       ("Could you update your review on Trustpilot?", True), ("I have removed my 1-star review.", True),
                       ("Would you consider changing the negative review?", True)):
        t.check("review change " + sent[:30], bool(rx_.search(sent)) == want, sent)
    # an evidence request alone is not a decision candidate
    ev = [{"id": "T-0001", "messages": [{"role": "customer", "text": "My order arrived broken."},
                                        {"role": "agent", "text": "Could you send us a photo of the damage?"}]},
          {"id": "T-0002", "messages": [{"role": "customer", "text": "My order arrived broken."},
                                        {"role": "agent", "text": "Thanks for the photo. I've sent a replacement."}]}]
    got = [r_["ticket"] for r_ in decisions_mod.candidates(ev)]
    t.check("evidence alone is not a candidate", got == ["T-0002"], str(got))

    # a re-run of the tally keeps the model's notes under their headings
    old_md = "# Decisions\n\n## Risk rules\n\nRisk rule: x.\n\nNote: the owner said this is right.\n\n### 2. Parcel lost\n\nline\n\nNote: courier changed in spring.\n\n## Gone\n\nNote: orphan note.\n"
    new_md = "# Decisions\n\n## Risk rules\n\nRisk rule: y.\n\n### 1. Parcel lost\n\nline two\n"
    merged = decisions_mod.keep_notes(old_md, new_md)
    t.check("tally keeps notes", merged.index("Note: the owner said") < merged.index("### 1. Parcel lost") < merged.index("Note: courier changed")
            and merged.rstrip().endswith("Note: orphan note.") and decisions_mod.strip_notes(merged) == decisions_mod.strip_notes(new_md), merged)
    first = metrics_mod.classify_ticket({"messages": [{"role": "customer", "text": "Where is my order? It has not arrived."},
                                                      {"role": "agent", "text": "It's on the way."},
                                                      {"role": "customer", "text": "The tracking link expired."}]}, types)
    t.check("classify first message", first == "wismo", first)


# ----------------------------------------------------------------- 8e
def best_practice_checks(t):
    R = c.rules()
    bpmd = open(os.path.join(SKILL, "references", "best-practices.md"), encoding="utf-8").read()
    for sid, src in R["bp_sources"].items():
        t.check("best-practices.md source " + sid, ("| %s |" % sid) in bpmd and src["url"] in bpmd, "source not documented with its URL")
    t.check("best-practices.md dates", R["bp_checked"] in bpmd and "UNVERIFIED" in bpmd, "read date or UNVERIFIED marks missing")
    for bp in R["best_practices"]:
        t.check("best practice " + bp["id"], ("`%s`" % bp["id"]) in bpmd and ("`%s`" % bp["metric"]) in bpmd, "practice or metric not documented")
        t.check("best practice " + bp["id"], all(s in R["bp_sources"] for s in bp["sources"]), "unknown source id")
    t.check("best practices no policy", not any(re.search(r"(?i)chargeback|dispute|policy|review", bp["practice"] + bp["gap"])
                                                for bp in R["best_practices"]), "a best practice is about policy")
    base = os.path.join(FIX, "voice-examples", "store", "output")
    good = open(os.path.join(base, "best-practice-gaps.md"), encoding="utf-8").read()
    with tempfile.TemporaryDirectory() as d:
        for fn in os.listdir(base):
            shutil.copy(os.path.join(base, fn), d)
        rep = check_mod.Report()
        n = check_mod.check_gaps(rep, os.path.join(d, "best-practice-gaps.md"), d)
        t.check("gaps example passes", not rep.errors and n >= 1, str(rules_of(rep)))
        muts = [
            ("draft left", lambda s: s.replace("After: Thank you for waiting", "After: [DRAFT: rewrite] Thank you for waiting"), "bp.draft_left"),
            ("count tampered", lambda s: s.replace("Evidence: 3 of 3 replies. Metric: `bp.delay_sorry_without_thanks`", "Evidence: 2 of 3 replies. Metric: `bp.delay_sorry_without_thanks`"), "bp.count_mismatch"),
            ("unverified source", lambda s: s.replace("Source: B6 (", "Source: U1 ("), "bp.unknown_source"),
            ("before not real", lambda s: s.replace("Before (T-0023): I'm sorry nobody answered you sooner.", "Before (T-0023): Sorry for the delay."), "bp.before_not_found"),
            ("after adds a number", lambda s: s.replace("After: Thank you for waiting,", "After: Thank you for waiting 3 days,"), "bp.fact_added"),
            ("unchanged rewrite", lambda s: s.replace("After: Thank you for waiting, and I'm sorry nobody answered you sooner.", "After: I'm sorry nobody answered you sooner."), "bp.rewrite_unchanged"),
            ("gap removed", lambda s: s.split("### 1.")[0], "bp.gap_missing"),
            ("fake quote", lambda s: s.replace("> I'm sorry about the wait. (T-0036)", "> We are so sorry about the wait. (T-0036)"), "bp.quote_not_found"),
        ]
        for name, fn, rule in muts:
            bad = fn(good)
            t.check("gaps mutation " + name, bad != good, "mutation did not change the file")
            open(os.path.join(d, "best-practice-gaps.md"), "w", encoding="utf-8").write(bad)
            rep = check_mod.Report()
            check_mod.check_gaps(rep, os.path.join(d, "best-practice-gaps.md"), d)
            t.check("gaps mutation " + name, rule in rules_of(rep), "expected %s, got %s" % (rule, rules_of(rep)))
        open(os.path.join(d, "best-practice-gaps.md"), "w", encoding="utf-8").write(good)
        # opt-in: macros keep the team's voice unless the owner lists a practice
        mj = load(os.path.join(d, "macros.json"))
        rep = check_mod.Report()
        check_mod.check_macros(rep, d)
        t.check("macros default voice", not [r for r in rules_of(rep) if r.startswith("macro.bp.")], str(rules_of(rep)))
        mj["best_practices"] = ["plain_phrases", "sign_name"]
        mj["macros"][0]["body"] = mj["macros"][0]["body"] + "\n\nUnfortunately that is all."
        c.write_json(os.path.join(d, "macros.json"), mj)
        rep = check_mod.Report()
        check_mod.check_macros(rep, d)
        t.check("macros opt-in enforced", "macro.bp.plain_phrases" in rules_of(rep) and "macro.bp.sign_name" in rules_of(rep), str(rules_of(rep)))
        mj["best_practices"] = ["be_nicer"]
        c.write_json(os.path.join(d, "macros.json"), mj)
        rep = check_mod.Report()
        check_mod.check_macros(rep, d)
        t.check("macros opt-in unknown id", "macro.unknown_best_practice" in rules_of(rep), str(rules_of(rep)))
        # holdout: reveal refuses until every reply is written, and a changed reply is caught
        os.remove(os.path.join(d, "side-by-side.md"))
        replies = load(os.path.join(d, "holdout-replies.json"))
        short = {"replies": replies["replies"][:-1]}
        c.write_json(os.path.join(d, "holdout-replies.json"), short)
        code, _, err = run("holdout.py", ["reveal", "--dir", d])
        t.check("holdout reveal refuses", code == 1 and "holdout.reply_missing" in err and not os.path.exists(os.path.join(d, "side-by-side.md")), err[:200])
        rep = check_mod.Report()
        check_mod.check_holdout(rep, d)
        t.check("holdout not revealed", "holdout.not_revealed" in rules_of(rep), str(rules_of(rep)))
        os.makedirs(os.path.join(d, ".local"), exist_ok=True)
        qs = load(os.path.join(d, "holdout-questions.json"))
        c.write_json(os.path.join(d, ".local", "holdout-answers.json"), {"answers": [{"id": q["id"], "reply": "Real reply"} for q in qs["questions"]]})
        c.write_json(os.path.join(d, "holdout-replies.json"), replies)
        code, _, err = run("holdout.py", ["reveal", "--dir", d])
        t.check("holdout reveal", code == 0 and os.path.exists(os.path.join(d, "side-by-side.md")), err[:200])
        rep = check_mod.Report()
        check_mod.check_holdout(rep, d)
        t.check("holdout verified", not rep.errors, str(rules_of(rep)))
        sp = os.path.join(d, "side-by-side.md")
        with open(sp, "a", encoding="utf-8") as f:
            f.write("- Greeting matched.\n")
        code, _, err = run("holdout.py", ["reveal", "--dir", d])
        t.check("second reveal keeps the reading", code == 0 and open(sp, encoding="utf-8").read().rstrip().endswith("## Reading\n\n- Greeting matched."),
                open(sp, encoding="utf-8").read()[-200:])
        replies["replies"][0]["reply"] += " Changed later."
        c.write_json(os.path.join(d, "holdout-replies.json"), replies)
        rep = check_mod.Report()
        check_mod.check_holdout(rep, d)
        t.check("holdout changed after reveal", "holdout.changed" in rules_of(rep), str(rules_of(rep)))

# ------------------------------------------------------------------ 9
def examples(t):
    for ex, args in sorted(EXAMPLES.items()):
        base = os.path.join(FIX, "voice-examples", ex)
        with tempfile.TemporaryDirectory() as d:
            code, out, err = run("prepare.py", args + ["--out", d], cwd=base)
            t.check("example " + ex, code == 0, err)
            if code != 0:
                continue
            for fn in ("tickets.redacted.jsonl", "metrics.json", "redaction-report.md", "redaction-report.json",
                       "inconsistencies.json", "ticket-mix.md", "holdout-questions.json"):
                t.check("example %s reproduces" % ex, filecmp.cmp(os.path.join(d, fn), os.path.join(base, "output", fn), shallow=False),
                        "%s differs from the committed file" % fn)
            res = json.loads(out)
            t.check("example " + ex, res["messages_withheld"] == 0 and res["holdout_tickets"] == 5 and not res["small_sample"], "summary")
            raw = ""
            for fn in os.listdir(os.path.join(base, "input")):
                raw += open(os.path.join(base, "input", fn), encoding="utf-8").read()
            emails = set(re.findall(r"[\w.]+@mail\.example", raw))
            surnames = set(re.findall(r'"(?:lastname|last)": "(\w+)"', raw))
            blob = ""
            for root, _, files in os.walk(os.path.join(base, "output")):
                for fn in files:
                    blob += open(os.path.join(root, fn), encoding="utf-8").read()
            agent_surnames = {"Okafor", "Nair", "Hale", "Arden", "Merrow"}
            t.check("example %s leak" % ex, len(emails) >= 20 and not [e for e in emails if e in blob], "a customer email is in the output folder")
            t.check("example %s leak" % ex, len(surnames) >= 20 and not [s for s in surnames | agent_surnames if re.search(r"\b%s\b" % s, blob)],
                    "a surname is in the output folder: %s" % [s for s in surnames | agent_surnames if re.search(r"\b%s\b" % s, blob)][:5])
            t.check("example %s leak" % ex, not re.search(r"#SM\d|LA-\d{4}|555-01|1Z999", blob), "an order number, phone or tracking number is in the output folder")
        code, out, err = run("check.py", ["all", "--dir", os.path.join(base, "output")] +
                             (["--profile", os.path.join(base, "input", "profile.json")] if ex == "store" else []))
        t.check("example %s check" % ex, code == 0 and out.startswith("PASS"), out[:400])
        for fn in ("voice-guide.md", "macros.md", "inconsistencies.md", "voice-card.md", "redaction-report.md",
                   "best-practice-gaps.md", "side-by-side.md", "holdout-replies.json"):
            t.check("example %s files" % ex, os.path.exists(os.path.join(base, "output", fn)), fn + " missing")
        t.check("example %s walkthrough" % ex, os.path.exists(os.path.join(base, "OUTPUT.md")), "OUTPUT.md missing")
        # holdout tickets are not measured
        m = load(os.path.join(base, "output", "metrics.json"))
        hold = set(q["id"] for q in load(os.path.join(base, "output", "holdout-questions.json"))["questions"])
        used = set(e["ref"] for mm in m["metrics"].values() for e in mm["examples"])
        t.check("example %s holdout" % ex, len(hold) == 5 and not (hold & used), "a held-out ticket was measured")
        red = set(x["id"] for x in c.read_jsonl(os.path.join(base, "output", "tickets.redacted.jsonl")))
        t.check("example %s holdout" % ex, not (hold & red), "a held-out ticket is in tickets.redacted.jsonl")
        qtext = open(os.path.join(base, "output", "holdout-questions.json"), encoding="utf-8").read()
        t.check("example %s holdout" % ex, "real_replies" not in qtext and "\"reply\"" not in qtext, "holdout-questions.json holds a real reply")


# ----------------------------------------------------------------- 9b
AUDIT_EXAMPLES = {"store": "Your Store", "academy": "Your Academy"}


def _audit_dir(ex, d):
    """A working copy of an audit example: the redacted tickets and the reading."""
    src = os.path.join(ROOT, "examples", ex, "output")
    for fn in ("tickets.redacted.jsonl", "audit.coding.json"):
        shutil.copy(os.path.join(src, fn), os.path.join(d, fn))
    return src


def _build_rules(tickets, coding):
    built, P = audit_mod.build(tickets, coding)
    return built, sorted(set(i["rule"] for i in P.items))


def audit_checks(t):
    Q = lambda s: s.replace("<<", "\u201c").replace(">>", "\u201d")
    for ex, brand in sorted(AUDIT_EXAMPLES.items()):
        base = os.path.join(ROOT, "examples", ex)
        src = os.path.join(base, "output")
        # the export reproduces the redacted tickets and the counts, byte for byte
        with tempfile.TemporaryDirectory() as d:
            code, out, err = run("prepare.py", [os.path.join(base, "input", "tickets.csv"), "--out", d, "--business", brand])
            t.check("audit %s prepare" % ex, code == 0, err[:300])
            for fn in ("tickets.redacted.jsonl", "audit.draft.json", "redaction-report.md"):
                t.check("audit %s reproduces" % ex, code == 0 and filecmp.cmp(os.path.join(d, fn), os.path.join(src, fn), shallow=False), fn + " differs")
            res = json.loads(out) if code == 0 else {}
            t.check("audit %s no holdout by default" % ex, res.get("holdout_tickets") == 0 and not os.path.exists(os.path.join(d, "holdout-questions.json")), "tickets were held out")
            t.check("audit %s starter coding" % ex, os.path.exists(os.path.join(d, "audit.coding.json"))
                    and set(load(os.path.join(d, "audit.coding.json"))["types"]["of"]) == set(x["id"] for x in c.read_jsonl(os.path.join(d, "tickets.redacted.jsonl"))), "starter file")
            # prepare.py never overwrites the reading
            shutil.copy(os.path.join(src, "audit.coding.json"), os.path.join(d, "audit.coding.json"))
            run("prepare.py", [os.path.join(base, "input", "tickets.csv"), "--out", d, "--business", brand])
            t.check("audit %s coding kept" % ex, filecmp.cmp(os.path.join(d, "audit.coding.json"), os.path.join(src, "audit.coding.json"), shallow=False), "prepare.py overwrote audit.coding.json")
            code, out, err = run("audit.py", ["build", "--dir", d])
            t.check("audit %s build" % ex, code == 0, err[:400])
            t.check("audit %s reproduces" % ex, code == 0 and filecmp.cmp(os.path.join(d, "audit.json"), os.path.join(src, "audit.json"), shallow=False), "audit.json differs")
            code, out, err = run("render.py", ["--dir", d, "--html-only"])
            t.check("audit %s render" % ex, code == 0, (out + err)[:300])
            got = open(os.path.join(d, "ticket-audit.html"), encoding="utf-8").read() if code == 0 else ""
            want = open(os.path.join(src, "ticket-audit.html"), encoding="utf-8").read()
            t.check("audit %s reproduces" % ex, render_mod.strip_fit(got) == render_mod.strip_fit(want), "ticket-audit.html differs")
            code, out, err = run("check.py", ["audit", "--dir", d])
            t.check("audit %s check" % ex, code == 0 and out.startswith("PASS"), out[:400])
        code, out, err = run("check.py", ["audit", "--dir", src])
        t.check("audit %s committed check" % ex, code == 0 and out.startswith("PASS"), out[:400])
        code, out, err = run("check.py", ["all", "--dir", src])
        t.check("audit %s check all" % ex, code == 0 and out.startswith("PASS"), out[:400])
        # no input detail survives into the output folder
        raw = open(os.path.join(base, "input", "tickets.csv"), encoding="utf-8").read()
        blob = "".join(open(os.path.join(src, fn), encoding="utf-8").read() for fn in os.listdir(src) if not fn.endswith(".pdf"))
        orders = set(re.findall(r"#\d{5}", raw))
        t.check("audit %s leak" % ex, not [o for o in orders if o in blob] and "@mail.example" not in blob, "an order number or email is in the output folder")

        a = load(os.path.join(src, "audit.json"))
        page = open(os.path.join(src, "ticket-audit.html"), encoding="utf-8").read()
        slides = re.findall(r'(?s)<section class="s[^"]*" data-page="(\d+)">(.*?)</section>', page)
        t.check("audit %s pages" % ex, len(slides) == a["page_count"] and [int(n) for n, _ in slides] == list(range(1, a["page_count"] + 1)), "page numbers")
        t.check("audit %s cover" % ex, "What %d support tickets uncovered at %s" % (a["tickets"], brand) in slides[0][1], "cover title")
        t.check("audit %s website on every page" % ex, all("frontlinesupport.ai" in body for _, body in slides), "website missing")
        t.check("audit %s source on every page" % ex, all(a["source"].split(".")[0] in html_mod.unescape(body) for _, body in slides[1:]), "source line missing")
        t.check("audit %s booking link" % ex, render_mod.CAL_LINK.startswith("https://") and 'href="%s"' % render_mod.CAL_LINK in slides[-1][1]
                and "Book a 20-minute call" in slides[-1][1], "booking link missing from the last page")
        t.check("audit %s no placeholder" % ex, "CAL_LINK" not in page, "a placeholder is on the page")
        t.check("audit %s characters" % ex, not re.search("[\u2014\u00b7\u2022\u2026]", page) and not c.EMOJI_RE.search(page), "em dash, middle dot or emoji")
        t.check("audit %s colours" % ex, set(x.lower() for x in re.findall(r"#[0-9a-fA-F]{3,6}\b", page)) <= set(render_mod.PALETTE), "colour outside the palette")
        t.check("audit %s sorted" % ex, not render_mod.assert_sorted(a) and not [p for p in check_mod.audit_html_problems(page, a)], str(check_mod.audit_html_problems(page, a))[:300])
        t.check("audit %s every count has tickets" % ex, all(v["n"] == len(v["tickets"]) for v in a["counts"].values()), "a count without its ticket list")
        tickets = audit_mod.load_tickets(src)
        by = dict((x["id"], x) for x in tickets)
        nq = 0
        for where, text in audit_mod.written_text(a):
            for q, tid in audit_mod.quotes_in(text):
                nq += 1
                t.check("audit %s quote exact" % ex, tid in by and audit_mod.quote_in_ticket(q, by[tid]), "%s %s" % (where, q[:60]))
            for n in audit_mod.numbers_in(text):
                t.check("audit %s number counted" % ex, audit_mod.norm_num(n) in a["numbers"], "%s %s" % (where, n))
        t.check("audit %s has quotes" % ex, nq >= 8, str(nq))

    # ---- the shape follows the data
    st = load(os.path.join(ROOT, "examples", "store", "output", "audit.json"))
    ac = load(os.path.join(ROOT, "examples", "academy", "output", "audit.json"))
    t.check("audit store sections", [p["section"] for p in st["pages"]] == ["mix", "reused", "paths", "outcomes", "next"] and st["page_count"] == 7 and not st["dropped"], str(st["pages"]))
    t.check("audit academy sections", [p["section"] for p in ac["pages"]] == ["mix", "paths", "next"] and ac["pages"][1].get("also") == "outcomes"
            and ac["page_count"] == 5 and [x["section"] for x in ac["dropped"]] == ["reused"], str(ac["pages"]))
    t.check("audit academy business", ac["business"] == "course" and "member and payment data" in open(os.path.join(ROOT, "examples", "academy", "output", "ticket-audit.html"), encoding="utf-8").read(), "course wording")
    t.check("audit small sample flag", ac["small_sample"] is True and st["small_sample"] is False, "small_sample")
    t.check("audit findings point at pages", [f["page"] for f in ac["summary"]["findings"]] == [3, 4, 5] and [f["page"] for f in st["summary"]["findings"]] == [3, 4, 5, 6, 7], "finding pages")

    # ---- counts the script owns
    d_ = load(os.path.join(ROOT, "examples", "store", "output", "audit.draft.json"))
    cl = dict((x["id"], x) for x in d_["reused"]["clusters"])
    t.check("audit reused counts", d_["reused"]["replies_reused"] == sum(x["replies"] for x in d_["reused"]["clusters"]) and cl["P01"]["replies"] == 15
            and all(len(x["tickets"]) >= 2 for x in d_["reused"]["clusters"]), "reused paragraphs")
    vary = [(v["kind"], [(x["value"], x["n"]) for x in v["values"]]) for v in cl["P03"]["varying"]]
    t.check("audit same paragraph, two numbers", vary == [("percent", [("20%", 5), ("40%", 1)])], str(vary))
    t.check("audit writing-again candidates", len(d_["candidates"]["writing_again"]) >= 5 and len(d_["candidates"]["times_customers_quote"]) >= 4, "candidates")
    t.check("audit percentages the team states", [(v["value"], v["n"]) for v in d_["candidates"]["percentages_the_team_states"]][:2] == [("20%", 5), ("40%", 4)],
            str(d_["candidates"]["percentages_the_team_states"])[:200])
    t.check("audit period", d_["period"]["text"] == "3 to 14 March 2026", d_["period"]["text"])
    for a_, b_, want in (("2026-03-03", "2026-03-03", "3 March 2026"), ("2026-03-28", "2026-04-02", "28 March to 2 April 2026"),
                         ("2025-12-30", "2026-01-02", "30 December 2025 to 2 January 2026")):
        got = audit_mod.period_of([{"messages": [{"role": "agent", "created": a_ + "T10:00:00Z"}, {"role": "agent", "created": b_}]}])["text"]
        t.check("audit period " + want, got == want, got)
    t.check("audit share", [audit_mod.fmt_share(*x) for x in ((96, 200), (33, 200), (1, 3), (0, 0))] == ["48", "16.5", "33.3", "0"], "shares")
    types = c.rules()["ticket_types"]
    ty, sure, hits = audit_mod.first_request({"messages": [{"role": "customer", "text": "Please cancel my order or I will dispute the charge with my bank."}]}, types)
    t.check("audit type ignores a bank mention", ty == "cancel_order", ty)
    ty, sure, hits = audit_mod.first_request({"messages": [{"role": "customer", "text": "Hello there, thank you."}]}, types)
    t.check("audit type unsure", ty == "other" and sure is False, "%s %s" % (ty, sure))
    t.check("audit numbers in text", audit_mod.numbers_in(Q("13 of 27 were refused <<within 2 hours>> [T-0109], six ways, 16.5% of T-0001")) == ["13", "27", "16.5", "6"], "numbers_in")
    t.check("audit quote ticket", audit_mod.quotes_in(Q("<<one two three>> [T-0001] <<four five six>> then <<seven eight nine>> [T-0002]")) ==
            [("one two three", "T-0001"), ("four five six", "T-0002"), ("seven eight nine", "T-0002")], "quotes_in")

    # ---- sorting is a rule
    rows = [{"label": "Other", "n": 9}, {"label": "b", "n": 2}, {"label": "a", "n": 5}, {"label": "c", "n": 2}]
    t.check("audit sort", [x["label"] for x in audit_mod._sorted_desc(rows)] == ["a", "b", "c", "Other"], "largest first, Other last, ties in order")
    t.check("audit sort check", audit_mod.is_sorted_desc(audit_mod._sorted_desc(rows)) and not audit_mod.is_sorted_desc(rows)
            and not audit_mod.is_sorted_desc([{"label": "a", "n": 1}, {"label": "b", "n": 2}]), "is_sorted_desc")
    bad = json.loads(json.dumps(st))
    bad["sections"]["mix"]["bars"].reverse()
    try:
        render_mod.render_html(bad)
        t.check("audit renderer refuses unsorted", False, "rendered an unsorted list")
    except ValueError:
        t.check("audit renderer refuses unsorted", True)
    for path_ in (["mix", "facts"], ["reused", "bars"]):
        bad = json.loads(json.dumps(st))
        bad["sections"][path_[0]][path_[1]].reverse()
        t.check("audit unsorted " + ".".join(path_), render_mod.assert_sorted(bad) == [".".join(path_)], str(render_mod.assert_sorted(bad)))
    bad = json.loads(json.dumps(st))
    bad["sections"]["outcomes"]["groups"][0]["segments"].reverse()
    t.check("audit unsorted segments", render_mod.assert_sorted(bad) == ["outcomes.groups[0].segments"], str(render_mod.assert_sorted(bad)))
    # the reading's order never survives the build
    tickets = audit_mod.load_tickets(os.path.join(ROOT, "examples", "store", "output"))
    good = load(os.path.join(ROOT, "examples", "store", "output", "audit.coding.json"))
    shuffled = json.loads(json.dumps(good))
    shuffled["mix"]["facts"].reverse()
    shuffled["outcomes"]["groups"][0]["outcomes"] = dict(reversed(list(shuffled["outcomes"]["groups"][0]["outcomes"].items())))
    shuffled["outcomes"]["groups"][0]["reasons"]["rows"].reverse()
    built, rules = _build_rules(tickets, shuffled)
    t.check("audit build sorts", built is not None and not render_mod.assert_sorted(built)
            and [s_["n"] for s_ in built["sections"]["outcomes"]["groups"][0]["segments"]] == [6, 3, 1], str(rules))
    big = json.loads(json.dumps(st))
    big["sections"]["mix"]["bars"][-1]["n"] = 40
    t.check("audit Other is last even when largest", big["sections"]["mix"]["bars"][-1]["label"] == "Other" and not render_mod.assert_sorted(big), "Other last")
    big["sections"]["mix"]["bars"].insert(0, big["sections"]["mix"]["bars"].pop())
    t.check("audit Other first is refused", render_mod.assert_sorted(big) == ["mix.bars"], str(render_mod.assert_sorted(big)))

    # ---- a reading that breaks a rule does not build
    def case(name, change, rule, base=good, tk=tickets):
        cd = json.loads(json.dumps(base))
        change(cd)
        built, rules = _build_rules(tk, cd)
        t.check("audit refuses: " + name, built is None and rule in rules, "wanted %s, got %s" % (rule, rules))

    built, rules = _build_rules(tickets, good)
    t.check("audit example builds", built is not None and not rules, str(rules))
    t1 = sorted(good["types"]["of"])[0]
    case("a number nobody counted", lambda g: g["summary"].__setitem__("title", "41 of 60 tickets ask where an order is."), "audit.number")
    case("a number word nobody counted", lambda g: g["mix"].__setitem__("title", "Customers quote eleven delivery times."), "audit.number")
    case("a share computed by hand", lambda g: g["mix"].__setitem__("note", "That is 44.5% of the queue."), "audit.number")
    case("a changed quote", lambda g: g["mix"]["facts"][0].__setitem__("quote", Q("<<This is my third email about order>> [%s]" % g["counts"][0]["tickets"][1])), "audit.quote_not_found")
    case("a quote from another ticket", lambda g: g["mix"]["facts"][0].__setitem__("quote", Q("<<This is my second email about order>> [%s]" % t1)), "audit.quote_not_found")
    case("the team's words given as the customer's", lambda g: g["reused"]["mismatch"][0].__setitem__("customer", Q("<<Your order is already on its way.>> [%s]" % t1)), "audit.quote_not_found")
    case("a quote with no ticket", lambda g: g["mix"]["facts"][0].__setitem__("quote", Q("<<This is my second email about order>>")), "audit.quote_no_ticket")
    case("a two-word quote", lambda g: g["mix"]["facts"][0].__setitem__("quote", Q("<<second email>> [%s]" % g["counts"][0]["tickets"][1])), "audit.quote_short")
    case("an unknown ticket in a list", lambda g: g["counts"][0]["tickets"].append("T-9999"), "audit.unknown_ticket")
    case("an unknown ticket reference", lambda g: g["mix"].__setitem__("note", "See [T-9999]."), "audit.unknown_ticket")
    case("an unknown list", lambda g: g["mix"]["facts"][0].__setitem__("set", "nobody_defined_this"), "audit.unknown_set")
    case("a fact with no tickets behind it", lambda g: g["mix"]["facts"][0].pop("set"), "audit.no_tickets")
    case("a ticket with no type", lambda g: g["types"]["of"].pop(t1), "audit.type_missing")
    case("a type with no label", lambda g: g["types"]["of"].__setitem__(t1, "mystery"), "audit.type_unknown")
    case("an em dash", lambda g: g["mix"].__setitem__("takeaway", "These tickets start before support \u2014 on the site."), "audit.em_dash")
    case("a middle dot", lambda g: g["mix"].__setitem__("note", "Site \u00b7 tracking page"), "audit.middle_dot")
    case("an emoji", lambda g: g["mix"].__setitem__("note", "Delivery tickets \U0001F4E6 lead."), "audit.emoji")
    case("an en dash outside a quote", lambda g: g["mix"].__setitem__("note", "Delivery in 3\u20135 days."), "audit.en_dash")
    case("a masked word", lambda g: g["mix"].__setitem__("note", "A customer signs as [NAME]."), "audit.masked_word")
    case("a card dispute as a finding", lambda g: g["summary"]["findings"][3].__setitem__("detail", "Refunds follow when a customer mentions a chargeback."), "audit.bank_dispute")
    case("the customer's bank", lambda g: g["outcomes"].__setitem__("takeaway", "Customers who mention their bank are refunded."), "audit.bank_dispute")
    case("review handling", lambda g: g["next"]["decisions"][0].__setitem__("shows", "A customer who left a review was refunded."), "audit.review_handling")
    case("a review site", lambda g: g["mix"].__setitem__("note", "Some mention Trustpilot."), "audit.review_handling")
    case("advice on how replies read", lambda g: g["mix"].__setitem__("takeaway", "It is a best practice to add a sign-off."), "audit.banned_word")
    case("a verdict on the team", lambda g: g["outcomes"].__setitem__("takeaway", "The team is inconsistent."), "audit.banned_word")
    case("consultant filler", lambda g: g["next"].__setitem__("title", "Four decisions unlock a seamless queue"), "audit.banned_word")
    case("an invented amount", lambda g: g["next"]["boxes"][0].__setitem__("text", "This costs about $4,000 a month."), "audit.money")
    case("a title too long for the page", lambda g: g["mix"].__setitem__("title", "Nearly half of the tickets ask where an order is " * 5), "audit.too_long")
    case("a whole reply as a quote", lambda g: g["evidence"].append(Q("<<Thank you for checking in, and apologies for the wait. Your order is already on its way. We do not have an exact delivery date yet, but we have asked the carrier to move it along. You can follow it on the tracking page, which updates once the parcel is close to you.>> [%s]" % t1)), "audit.quote_long")
    case("six steps in a path", lambda g: g["paths"]["paths"][0]["steps"].extend(g["paths"]["paths"][0]["steps"][:2]), "audit.steps")
    case("two steps in a path", lambda g: g["paths"]["paths"][0].__setitem__("steps", g["paths"]["paths"][0]["steps"][:2]), "audit.steps")
    case("a third path", lambda g: g["paths"]["paths"].append(g["paths"]["paths"][0]), "audit.too_many")
    case("a path with too few tickets", lambda g: g["paths"]["paths"][1].update({"set": "fault_replaced", "steps": [dict(s_, set="fault_replaced") for s_ in g["paths"]["paths"][1]["steps"]]}), "audit.thin_path")
    case("a step with no quote", lambda g: g["paths"]["paths"][0]["steps"][0].__setitem__("text", "The team offers part of the order back."), "audit.no_quote")
    case("a step outside its path", lambda g: g["paths"]["paths"][0]["steps"][0].__setitem__("set", "type:fault"), "audit.step_outside")
    case("a ticket with two outcomes", lambda g: g["outcomes"]["groups"][0]["outcomes"].__setitem__("Asked why", g["outcomes"]["groups"][0]["outcomes"]["Cancelled and refunded"][:1]), "audit.outcome_twice")
    case("a group with one outcome", lambda g: g["outcomes"]["groups"][1].__setitem__("outcomes", {"A question": g["outcomes"]["groups"][1]["outcomes"]["A question"]}), "audit.thin_group")
    case("seven outcomes", lambda g: g["outcomes"]["groups"].__setitem__(1, {"heading": "x", "outcomes": dict(("o%s" % chr(97 + i), [tid]) for i, tid in enumerate(sorted(g["types"]["of"])[:7]))}), "audit.too_many")
    case("a decision that is not a question", lambda g: g["next"]["decisions"][0].__setitem__("question", "Cancel orders until they ship."), "audit.decision_question")
    case("two decisions", lambda g: g["next"].__setitem__("decisions", g["next"]["decisions"][:2]), "audit.decisions")
    case("six findings", lambda g: g["summary"]["findings"].append(g["summary"]["findings"][-1]), "audit.findings")
    case("findings out of page order", lambda g: g["summary"]["findings"].reverse(), "audit.findings_order")
    case("five headline numbers", lambda g: g["summary"]["kpis"].append(g["summary"]["kpis"][0]), "audit.kpis")
    case("no brand", lambda g: g.__setitem__("brand", ""), "audit.brand")
    case("an unknown key", lambda g: g.__setitem__("playbook", {}), "audit.unknown_key")
    case("a label from another paragraph", lambda g: g["reused"]["labels"].__setitem__("P02", g["reused"]["labels"]["P01"]), "audit.label_wrong_paragraph")
    case("a pattern that does not compile", lambda g: g["counts"].append({"name": "broken", "pattern": "(", "role": "agent"}), "audit.bad_count")
    agood = load(os.path.join(ROOT, "examples", "academy", "output", "audit.coding.json"))
    atk = audit_mod.load_tickets(os.path.join(ROOT, "examples", "academy", "output"))
    case("a finding about a section that was dropped", lambda g: g["summary"]["findings"][0].__setitem__("section", "reused"), "audit.finding_section", agood, atk)
    case("too few tickets", lambda g: None, "audit.too_few", agood, atk[:19])
    thin = [x for x in atk if good is not None][:0] + [dict(x, messages=[m if m["role"] != "agent" else dict(m, text="Reply number %d is its own text entirely, written once for ticket %s." % (i, "abcdefghijklmnopqrstuvwxyz"[i % 26] * (i + 3)))
                                                                      for m in x["messages"]]) for i, x in enumerate(atk)]
    case("a reused section with nothing reused", lambda g: (g["reused"].__setitem__("title", "Most replies are already written"), g.__setitem__("counts", []), g.__setitem__("summary", agood["summary"]),
                                                              g.__setitem__("paths", {}), g.__setitem__("outcomes", {})), "audit.thin_section", agood, thin)

    # ---- a page that was changed after the build does not pass
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(ROOT, "examples", "store", "output")
        for fn in ("tickets.redacted.jsonl", "audit.coding.json", "audit.json", "ticket-audit.html"):
            shutil.copy(os.path.join(src, fn), os.path.join(d, fn))
        page = open(os.path.join(d, "ticket-audit.html"), encoding="utf-8").read()
        ajson = open(os.path.join(d, "audit.json"), encoding="utf-8").read()

        def tamper(name, rule, new_page=None, new_json=None):
            with open(os.path.join(d, "ticket-audit.html"), "w", encoding="utf-8") as f:
                f.write(new_page if new_page is not None else page)
            with open(os.path.join(d, "audit.json"), "w", encoding="utf-8") as f:
                f.write(new_json if new_json is not None else ajson)
            rep = check_mod.Report()
            check_mod.check_audit(rep, d)
            t.check("audit check fails: " + name, rule in rules_of(rep), "wanted %s, got %s" % (rule, rules_of(rep)))

        tamper("untouched", "none") if False else None
        rep = check_mod.Report()
        check_mod.check_audit(rep, d)
        t.check("audit check passes untouched", not rep.errors, str(rules_of(rep)))
        tamper("a number changed on the page", "audit.number", page.replace("26 of 60", "41 of 60"))
        tamper("a number changed to another count", "audit.html_changed", page.replace("26 of 60", "12 of 60"))
        tamper("a count changed in audit.json", "audit.changed", new_json=ajson.replace('"tickets": 60', '"tickets": 61', 1))
        tamper("website removed from a footer", "audit.website", page.replace('<span class="w"><b>frontlinesupport.ai</b>&nbsp;&nbsp;&nbsp;3</span>', '<span class="w">3</span>'))
        tamper("source line removed", "audit.source_line", page.replace("Personal data masked before reading. Counts are from the ticket text and quotes are exact. Ticket type", "Ticket type"))
        m1 = re.search(r'<div class="hbar" data-n="26".*?</div>', page).group(0)
        m2 = re.search(r'<div class="hbar" data-n="12".*?</div>', page).group(0)
        tamper("two bars swapped", "audit.unsorted", page.replace(m1, "@@").replace(m2, m1).replace("@@", m2))
        tamper("a blue heading", "audit.colour", page.replace("--green:#0e5c3c", "--green:#1f3a8a"))
        tamper("an email on the page", "audit.pii", page.replace("These tickets start before support.", "Write to sam.reader@mail.example."))
        tamper("an em dash on the page", "audit.em_dash", page.replace("These tickets start before support.", "These tickets start before support \u2014 here."))
        tamper("a card dispute on the page", "audit.bank_dispute", page.replace("These tickets start before support.", "Chargebacks drive the refunds."))
        tamper("a quote edited on the page", "audit.html_changed", page.replace("This is my second email about order", "This is my fifth email about order"))
        tamper("a page removed", "audit.pages", re.sub(r'(?s)<section class="s" data-page="4">.*?</section>', "", page))
        os.remove(os.path.join(d, "ticket-audit.html"))
        rep = check_mod.Report()
        check_mod.check_audit(rep, d)
        t.check("audit check fails: not rendered", "audit.not_rendered" in rules_of(rep), str(rules_of(rep)))

    # ---- renderer
    page = render_mod.render_html(st, {3: 0.9, 5: 1.12})
    t.check("audit fit is the only difference", 'class="fit" style="zoom:0.9"' in page and 'style="zoom:1.12"' in page and render_mod.strip_fit(page) == render_mod.render_html(st), "zoom")
    t.check("audit rich text", render_mod.rich(Q("**Bold** <<a < b>> [T-0001, T-0002]\nnext")) ==
            "<b>Bold</b> \u201ca &lt; b\u201d <span class=\"id\">T-0001, T-0002</span><br>next", render_mod.rich(Q("**Bold** <<a < b>> [T-0001, T-0002]\nnext")))
    old = os.environ.get("CHROME_PATH")
    os.environ["CHROME_PATH"] = os.path.join(ROOT, "no-such-browser")
    try:
        t.check("audit no browser", render_mod.find_browser() is None, "CHROME_PATH to a missing file must mean no browser")
        with tempfile.TemporaryDirectory() as d:
            for fn in ("audit.json",):
                shutil.copy(os.path.join(ROOT, "examples", "academy", "output", fn), os.path.join(d, fn))
            p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "render.py"), "--dir", d], capture_output=True, text=True, env=dict(os.environ))
            res = json.loads(p.stdout)
            t.check("audit HTML when there is no browser", p.returncode == 0 and res["status"] == "html" and os.path.exists(os.path.join(d, "ticket-audit.html"))
                    and not os.path.exists(os.path.join(d, "ticket-audit.pdf")) and "print to PDF" in res.get("note", ""), p.stdout[:300])
    finally:
        if old is None:
            del os.environ["CHROME_PATH"]
        else:
            os.environ["CHROME_PATH"] = old
    sk = open(os.path.join(SKILL, "SKILL.md"), encoding="utf-8").read()
    for word in ("audit.py", "render.py", "check.py\" audit", "audit-schema.md", "voice-mode.md", "ticket-audit.pdf"):
        t.check("SKILL.md names " + word, word in sk, "missing")
    schema = open(os.path.join(SKILL, "references", "audit-schema.md"), encoding="utf-8").read()
    for k, v in sorted(audit_mod.LIMITS.items()):
        t.check("schema limit %s" % k, "| %d |" % v in schema, "limit %d for %s is not in audit-schema.md" % (v, k))


# ----------------------------------------------------------------- 10
def hygiene(t):
    skill_md = open(os.path.join(SKILL, "SKILL.md"), encoding="utf-8").read()
    t.check("SKILL.md size", len(skill_md.encode("utf-8")) < 20000, "%d bytes" % len(skill_md.encode("utf-8")))
    for ref in re.findall(r"`(references/[\w\-./]+|scripts/[\w\-./]+|templates/[\w\-./]+)`", skill_md):
        t.check("SKILL.md pointers", os.path.exists(os.path.join(SKILL, ref)), "SKILL.md points to a missing file: %s" % ref)
    ok_domains = re.compile(r"@(?:[\w\-]+\.)*(?:example|example\.com|example\.org|test|anthropic\.com)$")
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in (".git", "dist", "__pycache__")]
        for fn in files:
            if fn.endswith((".zip", ".pyc", ".DS_Store")):
                continue
            path = os.path.join(root, fn)
            rel = os.path.relpath(path, ROOT)
            try:
                text = open(path, encoding="utf-8").read()
            except UnicodeDecodeError:
                continue
            t.check("hygiene " + rel, chr(0xB7) not in text, "middle dot")
            t.check("hygiene " + rel, not re.search(r"/(Users|home)/[a-z]", text), "absolute local path")
            t.check("hygiene " + rel, chr(0x2014) not in text, "em dash")
            if rel.startswith(("examples", "evals" + os.sep + "fixtures")) or rel.endswith(".md"):
                bad = [e for e in redact_mod.EMAIL_RE.findall(text) if not ok_domains.search(e)]
                t.check("hygiene " + rel, not bad, "email outside a reserved domain: %s" % bad[:2])
    sources = open(os.path.join(SKILL, "references", "sources.md"), encoding="utf-8").read()
    ids = set(re.findall(r"\| (S\d+) \|", sources))
    used = set()
    for pf in c.rules()["platforms"].values():
        used.update(pf["sources"])
    for f in c.rules()["formats"]:
        used.update(f["sources"])
    t.check("sources", used <= ids, "source IDs used in rules.json but not listed in sources.md: %s" % sorted(used - ids))
    t.check("sources", "UNVERIFIED" in sources and c.rules()["checked"] in sources, "sources.md needs dates and UNVERIFIED marks")


def main():
    t = T()
    steps = [("rules.json in sync", rules_in_sync), ("input formats", formats), ("Gorgias ticket CSV layouts", gorgias_csv),
             ("planted personal data", pii), ("fail closed", fail_closed), ("macro variable syntax", macro_checks),
             ("voice guide evidence", guide_checks), ("inconsistencies", inconsistency_checks), ("small sample", small_sample),
             ("check and rewrite modes", draft_and_rewrite), ("how the team decides", decision_checks),
             ("risk rules and reviews", risk_and_reviews), ("cleaning and measuring", cleaning_and_measuring),
             ("best-practice gaps, opt-in and holdout", best_practice_checks),
             ("worked examples", examples), ("ticket audit", audit_checks), ("repo hygiene", hygiene)]
    for label, fn in steps:
        before, start = len(t.failures), t.total
        try:
            fn(t)
        except Exception as e:  # a crash is a failure, not a pass
            t.total += 1
            t.failures.append("%s: crashed: %s: %s" % (label, type(e).__name__, e))
        print("%s  %s (%d checks)" % ("ok  " if len(t.failures) == before else "FAIL", label, t.total - start))
    print()
    if t.failures:
        for f in t.failures:
            print("FAIL " + f)
        print("\n%d of %d checks failed" % (len(t.failures), t.total))
        sys.exit(1)
    print("All %d checks passed" % t.total)


if __name__ == "__main__":
    main()
