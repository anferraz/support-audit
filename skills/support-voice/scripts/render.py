#!/usr/bin/env python3
"""audit.json -> ticket-audit.html -> ticket-audit.pdf.

    render.py --dir OUT [--pdf PATH] [--html-only]

The page system is fixed: 13.333 x 7.5 inch landscape slides, white, one green, grey text, a source line and
frontlinesupport.ai on every page. The script lays out only what audit.json holds. A section the build dropped
has no page, and a page with one block missing gives the other block the room.

Sorting is a rule here, not a habit: every bar list, stacked bar, fact stack and count table is drawn largest
first with "Other" last, and the renderer refuses an audit.json that is not in that order. Numbered sequences
(the steps of a decision path, the findings, the owner's decisions) keep their own order.

The PDF is printed by headless Chrome, Chromium, Edge or Brave when one is installed (macOS, Linux, Windows).
Without one the HTML is the deliverable: open it and print to PDF. Standard library only.
"""

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit as au  # noqa: E402
import sv_common as c  # noqa: E402

# The booking link on the last page.
CAL_LINK = "https://cal.com/ferraz/introcall"
WEBSITE = au.WEBSITE
HTML_NAME = "ticket-audit.html"
PDF_NAME = "ticket-audit.pdf"
FIT_MIN = 0.72
FIT_MAX = 1.24
PALETTE = ("#0e5c3c", "#197a56", "#29ba74", "#9ad2b0", "#e8f5ee", "#111", "#1a1a1a", "#333", "#4d4d4d", "#7f7f7f", "#8c8c8c",
           "#b3b3b3", "#cfcfcf", "#e6e6e6", "#f2f2f2", "#fafafa", "#fff")
SEGMENTS = (("#0e5c3c", "#fff"), ("#29ba74", "#fff"), ("#9ad2b0", "#111"), ("#4d4d4d", "#fff"), ("#8c8c8c", "#fff"), ("#cfcfcf", "#111"))

CSS = """
@page{size:13.333in 7.5in;margin:0}
:root{--green:#0e5c3c;--mid:#29ba74;--ink:#111;--g1:#4d4d4d;--g2:#7f7f7f;--g3:#b3b3b3;--g4:#e6e6e6}
*{box-sizing:border-box}
body{margin:0;font-family:"Helvetica Neue",Helvetica,Arial,sans-serif;color:#1a1a1a;font-size:11pt;line-height:1.35}
.s{width:13.333in;height:7.5in;padding:.55in .6in .5in;position:relative;break-after:page;overflow:hidden;background:#fff}
.s:last-child{break-after:auto}
.s::before{content:"";position:absolute;left:0;top:0;width:.16in;height:1.15in;background:var(--green)}
.t{font-weight:700;color:var(--ink);font-size:21pt;line-height:1.2;letter-spacing:-.01em;max-width:11.4in;margin:0 0 .12in}
.ex{font-size:8.5pt;font-weight:700;color:var(--green);letter-spacing:.06em;text-transform:uppercase;margin:0 0 .04in}
.exh{font-size:11pt;font-weight:700;color:#1a1a1a;margin:0 0 .02in}
.exs{font-size:9pt;color:var(--g2);margin:0 0 .12in}
.exn{font-weight:400;color:var(--g2);font-size:9pt;margin-left:.08in}
.foot{position:absolute;left:.6in;right:.6in;bottom:.28in;font-size:7.5pt;color:var(--g2);display:flex;justify-content:space-between;gap:.4in;border-top:.75pt solid var(--g3);padding-top:.07in}
.foot .src{max-width:10.6in}
.foot .w{white-space:nowrap}
.foot .w b,.title .bar b{color:var(--green)}
.track{position:absolute;top:.22in;left:.6in;right:.6in;font-size:7.5pt;color:var(--g2);display:flex;justify-content:space-between;letter-spacing:.04em}
.track b{color:var(--green)}
.title{color:var(--ink);padding:.9in .9in .8in 1.1in}
.title .k{font-size:10pt;font-weight:700;letter-spacing:.02em;color:var(--green)}
.title h1{font-weight:700;font-size:38pt;line-height:1.1;letter-spacing:-.02em;margin:1in 0 .25in;max-width:9.6in}
.title p{font-size:15pt;color:var(--g1);max-width:8.5in;margin:0}
.title .bar{position:absolute;left:1.1in;bottom:.7in;right:.9in;display:flex;justify-content:space-between;gap:.3in;font-size:9.5pt;color:var(--g2);border-top:.75pt solid var(--g3);padding-top:.12in}
.es{display:grid;grid-template-columns:.42in 1fr;row-gap:.13in;column-gap:.1in;font-size:11pt}
.es .n{width:.3in;height:.3in;border-radius:50%;background:var(--green);color:#fff;font-weight:700;font-size:10pt;display:flex;align-items:center;justify-content:center}
.es b{color:var(--green)}
.es .d{color:var(--g1);font-size:.85em;margin-top:.04in}
table{width:100%;border-collapse:collapse;font-size:9.4pt}
th{background:#fff;color:var(--ink);border-bottom:2pt solid var(--green);border-top:.75pt solid var(--g3);text-align:left;font-weight:700;padding:.06in .08in;font-size:8.6pt}
td{border-bottom:.75pt solid var(--g4);padding:.055in .08in;vertical-align:top}
tr:nth-child(even) td{background:#fafafa}
td.c,th.c{text-align:center}
table.mini{font-size:8.7pt}
table.mini th{font-size:8.2pt}
table.mini td{padding:.05in .08in}
.hbar{display:flex;align-items:center;margin:.07in 0;font-size:9.4pt}
.hbar .l{flex:none;width:2.3in;color:#1a1a1a;padding-right:.08in;line-height:1.2}
.hbar .b{flex:none;height:.24in;background:var(--green)}
.hbar .b.lt{background:var(--mid)}
.hbar .b.gr{background:var(--g3)}
.hbar .v{margin-left:.08in;font-weight:700;color:var(--green);white-space:nowrap}
.wide .hbar{font-size:8.7pt;margin:.062in 0}
.wide .hbar .l{width:3.25in;padding-right:.1in}
.wide .hbar .b{height:.2in}
.stack{display:flex;height:.42in;width:100%;margin:.08in 0 .05in}
.stack div{display:flex;align-items:center;justify-content:center;color:#fff;font-size:9.5pt;font-weight:700;border-right:2px solid #fff;text-align:center;line-height:1.15}
.legend{display:flex;gap:.05in .2in;font-size:8.4pt;color:var(--g1);flex-wrap:wrap}
.legend i{display:inline-block;width:.12in;height:.12in;margin-right:.05in;vertical-align:-1px}
.cols{display:grid;gap:.45in}
.box{border-top:3pt solid var(--green);padding-top:.1in}
.box h4{margin:0 0 .06in;font-size:11.5pt;color:var(--ink)}
.box p{font-size:9.6pt;color:#333;margin:0}
.so{background:#f2f2f2;border-left:4pt solid var(--green);padding:.12in .16in;font-size:10.5pt;color:var(--ink)}
.so b{font-weight:700}
.kpis{display:grid;gap:.3in}
.kpi{border-top:3pt solid var(--green);padding-top:.08in}
.kpi b{display:block;font-weight:700;font-size:26pt;color:var(--green);line-height:1.05;letter-spacing:-.02em;white-space:nowrap}
.kpi span{font-size:9.4pt;color:var(--g1)}
.id{color:var(--g2);font-size:.88em;white-space:nowrap}
.note{font-size:8.8pt;color:var(--g1);margin:0}
.mut{color:var(--g2)}
.fact{display:grid;grid-template-columns:.62in 1fr;column-gap:.1in;border-top:.75pt solid var(--g3);padding:.085in 0 .07in}
.fact .n{font-weight:700;font-size:23pt;color:var(--green);line-height:1;letter-spacing:-.02em}
.fact h4{margin:0 0 .025in;font-size:10.4pt;color:var(--ink)}
.fact p{margin:0;font-size:9pt;color:#333}
.fact p.q{color:var(--g1);margin-top:.03in;font-size:8.8pt}
.chev{display:flex;gap:.04in;margin:.06in 0 .07in}
.chev div{flex:1;background:var(--green);color:#fff;font-weight:700;font-size:9.2pt;padding:.09in .24in .09in .3in;display:flex;align-items:center;min-height:.5in;clip-path:polygon(0 0,92% 0,100% 50%,92% 100%,0 100%,6% 50%)}
.chev div:first-child{clip-path:polygon(0 0,92% 0,100% 50%,92% 100%,0 100%)}
.steps{display:grid;gap:.04in;margin:0 0 .12in}
.steps>div{padding:0 .2in 0 .1in;font-size:8.6pt;color:#333;line-height:1.3}
.steps b{display:block;font-size:11.5pt;color:var(--green);margin-bottom:.025in}
.cta{margin-top:.09in;font-size:12pt;color:var(--ink)}
.cta b,.cta a{color:var(--green);text-decoration:none}
"""

MEASURE_JS = """
(function(){var out=[];document.querySelectorAll('section.s').forEach(function(s){var f=s.querySelector('.fit'),ft=s.querySelector('.foot,.bar');
if(!f||!ft){out.push(1);return;}var z=1,ok=function(){return f.getBoundingClientRect().bottom<=ft.getBoundingClientRect().top-7&&s.scrollWidth<=s.clientWidth+1;};
while(!ok()&&z>%(min).2f){z=Math.round((z-0.02)*100)/100;f.style.zoom=z;}
var r=f.getBoundingClientRect(),room=ft.getBoundingClientRect().top-7-r.top;
if(z==1&&!s.classList.contains('title')&&r.height<0.62*room){while(z<%(max).2f){var n=Math.round((z+0.03)*100)/100;f.style.zoom=n;if(ok()){z=n;}else{f.style.zoom=z;break;}}}
out.push(ok()?z:-z);});
document.body.setAttribute('data-fits',JSON.stringify(out));})();
"""


def esc(s):
    return html.escape(s or "", quote=False)


def rich(text):
    """Escaped text with **bold**, [T-0001] references and line breaks."""
    s = esc(text or "")
    s = au.REF_RE.sub(lambda m: '<span class="id">%s</span>' % m.group(1), s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return s.replace("\n", "<br>")


def lead(text):
    """A takeaway: the first sentence bold unless the text marks its own bold."""
    if "**" in (text or ""):
        return rich(text)
    m = re.match(r"^(.+?[.:?!])(\s+.*)?$", text or "", re.S)
    if not m or not m.group(2):
        return "<b>%s</b>" % rich(text)
    return "<b>%s</b>%s" % (rich(m.group(1)), rich(m.group(2)))


def tickets_word(n):
    return "1 ticket" if n == 1 else "%d tickets" % n


def assert_sorted(a):
    """Largest first, Other last, in every list the renderer draws as a ranking."""
    bad = []

    def chk(items, where, key="n", label="label"):
        if not au.is_sorted_desc(items, key, label):
            bad.append(where)

    S = a["sections"]
    if "mix" in S:
        chk(S["mix"]["bars"], "mix.bars")
        chk(S["mix"]["facts"], "mix.facts", label="head")
    if "reused" in S:
        chk(S["reused"]["bars"], "reused.bars")
    if "outcomes" in S:
        for i, g in enumerate(S["outcomes"]["groups"]):
            chk(g["segments"], "outcomes.groups[%d].segments" % i)
            if g.get("reasons"):
                chk(g["reasons"]["rows"], "outcomes.groups[%d].reasons.rows" % i)
    return bad


class Deck(object):
    def __init__(self, a, fits=None):
        self.a = a
        self.fits = fits or {}
        self.ex = 0
        self.out = []

    def exhibit(self):
        self.ex += 1
        return '<p class="ex">Exhibit %d</p>' % self.ex

    def foot(self, page, extra=""):
        src = self.a["source"] + (" " + extra if extra else "")
        return ('<div class="foot"><span class="src">%s</span><span class="w"><b>%s</b>&nbsp;&nbsp;&nbsp;%d</span></div>'
                % (esc(src), WEBSITE, page))

    def slide(self, page, track, body, extra=""):
        z = self.fits.get(page)
        style = ' style="zoom:%s"' % ("%.2f" % z).rstrip("0").rstrip(".") if z and z != 1 else ""
        self.out.append('<section class="s" data-page="%d">\n<div class="track"><span>%s</span><b>%s</b></div>\n<div class="fit"%s>\n%s\n</div>\n%s\n</section>'
                        % (page, esc(track), esc(self.a["brand"]), style, body, self.foot(page, extra)))

    # ---------------------------------------------------------------- pages

    def cover(self):
        cv = self.a["cover"]
        z = self.fits.get(1)
        style = ' style="zoom:%s"' % ("%.2f" % z).rstrip("0").rstrip(".") if z and z != 1 else ""
        self.out.append(
            '<section class="s title" data-page="1">\n<div class="fit"%s>\n<div class="k">%s</div>\n<h1>%s</h1>\n<p>%s</p>\n</div>\n'
            '<div class="bar"><span>%s</span><span>%s</span><span>Made with the support-voice skill by Frontline, <b>%s</b></span></div>\n</section>'
            % (style, esc(cv["kicker"]), esc(cv["title"]), rich(cv["subtitle"]), esc(self.a["brand"]), esc(cv["line"]), WEBSITE))

    def summary(self):
        s = self.a["summary"]
        b = ['<h2 class="t">%s</h2>' % rich(s["title"])]
        b.append('<div class="kpis" style="grid-template-columns:repeat(%d,1fr);margin:.16in 0 .3in">' % len(s["kpis"]))
        for k in s["kpis"]:
            b.append('<div class="kpi"><b>%s</b><span>%s</span></div>' % (rich(k["value"]), rich(k["label"])))
        b.append('</div>\n<div class="es">')
        for i, f in enumerate(s["findings"]):
            detail = (f["detail"] + " " if f["detail"] else "") + "Page %d" % f["page"]
            b.append('<div class="n">%d</div><div><b>%s</b> %s<div class="d">%s</div></div>' % (i + 1, rich(f["head"]), rich(f["body"]), rich(detail)))
        b.append("</div>")
        self.slide(2, "Executive summary", "\n".join(b))

    def bars(self, items, width, wide=False, share=False):
        top = max([x["n"] for x in items] or [1]) or 1
        rows = []
        for i, x in enumerate(items):
            w = max(0.06, width * x["n"] / float(top))
            if wide:
                cls = "" if x.get("dark") else "lt"
            else:
                cls = "" if i == 0 and x.get("id") != "other" else "gr"
            val = "%d &nbsp;(%s%%)" % (x["n"], x["share"]) if share else "%d" % x["n"]
            other = ' data-other="1"' if str(x.get("label", "")).strip().lower() == "other" else ""
            rows.append('<div class="hbar" data-n="%d"%s><span class="l">%s</span><span class="b %s" style="width:%.2fin"></span><span class="v">%s</span></div>'
                        % (x["n"], other, rich(re.sub(r"\s+([,.;:])", r"\1", c.norm_ws(au.REF_RE.sub("", x["label"]))) if wide else x["label"]), cls, w, val))
        return '<div data-sort="desc"%s>%s</div>' % (' class="wide"' if wide else "", "".join(rows))

    def mix(self, pg):
        s = self.a["sections"]["mix"]
        two = bool(s["facts"])
        b = ['<h2 class="t">%s</h2>' % rich(s["title"])]
        left = [self.exhibit(), '<p class="exh">%s</p><p class="exs">%s</p>' % (esc(s["heading"]), esc(s["sub"])),
                self.bars(s["bars"], 2.35 if two else 6.5, share=True)]
        if s["note"]:
            left.append('<p class="note" style="margin-top:.16in">%s</p>' % rich(s["note"]))
        if two:
            right = [self.exhibit(), '<p class="exh">%s</p><p class="exs">%s</p>' % (rich(s["facts_heading"]), rich(s["facts_sub"])), '<div data-sort="desc">']
            for f in s["facts"]:
                q = '<p class="q">%s</p>' % rich(f["quote"]) if f["quote"] else ""
                body = "<p>%s</p>" % rich(f["body"]) if f["body"] else ""
                right.append('<div class="fact" data-n="%d"><div class="n">%d</div><div><h4>%s</h4>%s%s</div></div>' % (f["n"], f["n"], rich(f["head"]), body, q))
            right.append("</div>")
            b.append('<div class="cols" style="grid-template-columns:1fr 1.12fr;margin-top:.14in"><div>%s</div><div>%s</div></div>' % ("\n".join(left), "\n".join(right)))
        else:
            b.append('<div style="margin-top:.14in">%s</div>' % "\n".join(left))
        if s["takeaway"]:
            b.append('<div class="so" style="margin-top:.16in">%s</div>' % lead(s["takeaway"]))
        self.slide(pg["page"], pg["track"], "\n".join(b), s["source_extra"])

    def reused_note(self, s):
        st = s["stats"]
        parts = []
        if st["rest_paragraphs"]:
            lo, hi = st["rest_min"], st["rest_max"]
            times = "%d times" % lo if lo == hi else ("%d or %d times" % (lo, hi) if hi - lo == 1 else "%d to %d times" % (lo, hi))
            parts.append("%d more paragraphs were each used %s (%d replies)." % (st["rest_paragraphs"], times, st["rest_replies"])
                         if st["rest_paragraphs"] > 1 else "1 more paragraph was used %s." % times)
        if s["note"]:
            parts.append(s["note"])
        return " ".join(parts)

    def reused(self, pg):
        s = self.a["sections"]["reused"]
        two = bool(s["mismatch"])
        b = ['<h2 class="t">%s</h2>' % rich(s["title"])]
        left = [self.exhibit(), '<p class="exh">%s</p><p class="exs">%s</p>' % (esc(s["heading"]), rich(s["sub"])),
                self.bars(s["bars"], 2.05 if two else 6.0, wide=True)]
        note = self.reused_note(s)
        if note:
            left.append('<p class="note" style="margin-top:.1in">%s</p>' % rich(note))
        if two:
            right = [self.exhibit(), '<p class="exh">%s</p><p class="exs">%s</p>' % (rich(s["mismatch_heading"]), rich(s["mismatch_sub"])),
                     '<table><tr><th style="width:44%">The customer wrote</th><th>The team sent</th></tr>']
            for r in s["mismatch"]:
                right.append("<tr><td>%s</td><td>%s</td></tr>" % (rich(r["customer"]), rich(r["team"])))
            right.append("</table>")
            b.append('<div class="cols" style="grid-template-columns:1fr 1fr;gap:.4in;margin-top:.12in"><div>%s</div><div>%s</div></div>' % ("\n".join(left), "\n".join(right)))
        else:
            b.append('<div style="margin-top:.12in">%s</div>' % "\n".join(left))
        if s["takeaway"]:
            b.append('<div class="so" style="margin-top:.2in">%s</div>' % lead(s["takeaway"]))
        self.slide(pg["page"], pg["track"], "\n".join(b), s["source_extra"])

    def path_block(self, p, first):
        sub = "%s. The number under each step is the tickets where it appears." % tickets_word(p["n"]) if first else tickets_word(p["n"])
        b = [self.exhibit(), '<p class="exh">%s <span class="exn">%s</span></p>' % (rich(p["heading"]), sub), '<div class="chev">']
        for i, st in enumerate(p["steps"]):
            b.append("<div>%d. %s</div>" % (i + 1, rich(st["label"])))
        b.append('</div>\n<div class="steps" style="grid-template-columns:repeat(%d,1fr)">' % len(p["steps"]))
        for st in p["steps"]:
            b.append("<div><b>%s</b>%s</div>" % (rich(st["count_label"]) if st["count_label"] else tickets_word(st["n"]), rich(st["text"])))
        b.append("</div>")
        if p["note"]:
            b.append('<p class="note" style="margin:-.04in 0 .16in">%s</p>' % rich(p["note"]))
        return "\n".join(b)

    def group_block(self, g, width, reasons=True):
        total = float(g["n"]) or 1.0
        raw = [max(width * x["n"] / total, 0.24) for x in g["segments"]]
        k = width / sum(raw)
        b = [self.exhibit(), '<p class="exh">%s</p>' % rich(g["heading"]), '<div class="stack" data-sort="desc" style="width:%.2fin">' % width]
        legend = []
        for i, x in enumerate(g["segments"]):
            bg, fg = SEGMENTS[i % len(SEGMENTS)]
            other = ' data-other="1"' if x["label"].strip().lower() == "other" else ""
            b.append('<div data-n="%d"%s style="width:%.3fin;background:%s;color:%s">%d</div>' % (x["n"], other, raw[i] * k, bg, fg, x["n"]))
            legend.append('<span><i style="background:%s"></i>%s %d</span>' % (bg, rich(x["label"]), x["n"]))
        b.append('</div>\n<div class="legend" style="max-width:%.2fin">%s</div>' % (width, "".join(legend)))
        if reasons and g.get("reasons"):
            b.append(self.reasons_table(g["reasons"]))
        if g["note"]:
            b.append('<p class="note" style="margin:.07in 0 .14in">%s</p>' % rich(g["note"]))
        else:
            b.append('<div style="height:.14in"></div>')
        return "\n".join(b)

    def reasons_table(self, r):
        b = ['<table class="mini" data-sort="desc" style="margin-top:.12in"><tr><th style="width:38%%">%s</th><th class="c" style="width:11%%">Tickets</th><th>%s</th></tr>'
             % (rich(r["heading"]), rich(r["words_heading"]))]
        for row in r["rows"]:
            b.append('<tr data-n="%d"><td>%s</td><td class="c">%d</td><td>%s</td></tr>' % (row["n"], rich(row["label"]), row["n"], rich(row["text"])))
        b.append("</table>")
        return "\n".join(b)

    def narrow_block(self, s):
        b = [self.exhibit(), '<p class="exh">%s</p>' % rich(s["narrow_heading"]),
             '<table class="mini"><tr><th style="width:27%">Request</th><th>What the replies say</th></tr>']
        for r in s["narrow"]:
            sub = '<br><span class="mut">%s</span>' % rich(r["sub"]) if r["sub"] else ""
            b.append("<tr><td><b>%s</b>%s</td><td>%s</td></tr>" % (rich(r["request"]), sub, rich(r["text"])))
        b.append("</table>")
        return "\n".join(b)

    def paths(self, pg):
        s = self.a["sections"]["paths"]
        b = ['<h2 class="t">%s</h2>' % rich(s["title"]), '<div style="height:.1in"></div>']
        for i, p in enumerate(s["paths"]):
            b.append(self.path_block(p, i == 0))
        if pg.get("also") == "outcomes":
            o = self.a["sections"]["outcomes"]
            g = o["groups"][0]
            if g.get("reasons"):
                b.append('<div class="cols" style="grid-template-columns:5.4in 1fr;gap:.42in"><div>%s</div><div>%s</div></div>'
                         % (self.group_block(g, 5.4, reasons=False), self.reasons_table(g["reasons"])))
            else:
                b.append(self.group_block(g, 8.0))
        if s["takeaway"]:
            b.append('<div class="so" style="margin-top:.02in">%s</div>' % lead(s["takeaway"]))
        self.slide(pg["page"], pg["track"], "\n".join(b))

    def outcomes(self, pg):
        s = self.a["sections"]["outcomes"]
        b = ['<h2 class="t">%s</h2>' % rich(s["title"])]
        so = '<div class="so" style="margin-top:.22in">%s</div>' % lead(s["takeaway"]) if s["takeaway"] else ""
        if s["groups"] and s["narrow"]:
            left = "\n".join(self.group_block(g, 6.0) for g in s["groups"])
            b.append('<div class="cols" style="grid-template-columns:6.0in 1fr;gap:.42in;margin-top:.1in"><div>%s</div><div>%s%s</div></div>'
                     % (left, self.narrow_block(s), so))
        elif len(s["groups"]) == 2:
            b.append('<div class="cols" style="grid-template-columns:1fr 1fr;gap:.42in;margin-top:.1in"><div>%s</div><div>%s</div></div>%s'
                     % (self.group_block(s["groups"][0], 5.8), self.group_block(s["groups"][1], 5.8), so))
        elif s["groups"]:
            b.append('<div class="cols" style="grid-template-columns:7.2in 1fr;gap:.42in;margin-top:.1in"><div>%s</div><div>%s</div></div>'
                     % (self.group_block(s["groups"][0], 7.2), so))
        else:
            b.append('<div style="margin-top:.1in">%s</div>%s' % (self.narrow_block(s), so))
        self.slide(pg["page"], pg["track"], "\n".join(b))

    def next(self, pg):
        s = self.a["sections"]["next"]
        course = self.a.get("business") == "course"
        b = ['<h2 class="t">%s</h2>' % rich(s["title"])]
        left = [self.exhibit(), '<p class="exh">%s</p><p class="exs">%s</p>' % (esc(s["decisions_heading"]), rich(s["decisions_sub"])),
                '<table><tr><th style="width:4%"></th><th style="width:40%">Decide once</th><th>What the tickets show today</th></tr>']
        for i, d in enumerate(s["decisions"]):
            left.append("<tr><td><b>%d</b></td><td><b>%s</b></td><td>%s</td></tr>" % (i + 1, rich(d["question"]), rich(d["shows"])))
        left.append("</table>")
        right = []
        for i, x in enumerate(s["boxes"]):
            right.append('<div class="box"%s><h4>%s</h4><p>%s</p></div>' % (' style="margin-top:.2in"' if i else "", rich(x["heading"]), rich(x["text"])))
        cal = re.sub(r"^https?://", "", CAL_LINK)
        data = "your member and payment data" if course else "the order data"
        right.append('<div class="so"%s><b>Frontline can run this queue for you.</b> Frontline turns a brand\'s tickets into the rules an AI agent follows, '
                     'connects it to %s and answers the queue. Your team only gets the escalations.'
                     '<div class="cta">Book a 20-minute call: <b><a href="%s">%s</a></b><br><a href="https://%s">%s</a></div></div>'
                     % (' style="margin-top:.26in"' if s["boxes"] else "", data, esc(CAL_LINK), esc(cal), WEBSITE, WEBSITE))
        b.append('<div class="cols" style="grid-template-columns:1.28fr 1fr;margin-top:.14in"><div>%s</div><div>%s</div></div>' % ("\n".join(left), "\n".join(right)))
        self.slide(pg["page"], pg["track"], "\n".join(b), s["source_extra"])

    def build(self):
        self.cover()
        self.summary()
        for pg in self.a["pages"]:
            getattr(self, pg["section"])(pg)
        return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>%s ticket audit</title>\n<style>%s</style></head><body>\n%s\n</body></html>\n'
                % (esc(self.a["brand"]), CSS, "\n\n".join(self.out)))


def render_html(a, fits=None):
    bad = assert_sorted(a)
    if bad:
        raise ValueError("not sorted largest first with Other last: %s. Run audit.py build again, do not edit audit.json." % ", ".join(bad))
    return Deck(a, fits).build()


def strip_fit(text):
    """The page without the zoom the fitting step added, so two renders can be compared."""
    return re.sub(r'(<div class="fit") style="zoom:[0-9.]+"', r"\1", text)


# ------------------------------------------------------------------ chrome

def find_browser():
    env = os.environ.get("CHROME_PATH") or os.environ.get("SUPPORT_VOICE_CHROME")
    if env:
        return env if os.path.exists(env) else None
    names = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "microsoft-edge", "microsoft-edge-stable",
             "brave-browser", "msedge"]
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    paths = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium",
             "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
             "/Applications/Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary",
             os.path.expanduser("~/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"), "/snap/bin/chromium"]
    for base in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), os.environ.get("LOCALAPPDATA")):
        if base:
            paths += [os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"),
                      os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
                      os.path.join(base, "Chromium", "Application", "chrome.exe"),
                      os.path.join(base, "BraveSoftware", "Brave-Browser", "Application", "brave.exe")]
    for p in paths:
        if os.path.exists(p):
            return p
    return None


def _chrome(browser, args, timeout=120):
    prof = tempfile.mkdtemp(prefix="sv-chrome-")
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
           "--hide-scrollbars", "--user-data-dir=" + prof]
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        cmd.append("--no-sandbox")
    try:
        return subprocess.run(cmd + args, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(cmd, 1, "", str(e))
    finally:
        shutil.rmtree(prof, ignore_errors=True)


def file_url(path):
    p = os.path.abspath(path).replace(os.sep, "/")
    from urllib.parse import quote
    return "file://" + ("" if p.startswith("/") else "/") + quote(p)


def measure_fits(browser, page_html):
    """Ask the browser how far each page must shrink to sit above its footer. {page: zoom}, and pages that still overflow."""
    tmp = tempfile.mkdtemp(prefix="sv-fit-")
    try:
        p = os.path.join(tmp, "measure.html")
        with open(p, "w", encoding="utf-8") as f:
            f.write(page_html.replace("</body>", "<script>%s</script></body>" % (MEASURE_JS % {"min": FIT_MIN, "max": FIT_MAX})))
        r = _chrome(browser, ["--virtual-time-budget=4000", "--dump-dom", file_url(p)])
        m = re.search(r'data-fits="([^"]+)"', r.stdout or "")
        if not m:
            return None, []
        vals = json.loads(html.unescape(m.group(1)))
        fits, over = {}, []
        for i, z in enumerate(vals):
            if z < 0:
                over.append(i + 1)
            if abs(z) != 1:
                fits[i + 1] = abs(z)
        return fits, over
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def print_pdf(browser, html_path, pdf_path):
    if os.path.exists(pdf_path):
        os.remove(pdf_path)
    r = _chrome(browser, ["--no-pdf-header-footer", "--print-to-pdf-no-header", "--virtual-time-budget=4000",
                          "--print-to-pdf=" + os.path.abspath(pdf_path), file_url(html_path)])
    return os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 1000, (r.stderr or "")[-400:]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render the ticket audit: audit.json to HTML, and to PDF when a Chromium browser is installed.")
    ap.add_argument("--dir", required=True, help="the output folder that holds audit.json")
    ap.add_argument("--pdf", default=None, help="where to write the PDF (default: <dir>/ticket-audit.pdf)")
    ap.add_argument("--html-only", action="store_true", help="write the HTML and stop")
    a = ap.parse_args(argv)
    p = os.path.join(a.dir, "audit.json")
    if not os.path.exists(p):
        c.die("not found: %s. Run audit.py build first." % p)
    data = c.load_json(p)
    try:
        page = render_html(data)
    except ValueError as e:
        c.die(str(e), 1)
    out = {"status": "html", "html": os.path.join(a.dir, HTML_NAME), "pages": data["page_count"]}
    browser = None if a.html_only else find_browser()
    over = []
    if browser:
        fits, over = measure_fits(browser, page)
        if fits is None:
            out["fit"] = "could not measure the pages; printed as laid out"
        else:
            page = render_html(data, fits)
            out["page_zoom"] = dict((str(k), v) for k, v in sorted(fits.items()))
    with open(out["html"], "w", encoding="utf-8") as f:
        f.write(page)
    if browser:
        pdf = a.pdf or os.path.join(a.dir, PDF_NAME)
        ok, err = print_pdf(browser, out["html"], pdf)
        if ok:
            out["status"] = "pdf"
            out["pdf"] = pdf
        else:
            out["pdf_error"] = err or "the browser wrote no file"
    else:
        out["note"] = ("No Chrome, Chromium, Edge or Brave found (set CHROME_PATH to point at one). The HTML is the deliverable: "
                       "open it in a browser and print to PDF, landscape, no margins, background graphics on.")
    if over:
        out["overflow_pages"] = over
        out["status"] = "overflow"
        out["fix"] = "These pages hold more text than fits even at the smallest size. Shorten the longest text on them in audit.coding.json, build and render again."
    print(json.dumps(out, indent=2))
    sys.exit(1 if over else 0)


if __name__ == "__main__":
    main()
