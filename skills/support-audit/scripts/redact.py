#!/usr/bin/env python3
"""Mask personal data in normalized tickets before anything else reads them.

Input: the JSONL that ingest.py writes (one ticket per line).
Output: tickets.redacted.jsonl, redaction-report.md, redaction-report.json and a
.local/ folder (id map and the list of words masked as unsure) that is for the
person running the script, not for the assistant.

Fail closed: a word the script is unsure about is masked, and a message that
still shows a pattern after masking is withheld whole.

Usage:
  python3 redact.py tickets.raw.jsonl --out support-audit-out [--keep "Brand,Product"]
                    [--keep-domain brand.example] [--mask-agents]

Standard library only. No network.
"""

import argparse
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sv_common as c  # noqa: E402

# Words that are safe at the start of a sentence or capitalised mid-sentence.
SAFE_WORDS = set("""
a about above across actually after afterwards again all almost already also although always am an and another any anyone
anything anyway apologies apologise apologize are as at absolutely
back based because been before being below best between both but by bye
can cannot can't certainly cheers could couldn't currently
dear did didn't do does doesn't done don't due during
each either else enjoy even every everything everyone
feel few fine first following for from fully further
give glad go good goodbye got great greetings
had happy has hasn't have haven't having he hello help hence her here here's hey hi hiya hope hopefully how however
i i'd i'll i'm i've if in indeed instead into is isn't it it's its
just
kind kindly
last lastly later least let let's like likewise looking lovely
many may maybe me meanwhile might more most much must my
need never new next no nope nor not note nothing now
of off often oh ok okay on once one only or other otherwise our ours out over
perfect perhaps please
quick quite
rather re really regarding regards
same secondly see she should shouldn't since sincerely so some someone something sometimes soon sorry still such sure
take talk thank thanks thankyou that that's the their them then there there's therefore these they they're this those though
through thus to today together tomorrow tonight too
under understood unfortunately unless until up upon us
very
warm warmly was wasn't we we'd we'll we're we've welcome well were what whatever when whenever where whereas whether which
while who whoever whose why will with within without wonderful won't would wouldn't
yeah yep yes yesterday yet you you'd you'll you're you've your yours
monday tuesday wednesday thursday friday saturday sunday
january february march april june july august september october november december
mon tue tues wed thu thur thurs fri sat sun jan feb mar apr jun jul aug sep sept oct nov dec
morning afternoon evening night
order orders refund refunds return returns shipping delivery tracking package parcel item items product products account
subscription payment invoice receipt support team customer customers service policy exchange replacement store shop
website email emails phone address number code discount coupon gift card cards bank courier warehouse label labels
course courses lesson lessons module modules membership member members access login password link
ps p.s fyi asap faq
able accept add added also answer anytime apply arrived ask asked attached available await
bear before begin believe bought bring brought browse buy
call called came cancel cancelled caught change changed check checked choose click come confirm confirmed contact
continue correct create created
deliver delivered delivery details different does double download
easy edit either enter every exactly expect
feel fill find fixed follow forgot forward found free fresh
gave get getting given giving going gone
happened hang having hear heard hit hold hopefully
important include included instructions
keep kept know
learn leave left less let letting log login long look looks lost lots
made make making mark mean message messages might mine missing moved
needed nice noted nothing notice
open opened option options ordered original ours
paid pause paused pay pick place placed pop postcode prefer press problem process processed provide put
question questions
reach read ready received recently refunded remember reminder remove reply replied request requested resend resent reset
right
said save saw say second seems seen select send sending sent set several ship shipped short show shows sign simply sit
small something sort sorted sounds speak standard start started stay step still stop straight subject submit suggest
tell thing things think thought three till time tip told totally tracked tried try trying turn two typically
ugh unfortunately update updated use used using usually
view visit
wait waiting want wanted watch way went whichever whoops wish wondering work worked working worry would write wrong
zero zip
reference references confirmation invoice invoices number receipt booking case
caught good great lovely nice perfect brilliant amazing awesome sounds totally sure thing
gift wrap note notes box bottle size sizes colour color colours colors stock sale price prices total amount
tracking number numbers page site form
first second third fourth fifth
""".split())

# Brand and carrier names that are not personal data.
SAFE_PROPER = set("""
shopify paypal stripe klarna afterpay visa mastercard amex discover apple google amazon ups usps fedex dhl royal mail
evri dpd hermes ontrac purolator canada post australia gmail outlook yahoo instagram facebook tiktok youtube whatsapp
zoom kajabi teachable thinkific whop gumroad patreon discord slack english spanish french german
""".split())

NAME_COMMON = set("will may grace hope joy faith mark rose bill art sunny summer april june august dawn chase rob pat "
                  "frank grant miles penny ray rich sky skye ivy holly iris olive amber crystal jade pearl ruby".split())

GREET_RE = re.compile(
    r"(?im)^[ \t>]*(hi+|hello|hey+|hiya|dear|greetings|good (?:morning|afternoon|evening|day)|thanks|thank you)"
    r"[ \t,]+((?-i:(?:[A-ZÀ-Ö][\w'’-]+)(?:[ \t]+[A-ZÀ-Ö][\w'’-]+){0,2}))[ \t]*(?=[,!.:\-–\u2014]|$)")
CLOSING_RE = re.compile(
    r"(?i)^(best|best regards|best wishes|kind regards|kindest regards|warm regards|regards|thanks|thank you|thanks again|"
    r"many thanks|thanks so much|thank you so much|cheers|sincerely|yours sincerely|yours truly|yours|warmly|take care|"
    r"talk soon|all the best|with thanks|respectfully|love|xx|xoxo|cordially|saludos|gracias|merci|cordialement|danke|"
    r"mit freundlichen grüßen|obrigado|obrigada|grazie)[\s,.!\-–\u2014]*$")
MYNAME_RE = re.compile(
    r"(?i)\b(?:my name is|my name's|name is|this is|i am called|it's|it is|name:|full name:|ordered under(?: the name)?|"
    r"under the name(?: of)?|on behalf of|for my (?:wife|husband|son|daughter|mum|mom|dad|mother|father|partner|friend),?)"
    r"[ \t]+((?-i:[A-ZÀ-Ö][\w'’-]+(?:[ \t]+[A-ZÀ-Ö][\w'’-]+){0,2}))")
CAP_TOKEN = r"[A-ZÀ-Ö][a-zà-öø-ÿ]+(?:['’-][A-Za-zÀ-ÖØ-öø-ÿ]+)*"
# "LeMon", "McAllister": a capital inside a capitalised word. Never an ordinary word, so it is a name or a brand.
CAMEL_RE = re.compile(r"(?<![\w\[@/\x00])([A-ZÀ-Ö][a-zà-öø-ÿ]+(?:[A-ZÀ-Ö][a-zà-öø-ÿ]+)+)(?![\w\]@])")
# "youAshley": a capitalised word typed straight onto the end of a lower-case one.
GLUED_RE = re.compile(r"(?<![\w\[@/\x00])([a-zà-öø-ÿ]{2,})([A-ZÀ-Ö][a-zà-öø-ÿ]{2,})(?![\w\]@])")
# Words that follow a greeting and are not a name: "Hi there,", "Hello again,".
GREET_NOT_NAME = set("there again all everyone everybody team both guys folks friend friends sir madam and".split())
PAIR_RE = re.compile(r"(?<![\w\[@/])(" + CAP_TOKEN + r")[ \t]+(" + CAP_TOKEN + r")(?![\w\]@])")
# A NAME IN CAPITALS: four or more capital letters that are not an ordinary word or a usual abbreviation.
ALLCAPS_RE = re.compile(r"(?<![\w\[@/\x00])([A-ZÀ-Ö]{4,})(?![\w\]@\x00])")
ACRONYMS = set("asap fyi faq faqs pdf html https http json wifi usps usda gdpr vat hmrc nasa imho iirc tbh btw rsvp atm "
               "sms mms gmt utc est pst cst cet bst usa uae ceo cfo cto coo diy led lcd usb hdmi sku upc isbn "
               "vip dm dms url urls aka etc n/a tba tbd tbc eta etd wtf omg lol plz pls thx".split())
CAP_RE = re.compile(r"(?<![\w\[@/])(" + CAP_TOKEN + r")(?![\w\]@])")
AUTO_TOKEN = r"(?:\d{1,3}-)?[A-Z][A-Za-z]*(?:['’-][A-Za-z]+)*"
AUTO_TERM_RE = re.compile(r"(?<![\w\[@/.])" + AUTO_TOKEN + r"(?:[ ](?:&[ ])?" + AUTO_TOKEN + r")+(?![\w\]@])")
AUTO_LEAD = set("the your our my a an this that these those thanks thank hi hello hey dear please and or for with in on at to "
                "from if when once as so but by of our i we you it is are was".split())
AUTO_PRODUCT_NOUNS = set("kit pack bundle set box course courses program programme programs academy accelerator masterclass bootcamp "
                         "blueprint challenge membership club plan plans package tier serum cream balm oil cleanser moisturiser "
                         "moisturizer lotion mask toner scrub spray shampoo conditioner watch band strap charger app system method "
                         "formula edition collection series workshop coaching mastermind community lab studio toolkit template "
                         "templates guide playbook launch starter basics foundations essentials pro plus premium vip".split())
AUTO_TITLES = set("mr mrs ms miss mx dr doctor sir madam coach mentor professor prof captain founder ceo".split())

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+\s?@\s?[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")
EMAIL_SPELLED_RE = re.compile(r"(?i)\b[\w.+\-]+\s*(?:\(at\)|\[at\]|\sat\s)\s*[\w\-]+\s*(?:\(dot\)|\[dot\]|\sdot\s)\s*[a-z]{2,}\b")
# "support@brandname" with the ending cut off is still an address
EMAIL_LOOSE_RE = re.compile(r"(?<![\w.@/\[])[A-Za-z0-9][A-Za-z0-9._%+\-]*@[A-Za-z0-9][A-Za-z0-9.\-]{2,}(?![\w@\]])")
URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>\"')\]]+")
BARE_DOMAIN_RE = re.compile(r"(?i)(?<![\w@.])(?:[a-z0-9\-]+\.)+(?:com|net|org|io|co|shop|store|app|co\.uk|de|fr|es|it|nl|pt|ca|com\.au|us|info|biz|me)(?:/[^\s<>\"')\]]*)?(?![\w])")
IP_RE = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){2,7}(?:[ ]?[A-Z0-9]{1,4})?\b")
CARD_RE = re.compile(r"(?<![\w])(?:\d[ \-]?){12,18}\d(?![\w])")
CARD_LAST4_RE = re.compile(
    r"(?i)((?:ending|ends)(?: in| with)?|last (?:4|four)(?: digits)?(?: of [\w ]{1,20})?(?: are| is|:)?|card(?: number)?(?: ending)?|"
    r"[*x•]{2,}[ \-]?(?:[*x•]{2,}[ \-]?)*)[ \t:#]*(\d{4})(?!\d)")
SSN_RE = re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")
DOB_RE = re.compile(r"(?i)\b(born(?: on)?|d\.?o\.?b\.?|date of birth|birthday)(?: is| was)?[ \t:]*"
                    r"(\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}|\d{1,2}(?:st|nd|rd|th)? [A-Za-z]{3,9},? \d{4}|[A-Za-z]{3,9} \d{1,2}(?:st|nd|rd|th)?,? \d{4})")
TRACK_CTX_RE = re.compile(r"(?i)\b(tracking(?: (?:number|no\.?|code|id|#))?|track(?:ing)? ?#|waybill|awb|consignment(?: number)?)"
                          r"((?:[ \t]+(?:is|was|of|:))?[ \t:#]*)([A-Z0-9][A-Z0-9\-]{7,34})\b")
TRACK_UPS_RE = re.compile(r"\b1Z[0-9A-Z]{16}\b")
ORDER_CTX_RE = re.compile(
    r"(?i)\b(order|orders|ord|invoice|inv|receipt|confirmation|reference|ref|booking|ticket|case|return|rma|po|"
    r"transaction|subscription|membership|account|customer|member|policy)"
    r"((?:[ \t]+(?:number|numbers|no\.?|num|id|code|#))?(?:[ \t]+(?:is|was|of|:))?[ \t:#]*)"
    r"(#?[A-Z]{0,6}[\-_]?\d[A-Z0-9\-_]{2,24})\b")
HASH_NUM_RE = re.compile(r"#[ ]?[A-Za-z]{0,6}[\-_]?\d[\w\-]{2,24}")
PHONE_RE = re.compile(r"(?<![\w.,/\-])(\+?\(?\d[\d\s().\-]{5,18}\d)(?![\w]|[.,]\d)")
STREET_WORDS = (r"street|st|avenue|ave|road|rd|lane|ln|drive|dr|boulevard|blvd|court|ct|place|pl|way|terrace|ter|close|"
                r"crescent|cres|square|sq|highway|hwy|parkway|pkwy|circle|cir|trail|trl|row|walk|gardens|grove|mews|"
                r"rua|avenida|calle|rue|strasse|straße|via|quay|wharf|hill|park")
STREET_RE = re.compile(
    r"(?i)\b\d{1,6}[a-z]?(?:[ \t]*[-/][ \t]*\d{1,5})?,?[ \t]+(?:[A-Za-zÀ-ÿ0-9.'’\-]+[ \t]+){0,4}(?:" + STREET_WORDS + r")\b\.?"
    r"(?:,?[ \t]*(?:apt|apartment|unit|suite|ste|flat|floor|fl|#)[ \t.#]*[\w\-]+)?")
STREET_REV_RE = re.compile(r"(?i)\b(?:rua|avenida|calle|rue|via|strasse|straße)[ \t]+(?:[A-Za-zÀ-ÿ.'’\-]+[ \t]+){0,4}\d{1,5}\b")
# Dutch, German and Nordic street names are one word with the street word at the end: "beatrixlaan 4", "Hauptstraße 12b"
STREET_SUFFIX_RE = re.compile(r"(?i)\b[A-Za-zÀ-ÿ'’\-]{2,40}(?:laan|straat|weg|plein|gracht|kade|singel|dijk|steeg|hof|park|"
                              r"straße|strasse|gasse|allee|platz|ring|damm|ufer|gatan|gade|vej|veien|gata|vägen)[ \t]+\d{1,5}[a-z]?\b")
UNIT_RE = re.compile(r"(?i)\b(?:apt|apartment|unit|suite|flat)[ \t.#]*\d+[a-z]?\b")
POBOX_RE = re.compile(r"(?i)\bp\.?[ \t]?o\.?[ \t]?box[ \t]+\d+\b")
CA_POST_RE = re.compile(r"\b[ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z][ \t]?\d[ABCEGHJ-NPRSTV-Z]\d\b")
PASSWORD_RE = re.compile(r"(?i)\b((?:temporary |temp |new |your )?(?:password|passcode|pwd|pin code|login code))(\**[ \t]*[:=][ \t]*\**[ \t]*)([^\s*]{3,64})")
HANDLE_RE = re.compile(r"(?<![\w.@/\[])@[A-Za-z0-9_](?:[A-Za-z0-9_.]{1,28}[A-Za-z0-9_])?(?![\w@])")
UNDERSCORE_ID_RE = re.compile(r"(?<![\w\[])[A-Za-z]{2,10}\\?_(?=[a-z0-9]*[A-Z0-9])[A-Za-z0-9]{8,40}(?![\w\]])")
# "payment ID K3WB4NUOVCAMN8", "case number AB12CD": the word before says it is an identifier.
ID_CTX_RE = re.compile(r"(?i)\b((?:payment|transaction|charge|invoice|receipt|case|ticket|reference|confirmation|membership|member|customer|"
                       r"account|subscription|booking|purchase)[ \t]*(?:id|no\.?|number|ref(?:erence)?|code|#))([ \t]*(?:is|was|:|#|=)?[ \t]*)"
                       r"((?-i:[A-Za-z0-9][A-Za-z0-9\-_]{4,40}))(?![\w\]])")
# A long run of capitals and digits, with digits in more than one place, is a generated identifier.
UPPER_ID_RE = re.compile(r"(?<![\w\[\x00])(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])[A-Z0-9]{10,40}(?![\w\]\x00])")
USERNAME_RE = re.compile(r"(?<![\w\[@/.\-])[a-z]{3,}\d{1,4}[a-z]{0,3}(?![\w\]@])")
UK_POST_RE = re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]?[ \t]?\d[A-Z]{2}\b")
US_CITY_ZIP_RE = re.compile(r"(?:[A-Z][A-Za-z.'’\-]+[ \t]+){0,2}[A-Z][A-Za-z.'’\-]+,[ \t]*[A-Z]{2}[ \t]+\d{5}(?:-\d{4})?\b")
ZIP_CTX_RE = re.compile(r"(?i)\b(zip(?: ?code)?|post ?code|postal code)([ \t]+(?:is|:))?[ \t:]*((?-i:[A-Z0-9][A-Z0-9 \-]{1,8}[A-Z0-9]))\b")
DIGITS5_RE = re.compile(r"(?<![\w.,])\d[\d \-]{3,}\d(?![\w]|[.,]\d)")
MIXED_REF_RE = re.compile(r"(?<![\w\[])(?=[A-Za-z0-9\-_]*[A-Za-z])(?=(?:[A-Za-z\-_]*\d){4})[A-Za-z0-9][A-Za-z0-9\-_]{4,34}(?![\w\]])")
DIGITS4_RE = re.compile(r"(?<![\w.,:/\-])\d{4}(?![\w]|[.,:/\-]\d)")

# Things that look like identifiers but are not: shielded before masking.
SHIELD_RES = [
    re.compile(r"(?i)(?:[$€£¥]|(?:usd|eur|gbp|cad|aud)\s?)\d[\d,]*(?:\.\d{1,2})?"),
    re.compile(r"(?i)\b\d[\d,]*(?:\.\d{1,2})?\s?(?:usd|eur|gbp|cad|aud|dollars?|euros?|pounds?|cents|%|percent)(?![\w])"),
    re.compile(r"\b(?:19|20)\d\d-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?)?\b"),
    re.compile(r"\b\d{1,2}[/.]\d{1,2}[/.](?:\d{4}|\d{2})\b"),
    re.compile(r"\b(?:19|20)\d\d\s?[-–/]\s?(?:19|20)?\d\d\b"),
    re.compile(r"(?i)\b\d{1,2}(?::\d{2})?\s?(?:am|pm)\b|\b\d{1,2}:\d{2}(?::\d{2})?\b"),
    re.compile(r"(?i)\b\d{1,4}(?:\s?(?:-|–|to)\s?\d{1,4})?\s?(?:business |working |calendar )?"
               r"(?:days?|hours?|hrs?|minutes?|mins?|weeks?|months?|years?|ml|g|kg|oz|lbs?|cm|mm|inch(?:es)?|items?|pieces?|"
               r"pack|pcs|x|times|lessons?|modules?|seats?|points|stars?)\b"),
    re.compile(r"(?i)\b(?:spf|size|qty|quantity|step|lesson|module|week|day|chapter|version|v|page|level|x)[ \t]?\d{1,3}\b"),
]
YEAR_RE = re.compile(r"^(?:19[5-9]\d|20[0-4]\d)$")

TYPES = ["EMAIL", "URL", "PASSWORD", "HANDLE", "PHONE", "CARD", "CARD_LAST4", "ORDER_NO", "TRACKING_NO", "ADDRESS", "POSTCODE", "NAME",
         "AGENT", "DOB", "IP", "IBAN", "ID_NUMBER", "NUMBER", "REF", "UNSURE"]
LABELS = {
    "EMAIL": "Email addresses", "URL": "Links and web addresses", "PASSWORD": "Passwords and login codes",
    "HANDLE": "Social media handles (@name)", "PHONE": "Phone numbers",
    "CARD": "Card-length digit runs", "CARD_LAST4": "Card last-four fragments", "ORDER_NO": "Order and reference numbers",
    "TRACKING_NO": "Tracking numbers", "ADDRESS": "Street addresses", "POSTCODE": "Postcodes",
    "NAME": "Names (from name fields, greetings, signatures)", "AGENT": "Agent names (surnames, or all with --mask-agents)",
    "DOB": "Dates of birth", "IP": "IP addresses", "IBAN": "Bank account numbers (IBAN)",
    "ID_NUMBER": "National ID style numbers", "NUMBER": "Other digit runs masked to be safe",
    "REF": "Other letter-and-digit codes masked to be safe", "UNSURE": "Capitalised words masked as unsure",
}


# "Don't" and "Will've" are not a Don or a Will: a name is never followed by a contraction ending.
NOT_CONTRACTION = r"(?!['\u2019](?:t|ll|ve|d|re|m)\b)"


def luhn(digits):
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


def name_tokens(s):
    """Split a name or an email local part into tokens worth masking."""
    out = []
    for tok in re.split(r"[^A-Za-zÀ-ÖØ-öø-ÿ'’]+", s or ""):
        tok = tok.strip("'’")
        if len(tok) >= 2 and not tok.isdigit():
            out.append(tok.lower())
    return out


GENERIC_LOCALS = set("info support help hello contact sales admin office mail team orders service customer care billing "
                     "noreply no reply hi shop store enquiries inquiries accounts me the my".split())


class Context(object):
    def __init__(self, tickets, keep=(), keep_domains=(), mask_agents=False, auto_keep=False, veto=()):
        self.mask_agents = mask_agents
        self.keep_domains = set(d.lower().lstrip("@") for d in keep_domains if d)
        self.keep_phrases = sorted((k.strip() for k in keep if k.strip()), key=len, reverse=True)
        self.keep_words = set()
        for k in self.keep_phrases:
            self.keep_words.update(w.lower() for w in re.findall(r"[A-Za-zÀ-ÿ'’]+", k))
            self.keep_words.update(w.lower() for w in re.findall(r"[A-Za-zÀ-ÿ'’]+(?:-[A-Za-zÀ-ÿ'’]+)+", k) for w in [w.replace("-", "")])
        self.customer = set()
        self.agent_first = set()
        self.agent_other = set()
        self.lower_seen = set()
        self.lower_count = collections.Counter()
        self.unsure = collections.Counter()
        self._collect(tickets)
        self.auto_kept = []
        if auto_keep:
            vetoed = set(v.strip().lower() for v in veto if v.strip())
            self.auto_kept = [(t, n) for t, n in self._auto_terms(tickets) if t.lower() not in vetoed]
            # kept as whole phrases only: their words stay masked anywhere else
            self.keep_phrases = sorted(self.keep_phrases + [t for t, _ in self.auto_kept], key=len, reverse=True)

    def _ordinary(self, tok):
        low = re.sub(r"['’]s$", "", tok.lower())
        if re.match(r"^\d+-", low):
            return True
        return low in SAFE_WORDS or low in SAFE_PROPER or low in self.lower_seen or low in self.keep_words

    def _auto_terms(self, tickets):
        """Capitalised multi-word terms that agents write in 2 or more tickets: product and plan names.

        A term is left out when any word in it is a known customer or agent name, a common first name or a title
        ("Coach", "Dr"), when it holds two unknown words in a row (the shape of "First Last"), or when it holds
        no ordinary word at all. Only terms with at least one word that would otherwise be masked are listed.
        """
        seen = collections.defaultdict(set)
        for n, t in enumerate(tickets):
            for m in t.get("messages", []):
                if m.get("role") != "agent":
                    continue
                for line in (m.get("text") or "").split("\n"):
                    for run in AUTO_TERM_RE.finditer(line):
                        toks = run.group(0).split()
                        while toks and toks[0].lower() in AUTO_LEAD:
                            toks = toks[1:]
                        if len(toks) >= 2:
                            seen[" ".join(toks)].add(n)
        names = self.customer | self.agent_first | self.agent_other
        out = []
        for term, ids in seen.items():
            if len(ids) < 2:
                continue
            toks = term.split()
            lows = [re.sub(r"['’]s$", "", x.lower()) for x in toks]
            if any(x in names or x in NAME_COMMON or x in AUTO_TITLES for x in lows):
                continue
            plain = [self._ordinary(x) for x in toks]
            if all(plain):
                continue
            # "Glow Serum Kit" ends in a product word. Otherwise an ordinary word must sit between unknown ones,
            # so two unknown capitalised words in a row ("Marcus Bell") are never kept.
            if lows[-1] not in AUTO_PRODUCT_NOUNS and (not any(plain) or any(not a and not b for a, b in zip(plain, plain[1:]))):
                continue
            if len(toks) == 2 and not any(plain) and lows[-1] not in AUTO_PRODUCT_NOUNS:
                continue
            out.append((term, len(ids)))
        # the longest form wins: "Profit Engine Blueprint" over "Profit Engine"
        out.sort(key=lambda x: (-len(x[0]), x[0]))
        kept = []
        for term, n in out:
            if not any(re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", k) for k, _ in kept):
                kept.append((term, n))
        return sorted(kept, key=lambda x: (-x[1], x[0]))

    def _collect(self, tickets):
        # a tag or field value that repeats across tickets is a category, not a person
        cats = collections.Counter()
        for t in tickets:
            for v in list(t.get("tags") or []) + list((t.get("fields") or {}).values()):
                cats[str(v).strip().lower()] += 1
        self.category_words = set()
        for v, n in cats.items():
            if n >= 3:
                self.category_words.update(w for w in re.findall(r"[a-zà-ÿ'’]+", v))
        for t in tickets:
            cust = t.get("customer") or {}
            self._add_customer(cust.get("name"))
            self._add_customer_email(cust.get("email"))
            ag = t.get("agent") or {}
            self._add_agent(ag.get("name"))
            for m in t.get("messages", []):
                text = m.get("text") or ""
                # words inside an email address, a link or a handle are not evidence that a word is ordinary
                prose = HANDLE_RE.sub(" ", BARE_DOMAIN_RE.sub(" ", EMAIL_LOOSE_RE.sub(" ", EMAIL_RE.sub(" ", URL_RE.sub(" ", text)))))
                for w in set(re.findall(r"(?<![\w'’.@/_\-])[a-zà-öø-ÿ][a-zà-öø-ÿ'’]+(?![\w@])", prose)):
                    self.lower_seen.add(w)
                    self.lower_count[w] += 1
                if m.get("role") == "agent":
                    self._add_agent(m.get("author_name"))
                else:
                    self._add_customer(m.get("author_name"))
                    self._add_customer_email(m.get("author_email"))
        # second pass: names that only show up inside the text
        for t in tickets:
            for m in t.get("messages", []):
                text = m.get("text") or ""
                is_agent = m.get("role") == "agent"
                for g in GREET_RE.finditer(text):
                    toks = name_tokens(g.group(2))
                    if is_agent:
                        # after an agent's greeting, a word that is also a first name ("Mark", "Will") is the name
                        self.customer.update(x for x in toks if not self._plain(x) or (x in NAME_COMMON and x not in GREET_NOT_NAME))
                    else:
                        # a customer greeting names the agent: keep only names already known as agents
                        pass
                for g in MYNAME_RE.finditer(text):
                    toks = [x for x in name_tokens(g.group(1)) if not self._plain(x)]
                    if is_agent:
                        if toks:
                            self.agent_first.add(toks[0])
                            self.agent_other.update(toks[1:])
                    else:
                        self.customer.update(toks)
                for line in self._signature_lines(text):
                    toks = [x for x in name_tokens(line) if not self._plain(x)]
                    if is_agent:
                        if toks and len(toks) <= 3 and re.match(r"^[A-ZÀ-Ö]", line.strip()):
                            first = toks[0]
                            if first not in self.keep_words:
                                self.agent_first.add(first)
                    else:
                        self.customer.update(toks)
        # "Jayson Whitlock sent the link" and later "the link jayson sent": a capitalised word in front of an unknown
        # capitalised word is a first name, even when someone also typed it in lower case once or twice.
        for t in tickets:
            for m in t.get("messages", []):
                for pm in PAIR_RE.finditer(m.get("text") or ""):
                    a, b = pm.group(1).lower(), pm.group(2).lower()
                    if self._plain(a) or self._plain(b) or a in NAME_COMMON or a in self.agent_first:
                        continue
                    if a in self.lower_seen and self.lower_count[a] <= 2 and b not in self.lower_seen and len(a) >= 4:
                        self.customer.add(a)
        self.category_words -= (self.customer | self.agent_other)
        self.lower_seen |= self.category_words
        self.agent_other -= self.agent_first
        self.customer -= self.keep_words
        self.agent_other -= self.keep_words

    def _plain(self, tok):
        """True for a token that is an ordinary word, not a name."""
        return tok in SAFE_WORDS or tok in SAFE_PROPER or tok in self.keep_words

    def _add_customer(self, name):
        for tok in name_tokens(name):
            if tok not in GENERIC_LOCALS and tok not in self.keep_words:
                self.customer.add(tok)

    def _add_customer_email(self, email):
        if not email or "@" not in email:
            return
        local = email.split("@", 1)[0]
        for tok in name_tokens(re.sub(r"\d+", " ", local)):
            if len(tok) >= 3 and tok not in GENERIC_LOCALS and tok not in self.keep_words:
                self.customer.add(tok)

    def _add_agent(self, name):
        toks = [x for x in name_tokens(name) if x not in GENERIC_LOCALS]
        if not toks:
            return
        if toks[0] not in self.keep_words:
            self.agent_first.add(toks[0])
        self.agent_other.update(x for x in toks[1:] if x not in self.keep_words)

    @staticmethod
    def _signature_lines(text):
        lines = [x.strip() for x in text.split("\n")]
        while lines and not lines[-1]:
            lines.pop()
        tail = lines[-6:]
        for i, line in enumerate(tail):
            if CLOSING_RE.match(line):
                return [x for x in tail[i + 1:] if x and len(x) <= 60]
            m = re.match(r"(?i)^(best|regards|thanks|thank you|cheers|kind regards|best regards|sincerely|warmly|many thanks)"
                         r"[,!.\-–\u2014 ]+((?-i:[A-ZÀ-Ö][\w'’-]+(?: [A-ZÀ-Ö][\w'’-]+)?))\s*$", line)
            if m:
                return [m.group(2)] + [x for x in tail[i + 1:] if x and len(x) <= 60]
        # a short last line that is only one or two capitalised words reads as a signature
        if lines and re.match(r"^[-–\u2014 ]*" + CAP_TOKEN + r"(?: " + CAP_TOKEN + r")?\.?$", lines[-1]) and len(lines) > 1:
            return [lines[-1]]
        return []


class Redactor(object):
    def __init__(self, ctx):
        self.ctx = ctx
        self.counts = collections.Counter()
        self.counts_by_role = {"customer": collections.Counter(), "agent": collections.Counter(), "field": collections.Counter()}
        self.withheld = 0
        self._role = "field"
        names = sorted(ctx.customer | ctx.agent_other, key=len, reverse=True)
        # two alternations, so a large export does not mean one regex per name
        plain, common = [], []
        for n in names:
            if n in NAME_COMMON or n in SAFE_WORDS or (n in ctx.lower_seen and len(n) <= 4):
                # ordinary word that is also a name: mask the capitalised form only
                common.append(re.escape(n[0].upper() + n[1:]))
                common.append(re.escape(n.upper()))
            else:
                plain.append(re.escape(n))
        self._name_res = []
        glued = [re.escape(n[0].upper() + n[1:]) for n in names if len(n) >= 3]
        self._glued_re = re.compile(r"(?<=[a-zà-öø-ÿ])(?:" + "|".join(glued) + r")(?![a-zà-öø-ÿ\]@])") if glued else None
        if plain:
            self._name_res.append(("plain", re.compile(r"(?i)(?<![\w\[@])(?:" + "|".join(plain) + r")" + NOT_CONTRACTION + r"(?:['\u2019]s)?(?![\w\]@])")))
        if common:
            self._name_res.append(("common", re.compile(r"(?<![\w\[@])(?:" + "|".join(common) + r")" + NOT_CONTRACTION + r"(?:['\u2019]s)?(?![\w\]@])")))

    def _hit(self, kind, n=1):
        self.counts[kind] += n
        self.counts_by_role[self._role][kind] += n

    def _sub(self, regex, kind, text, group=0, check=None):
        def rep(m):
            val = m.group(group)
            if check and not check(m):
                return m.group(0)
            self._hit(kind)
            token = "[%s]" % kind
            if group == 0:
                return token
            s, e = m.span(group)
            return m.group(0)[:s - m.start()] + token + m.group(0)[e - m.start():]
        return regex.sub(rep, text)

    # -- main entry
    def redact(self, text, role="field", signature_role=None):
        if not text:
            return ""
        self._role = role
        ctx = self.ctx
        shields = []

        def shield(m):
            shields.append(m.group(0))
            return "\x00%d\x00" % (len(shields) - 1)



        def url_rep(m):
            host = re.sub(r"(?i)^(https?://|www\.)", "", m.group(0)).split("/")[0].split("?")[0].lower()
            host = host[4:] if host.startswith("www.") else host
            if host in ctx.keep_domains and not re.search(r"[?=&]|\d{4,}", m.group(0)):
                return shield(m)
            self._hit("URL")
            return "[URL]"
        text = URL_RE.sub(url_rep, text)
        text = self._sub(EMAIL_RE, "EMAIL", text)
        text = self._sub(EMAIL_SPELLED_RE, "EMAIL", text)
        text = self._sub(EMAIL_LOOSE_RE, "EMAIL", text)
        # kept terms are shielded only now: a brand name inside an email address or a link must not protect it
        for phrase in ctx.keep_phrases:
            # "E-Com" also keeps "Ecom" and "E Com"
            text = re.sub(r"(?i)(?<![\w])" + re.escape(phrase).replace("\\-", "[-\\s]?") + r"(?![\w])", shield, text)
        text = BARE_DOMAIN_RE.sub(url_rep, text)
        text = self._sub(PASSWORD_RE, "PASSWORD", text, group=3, check=lambda m: not m.group(3).startswith("["))
        text = self._sub(HANDLE_RE, "HANDLE", text)
        text = self._sub(UNDERSCORE_ID_RE, "REF", text)

        text = self._sub(DOB_RE, "DOB", text, group=2)
        text = self._sub(SSN_RE, "ID_NUMBER", text)
        text = self._sub(IBAN_RE, "IBAN", text, check=lambda m: sum(ch.isdigit() for ch in m.group(0)) >= 8)
        text = self._sub(CARD_RE, "CARD", text)
        text = self._sub(CARD_LAST4_RE, "CARD_LAST4", text, group=2)
        text = self._sub(IP_RE, "IP", text)
        text = self._sub(TRACK_UPS_RE, "TRACKING_NO", text)
        text = self._sub(TRACK_CTX_RE, "TRACKING_NO", text, group=3,
                         check=lambda m: sum(ch.isdigit() for ch in m.group(3)) >= 4)
        text = self._sub(STREET_RE, "ADDRESS", text, check=self._street_ok)
        text = self._sub(STREET_REV_RE, "ADDRESS", text)
        text = self._sub(STREET_SUFFIX_RE, "ADDRESS", text)
        text = self._sub(POBOX_RE, "ADDRESS", text)
        text = self._sub(UNIT_RE, "ADDRESS", text)
        text = self._sub(US_CITY_ZIP_RE, "ADDRESS", text)
        text = self._sub(ZIP_CTX_RE, "POSTCODE", text, group=3, check=lambda m: any(ch.isdigit() for ch in m.group(3)))
        text = self._sub(UK_POST_RE, "POSTCODE", text)
        text = self._sub(CA_POST_RE, "POSTCODE", text)

        for rx in SHIELD_RES[:6]:
            text = rx.sub(shield, text)
        text = self._sub(ORDER_CTX_RE, "ORDER_NO", text, group=3, check=self._order_ok)
        text = self._sub(HASH_NUM_RE, "ORDER_NO", text)
        text = self._sub(ID_CTX_RE, "REF", text, group=3,
                         check=lambda m: any(ch.isdigit() for ch in m.group(3)) or (m.group(3).isupper() and len(m.group(3)) >= 6))
        # "THANKYOU10" is a discount code: an identifier has digits in more than one place
        text = self._sub(UPPER_ID_RE, "REF", text, check=lambda m: len(re.findall(r"\d+", m.group(0))) >= 2)
        text = self._sub(PHONE_RE, "PHONE", text, group=1, check=self._phone_ok)
        for rx in SHIELD_RES[6:]:
            text = rx.sub(shield, text)

        text = self._names(text, role, signature_role or role)
        text = self._sub(DIGITS5_RE, "NUMBER", text, check=lambda m: sum(ch.isdigit() for ch in m.group(0)) >= 5)
        text = self._sub(MIXED_REF_RE, "REF", text)
        text = self._sub(USERNAME_RE, "REF", text)
        text = self._sub(DIGITS4_RE, "NUMBER", text, check=lambda m: not YEAR_RE.match(m.group(0)))
        text = self._unsure(text)

        for _ in range(3):
            text = re.sub(r"\x00(\d+)\x00", lambda m: shields[int(m.group(1))], text)
        text = re.sub(r"\[(NAME|AGENT|UNSURE|ADDRESS)\](?:[ \t]+\[(?:NAME|AGENT|UNSURE|ADDRESS)\])+", lambda m: "[%s]" % m.group(1), text)
        text = re.sub(r"\[ADDRESS\](?:,?[ \t]*\[(?:ADDRESS|POSTCODE|UNSURE|NAME)\])+", "[ADDRESS]", text)
        # the rest of an address line: "[ADDRESS] Park WA [NUMBER]"
        text = re.sub(r"\[ADDRESS\](?:[ \t]+[A-ZÀ-Ö][a-zà-öø-ÿ]+){0,2},?[ \t]+[A-Z]{2},?[ \t]+\[(?:NUMBER|POSTCODE)\]", "[ADDRESS]", text)
        # an initial between two masked words: "[UNSURE] N [UNSURE]"
        text = re.sub(r"\[(NAME|UNSURE)\][ \t]+[A-Z]\.?[ \t]+\[(?:NAME|UNSURE)\]", r"[\1]", text)
        # an initial after a masked name ("[NAME] J." or "[NAME]. J,") is part of the name
        text = re.sub(r"\[NAME\](\.?[ \t]+)[A-Z]\.?(?=[ \t]*[,!:\n]|$)", "[NAME]", text)
        # a middle initial: "[NAME] C. [UNSURE]"
        text = re.sub(r"\[NAME\][ \t]+[A-Z]\.(?=[ \t]|$)(?:[ \t]+\[(?:NAME|UNSURE)\])?", "[NAME]", text)
        return text

    def _street_ok(self, m):
        s = m.group(0)
        # "2 days in st" style false hits: need a capital letter or a multi-digit number
        return bool(re.search(r"[A-ZÀ-Ö]", s)) or bool(re.match(r"\d{2,}", s))

    @staticmethod
    def _order_ok(m):
        val = m.group(3)
        digits = sum(ch.isdigit() for ch in val)
        if digits >= 3:
            return True
        return val.startswith("#")

    @staticmethod
    def _phone_ok(m):
        val = m.group(1)
        digits = sum(ch.isdigit() for ch in val)
        if digits < 7 or digits > 15:
            return False
        return bool(re.search(r"[\s().\-+]", val)) or digits >= 9

    def _names(self, text, role, sig_role):
        ctx = self.ctx
        for _, rx in self._name_res:
            text, n = rx.subn("[NAME]", text)
            if n:
                self._hit("NAME", n)
        if self._glued_re is not None:
            text, n = self._glued_re.subn(" [NAME]", text)
            if n:
                self._hit("NAME", n)
        if ctx.mask_agents:
            for n in sorted(ctx.agent_first, key=len, reverse=True):
                text, k = re.subn(r"(?<![\w\[@])" + re.escape(n[0].upper() + n[1:]) + r"(?:['’]s)?(?![\w\]@])", "[AGENT]", text)
                if k:
                    self._hit("AGENT", k)

        # greeting line: whatever follows the greeting word is a name unless it is a known agent or a plain word
        def greet(m):
            out = []
            changed = False
            for tok in m.group(2).split():
                low = tok.lower().strip("'’")
                if low in ctx.agent_first and not ctx.mask_agents and role != "agent":
                    out.append(tok)
                elif (low in SAFE_WORDS and not (role == "agent" and low in NAME_COMMON and low not in GREET_NOT_NAME)) or low in ctx.keep_words:
                    out.append(tok)
                else:
                    out.append("[NAME]")
                    changed = True
                    self._hit("NAME")
            if not changed:
                return m.group(0)
            s, e = m.span(2)
            return m.group(0)[:s - m.start()] + " ".join(out) + m.group(0)[e - m.start():]
        text = GREET_RE.sub(greet, text)

        def myname(m):
            toks = m.group(1).split()
            keep_first = role == "agent" and not ctx.mask_agents
            out = []
            for i, tok in enumerate(toks):
                low = tok.lower()
                if low in SAFE_WORDS or low in ctx.keep_words or low in SAFE_PROPER:
                    out.append(tok)
                elif keep_first and i == 0 and low in ctx.agent_first:
                    out.append(tok)
                else:
                    out.append("[NAME]")
                    self._hit("NAME")
            s, e = m.span(1)
            return m.group(0)[:s - m.start()] + " ".join(out) + m.group(0)[e - m.start():]
        text = MYNAME_RE.sub(myname, text)

        # signature block
        lines = text.split("\n")
        idx = len(lines)
        while idx > 0 and not lines[idx - 1].strip():
            idx -= 1
        start = max(0, idx - 6)
        sig_from = None
        for i in range(start, idx):
            if CLOSING_RE.match(lines[i].strip()):
                sig_from = i + 1
                break
        if sig_from is not None:
            for i in range(sig_from, idx):
                lines[i] = self._sig_line(lines[i], sig_role)
        text = "\n".join(lines)
        return text

    def _sig_line(self, line, role):
        ctx = self.ctx
        first_done = [False]

        def rep(m):
            tok = m.group(1)
            low = tok.lower()
            if low in ctx.keep_words or low in SAFE_WORDS or low in SAFE_PROPER:
                return tok
            if role == "agent" and not ctx.mask_agents and low in ctx.agent_first and not first_done[0]:
                first_done[0] = True
                return tok
            self._hit("AGENT" if role == "agent" else "NAME")
            return "[AGENT]" if role == "agent" else "[NAME]"
        return CAP_RE.sub(rep, CAMEL_RE.sub(rep, line))

    def _unsure(self, text):
        ctx = self.ctx

        def rep(m):
            tok = m.group(1)
            low = tok.lower()
            base = re.sub(r"['’](s|ll|re|ve|d|m|t)$", "", low)
            if re.search(r"n['’]t$", low):  # Don't, Won't, Can't: never a name
                return tok
            if base in SAFE_WORDS or base in SAFE_PROPER or base in ctx.keep_words or base in ctx.lower_seen:
                return tok
            if base in ctx.agent_first and not ctx.mask_agents:
                return tok
            # plural or verb forms of a word seen in lower case
            for suf in ("s", "es", "ed", "ing", "ly", "d"):
                if base.endswith(suf) and len(base) - len(suf) >= 3 and base[:-len(suf)] in (ctx.lower_seen | SAFE_WORDS):
                    return tok
            ctx.unsure[tok] += 1
            self._hit("UNSURE")
            return "[UNSURE]"

        def camel(m):
            tok = m.group(1)
            if tok.lower() in SAFE_PROPER or tok.lower() in ctx.keep_words:
                return tok
            ctx.unsure[tok] += 1
            self._hit("UNSURE")
            return "[UNSURE]"

        def glued(m):
            tok = m.group(2)
            low = tok.lower()
            if low in SAFE_WORDS or low in SAFE_PROPER or low in ctx.keep_words or low in ctx.lower_seen:
                return m.group(0)
            ctx.unsure[tok] += 1
            self._hit("UNSURE")
            return m.group(1) + " [UNSURE]"
        def shout(m):
            tok = m.group(1)
            low = tok.lower()
            if low in ACRONYMS or ctx._ordinary(low) or low in ctx.agent_first:
                return tok
            for suf in ("s", "es", "ed", "ing", "ly", "d", "er", "ers"):
                if low.endswith(suf) and len(low) - len(suf) >= 3 and (low[:-len(suf)] in ctx.lower_seen or low[:-len(suf)] in SAFE_WORDS):
                    return tok
            ctx.unsure[tok] += 1
            self._hit("UNSURE")
            return "[UNSURE]"
        text = ALLCAPS_RE.sub(shout, text)
        text = CAMEL_RE.sub(camel, text)
        text = GLUED_RE.sub(glued, text)
        return CAP_RE.sub(rep, text)

    # -- verification
    def residue(self, text):
        """Return the kinds of pattern still visible in redacted text."""
        found = []
        probe = text
        # looked for before kept terms are taken out: a brand name can be part of an address
        if re.search(r"[A-Za-z0-9]@[A-Za-z0-9\x00\-]+\.[A-Za-z\[]", text):
            found.append("EMAIL")
        for phrase in self.ctx.keep_phrases:
            probe = re.sub(r"(?i)" + re.escape(phrase), " ", probe)
        if EMAIL_RE.search(probe) or re.search(r"\S@\S+\.\S", probe):
            found.append("EMAIL")
        for m in URL_RE.finditer(probe):
            host = re.sub(r"(?i)^(https?://|www\.)", "", m.group(0)).split("/")[0].lower()
            host = host[4:] if host.startswith("www.") else host
            if host not in self.ctx.keep_domains:
                found.append("URL")
                break
        for m in PASSWORD_RE.finditer(probe):
            if not m.group(3).startswith("["):
                found.append("PASSWORD")
                break
        if re.search(r"\d{5,}", probe) or re.search(r"(?:\d[ \-]){6,}\d", probe):
            found.append("NUMBER")
        for _, rx in self._name_res:
            if rx.search(probe):
                found.append("NAME")
                break
        return found


def redact_tickets(tickets, keep=(), keep_domains=(), mask_agents=False, auto_keep=False, veto=()):
    ctx = Context(tickets, keep, keep_domains, mask_agents, auto_keep, veto)
    r = Redactor(ctx)
    out, id_map = [], {}
    agents_seen = {}
    stats = {"tickets": 0, "messages": 0, "customer_messages": 0, "agent_messages": 0, "internal_dropped": 0, "withheld": 0}
    for n, t in enumerate(tickets, 1):
        tid = "T-%04d" % n
        id_map[tid] = str(t.get("ticket_id", ""))
        msgs = []
        for m in t.get("messages", []):
            if not m.get("public", True):
                stats["internal_dropped"] += 1
                continue
            raw = m.get("text") or ""
            if not raw.strip():
                continue
            role = "agent" if m.get("role") == "agent" else "customer"
            red = r.redact(raw, role)
            item = {"role": role, "text": red}
            left = r.residue(red)
            if left:
                item["text"] = "[MESSAGE WITHHELD]"
                item["withheld"] = True
                item["withheld_reason"] = sorted(set(left))
                stats["withheld"] += 1
            if role == "agent":
                an = (m.get("author_name") or (t.get("agent") or {}).get("name") or "").strip()
                toks = name_tokens(an)
                if toks:
                    key = " ".join(toks)
                    if mask_agents:
                        agents_seen.setdefault(key, "Agent %s" % _letters(len(agents_seen)))
                        item["agent"] = agents_seen[key]
                    else:
                        first = toks[0]
                        item["agent"] = "[NAME]" if first in ctx.customer else first[0].upper() + first[1:]
                stats["agent_messages"] += 1
            else:
                stats["customer_messages"] += 1
            if m.get("created"):
                item["created"] = str(m["created"])[:10]
            msgs.append(item)
            stats["messages"] += 1
        rec = {"id": tid, "source_format": t.get("source_format", ""), "messages": msgs}
        for k in ("channel", "created", "language"):
            if t.get(k):
                rec[k] = str(t[k])[:10] if k == "created" else t[k]
        if t.get("subject"):
            rec["subject"] = r.redact(str(t["subject"]), "field")
            if r.residue(rec["subject"]):
                rec["subject"] = "[SUBJECT WITHHELD]"
        if t.get("tags"):
            rec["tags"] = [r.redact(str(x), "field") for x in t["tags"]][:20]
        if t.get("fields"):
            rec["fields"] = dict((k, r.redact(str(v), "field")) for k, v in t["fields"].items() if str(v).strip())
        if t.get("stats"):
            rec["stats"] = t["stats"]
        out.append(rec)
        stats["tickets"] += 1
    return out, r, ctx, stats, id_map


def _letters(i):
    s = ""
    i += 1
    while i:
        i, rem = divmod(i - 1, 26)
        s = chr(65 + rem) + s
    return s


def report_md(r, ctx, stats, source_name=""):
    L = ["# Redaction report", ""]
    L.append("Masking ran on this machine before any ticket text was shown to the assistant. "
             "The assistant reads `tickets.redacted.jsonl` only.")
    L.append("")
    L.append("| | Count |")
    L.append("|---|---|")
    L.append("| Tickets | %d |" % stats["tickets"])
    L.append("| Customer messages kept | %d |" % stats["customer_messages"])
    L.append("| Agent replies kept | %d |" % stats["agent_messages"])
    L.append("| Internal notes dropped | %d |" % stats["internal_dropped"])
    L.append("| Messages withheld whole (a pattern was still visible after masking) | %d |" % stats["withheld"])
    L.append("")
    L.append("## What was masked")
    L.append("")
    L.append("| Type | Placeholder | Total | In customer messages | In agent replies | In subjects, tags, fields |")
    L.append("|---|---|---|---|---|---|")
    for k in TYPES:
        if r.counts.get(k):
            L.append("| %s | `[%s]` | %d | %d | %d | %d |" % (
                LABELS[k], k, r.counts[k], r.counts_by_role["customer"][k], r.counts_by_role["agent"][k],
                r.counts_by_role["field"][k]))
    if not sum(r.counts.values()):
        L.append("| Nothing matched | | 0 | 0 | 0 | 0 |")
    L.append("")
    L.append("Names known to the script: %d customer name parts, %d agent first names, %d agent surnames. "
             "The names themselves are not written to this report." % (len(ctx.customer), len(ctx.agent_first), len(ctx.agent_other)))
    L.append("Agent first names are %s." % ("masked (`--mask-agents`)" if ctx.mask_agents else "kept, because the sign-off is part of the voice. Use `--mask-agents` to mask them"))
    L.append("Ticket IDs were replaced with `T-0001` style IDs. Customer name and email columns were dropped.")
    L.append("")
    if ctx.auto_kept:
        L.append("## Kept automatically")
        L.append("")
        L.append("These capitalised terms appear in agent replies in 2 or more tickets and look like product or plan names, "
                 "so they were left unmasked. Read the list. If one is a person, run again with `--no-keep \"Term\"`, "
                 "or `--no-auto-keep` to switch this off.")
        L.append("")
        for term, n in ctx.auto_kept:
            L.append("- %s (%d tickets)" % (term, n))
        L.append("")
    L.append("## Your spot check")
    L.append("")
    if r.counts.get("UNSURE"):
        L.append("%d capitalised words (%d distinct) were masked as `[UNSURE]` because the script could not tell a name from a product or place. "
                 "The list is in `.local/unsure-words.txt`. Open it yourself. If it holds product or brand names you want kept, "
                 "run again with `--keep \"Name One,Name Two\"`. Do not paste that file into a chat." % (r.counts["UNSURE"], len(ctx.unsure)))
    else:
        L.append("No words were masked as unsure.")
    L.append("Then open `tickets.redacted.jsonl`, read ten messages and look for anything that identifies a person. "
             "If you find something, stop and report the pattern as an issue (with an invented example, not the real text).")
    L.append("")
    L.append("## What this does not catch")
    L.append("")
    L.append("- A name written in lower case in the middle of a sentence when it is in no name field, greeting or signature.")
    L.append("- A person described without a name (\"the tall man who delivers on Fridays\"), health details, or anything else that identifies by context.")
    L.append("- City and country names in the built-in list of ordinary words, and anything you pass to `--keep`.")
    L.append("- Text inside attachments and images. They are not read.")
    L.append("")
    L.append("Masked text is pseudonymised, not anonymous. It is still personal data under GDPR (Art. 4(5), Recital 26).")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Mask personal data in normalized tickets.")
    ap.add_argument("raw", help="JSONL from ingest.py")
    ap.add_argument("--out", required=True, help="output folder")
    ap.add_argument("--keep", default="", help="comma-separated brand and product names to leave unmasked")
    ap.add_argument("--keep-domain", default="", help="comma-separated domains of the business whose links may stay")
    ap.add_argument("--mask-agents", action="store_true", help="mask agent first names too")
    a = ap.parse_args(argv)
    tickets = c.read_jsonl(a.raw)
    run(tickets, a.out, a.keep.split(","), a.keep_domain.split(","), a.mask_agents)


def run(tickets, out_dir, keep=(), keep_domains=(), mask_agents=False, quiet=False, auto_keep=False, veto=()):
    if not tickets:
        c.die("no tickets to redact", 1)
    out, r, ctx, stats, id_map = redact_tickets(tickets, keep, keep_domains, mask_agents, auto_keep, veto)
    if stats["messages"] == 0:
        c.die("no message text found, nothing written", 1)
    os.makedirs(os.path.join(out_dir, ".local"), exist_ok=True)
    c.write_jsonl(os.path.join(out_dir, "tickets.redacted.jsonl"), out)
    with open(os.path.join(out_dir, "redaction-report.md"), "w", encoding="utf-8") as f:
        f.write(report_md(r, ctx, stats))
    c.write_json(os.path.join(out_dir, "redaction-report.json"), {
        "stats": stats, "masked": dict((k, r.counts[k]) for k in TYPES if r.counts.get(k)),
        "masked_by_role": dict((role, dict(v)) for role, v in r.counts_by_role.items()),
        "unsure_distinct": len(ctx.unsure), "mask_agents": bool(mask_agents),
        "auto_kept": [{"term": t, "tickets": n} for t, n in ctx.auto_kept]})
    c.write_json(os.path.join(out_dir, ".local", "id-map.json"), id_map)
    with open(os.path.join(out_dir, ".local", "unsure-words.txt"), "w", encoding="utf-8") as f:
        f.write("# Words masked as [UNSURE], with counts. For you, not for the assistant.\n")
        for w, n in ctx.unsure.most_common():
            f.write("%d\t%s\n" % (n, w))
    gi = os.path.join(out_dir, ".gitignore")
    if not os.path.exists(gi):
        with open(gi, "w", encoding="utf-8") as f:
            f.write("# ticket data: never commit\n*\n")
    if not quiet:
        total = sum(r.counts.values())
        print("Redacted %d tickets, %d messages. %d items masked, %d messages withheld. Report: %s" % (
            stats["tickets"], stats["messages"], total, stats["withheld"], os.path.join(out_dir, "redaction-report.md")))
    return out, stats


if __name__ == "__main__":
    main()
