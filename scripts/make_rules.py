#!/usr/bin/env python3
"""Write skills/support-voice/references/rules.json.

The scripts read rules.json. The reference .md files explain it and carry the
links. Edit this file, run it, and change the matching .md file in the same
commit. Source IDs (S1, S2, ...) are listed in references/sources.md.

Usage: python3 scripts/make_rules.py skills/support-voice/references/rules.json
"""
import json
import sys

CHECKED = "2026-12-11"

# ---------------------------------------------------------------- macros
# Neutral tokens the model writes in macros.json. Each platform maps a token to
# its own variable, or to None when the platform's documentation prints no
# variable for it. None becomes a [FILL: ...] note the agent completes by hand.

TOKENS = {
    "customer_first_name": "customer's first name",
    "customer_full_name": "customer's full name",
    "customer_email": "customer's email",
    "agent_first_name": "agent's first name",
    "agent_full_name": "agent's full name",
    "ticket_id": "ticket number",
    "ticket_subject": "ticket subject",
    "business_name": "business name",
    "order_number": "order number",
    "tracking_number": "tracking number",
    "tracking_url": "tracking link",
}

PLATFORMS = {
    "gorgias": {
        "name": "Gorgias",
        "status": "verified",
        "sources": ["S4", "S5"],
        "syntax": "{{object.field}}",
        "variable_regex": r"\{\{[^{}]*\}\}",
        "tokens": {
            "customer_first_name": "{{ticket.customer.firstname}}",
            "customer_full_name": None,
            "customer_email": "{{ticket.customer.email}}",
            "agent_first_name": "{{current_user.firstname}}",
            "agent_full_name": "{{current_user.name}}",
            "ticket_id": "{{ticket.id}}",
            "ticket_subject": "{{ticket.subject}}",
            "business_name": None,
            "order_number": None,
            "tracking_number": None,
            "tracking_url": None,
        },
        "also_allowed": [
            "{{current_user.lastname}}",
            "{{ticket.assignee_user.name}}",
            "{{ticket.created_datetime}}",
            "{{ticket.customer.integrations.shopify.customer.first_name}}",
            "{{ticket.customer.integrations.shopify.customer.last_name}}",
            "{{ticket.customer.integrations.shopify.orders[0].id}}",
            "{{ticket.customer.integrations.shopify.orders[0].total_price}}",
            "{{ticket.customer.integrations.shopify.orders[0].line_items[0].name}}",
            "{{ticket.customer.integrations.shopify.orders[0].line_items[0].variant_title}}",
            "{{ticket.customer.integrations.shopify.customer.default_address.address1}}",
            "{{ticket.customer.integrations.shopify.customer.default_address.address2}}",
            "{{ticket.customer.integrations.shopify.customer.default_address.city}}",
            "{{ticket.customer.integrations.shopify.customer.default_address.zip}}",
            "{{ticket.customer.integrations.shopify.customer.default_address.province_code}}",
        ],
        "fallback": None,
        "missing_data": "A variable with no data is replaced with a blank space (S4). \"Hi {{ticket.customer.firstname}},\" "
                        "can render as \"Hi ,\". No fallback syntax is documented.",
        "unverified": "Variables for the Shopify order number as the customer sees it, tracking number, tracking link and "
                      "fulfillment status are not printed on the variables page read (S4). They are left as [FILL] notes. "
                      "The action title in the JSON (\"Set response text\") is this tool's wording: the API reference shows "
                      "no example title for setResponseText.",
        "import": "api",
        "endpoint": "POST /api/macros",
    },
    "zendesk": {
        "name": "Zendesk",
        "status": "verified",
        "sources": ["S9", "S10", "S11", "S12"],
        "syntax": "{{object.field}}",
        "variable_regex": r"\{\{[^{}]*\}\}",
        "tokens": {
            "customer_first_name": "{{ticket.requester.first_name}}",
            "customer_full_name": "{{ticket.requester.name}}",
            "customer_email": "{{ticket.requester.email}}",
            "agent_first_name": "{{current_user.first_name}}",
            "agent_full_name": "{{current_user.name}}",
            "ticket_id": "{{ticket.id}}",
            "ticket_subject": "{{ticket.title}}",
            "business_name": "{{ticket.account}}",
            "order_number": None,
            "tracking_number": None,
            "tracking_url": None,
        },
        "also_allowed": [
            "{{ticket.assignee.name}}",
            "{{ticket.assignee.first_name}}",
            "{{satisfaction.rating_section}}",
            "{{satisfaction.rating_url}}",
        ],
        "fallback": None,
        "missing_data": "Placeholders are case-sensitive (S9). Liquid control statements work in a macro's comment action "
                        "(S10), so a fallback greeting can be written with an if/else block. This tool does not emit one, "
                        "because no official example of the exact test for an empty first name was found.",
        "unverified": "The `| default:` filter in macros. Order and tracking placeholders depend on custom fields or an "
                      "integration and are left as [FILL] notes. The value format of `comment_value_html` is not specified, "
                      "so the JSON uses `comment_value` with plain text.",
        "import": "api",
        "endpoint": "POST /api/v2/macros",
    },
    "helpscout": {
        "name": "Help Scout",
        "status": "verified",
        "sources": ["S16", "S17", "S18"],
        "syntax": "{%object.field%}",
        "variable_regex": r"\{%[^{}%]*%\}",
        "tokens": {
            "customer_first_name": "{%customer.firstName,fallback=there%}",
            "customer_full_name": "{%customer.fullName%}",
            "customer_email": "{%customer.email%}",
            "agent_first_name": "{%user.firstName%}",
            "agent_full_name": "{%user.fullName%}",
            "ticket_id": "{%conversation.number%}",
            "ticket_subject": None,
            "business_name": "{%mailbox.name%}",
            "order_number": None,
            "tracking_number": None,
            "tracking_url": None,
        },
        "also_allowed": [
            "{%customer.firstName%}", "{%customer.lastName%}", "{%user.lastName%}", "{%user.email%}",
            "{%user.jobTitle%}", "{%user.phone%}", "{%mailbox.email%}",
        ],
        "fallback": "{%customer.firstName,fallback=there%}",
        "fallback_regex": r"\{%(customer\.firstName|customer\.fullName|customer\.lastName|user\.firstName|user\.fullName),fallback=[^{}%]{1,40}%\}",
        "missing_data": "A fallback is written inside the variable: {%customer.firstName,fallback=there%} (S16).",
        "unverified": "What a variable with no value and no fallback renders as. Whether the `text` field of the "
                      "saved-reply API is HTML: the reference example uses <br /> in `text` and line breaks in `chatText`, "
                      "and the JSON follows that example. `conversation.subject` is not available in saved replies (S16).",
        "import": "api",
        "endpoint": "POST /v2/mailboxes/{mailboxId}/saved-replies",
    },
    "intercom": {
        "name": "Intercom",
        "status": "partly verified",
        "sources": ["S21", "S22", "S23"],
        "syntax": "{{attribute|fallback:\"text\"}}",
        "variable_regex": r"\{\{[^{}]*\}\}",
        "tokens": {
            "customer_first_name": "{{first_name|fallback:\"there\"}}",
            "customer_full_name": None,
            "customer_email": None,
            "agent_first_name": None,
            "agent_full_name": None,
            "ticket_id": None,
            "ticket_subject": None,
            "business_name": None,
            "order_number": None,
            "tracking_number": None,
            "tracking_url": None,
        },
        "also_allowed": [],
        "fallback": "{{first_name|fallback:\"there\"}}",
        "fallback_regex": r"\{\{ ?first_name ?\| ?fallback: ?\"[^\"{}]{1,40}\" ?\}\}",
        "missing_data": "The fallback text is written inside the variable (S21).",
        "unverified": "Only the first-name variable is printed in Intercom's help pages (S21). Last name, email, teammate "
                      "name and company are inserted from the attribute picker in the macro editor and are left as [FILL] "
                      "notes. Creating a macro by API exists in the Preview version only (S23), and the two API references "
                      "disagree on the attribute key (`first_name` or `user.first_name`), so the output is copy and paste.",
        "import": "copy_paste",
        "endpoint": None,
    },
    "plain": {
        "name": "Plain text",
        "status": "n/a",
        "sources": [],
        "syntax": "[square brackets]",
        "variable_regex": r"\[(?:first name|full name|email|your first name|your name|ticket number|subject|business name|order number|tracking number|tracking link)\]",
        "tokens": {
            "customer_first_name": "[first name]",
            "customer_full_name": "[full name]",
            "customer_email": "[email]",
            "agent_first_name": "[your first name]",
            "agent_full_name": "[your name]",
            "ticket_id": "[ticket number]",
            "ticket_subject": "[subject]",
            "business_name": "[business name]",
            "order_number": "[order number]",
            "tracking_number": "[tracking number]",
            "tracking_url": "[tracking link]",
        },
        "also_allowed": [],
        "fallback": None,
        "missing_data": "Fill every square bracket by hand before sending. For Gmail templates and any tool with no variables.",
        "unverified": "",
        "import": "copy_paste",
        "endpoint": None,
    },
}

# ------------------------------------------------------------- taxonomy
# Ticket types. Patterns run on the customer's messages, the subject, tags and
# any contact-reason style field, lower-cased. First match in this order wins.

TICKET_TYPES = [
    {"id": "dispute", "label": "Customer mentions their bank or a dispute",
     "patterns": [r"\bcharge ?back", r"\bdispute[ds]?\b.{0,40}\b(charge|payment|transaction|bank|card|paypal)", r"\b(my|the) bank\b.{0,60}\b(reverse|dispute|refund|claim|report|block)",
                  r"\b(contact|call|report|go to|speak to|tell)(ed|ing)? (it to )?(my|the) (bank|card (company|issuer|provider)|credit card company)", r"\bpaypal (claim|case|dispute)", r"\bfraud(ulent)? (charge|transaction)", r"\b(open(ed|ing)?|file[ds]?|submit(ted)?|raise[ds]?) (a |an )?(formal )?(case|claim|dispute|resolution)\b.{0,40}\b(paypal|stripe|whop|klarna|afterpay|claritypay|bank|card)", r"\b(paypal|whop|klarna|afterpay|claritypay)\b.{0,30}\b(case|claim|dispute|resolution)", r"\bdispute\b.{0,30}\b(with|through) (my|the) (card issuer|bank|card company)"],
     "macro": "holding", "note": "A reply before the bank is involved. Once a dispute is filed with the bank, use the chargeback-reply skill."},
    {"id": "presale_question", "label": "Question before buying",
     "patterns": [r"\bbefore (purchasing|buying|i buy|i purchase|signing up|i sign up|enrolling|i enroll|proceeding)", r"\b(interested in|looking at) (your|the)\b.{0,60}\b(program|programme|course|store|offer|service|coaching|kit)", r"\bwhat('?s| is) the catch\b", r"\b(added|additional|extra|hidden) (cost|fee|charge)s? (if|when|for|to|on top)\b", r"\bhow much (do|does|is|are|would|will)\b",
                  r"\b(get(ting)?|purchas(e|ing)|buy(ing)?|order(ing)?)\b.{0,20}\b(a |an )?(replacement|spare|extra|new) (band|strap|part|cable|charger)s?\b"]},
    {"id": "access_login", "label": "Login or access problem",
     "patterns": [r"\b(can'?t|cannot|unable to|not able to|couldn'?t) (log ?in|login|sign ?in|access|open|get in)", r"\b(password|login|log-in) (reset|link|issue|problem|not working|doesn'?t work)", r"\breset (my )?password", r"\b(no|lost|don'?t have) access\b", r"\b(course|lesson|module|video|download|file|link)s?\b.{0,40}\b(won'?t|not|doesn'?t|isn'?t|can'?t)\b.{0,20}\b(load|open|play|work(?!ing out| out)|download|show)", r"\b(didn'?t|never|haven'?t|did not|have not) (get|got|gotten|receive|received) (the |my |an? |any )?(course |account |member )?(login|log-in|access|download|link|welcome email)", r"\b(videos?|lessons?|modules?) .{0,30}(won'?t|not|don'?t|doesn'?t) (load|play|open|work)", r"\bnot letting me (log|sign|get) ?in", r"\bnot letting me (in|access)\b", r"\baccess (has been |was |got )?(deactivated|removed|revoked|disabled|cut off)", r"\b(pw|password)\b.{0,30}\b(wrong|incorrect|not working)", r"\bwhere (are|is|do i find) (the|my) (prompts?|course|lessons?|modules?|videos?|files?|templates?|kit|bonus(es)?)\b", r"\b(trouble|difficulty|problem|issues?) (logging|signing|getting|accessing) (back )?(in|into|the|my)", r"\b(haven'?t|not|never|didn'?t) (received|got|get) (anything|an email|the email|any email|my info|the info)\b.{0,25}\b(to )?(log ?in|login|access)", r"\bforgot (my )?password", r"\bpassword\b.{0,30}\b(wrong|incorrect|not working|doesn'?t work|expired)", r"\b(can'?t|cannot|couldn'?t) find (the|my) (course|lesson|login|module|program)", r"\bonly (have|see|got) access\b", r"\b(reset|login|log-in|access) (link|email)\b.{0,40}\b(expired|never came|didn'?t (come|arrive))", r"\b(send|resend)\b.{0,30}\b(login|password|reset|access)", r"\b(may|can|could) i (please )?(get|have|receive) (the )?access\b",
                  r"\b(login )?credentials\b", r"\blink to (the|my) (product|course|upgrade|program|programme|kit)\b"]},
    {"id": "cancel_order", "label": "Cancel an order",
     "patterns": [r"\bcancel(l?ing|l?ed|lation)?\b.{0,25}\b(an |my |the |this |that |our )?order", r"\bcancel(l?ing|l?ed|lation)? (it|this) (before|now)", r"\bstop (the|my) (order|shipment)", r"\border\b.{0,30}\bcancel(l?ed|l?ing|lation)?\b"]},
    {"id": "damaged_or_wrong", "label": "Damaged, faulty or wrong item",
     "patterns": [r"\b(damaged|broken|cracked|smashed|leak(ed|ing|y)?|faulty|defective|shattered|dented|torn|spoiled|melted)\b", r"\b(won'?t|will not|doesn'?t|does not|not|isn'?t|stopped|no longer) (charg(e|ing)|turn(ing)? on|power(ing)? on|switch(ing)? on)\b", r"\bonly (got|received|found|came with) (\d+|one|two|three|four)\b", r"\b(starting|started|begun) to (break|crack|peel|fall apart)", r"\bwrong (item|product|size|colou?r|order|one|scent|shade)", r"\b(missing|incomplete) (item|part|piece|product|from (my|the) order)", r"\bnot what i ordered", r"\b(it|item|device|watch|product|alarm|unit|button|charger|cable)\b.{0,20}\b(doesn'?t|does not|won'?t|stopped|isn'?t) work(ing)?\b"]},
    {"id": "cancel_subscription", "label": "Cancel or pause a subscription",
     "patterns": [r"\bcancel(l?ed|l?ing|lation)?\b.{0,40}\b(subscription|membership|plan|renewal|auto[- ]?renew|recurring)", r"\b(subscription|membership|plan|renewal)\b.{0,40}\b(cancel|stop|end|pause|skip)", r"\b(pause|skip)\b.{0,30}\b(delivery|month|shipment|subscription|box)", r"\bunsubscribe from (the |my )?(plan|subscription|membership)", r"\bstop (charging|billing) me"]},
    {"id": "billing", "label": "Billing problem or double charge",
     "patterns": [r"\b(charged|billed) (me )?(twice|two times|double|again|multiple)", r"\bdouble charge", r"\b(unexpected|unauthori[sz]ed|unknown|extra|duplicate) (charge|payment|transaction)", r"\bovercharged\b", r"\bcharged (the )?(wrong|full) (amount|price)", r"\b(invoice|receipt|vat)\b.{0,30}\b(need|send|copy|request|missing)", r"\bpayment (failed|declined|didn'?t go|did not go)", r"\bdouble (payment|charge|billing)s?\b", r"\b(need|want|send|request|get)\b.{0,20}\b(an? |the |my )?(invoice|receipt)\b"]},
    {"id": "return_refund", "label": "Return or refund request",
     "strong": [r"\b(request|requesting|want|would like|i'd like|asking for|ask for|need|like to request) (a |my |the |for a )?(full |complete |partial )?refund\b",
                r"\brefund request\b", r"\bmoney[- ]back guarantee\b.{0,80}\brefund|\brefund\b.{0,80}\bmoney[- ]back guarantee"],
     "patterns": [r"\brefund", r"\bmoney back\b", r"\breturn(s|ed|ing)?\b", r"\bsend (it|them|this) back", r"\bexchange\b", r"\bcancel (my |the |this )?order"]},
    {"id": "call_booking", "label": "Book, reschedule or chase a call",
     "patterns": [r"\b(book|booked|booking|schedule|scheduled|reschedule|re-schedule|arrange|set up|missed)\b.{0,30}\b(call|meeting|appointment|session|onboarding)s?\b", r"\b(never|haven'?t|didn'?t|not|no one|nobody)\b.{0,20}\b(received|got|had|called|call)\b.{0,20}\b(a |any |the |my )?(call|invite)\b", r"\bwaiting (on|for) (the |a |my |your )?(call|callback|invite)", r"\b(need|want|like) (a |to have a )?(quick )?(phone )?call\b", r"\b(give|get) me a call\b", r"\bcall (me )?back\b", r"\b(will|to|going to|supposed to) call me\b", r"\b(phone|quick|free|strategy|discovery|coaching|onboarding) call\b"]},
    {"id": "setup_help", "label": "Setup help or next steps",
     "patterns": [r"\b(help|assist|support)\b.{0,30}\b(set ?up|setting up|get (it )?started|getting started|get it set up)", r"\b(next|first) steps?\b", r"\bhow (do|can|should) i (start|begin|set|connect|get started)", r"\bwalk me through\b", r"\b(set ?up|connect)\b.{0,30}\b(store|site|account|domain|app|integration)\b"]},
    {"id": "wismo", "label": "Where is my order",
     "patterns": [r"\bwhere('?s| is) my (order|package|parcel|delivery|stuff)", r"\b(hasn'?t|has not|not|never|still not|haven'?t|didn'?t) (yet )?(arrived?|shipped|been delivered|showed up|turned up|left)\b", r"\b(hasn'?t|has not|not|never|still not|haven'?t|didn'?t) (yet )?(received?|got|gotten) (it|them|my (order|package|parcel|items?|watch|delivery)|the (order|package|parcel|items?|delivery))\b", r"\bstatus (on|of) (my|the) order", r"\bupdate on (my|the) order", r"\bwhere (are|is) (my|the) (watch|watches|item|items|order|package|stuff|parcel|bands?)", r"\b(get here|arrive|be delivered|receive it|be here)\b.{0,30}\b(by|before|in time for) (christmas|tomorrow|the weekend|this weekend|next week|friday|monday)", r"\bwill (i|it|they) (receive|get here|arrive)", r"\bwhere (my|the) (\w+ )?(watch|watches|order|package|parcel|items?|bands?) (are|is)\b", r"\b(has not|hasn'?t|not) (been )?moved\b", r"\b(before|by|for) christmas\b", r"\btracking\b", r"\b(order|package|parcel|delivery)\b.{0,40}\b(late|delayed|stuck|lost|missing|status|update)", r"\bwhen will (it|my order|my package|my parcel|this) (ship|arrive|be delivered|be shipped|come)", r"\b(says|shows|marked( as)?) delivered\b"]},
    {"id": "order_change", "label": "Change an order or address",
     "patterns": [r"\b(change|update|edit|correct|wrong|fix)\b.{0,30}\b(address|shipping address|delivery address|size|colou?r|order|quantity)", r"\b(add|remove)\b.{0,30}\b(to|from) (my|the) order", r"\b(typo|mistake) in (my|the) (address|order|email)"]},
    {"id": "discount_code", "label": "Discount code or promotion",
     "patterns": [r"\b(discount|promo|coupon|voucher|gift) ?(code|card)s?\b", r"\bcode\b.{0,30}\b(not working|doesn'?t work|didn'?t work|invalid|expired|won'?t apply)", r"\b(sale|offer|promotion|black friday)\b.{0,40}\b(price|apply|missed|adjust|honou?r)", r"\bprice (match|adjust)"]},
    {"id": "product_question", "label": "Product or pre-sale question", "first_only": True,
     "patterns": [r"\b(is|are|does|do|can|will) (it|this|these|they|the|your)\b.{0,80}\?", r"\b(purchase|buy|order|get) (a )?(replacement|spare|extra|new) (band|strap|part|cable|charger)s?\b", r"\b(ingredient|allerg|vegan|size guide|sizing|dimensions|compatible|suitable|safe for|how (do|should) i use|instructions|restock|back in stock|available in)\b", r"\b(what|which)\b.{0,60}\b(recommend|difference|best for|included)\b", r"\bhow much\b", r"\bbefore (purchasing|buying|i buy|i purchase|signing up)", r"\b(added|additional|extra|hidden) (cost|fee|charge)s?\b", r"\bwhat('?s| is| do) (included|you (guys )?(do|offer))"]},
]

GENERIC_LABELS = {"other": "Other"}

# ------------------------------------------------------- phrase lists
PHRASES = {
    "apology": [r"(?<!no need to be )\bsorry\b", r"(?<!no need to )(?<!don't need to )\bapologi[sz]e\b", r"\bapologies\b", r"\bmy bad\b", r"\bregret\b"],
    "stiff": {
        "unfortunately": r"\bunfortunately\b",
        "apologize for any inconvenience": r"\bapologi[sz]e for (any|the) inconvenience\b|\bsorry for (any|the) inconvenience\b",
        "at this time": r"\bat this time\b",
        "please be advised": r"\bplease be (advised|informed)\b",
        "kindly": r"\bkindly\b",
        "as per": r"\bas per\b",
        "we are unable to": r"\bwe are unable to\b|\bwe're unable to\b",
        "do not hesitate": r"\b(do not|don't) hesitate\b",
        "valued customer": r"\bvalued customer\b",
        "reach out": r"\breach(ing|ed)? out\b",
        "per our policy": r"\b(per|according to|as stated in) (our|the) policy\b",
        "rest assured": r"\brest assured\b",
        "dear customer": r"\bdear (valued )?customer\b",
    },
    "closing_offer": [r"\blet (me|us) know\b", r"\banything else\b", r"\bhere (if|for|to help)\b", r"\bhappy to help\b", r"\bjust reply\b", r"\breply to this (email|message)\b", r"\bany (other |more |further )?questions\b", r"\bget in touch\b", r"\bgive (me|us) a shout\b", r"\bhit reply\b"],
    "thanks_open": [r"^(thanks|thank you|thx|many thanks)\b"],
    "time_commitment": [r"\b(within|in|by|before|up to|allow|takes?|about|around|approximately|roughly)\s+(the\s+)?(next\s+)?(approximately |about |around |roughly |up to |another )?\d+\s?(-|–|to)?\s?\d*\s?(business |working |calendar )?(hours?|days?|weeks?)\b",
                        r"(?<!for )(?<!\d)\b\d+\s?(-|–|to)\s?\d+\s?(business |working |calendar )?(hours?|days?|weeks?)\b",
                        r"\b(by|until|this|next|before) (monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", r"\bby (monday|tuesday|wednesday|thursday|friday|saturday|sunday|tomorrow|end of (the )?(day|week))\b(?![^.!?\n]*\?)",
                        r"\b(will|'ll|should|going to|by|before|until|later|ships?|shipped|arrives?|goes out|go out|be (sent|processed|shipped|delivered|with you|refunded|issued))\b[^.?!\n]{0,40}\b(today|tomorrow|tonight|this (afternoon|evening|week))\b(?![^.!?\n]*\?)"],
    "contraction": [r"\b(i'm|i've|i'll|i'd|we're|we've|we'll|we'd|you're|you've|you'll|you'd|it's|that's|there's|here's|don't|doesn't|didn't|can't|couldn't|won't|wouldn't|isn't|aren't|wasn't|haven't|hasn't|let's)\b"],
    "closings": ["best regards", "kind regards", "kindest regards", "warm regards", "best wishes", "all the best", "thanks again", "thanks so much", "thank you so much", "many thanks", "with thanks", "talk soon", "take care", "yours sincerely", "sincerely", "regards", "thank you", "thanks", "cheers", "warmly", "best", "speak soon", "have a great day", "have a lovely day", "have a good one"],
    "greetings": ["good morning", "good afternoon", "good evening", "hi there", "hello there", "hey there", "hiya", "hello", "hey", "hi", "dear", "greetings"],
}

# ------------------------------------------------------ best practices
# Customer-facing reply quality. Each practice has a measured gap metric in
# metrics.py and at least one source in references/best-practices.md (B1, B2,
# ...), read on BP_CHECKED. weight is this tool's own judgement of how much the
# gap costs (3 high, 1 low). It orders the report and is not a sourced number.
# A practice whose sources are all UNVERIFIED is never ranked as a gap.

BP_CHECKED = "2026-12-23"

BEST_PRACTICES = [
    {"id": "time_on_promise", "metric": "bp.promise_without_time", "weight": 3, "sources": ["B3", "B4"],
     "gap": "Promises an update or an action and gives no day or time",
     "practice": "When a reply promises something (an update, a call, a refund, a delivery), say when: a day, a date or a number of days.",
     "min_share": 0.2},
    {"id": "alternative_on_refusal", "metric": "bp.refusal_without_alternative", "weight": 3, "sources": ["B5"],
     "gap": "Says no and offers nothing else",
     "practice": "When the answer is no, say in the same reply what the customer can do instead.",
     "min_share": 0.2},
    {"id": "no_repeat_questions", "metric": "bp.asks_for_given_detail", "weight": 3, "sources": ["B7"],
     "gap": "Asks for an order number or email the customer already gave",
     "practice": "Do not ask for a detail the customer already gave in the ticket. Look it up, or say which detail is missing and why.",
     "min_share": 0.2},
    {"id": "no_passwords", "metric": "bp.password_in_reply", "weight": 3, "sources": ["B9"],
     "gap": "Sends a password in the reply",
     "practice": "Send a password reset link, never a password.",
     "min_share": 0.0, "min_n": 1},
    {"id": "sign_name", "metric": "signoff.no_agent_name", "weight": 2, "sources": ["B1"],
     "gap": "Reply is not signed by a person",
     "practice": "Sign each reply with the agent's first name, for example \"Best, {first name}\". If the helpdesk already shows the agent's name in the From line, check that first: this counts the reply text only.",
     "min_share": 0.5},
    {"id": "first_person", "metric": "person.we_only", "weight": 2, "sources": ["B2"],
     "gap": "Writes only as \"we\", never \"I\"",
     "practice": "Let the agent say \"I\" for what they did and will do (\"I've refunded\", \"I'll check\"). Keep \"we\" for the business's rules.",
     "min_share": 0.3},
    {"id": "thanks_for_patience", "metric": "bp.delay_sorry_without_thanks", "weight": 1, "sources": ["B6"],
     "gap": "Apologises for a wait without thanking the customer for it",
     "practice": "When the customer waited, thank them for their patience. An apology can stay, but the thanks does more.",
     "min_share": 0.3},
    {"id": "plain_phrases", "metric": "bp.stock_service_phrase", "weight": 1, "sources": ["B5"],
     "gap": "Uses \"apologize for any inconvenience\" or \"unfortunately\"",
     "practice": "Name the actual problem and what is being done, instead of \"we apologize for any inconvenience\". Lead with what can be done, instead of \"unfortunately\".",
     "min_share": 0.2},
    {"id": "short_paragraphs", "metric": "bp.long_paragraph", "weight": 1, "sources": ["B8"],
     "gap": "Has a paragraph over 60 words",
     "practice": "Put the answer first and keep paragraphs short, so a customer who scans still finds it. The 60-word line is this tool's choice, not the source's.",
     "min_share": 0.2},
]

BP_SOURCES = {
    "B1": {"cite": "Gao, Rui and Sun, MIS Quarterly 47(3), 2023", "url": "https://aisel.aisnet.org/misq/vol47/iss3/5", "status": "verified"},
    "B2": {"cite": "Packard, Moore and McFerran, Journal of Marketing Research 55(4), 2018",
           "url": "https://www.msi.org/working-papers/how-can-i-help-you-the-impact-of-personal-pronoun-use-in-customerfirm-agent-interactions/", "status": "verified"},
    "B3": {"cite": "Packard and Berger, Journal of Consumer Research, 2021",
           "url": "https://knowledge.wharton.upenn.edu/article/how-language-boosts-customer-satisfaction/", "status": "verified"},
    "B4": {"cite": "Atlassian Statuspage blog, 2017", "url": "https://www.atlassian.com/blog/statuspage/customer-service-email", "status": "verified"},
    "B5": {"cite": "Help Scout, customer service phrases", "url": "https://www.helpscout.com/blog/customer-service-phrases/", "status": "verified"},
    "B6": {"cite": "You, Yang, Wang and Deng, Journal of Marketing 84(2), 2020",
           "url": "https://www.ama.org/2020/03/24/why-you-should-say-thank-you-and-not-sorry-after-most-service-failures/", "status": "verified"},
    "B7": {"cite": "Zendesk CX Trends 2026 press release, 2025",
           "url": "https://www.zendesk.com/newsroom/press-releases/contextual-intelligence-becomes-the-new-standard-for-exceptional-customer-experience-in-2026/", "status": "verified"},
    "B8": {"cite": "Nielsen Norman Group, How People Read Online, 2020", "url": "https://www.nngroup.com/articles/how-people-read-online/", "status": "verified"},
    "B9": {"cite": "OWASP Forgot Password Cheat Sheet", "url": "https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html", "status": "verified"},
    "B10": {"cite": "Stripe Docs, measuring disputes", "url": "https://docs.stripe.com/disputes/measuring", "status": "verified"},
    "B11": {"cite": "Stripe, introduction to payment disputes", "url": "https://stripe.com/ie/guides/introduction-to-payment-disputes", "status": "verified"},
}

BP_PHRASES = {
    "promise": [r"\b(we'll|we will|i'll|i will|we're going to|i'm going to)\b", r"\byou(?:'ll| will) (receive|be notified|get|hear|see)\b",
                r"\b(get back to you|be in touch|follow up with you|reach out to you|contact you)\b", r"\bwill be (in touch|sent|shipped|processed|refunded|contacted|notified|updated)\b",
                r"\bonce (we|it|the|they|our|your|this)\b.{0,60}\b(you will|you'll|we will|we'll|will be|i will|i'll)\b"],
    "when": [r"\b(within|in|by|before|up to|after|about|around|for|approximately|roughly)\s+(the\s+)?(next\s+)?(approximately |about |around |roughly |up to )?(\d+|one|two|three|four|five|six|seven|ten|a few|24|48)\s?((-|–|to)\s?\d+\s?)?(business |working |calendar )?(hours?|days?|weeks?|minutes?)\b",
             r"\b\d+\s?((-|–|to)\s?\d+\s?)?(business |working )?(hours?|days?|weeks?)\b",
             r"\b(on|by|this|next|until|from) (monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|wed|thu|fri)\b",
             r"\b(today|tomorrow|tonight|this (morning|afternoon|evening|week)|end of (the )?(day|week)|right away|straight away)\b(?![^.!?\n]*\?)",
             r"\b(on|by|before) (the )?\d{1,2}(st|nd|rd|th)\b", r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* \d{1,2}\b", r"\b\d{1,2}(:\d\d)? ?(am|pm)\b"],
    "refusal": [r"\b(we|i)(?: are|'re| am|'m| were| was)? (unable|not able) to (?!find\b|locate\b|see\b|reach\b|get back\b|reply\b|respond\b|answer\b)",
                r"\bunfortunately\b[^.]{0,60}\b((does not|doesn'?t) include|(is|are) not included|isn'?t included)\b", r"\b(we|i) (can't|cannot|can not|won't be able to)\b",
                r"\bno longer able to\b", r"\bnot (possible|eligible)\b", r"\b(we|i) (don't|do not) (currently )?(offer|provide|allow|accept|ship)\b",
                r"\b(has|have) been declined\b", r"\bwill not be (issued|refunded|approved|possible)\b"],
    "alternative": [r"\bhowever\b", r"\binstead\b", r"\balternative(ly)?\b", r"\bwhat (i|we) can do\b", r"\b(you're|you are) welcome to\b",
                    r"\b(we|i) (can|could) (offer|arrange|send|help you|set up|give|provide|process|remove|refund|replace|extend|add|book)\b",
                    r"\b(we'd|we would|i'd|i would) (love|like|be happy|be glad) to (offer|arrange|send|help)\b", r"\b(another|other) options?\b",
                    r"\bonce (it|the order|your order|the item|the parcel|it's) (arrives|is delivered|has arrived)\b", r"\byou (can|may|could) (still|also|instead|request|return|use|try|book|contact|reach)\b",
                    r"\bas a (replacement|gesture|goodwill)\b", r"\b(free|complimentary) (access|replacement|upgrade)\b", r"\bin the meantime\b"],
    "delay_apology": [r"\b(sorry|apologi[sz]e|apologies)\b.{0,60}\b(delay|wait|waiting|keeping you|late|slow|took|long|sooner|response)\b",
                      r"\b(delay|wait|waiting|delayed response)\b.{0,30}\b(sorry|apologi[sz]e|apologies)\b"],
    "patience_thanks": [r"\bthank(s| you)\b.{0,25}\bfor (your )?(patience|waiting|bearing with|understanding|being patient)\b", r"\bappreciate (your|you) (patience|waiting|being patient)\b"],
    "stock_service": [r"\b(apologi[sz]e|apologies|sorry) for (any|the) inconvenience\b", r"\bunfortunately\b"],
    "asks_order": [r"\b(confirm|provide|share|send|let (us|me) know|what is|what's|reply with|need|give us|tell us)\b.{0,40}\border (number|#|no\b|id\b)"],
    "asks_email": [r"\b(confirm|provide|share|send|let (us|me) know|what is|what's|reply with|need|give us|tell us)\b.{0,40}\bemail( address)?\b"],
}

# Words that mark a decision as connected to changing or removing a public review.
# Such tickets are left out of the decision tally, macros and the voice card.
# "keep me updated on the outcome of the review" (an account or case review) is not a public review
_NOT_REVIEW = r"(?!(?:account|case|refund|application|internal|manual|security|fraud|payment|order|claim|dispute|annual)\b)"
REVIEW_CHANGE = (r"(?i)\b(updat|chang|edit|remov|delet|take down|taking down|took down|revis|amend|modif|withdr|reconsider|adjust)\w*\b"
                 r"(?:(?!\b(?:outcome|result|status|progress|completion) of\b).){0,30}?"
                 r"\b(your|the|my|a|that|this|their|his|her|negative|bad|public|\d[- ]?star|one[- ]star|two[- ]star)\s+(?:" + _NOT_REVIEW + r"\w+\s+)?(reviews?|ratings?)\b"
                 r"(?!\s+(?:of|process|team|period|is (?:complete|pending|ongoing)))"
                 r"|\b(your|the|my|their|his|her) (?:" + _NOT_REVIEW + r"\w+ )?(reviews?|ratings?)\b(?!\s+(?:of|process|team|period))"
                 r".{0,30}?\b(removed|updated|changed|deleted|taken down|edited|withdrawn|amended)\b")

# --------------------------------------------------------- fact topics
# Sentence-level extraction for the inconsistency report. A sentence belongs to
# a topic when every "all" group matches and no "none" pattern does. "value"
# pulls the stated fact. Categorical topics use "categories" instead.

DAYS = (r"(\d{1,3}(?:\s?(?:-|–|to)\s?\d{1,3})?)[\s-]?((?:business |working |calendar )?(?:day|week|month|year|hour)s?)(?![a-z])"
        r"(?!\s+ago\b)(?![\s-]+(?:client|accelerator|challenge|program|programme|course|bootcamp|sprint|plan|trial|kit)\b)")

FACT_TOPICS = [
    {"id": "return_window", "label": "Return or refund window",
     "all": [r"\b(return|refund|money[- ]back|exchange|send (it|them) back)", r"\b(within|window|policy|guarantee|up to|have \d+|\d+[- ]day|from (delivery|purchase|the day)|of (delivery|purchase|receiving|receipt)|after (delivery|purchase))"],
     "none": [r"\b(process|appear|show(s)? up|reach|bank|statement|issued|credited|back (on|in|to) your|take[s]? (up to )?\d+|business days|working days|warranty|access)\b"],
     "value": DAYS, "profile_key": "refund_window_days"},
    {"id": "refund_processing_time", "label": "How long a refund takes to arrive",
     "all": [r"\brefund", r"\b(process|appear|show(s)? up|reach|bank|statement|credited|back (on|in|to) your|take[s]?|see it|land)\b"],
     "none": [r"\bwarranty\b"],
     "value": DAYS},
    {"id": "shipping_time", "label": "Delivery time",
     "all": [r"\b(ship(s|ped|ping|ment)?|deliver(y|ed|ies|s)?|arrive[sd]?|transit|on its way)\b", r"\b(take[s]?|within|in|usually|typically|normally|expect|allow|between|arrive)\b"],
     "none": [r"\b(refund|return|warranty|leaves? our|processing time|packed\b|replacement|trace\b)"],
     "value": DAYS,
     "qualifiers": {"_skip": r"\b(it should|it will|it'll|you'll have it|you will have it|your (parcel|order|package) (should|will|is)|should be (with you|delivered)|will be (with you|delivered))\b",
                    "international": r"\b(international|overseas|outside (the )?(us|uk|eu|country)|abroad|worldwide|customs)\b", "express": r"\b(express|expedited|priority|next[- ]day|overnight)\b"}},
    {"id": "dispatch_time", "label": "Time to dispatch an order",
     "all": [r"\b(dispatch(ed|es)? within|leaves? our (warehouse|studio)|processing time|pack(ed)? and (ship|sent)|ship(s|ped)? out within|orders? (are |is )?(processed|packed))\b"],
     "none": [r"\b(refund|return|deliver)"],
     "value": DAYS},
    {"id": "return_shipping_cost", "label": "Who pays for return shipping",
     "all": [r"\breturn", r"\b(label|shipping|postage|post it|send it back|cost)\b"],
     "none": [],
     "categories": {
         "business pays": r"\b(prepaid|pre-paid|free return|free of charge|we('ll| will)? cover|we('ll| will) pay|on us|at no cost|no cost to you|our expense|i('ve| have) attached a (return )?label|here('s| is) (a|your) (prepaid |return )?label)\b",
         "customer pays": r"\b(at your (own )?(cost|expense)|you('ll| will)? (need to |have to )?(pay|cover)|customers? (pay|cover|are responsible)|not (covered|refundable|included)|is(n't| not) (covered|free)|your responsibility|deducted from (your|the) refund)\b"}},
    {"id": "restocking_fee", "label": "Restocking fee",
     "all": [r"\brestocking\b"], "none": [],
     "value": r"(\d{1,2})\s?()(%|percent)",
     "categories": {"no fee": r"\b(no|without( a| any)?|don't charge( a| any)?|do not charge( a| any)?) restocking\b"}},
    {"id": "response_time", "label": "Promised reply time",
     "all": [r"\b(reply|respond|get back to you|hear (back )?from (us|me)|be in touch|answer)\b", r"\b(within|in)\b"],
     "none": [r"\brefund\b.{0,40}\b(process|appear)"],
     "value": DAYS},
    {"id": "warranty", "label": "Warranty length",
     "all": [r"\bwarranty\b"], "none": [],
     "value": DAYS},
    {"id": "cancellation_notice", "label": "Notice needed to cancel or change before renewal",
     "all": [r"\b(cancel|pause|skip|change)", r"\b(before|at least|prior|notice|ahead)\b", r"\b(renew|billing|charge|next (order|box|shipment|payment))"],
     "none": [],
     "value": DAYS},
    {"id": "access_length", "label": "How long course or product access lasts",
     "all": [r"\baccess\b", r"\b(lifetime|for life|forever|\d+ (month|year|day)s?|\d+-(month|year|day))\b"],
     "none": [r"\b(refund|return|within \d+ (hours|minutes))\b"],
     "value": DAYS,
     "categories": {"lifetime": r"\b(lifetime|for life|forever)\b"}},
    {"id": "free_shipping_threshold", "label": "Free shipping threshold",
     "all": [r"\bfree (shipping|delivery)\b", r"\b(over|above|on orders|when you spend|minimum|or more)\b"],
     "none": [r"\breturn\b"],
     "value": r"([$€£]\s?\d{1,4}(?:\.\d{2})?)()()"},
]

# Words a macro must not contain. Same rule as the refund-policy skill's macros.
MACRO_BANNED = {
    "legal threat": r"\b(legal action|our (lawyer|attorney|solicitor)s?|take you to court|sue\b|debt collect|collections agency)",
    "accusation": r"\b(fraud(ulent)?|abus(e|ing)|scam(mer)?|liar|lying|dishonest)\b",
    "blame": r"\bas (clearly )?(stated|mentioned|explained)\b|\byou (failed|should have|were told|neglected)\b|\bper our policy as\b",
    "dispute fee": r"\b(fee|charge|penalty)\b.{0,40}\b(dispute|chargeback)\b|\b(dispute|chargeback)\b.{0,40}\b(fee|penalty)\b",
    "review request": r"\b(leave|write|post|give)\b.{0,20}\b(review|5[- ]star|five[- ]star)",
    "review change": REVIEW_CHANGE.replace("(?i)", ""),
    "password": r"\b(password|passcode)\s*\**\s*[:=]",
}

FORMATS = [
    {"id": "gorgias_api", "name": "Gorgias REST API JSON (messages)", "bodies": True, "status": "verified", "sources": ["S1", "S2"]},
    {"id": "gorgias_tickets_csv", "name": "Gorgias ticket export CSV", "bodies": False, "status": "verified from real export headers", "sources": ["S3"]},
    {"id": "gorgias_message_csv", "name": "Gorgias \"Export with message content\" CSV", "bodies": True, "status": "UNVERIFIED layout", "sources": ["S3"]},
    {"id": "zendesk_json", "name": "Zendesk JSON export and Ticket Comments API", "bodies": True, "status": "API verified, export comment fields UNVERIFIED", "sources": ["S6", "S7", "S8"]},
    {"id": "helpscout_json", "name": "Help Scout Mailbox API JSON", "bodies": True, "status": "verified", "sources": ["S13", "S14", "S15"]},
    {"id": "intercom_json", "name": "Intercom conversation JSON (REST API)", "bodies": True, "status": "verified, author types partly UNVERIFIED", "sources": ["S19"]},
    {"id": "intercom_text", "name": "Intercom Inbox text export", "bodies": True, "status": "UNVERIFIED layout", "sources": ["S20"]},
    {"id": "mbox", "name": "MBOX mailbox", "bodies": True, "status": "parser verified, Takeout format UNVERIFIED", "sources": ["S24", "S25"]},
    {"id": "transcript", "name": "Text with speaker lines", "bodies": True, "status": "this tool's own format", "sources": []},
    {"id": "paste", "name": "Pasted replies", "bodies": True, "status": "this tool's own format", "sources": []},
    {"id": "csv", "name": "Any CSV with a column mapping", "bodies": True, "status": "this tool's own format", "sources": []},
]

RULES = {
    "checked": CHECKED,
    "tokens": TOKENS,
    "platforms": PLATFORMS,
    "ticket_types": TICKET_TYPES,
    "phrases": PHRASES,
    "bp_checked": BP_CHECKED,
    "best_practices": BEST_PRACTICES,
    "bp_phrases": BP_PHRASES,
    "bp_sources": BP_SOURCES,
    "review_change": REVIEW_CHANGE,
    "fact_topics": FACT_TOPICS,
    "macro_banned": MACRO_BANNED,
    "formats": FORMATS,
    "limits": {
        "small_sample": 20,
        "min_replies_for_macro": 3,
        "max_macros": 10,
        "min_replies_for_policy_fact": 2,
        "holdout": 5,
        "voice_card_max_words": 200,
        "long_reply_words": 150,
        "long_paragraph_words": 60,
        "bp_min_n": 2,
        "confidence": {"high_share": 0.8, "high_n": 10, "medium_share": 0.6},
    },
}


def main():
    if len(sys.argv) != 2:
        sys.stderr.write(__doc__)
        sys.exit(2)
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        json.dump(RULES, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")
    print("Wrote %s (%d platforms, %d ticket types, %d fact topics)" % (
        sys.argv[1], len(PLATFORMS), len(TICKET_TYPES), len(FACT_TOPICS)))


if __name__ == "__main__":
    main()
