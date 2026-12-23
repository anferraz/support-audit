#!/usr/bin/env python3
"""Shared helpers for the support-audit scripts. Standard library only."""

import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RULES_PATH = os.path.join(HERE, "..", "references", "rules.json")

_RULES = None


def rules():
    global _RULES
    if _RULES is None:
        with open(RULES_PATH, encoding="utf-8") as f:
            _RULES = json.load(f)
    return _RULES


def die(msg, code=2):
    sys.stderr.write("error: %s\n" % msg)
    sys.exit(code)


def read_jsonl(path):
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------- text

_TAG_PARA = re.compile(r"(?i)<\s*/p\s*>")
_TAG_BREAK = re.compile(r"(?i)<\s*(br|/div|/li|/tr|/h[1-6]|/blockquote)\s*/?\s*>")
_TAG_DROP = re.compile(r"(?is)<(script|style|head)\b.*?</\1\s*>")
_TAG_QUOTE = re.compile(r"(?is)<blockquote\b.*?</blockquote\s*>")
_TAG_ANY = re.compile(r"(?s)<[^>]{0,2000}>")


def html_to_text(s):
    """Small HTML to text conversion. Quoted blocks are dropped."""
    if not s:
        return ""
    s = _TAG_DROP.sub("", s)
    s = _TAG_QUOTE.sub("", s)
    s = _TAG_PARA.sub("\n\n", s)
    s = _TAG_BREAK.sub("\n", s)
    s = _TAG_ANY.sub("", s)
    s = html.unescape(s).replace("\xa0", " ")
    return clean_text(s)


def looks_like_html(s):
    return bool(s) and bool(re.search(r"(?i)<\s*(p|br|div|span|a|b|i|strong|em|ul|li|table)\b[^>]*>", s))


_QUOTE_HEAD = re.compile(
    r"(?im)^(on .{5,200}wrote:|-{2,}\s*original message\s*-{2,}|from: .+|_{10,}|"
    r"le .{5,200}a écrit\s*:|am .{5,200}schrieb .{1,100}:|el .{5,200}escribió:|"
    r"sent from my \w+.*|get outlook for \w+.*)\s*$"
)


def strip_quoted(s):
    """Cut the quoted earlier message from an email body."""
    if not s:
        return ""
    lines = s.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out = []
    for i, line in enumerate(lines):
        if _QUOTE_HEAD.match(line.strip()):
            rest = [x for x in lines[i + 1:] if x.strip()]
            # "From:" only counts as a quote header when more header lines follow
            if line.strip().lower().startswith("from:"):
                if not any(re.match(r"(?i)^(sent|to|subject|date):", x.strip()) for x in lines[i + 1:i + 5]):
                    out.append(line)
                    continue
            if line.strip().lower().startswith(("sent from my", "get outlook")):
                continue
            del rest
            break
        if line.lstrip().startswith(">"):
            continue
        out.append(line)
    return clean_text("\n".join(out))


ZERO_WIDTH_RE = re.compile("[\u200b\u200c\u200d\u2060\ufeff\u00ad\u034f\u061c\u180e]")


def clean_text(s):
    s = ZERO_WIDTH_RE.sub("", s)
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"[ \t\f\v]+", " ", s)
    s = re.sub(r" ?\n ?", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def straight(s):
    """Curly apostrophes and quotes as straight ones, so word patterns match both. Same length."""
    return (s or "").replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')


def norm_ws(s):
    return re.sub(r"\s+", " ", s or "").strip()


WORD_RE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9]+(?:['’][A-Za-zÀ-ÖØ-öø-ÿ]+)*")
PLACEHOLDER_RE = re.compile(r"\[[A-Z][A-Z0-9_]{1,24}\]")


def words(s):
    """Word tokens. A redaction placeholder counts as one word."""
    s = PLACEHOLDER_RE.sub(" xx ", s or "")
    return WORD_RE.findall(s)


def sentences(s):
    """Split text into sentences, keeping the exact characters of each."""
    out = []
    for block in re.split(r"\n+", s or ""):
        block = block.strip()
        if not block:
            continue
        parts = re.split(r"(?<=[.!?])[\"')\]]?\s+(?=[A-Z\[\"'(])", block)
        out.extend(p.strip() for p in parts if p.strip())
    return out


EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF\U0001F900-\U0001F9FF❤⭐]"
)
EMOTICON_RE = re.compile(r"(?<![\w:])(?::-?\)|:-?D|;-?\)|:-?\(|<3)(?![\w])")


def lines_nonempty(s):
    return [x.strip() for x in (s or "").split("\n") if x.strip()]


def agent_replies(tickets):
    """Yield (ticket, index, message) for each public agent message with text."""
    for t in tickets:
        for i, m in enumerate(t.get("messages", [])):
            if m.get("role") == "agent" and m.get("public", True) and (m.get("text") or "").strip():
                if m.get("withheld"):
                    continue
                yield t, i, m


def customer_text(t):
    return "\n".join(m.get("text") or "" for m in t.get("messages", []) if m.get("role") == "customer")


def percentile(values, p):
    if not values:
        return 0
    v = sorted(values)
    k = (len(v) - 1) * p / 100.0
    lo = int(k)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


_LANG_WORDS = {
    "en": "the and you your for with have this that will was are our not can please thanks thank order we is it to of".split(),
    "es": "el la los las que para con por una usted gracias pedido hola su nos está de en y le".split(),
    "fr": "le la les des que pour avec vous votre merci commande bonjour est une nous pas de et en".split(),
    "de": "der die das und sie ihre für mit nicht ist wir bestellung danke bitte hallo eine haben zu".split(),
    "pt": "o a os as que para com uma obrigado obrigada pedido olá não você seu nos está de e em".split(),
    "it": "il la gli le che per con una grazie ordine ciao non lei suo ci è di e in".split(),
    "nl": "de het een en van voor met niet is we bestelling bedankt hallo uw je dat op te".split(),
}


def detect_language(s):
    toks = [w.lower() for w in WORD_RE.findall(s or "")]
    if len(toks) < 4:
        return "en"
    best, score = "en", 0
    for lang, ws in _LANG_WORDS.items():
        ws = set(ws)
        n = sum(1 for t in toks if t in ws)
        if n > score or (n == score and lang == "en"):
            best, score = lang, n
    return best if score else "en"
