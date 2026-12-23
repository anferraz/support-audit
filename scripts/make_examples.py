#!/usr/bin/env python3
"""Write the synthetic exports used by the examples and the evals.

Everything here is invented: the businesses, the customers, the agents and every
message. Emails use .example domains. Phone numbers come from ranges reserved
for fiction (555-01xx in the US, Ofcom's drama ranges in the UK).

Usage: python3 scripts/make_examples.py
Writes examples/*/ input files and evals/fixtures/formats/ and evals/fixtures/pii/.
"""

import csv
import io
import json
import os
import random

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

FIRST = ["Dana", "Ines", "Marcus", "Priyanka", "Tobias", "Leila", "Gareth", "Yuki", "Rosalind", "Emeka", "Carys", "Mateo",
         "Ingrid", "Declan", "Soraya", "Wendell", "Beatrix", "Kwame", "Odalys", "Fintan", "Marguerite", "Anselm", "Tamsin",
         "Ravindra", "Lucinda", "Osvaldo", "Henrietta", "Callum", "Zofia", "Thaddeus", "Mirela", "Cormac", "Anneliese",
         "Jericho", "Philippa", "Lorcan", "Esperanza", "Bartholomew", "Nerys", "Ignatius", "Delphine", "Ruairi", "Calliope",
         "Evander", "Winifred", "Leopold", "Saoirse", "Cassius", "Ottilie", "Barnaby", "Ximena", "Alaric", "Fenella", "Lazarus"]
LAST = ["Whitlock", "Carvalho", "Oyelaran", "Venkataraman", "Lindqvist", "Haddad", "Pryce", "Tanaka", "Ashdown", "Nwosu",
        "Bevan", "Quintero", "Solberg", "Fitzgerald", "Rahimi", "Ackroyd", "Thistlewood", "Boateng", "Zamora", "Gallagher",
        "Delacroix", "Hartigan", "Penhaligon", "Subramanian", "Fairweather", "Benitez", "Crowhurst", "Macallister",
        "Kowalczyk", "Underhill", "Dragomir", "Brannigan", "Vogelsang", "Okonkwo", "Wainwright", "Donnelly", "Villanueva",
        "Greenhalgh", "Llewellyn", "Castellanos", "Beaumont", "Hennessy", "Papadakis", "Strand", "Abernathy", "Kessler",
        "Mulcahy", "Oduya", "Winterbourne", "Fotheringham", "Arroyo", "Eklund", "Trevelyan", "Mbeki"]
STREETS = ["Alder Street", "Quarry Lane", "Fennel Road", "Harbour Way", "Larkspur Avenue", "Mill Court", "Tannery Row",
           "Juniper Drive", "Saltbox Road", "Wren Close"]
CITIES = [("Portland", "OR", "97214"), ("Asheville", "NC", "28801"), ("Duluth", "MN", "55802"), ("Tucson", "AZ", "85701"),
          ("Burlington", "VT", "05401")]
PHONES = ["(415) 555-0142", "503-555-0117", "+1 212 555 0188", "555-0163", "(617) 555-0109", "+44 7700 900123", "020 7946 0321"]


def person(i):
    f, l = FIRST[i % len(FIRST)], LAST[(i * 7 + 3) % len(LAST)]
    return f, l, "%s.%s%d@mail.example" % (f.lower(), l.lower(), 10 + i)


# ------------------------------------------------------------ business 1
# Your Store: a Shopify skincare shop on Gorgias. Three agents.

SM_PRODUCTS = ["Kelp Cleanser", "Sea Fennel Serum", "Tidewater Moisturiser", "Samphire Eye Balm"]

SM_AGENTS = {
    "Maya": {"full": "Maya Okafor", "greet": "Hi {first},", "close": "Best,\nMaya"},
    "Priya": {"full": "Priya Nair", "greet": "Hi {first},", "close": "Best,\nPriya"},
    "Tom": {"full": "Tom Hale", "greet": "Hello {first},", "close": "Kind regards,\nTom\nSupport Team"},
}

SM = {
    "wismo": {
        "subject": ["Where is my order?", "Order not arrived", "Tracking not updating", "Delivery status"],
        "customer": [
            "Hi, I ordered the {product} on the 2nd and it still hasn't arrived. My order number is #SM{order}. Can you tell me where it is?\n\nThanks,\n{first} {last}",
            "Where is my order #SM{order}? The tracking number 1Z999AA1{track} hasn't updated in five days. Please call me on {phone} if that's easier.\n\n{first}",
            "Hello, my parcel says delivered but nothing is here. Order #SM{order}, shipped to {addr}. Can you check?\n\n{first} {last}",
            "I'm still waiting on order #SM{order}. When will it arrive? My email is {email} in case you need it.",
        ],
        "Maya": [
            "Thanks for getting in touch. I've checked order [ORDER] and it left our studio on Monday. Standard delivery takes 3-5 business days, so it should be with you by Friday.\n\nHere's your tracking link: {url}\n\nIf it hasn't arrived by then, just reply to this email and I'll send a replacement.",
            "I'm sorry your order is taking longer than it should. I've looked at the tracking and the parcel is with the courier now. Delivery usually takes 3-5 business days from dispatch.\n\nI'll check on it again on Thursday. If it still hasn't moved, I'll send a new one the same day.\n\nLet me know if anything else comes up.",
            "Thanks for letting me know. The courier has marked it as delivered, so I've opened a trace with them today. That takes up to 2 business days.\n\nIf they can't find it, I'll send a replacement straight away. Just reply here if it turns up in the meantime.",
        ],
        "Priya": [
            "Thanks for your message. Your order shipped on Tuesday and is on its way. Standard delivery takes 3-5 business days.\n\nYou can follow it here: {url}\n\nLet me know if it hasn't arrived by Monday and I'll sort it out.",
            "I'm sorry about the wait. I've checked with the courier and your parcel is at the local depot. It should be delivered within 2 business days.\n\nIf anything changes, just reply to this email and I'll take care of it.",
        ],
        "Tom": [
            "Thank you for reaching out. Your order has been dispatched and is in transit. Please be advised that delivery takes 5-7 business days.\n\nYou can track the parcel here: {url}\n\nPlease do not hesitate to contact us if you require further assistance.",
            "Thank you for contacting us. Unfortunately there has been a delay with the courier. Delivery normally takes 5-7 business days, and we apologize for any inconvenience this may have caused.\n\nWe will monitor the shipment and contact you with an update.",
        ],
    },
    "return_refund": {
        "subject": ["Return request", "Refund please", "Can I return this?", "Return for order"],
        "customer": [
            "Hi, the {product} isn't right for my skin and I'd like to return it. Order #SM{order}. What do I need to do?\n\nThanks,\n{first}",
            "I'd like a refund for order #SM{order}. I've only used it once. My name is {first} {last} and the order was placed with {email}.",
            "Can I send back the {product}? It arrived last week. Do I have to pay for postage? My address is {addr} if you need to send a label.\n\n{first} {last}",
        ],
        "Maya": [
            "No problem at all. You can return anything within 30 days of delivery, opened or not.\n\nI've attached a prepaid return label, so there's no cost to you. Once the parcel is scanned by the courier, I'll refund you and you'll see the refund back on your card within 5 business days.\n\nLet me know if you need anything else.",
            "Thanks for letting me know. I'm sorry it wasn't right for you. Our return window is 30 days from delivery, so you're well within it.\n\nHere's your prepaid return label: {url}\n\nI'll refund the full amount as soon as it's on its way back. Just reply here if you have any questions.",
        ],
        "Priya": [
            "Thanks for your message. That's no trouble. We accept returns within 30 days of delivery.\n\nI've emailed you a prepaid label for the return. Once it's scanned, I'll process the refund, and it will appear on your statement within 5 business days.\n\nLet me know if I can help with anything else.",
            "I'm sorry the {product_l} didn't work out. You have 30 days from delivery to return it, so there's plenty of time.\n\nI'll send the return label today. Your refund will be back on your card within 5 business days of us receiving it.\n\nJust reply to this email if you need a hand.",
        ],
        "Tom": [
            "Thank you for reaching out. As per our policy, returns are accepted within 14 days of delivery. Unfortunately return shipping is at your own expense.\n\nKindly send the item to our returns address and we will process the refund. Please be advised that a refund can take up to 10 business days to appear on your statement.\n\nPlease do not hesitate to contact us if you have further questions.",
            "Thank you for contacting us. Our return window is 14 days from delivery. You will need to pay for the return shipping, as this is not covered.\n\nOnce we receive the item, the refund will be processed. We apologize for any inconvenience.",
        ],
    },
    "damaged_or_wrong": {
        "subject": ["Arrived broken", "Damaged item", "Wrong product sent", "Leaking bottle"],
        "customer": [
            "My {product} arrived cracked and it has leaked all over the box. Order #SM{order}. Photos attached.\n\n{first} {last}\n{phone}",
            "You sent me the wrong item. I ordered the {product} and got something else. Order #SM{order}.\n\nRegards,\n{first}",
            "The pump on the {product} is broken and doesn't work. I bought it two weeks ago, order #SM{order}, card ending in {last4}.",
        ],
        "Maya": [
            "I'm so sorry it arrived like that. That's not the standard we pack to.\n\nI've sent a replacement today by tracked post, and it will be with you within 3 business days. There's no need to send the damaged one back.\n\nLet me know if the new one isn't perfect.",
            "I'm sorry about that, and thanks for the photos. I've sent out the right item this morning. It should arrive within 3 business days.\n\nPlease keep the one you received or pass it on to a friend. Just reply here if anything else is wrong.",
        ],
        "Priya": [
            "I'm really sorry about this. I've arranged a replacement and it ships today. You'll have it within 3 business days.\n\nYou don't need to return the broken one. Let me know when the new one arrives.",
        ],
        "Tom": [
            "Thank you for reaching out. We apologize for any inconvenience caused by the damaged item. We are sorry for the trouble.\n\nKindly return the item to us so that we may inspect it. Once received, a replacement will be dispatched. Please be advised that this can take 5-7 business days.",
        ],
    },
    "cancel_subscription": {
        "subject": ["Cancel my subscription", "Pause subscription", "Stop my refill plan"],
        "customer": [
            "Please cancel my subscription for the {product}. I have too much at home. Account email {email}.\n\n{first}",
            "I want to pause my refill subscription for a couple of months. Is that possible? My next renewal is on the 14th.\n\nThanks,\n{first} {last}",
            "Cancel my subscription please, and stop charging me. Order #SM{order}.",
        ],
        "Maya": [
            "That's done. I've cancelled your subscription and you won't be charged again.\n\nIf you'd like to restart it later, just reply to this email and I'll set it up in a minute.",
            "No problem. I've paused your subscription for two months, and it will start again by itself after that. You can change or cancel up to 3 days before each renewal.\n\nLet me know if you'd like a different date.",
        ],
        "Priya": [
            "I've cancelled your subscription today, so there won't be any more charges.\n\nThanks for being with us. Let me know if I can help with anything else.",
        ],
        "Tom": [
            "Thank you for contacting us. Your subscription has been cancelled. Please be advised that changes must be made at least 5 days before the renewal date.\n\nPlease do not hesitate to contact us should you wish to resubscribe.",
        ],
    },
    "discount_code": {
        "subject": ["Discount code not working", "Promo code problem"],
        "customer": [
            "The discount code WELCOME10 doesn't work at checkout. Can you help?\n\n{first}",
            "I tried to use my promo code and it says invalid. I'm trying to buy the {product}. My email is {email}.",
        ],
        "Maya": [
            "Sorry about that. The code only works on a first order, and I can see you've ordered with us before, which is why checkout rejected it.\n\nI've made you a new one that works on any order: [CODE]. It's valid for 7 days.\n\nLet me know if it gives you any trouble.",
        ],
        "Priya": [
            "Thanks for flagging this. That code expired last week. I've created a fresh one for you and it's valid for 7 days.\n\nJust reply here if it doesn't apply at checkout.",
        ],
        "Tom": [
            "Thank you for reaching out. Unfortunately the code you entered is no longer valid. We are unable to apply discounts to orders at this time.\n\nPlease do not hesitate to contact us if you have further questions.",
        ],
    },
    "product_question": {
        "subject": ["Question about a product", "Is this suitable for sensitive skin?"],
        "customer": [
            "Is the {product} safe for sensitive skin? Does it have any fragrance in it?\n\n{first}",
            "Can I use the {product} with retinol? What do you recommend?\n\nThanks,\n{first} {last}",
        ],
        "Maya": [
            "Good question. Yes, it's fragrance free and we made it with sensitive skin in mind. The full ingredient list is on the product page.\n\nIf you'd like, tell me what else is in your routine and I'll suggest how to fit it in.",
        ],
        "Priya": [
            "Thanks for asking. It's fine to use with retinol. I'd apply it in the morning and keep the retinol for the evening.\n\nLet me know if you have any other questions.",
        ],
        "Tom": [
            "Thank you for your enquiry. The product is suitable for most skin types. Please refer to the product page for the full list of ingredients.\n\nPlease do not hesitate to contact us if you require further assistance.",
        ],
    },
    "billing": {
        "subject": ["Charged twice", "Double charge on my card"],
        "customer": [
            "I've been charged twice for order #SM{order}. Two payments of $48.00 on my card ending in {last4}. Please fix this.\n\n{first} {last}",
            "There's a duplicate charge on my statement. Order #SM{order}. Can you refund one of them? You can reach me on {phone}.",
        ],
        "Maya": [
            "I'm sorry about that. You're right, the payment went through twice. I've refunded the second charge of $48.00 today.\n\nYou'll see the refund back on your card within 5 business days. Just reply here if it hasn't shown up by then.",
        ],
        "Priya": [
            "I'm sorry for the mix-up. I've refunded the duplicate payment just now, and it will appear on your statement within 5 business days.\n\nLet me know if you don't see it.",
        ],
        "Tom": [
            "Thank you for reaching out. We apologize for any inconvenience. The duplicate charge has been refunded. Please be advised that a refund can take up to 10 business days to appear on your statement.",
        ],
    },
    "order_change": {
        "subject": ["Change delivery address", "Wrong address on my order"],
        "customer": [
            "I put the wrong address on order #SM{order}. It should go to {addr}. Can you change it?\n\n{first}",
        ],
        "Maya": [
            "Caught it in time. I've updated the address on your order and it ships tomorrow.\n\nLet me know if anything else needs changing.",
        ],
        "Priya": [
            "Thanks for letting me know so quickly. I've corrected the address and your order will ship today.\n\nJust reply here if you spot anything else.",
        ],
        "Tom": [
            "Thank you for contacting us. The address has been updated. Please be advised that we are unable to make changes once an order has been dispatched.",
        ],
    },
    "dispute": {
        "subject": ["No reply, going to my bank"],
        "customer": [
            "I've emailed twice about order #SM{order} and heard nothing. If I don't get my money back today I'm going to contact my bank and dispute the charge.\n\n{first} {last}",
        ],
        "Maya": [
            "I'm sorry nobody answered you sooner. That's on us.\n\nI've refunded your order in full just now. You'll see the refund back on your card within 5 business days, and I've emailed you the confirmation.\n\nIf anything about it doesn't look right, just reply here and I'll fix it today.",
        ],
    },
}

SM_PLAN = [("wismo", 17), ("return_refund", 9), ("damaged_or_wrong", 6), ("cancel_subscription", 5), ("discount_code", 4),
           ("product_question", 3), ("billing", 3), ("order_change", 2), ("dispute", 1)]
SM_AGENT_CYCLE = ["Maya", "Priya", "Maya", "Tom", "Maya", "Priya", "Tom", "Maya", "Priya", "Maya"]

# ------------------------------------------------------------ business 2
# Your Academy: an online weaving course business on Help Scout. Two people.

LA_AGENTS = {
    "Bex": {"full": "Bex Arden", "greet": "Hey {first}!", "close": "Cheers,\nBex"},
    "Joss": {"full": "Joss Merrow", "greet": "Hey {first},", "close": "Cheers,\nJoss"},
}
LA_PRODUCTS = ["Rigid Heddle Basics", "Tapestry Weaving Foundations", "Loom Setup Masterclass"]

LA = {
    "access_login": {
        "subject": ["Can't log in", "No access to my course", "Login link not working"],
        "customer": [
            "I bought {product} yesterday and I can't log in. The password reset link doesn't work. I paid with {email}.\n\n{first} {last}",
            "Hi, I never got my login details for {product}. Order {order}. Can you resend them?\n\nThanks,\n{first}",
            "The videos in module 3 won't load for me. I've tried two browsers. My account is under {email}.",
        ],
        "Bex": [
            "Sorry about that! Your account was set up under a different email, which is why the reset didn't arrive. I've moved it to the address you wrote from and sent a fresh login link.\n\nIt works for 24 hours. If it gives you any trouble, hit reply and I'll get you in myself.",
            "Thanks for flagging this! I've just resent your login details. Check your spam folder too, because our emails sometimes land there.\n\nYou get lifetime access to the course, so there's no rush. Hit reply if the link doesn't show up within 10 minutes.",
            "Ugh, sorry the videos are playing up! We had a hiccup with our video host this morning and it's fixed now. Give the page a refresh and you should be good.\n\nHit reply if module 3 still won't load and I'll dig in.",
        ],
        "Joss": [
            "Sorry for the runaround. I've reset your password and sent a new login link, which works for 24 hours.\n\nYou keep access to the course for 12 months from purchase, so you've got plenty of time. Hit reply if you get stuck.",
            "Thanks for the heads up. I've resent your login details to this address. Give it 10 minutes and check spam as well.\n\nHit reply if nothing arrives and I'll sort it.",
        ],
    },
    "return_refund": {
        "subject": ["Refund request", "Course isn't for me", "Can I get my money back?"],
        "customer": [
            "I signed up for {product} last week but it's too advanced for me. Can I get a refund? Order {order}.\n\n{first} {last}",
            "I'd like a refund please. I haven't watched any lessons yet. I paid $149.00 on the card ending in {last4}.\n\n{first}",
            "Is there a money back guarantee on {product}? I bought it on the 3rd. You can call me on {phone}.",
        ],
        "Bex": [
            "No worries at all! We have a 14-day money-back guarantee and you're inside it, so I've refunded you in full.\n\nYou'll see it back on your card within 5 business days. If you ever want to try the beginner course instead, hit reply and I'll point you to the right one.",
            "Totally fine! I've refunded the $149.00 just now under our 14-day money-back guarantee. It'll be back on your card within 5 business days.\n\nHit reply if it hasn't shown up by then.",
        ],
        "Joss": [
            "No problem. You're covered by our 30-day money-back guarantee, so I've sent the refund today.\n\nIt should be back on your card within 5 business days. Hit reply if you don't see it.",
            "Sure thing. Refunds are available within 30 days of purchase, and you're well inside that. I've processed yours now.\n\nYou'll see it back on your card within 5 business days.",
        ],
    },
    "billing": {
        "subject": ["Charged twice for the course", "Need an invoice"],
        "customer": [
            "I was charged twice for {product}. Two payments of $149.00. Order {order}. Please refund one.\n\n{first} {last}",
            "I need an invoice with my company details for {product}. Please send a copy to {email}.",
        ],
        "Bex": [
            "So sorry about that! The checkout hiccuped and took the payment twice. I've refunded the extra $149.00 and it'll be back on your card within 5 business days.\n\nHit reply if you don't see it by then.",
            "No problem! I've attached the invoice to this email with the details you gave me.\n\nHit reply if anything on it needs changing.",
        ],
        "Joss": [
            "Sorry about that. The payment went through twice, so I've refunded the extra $149.00. It should be back on your card within 5 business days.\n\nHit reply if you don't see it.",
            "Thanks for getting in touch. I've attached the invoice to this email with the details you gave me.\n\nHit reply if anything on it needs changing.",
        ],
    },
    "product_question": {
        "subject": ["Which course should I start with?", "Question before I buy"],
        "customer": [
            "Which course do you recommend for a complete beginner? I have a small rigid heddle loom.\n\n{first}",
            "Is {product} suitable if I've never used a loom? What's included?\n\nThanks,\n{first} {last}",
        ],
        "Bex": [
            "Great question! Start with Rigid Heddle Basics. It assumes you've never touched a loom and walks you through your first scarf in 6 lessons.\n\nHit reply if you want help picking yarn for it.",
        ],
        "Joss": [
            "Good question. Yes, it starts from zero. You get 6 lessons, the pattern files and a yarn guide.\n\nHit reply if you'd like a look at the first lesson before you buy.",
        ],
    },
    "discount_code": {
        "subject": ["Discount code question"],
        "customer": [
            "My discount code from the newsletter won't apply at checkout for {product}. It says invalid.\n\n{first}",
        ],
        "Bex": [
            "Sorry about that! That code ran out on Sunday. I've made you a new one that's good for 7 days, and I've sent it to this address.\n\nHit reply if checkout still complains.",
        ],
        "Joss": [
            "Thanks for telling me. The newsletter code expired at the weekend. I've sent you a fresh one, valid for 7 days.\n\nHit reply if it doesn't apply.",
        ],
    },
}
LA_PLAN = [("access_login", 10), ("return_refund", 8), ("billing", 3), ("product_question", 4), ("discount_code", 3)]
LA_AGENT_CYCLE = ["Bex", "Joss", "Bex", "Bex", "Joss"]


def build_tickets(spec, plan, agents, cycle, products, seed, id_start, order_fmt, align=False):
    rnd = random.Random(seed)
    tickets = []
    slots = []
    for ty, n in plan:
        slots += [ty] * n
    rnd.shuffle(slots)
    use = {}
    for i, ty in enumerate(slots):
        f, l, em = person(i + seed)
        ag = cycle[i % len(cycle)]
        if ag not in spec[ty]:
            ag = [a for a in agents if a in spec[ty]][0]
        k = use.get((ty, "c"), 0)
        use[(ty, "c")] = k + 1
        cust_t = spec[ty]["customer"][k % len(spec[ty]["customer"])]
        k2 = use.get((ty, ag), 0)
        use[(ty, ag)] = k2 + 1
        reply_t = spec[ty][ag][(k if align else k2) % len(spec[ty][ag])]
        product = products[i % len(products)]
        street = "%d %s" % (12 + i * 7, STREETS[i % len(STREETS)])
        city = CITIES[i % len(CITIES)]
        vals = {"first": f, "last": l, "email": em, "product": product, "product_l": product.lower(),
                "order": order_fmt % (48000 + i * 37), "track": "%08d" % (20564000 + i * 913),
                "phone": PHONES[i % len(PHONES)], "addr": "%s, %s, %s %s" % (street, city[0], city[1], city[2]),
                "last4": "%04d" % (4242 + i * 111 if i else 4242), "url": "https://track.courier.example/t/%s" % ("%08d" % (20564000 + i * 913))}
        body = reply_t.format(**vals).replace("[ORDER]", "#SM" + vals["order"]).replace("[CODE]", "THANKYOU%d" % (10 + i % 5))
        a = agents[ag]
        reply = "%s\n\n%s\n\n%s" % (a["greet"].format(first=f), body, a["close"])
        day = 1 + (i * 3) % 27
        t = {"id": id_start + i * 13, "type": ty, "subject": spec[ty]["subject"][k % len(spec[ty]["subject"])],
             "customer": {"first": f, "last": l, "email": em},
             "agent": {"first": ag, "full": a["full"], "email": "%s@%s" % (ag.lower(), "team.example")},
             "created": "2026-11-%02dT%02d:%02d:00+00:00" % (day, 8 + i % 9, (i * 7) % 60),
             "messages": [("customer", cust_t.format(**vals)), ("agent", reply)]}
        if i % 11 == 4:
            t["messages"].insert(1, ("note", "Checked with the warehouse. %s %s confirmed by phone on %s." % (f, l, vals["phone"])))
        if i % 9 == 5:
            t["messages"].append(("customer", "Thank you %s, that's great.\n\n%s" % (ag, f)))
        tickets.append(t)
    return tickets


# ------------------------------------------------------------- renderers

def gorgias_api(tickets, flat=False):
    out, mid = [], 900000
    msgs_flat = []
    for t in tickets:
        cu, ag = t["customer"], t["agent"]
        msgs = []
        for n, (role, text) in enumerate(t["messages"]):
            mid += 1
            from_agent = role != "customer"
            s = ({"id": 70, "email": ag["email"], "name": ag["full"], "firstname": ag["first"], "lastname": ag["full"].split()[-1]}
                 if from_agent else {"id": 5000 + t["id"] % 997, "email": cu["email"], "name": "%s %s" % (cu["first"], cu["last"]),
                                     "firstname": cu["first"], "lastname": cu["last"]})
            html = "".join("<div>%s</div>" % p.replace("\n", "<br>") for p in text.split("\n\n"))
            m = {"id": mid, "ticket_id": t["id"], "channel": "email", "via": "helpdesk" if from_agent else "email",
                 "from_agent": from_agent, "public": role != "note", "subject": t["subject"],
                 "body_text": text, "body_html": html, "stripped_text": text, "sender": s,
                 "created_datetime": t["created"][:17] + "%02d+00:00" % n}
            msgs.append(m)
            msgs_flat.append(m)
        out.append({"id": t["id"], "channel": "email", "via": "email", "status": "closed", "subject": t["subject"],
                    "created_datetime": t["created"], "customer": {"id": 5000 + t["id"] % 997, "email": cu["email"],
                                                                   "name": "%s %s" % (cu["first"], cu["last"])},
                    "assignee_user": {"id": 70, "email": ag["email"], "name": ag["full"]},
                    "tags": [{"name": t["type"].replace("_", "-")}], "messages": msgs})
    if flat:
        return {"object": "list", "uri": "/api/messages", "data": msgs_flat,
                "meta": {"prev_cursor": None, "next_cursor": None, "total_resources": None}}
    return out


GORGIAS_BASE = ["Ticket id", "Tags", "Channel", "Priority", "Last used integration name", "Last used integration type",
                "Created by an agent", "Subject", "Creation date", "Closed date", "Survey score", "Survey replied date",
                "Assignee name", "Assignee email", "Customer email", "Customer name", "First response time (s)",
                "Resolution time (s)", "Number of agent messages", "Number of customer messages", "Ticket URL"]
# Four layouts seen in real ticket exports: the custom-field columns differ per account, in number and order.
GORGIAS_VARIANTS = {
    "a": ["Ticket Field: Call status", "Ticket Field: Managed sentiment", "Ticket Field: AI Intent", "Ticket Field: Contact reason",
          "Ticket Field: Product", "Ticket Field: Resolution", "Customer Field: Customer Type"],
    "b": ["Ticket Field: AI Intent", "Ticket Field: Contact reason", "Ticket Field: Product", "Ticket Field: Resolution",
          "Ticket Field: Managed sentiment", "Ticket Field: Call status", "Customer Field: Customer Type"],
    "c": ["Ticket Field: AI Intent", "Ticket Field: Contact reason", "Ticket Field: Product", "Ticket Field: Resolution",
          "Ticket Field: Managed sentiment", "Ticket Field: Call status", "Ticket Field: AI Agent Outcome",
          "Ticket Field: AI Agent Sales Opportunity", "Ticket Field: AI Agent Sales Discount", "Customer Field: Customer Type"],
    "d": ["Customer Field: Customer Type"],
}
REASON = {"wismo": "Shipping::Status", "return_refund": "Return::Request", "damaged_or_wrong": "Order::Damaged",
          "cancel_subscription": "Subscription::Cancel", "discount_code": "Promotion::Code", "product_question": "Product::Question",
          "billing": "Billing::Double charge", "order_change": "Order::Edit", "dispute": "Billing::Dispute",
          "access_login": "Account::Login"}


def gorgias_csv(tickets, variant, products):
    cols = GORGIAS_BASE + GORGIAS_VARIANTS[variant]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(cols)
    for i, t in enumerate(tickets):
        cu, ag = t["customer"], t["agent"]
        row = {
            "Ticket id": t["id"], "Tags": ", ".join([t["type"].replace("_", "-")] + (["vip"] if i % 6 == 0 else [])),
            "Channel": "email", "Priority": "normal", "Last used integration name": "support inbox",
            "Last used integration type": "email", "Created by an agent": "false", "Subject": t["subject"],
            "Creation date": t["created"][:19].replace("T", " "), "Closed date": t["created"][:11].replace("T", " ") + "18:30:00",
            "Survey score": (5 if i % 4 == 0 else ""), "Survey replied date": "", "Assignee name": ag["full"],
            "Assignee email": ag["email"], "Customer email": cu["email"], "Customer name": "%s %s" % (cu["first"], cu["last"]),
            "First response time (s)": 600 + i * 240, "Resolution time (s)": 4000 + i * 700,
            "Number of agent messages": sum(1 for r, _ in t["messages"] if r == "agent"),
            "Number of customer messages": sum(1 for r, _ in t["messages"] if r == "customer"),
            "Ticket URL": "https://helpdesk.example/app/ticket/%d" % t["id"],
            "Ticket Field: Call status": "", "Ticket Field: Managed sentiment": "Negative" if t["type"] in ("dispute", "damaged_or_wrong") else "Neutral",
            "Ticket Field: AI Intent": REASON[t["type"]].split("::")[0], "Ticket Field: Contact reason": REASON[t["type"]],
            "Ticket Field: Product": products[i % len(products)], "Ticket Field: Resolution": "Resolved",
            "Ticket Field: AI Agent Outcome": "Handover", "Ticket Field: AI Agent Sales Opportunity": "",
            "Ticket Field: AI Agent Sales Discount": "", "Customer Field: Customer Type": "Returning" if i % 3 else "New",
        }
        w.writerow([row[c] for c in cols])
    return buf.getvalue()


def zendesk_ndjson(tickets):
    lines = []
    for t in tickets:
        cu, ag = t["customer"], t["agent"]
        rid, aid = 30000 + t["id"] % 997, 20001
        comments = []
        for n, (role, text) in enumerate(t["messages"]):
            comments.append({"id": t["id"] * 10 + n, "type": "Comment", "author_id": rid if role == "customer" else aid,
                             "body": text, "html_body": "<div class=\"zd-comment\"><p>%s</p></div>" % text.replace("\n\n", "</p><p>").replace("\n", "<br>"),
                             "plain_body": text, "public": role != "note",
                             "created_at": t["created"][:17] + "%02dZ" % n, "metadata": {"via": {"channel": "email"}},
                             "via": {"channel": "email"}, "attachments": []})
        lines.append(json.dumps({"id": t["id"], "subject": t["subject"], "raw_subject": t["subject"], "status": "closed",
                                 "created_at": t["created"][:19] + "Z", "requester_id": rid, "assignee_id": aid,
                                 "requester": {"id": rid, "name": "%s %s" % (cu["first"], cu["last"]), "email": cu["email"], "role": "end-user"},
                                 "assignee": {"id": aid, "name": ag["full"], "email": ag["email"], "role": "agent"},
                                 "via": {"channel": "email"}, "tags": [t["type"]], "comments": comments}))
    return "\n".join(lines) + "\n"


def helpscout_json(tickets):
    convs = []
    for t in tickets:
        cu, ag = t["customer"], t["agent"]
        threads = []
        for n, (role, text) in enumerate(t["messages"]):
            by = ({"id": 9, "type": "user", "first": ag["first"], "last": ag["full"].split()[-1], "email": ag["email"]}
                  if role != "customer" else {"id": 400 + t["id"] % 97, "type": "customer", "first": cu["first"], "last": cu["last"], "email": cu["email"]})
            threads.append({"id": t["id"] * 10 + n, "type": {"customer": "customer", "agent": "message", "note": "note"}[role],
                            "status": "active", "state": "published", "body": "<p>%s</p>" % text.replace("\n\n", "</p><p>").replace("\n", "<br />"),
                            "source": {"type": "email", "via": "customer" if role == "customer" else "user"},
                            "createdBy": by, "createdAt": t["created"][:17] + "%02dZ" % n})
        threads.append({"id": t["id"] * 10 + 9, "type": "lineitem", "status": "closed", "state": "published", "action": {"type": "default", "text": "closed"},
                        "createdBy": {"id": 9, "type": "user", "first": ag["first"], "last": ag["full"].split()[-1]}, "createdAt": t["created"][:17] + "59Z"})
        convs.append({"id": t["id"], "number": t["id"] % 10000, "status": "closed", "state": "published", "subject": t["subject"],
                      "mailboxId": 85, "createdAt": t["created"][:19] + "Z",
                      "primaryCustomer": {"id": 400 + t["id"] % 97, "type": "customer", "first": cu["first"], "last": cu["last"], "email": cu["email"]},
                      "assignee": {"id": 9, "first": ag["first"], "last": ag["full"].split()[-1], "email": ag["email"]},
                      "source": {"type": "email", "via": "customer"}, "tags": [{"id": 1, "tag": t["type"]}],
                      "_embedded": {"threads": list(reversed(threads))}})
    return {"_embedded": {"conversations": convs}, "_links": {"self": {"href": "https://api.helpscout.example/v3/conversations"}}}


def intercom_json(tickets):
    out = []
    for t in tickets:
        cu, ag = t["customer"], t["agent"]
        ts = 1793000000 + (t["id"] % 5000) * 60
        parts = []
        first = t["messages"][0]
        for n, (role, text) in enumerate(t["messages"][1:], 1):
            author = ({"type": "admin", "id": "991", "name": ag["full"], "email": ag["email"]} if role != "customer"
                      else {"type": "user", "id": "c%d" % t["id"], "name": "%s %s" % (cu["first"], cu["last"]), "email": cu["email"]})
            parts.append({"type": "conversation_part", "id": "%d%d" % (t["id"], n), "part_type": "note" if role == "note" else "comment",
                          "body": "<p>%s</p>" % text.replace("\n\n", "</p><p>").replace("\n", "<br>"), "created_at": ts + n * 600, "author": author})
        parts.append({"type": "conversation_part", "id": "%d9" % t["id"], "part_type": "close", "body": None, "created_at": ts + 9000,
                      "author": {"type": "admin", "id": "991", "name": ag["full"], "email": ag["email"]}})
        parts.append({"type": "conversation_part", "id": "%d8" % t["id"], "part_type": "comment", "body": "<p>Was this helpful?</p>",
                      "created_at": ts + 9100, "author": {"type": "bot", "id": "1", "name": "Bot"}})
        out.append({"type": "conversation", "id": str(t["id"]), "created_at": ts, "updated_at": ts + 9000, "state": "closed",
                    "admin_assignee_id": 991,
                    "source": {"type": "email", "id": "s%d" % t["id"], "subject": "<p>%s</p>" % t["subject"],
                               "body": "<p>%s</p>" % first[1].replace("\n\n", "</p><p>").replace("\n", "<br>"),
                               "author": {"type": "user", "id": "c%d" % t["id"], "name": "%s %s" % (cu["first"], cu["last"]), "email": cu["email"]}},
                    "conversation_parts": {"type": "conversation_part.list", "total_count": len(parts), "conversation_parts": parts}})
    return {"type": "conversation.list", "conversations": out}


def mbox_text(tickets, agent_domain="team.example"):
    out = []
    for t in tickets:
        cu, ag = t["customer"], t["agent"]
        prev = None
        n = 0
        for role, text in t["messages"]:
            if role == "note":
                continue
            n += 1
            mid = "<%d.%d@mail.example>" % (t["id"], n)
            frm = ("%s <%s>" % (ag["full"], ag["email"])) if role == "agent" else ("%s %s <%s>" % (cu["first"], cu["last"], cu["email"]))
            to = ("%s <%s>" % (ag["full"], ag["email"])) if role != "agent" else ("%s %s <%s>" % (cu["first"], cu["last"], cu["email"]))
            day = int(t["created"][8:10])
            head = ["From sender@mail.example Mon Nov %2d 10:%02d:00 2026" % (day, n),
                    "From: %s" % frm, "To: %s" % to, "Subject: %s%s" % ("Re: " if n > 1 else "", t["subject"]),
                    "Date: %s, %02d Nov 2026 10:%02d:00 +0000" % (["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][day % 7], day, n),
                    "Message-ID: %s" % mid, "X-Gmail-Labels: Inbox,Support", "Content-Type: text/plain; charset=\"utf-8\""]
            if prev:
                head += ["In-Reply-To: %s" % prev, "References: %s" % prev]
            body = text
            if n > 1:
                body += "\n\nOn Mon, 2 Nov 2026 at 09:00, someone wrote:\n> earlier message quoted here\n> with a second line"
            body = "\n".join((">" + l) if l.startswith("From ") else l for l in body.split("\n"))
            out.append("\n".join(head) + "\n\n" + body + "\n")
            prev = mid
    return "\n".join(out)


def transcript_text(tickets):
    out = []
    for t in tickets:
        lines = []
        for role, text in t["messages"]:
            if role == "note":
                continue
            lines.append("%s: %s" % ("Customer" if role == "customer" else "Agent (%s)" % t["agent"]["first"], text))
        out.append("\n".join(lines))
    return "\n---\n".join(out) + "\n"


def named_transcript_text(tickets):
    out = []
    for t in tickets:
        lines = []
        for n, (role, text) in enumerate(t["messages"]):
            if role == "note":
                continue
            who = t["agent"]["full"] if role == "agent" else "%s %s" % (t["customer"]["first"], t["customer"]["last"])
            lines.append("[10:%02d AM] %s: %s" % (n * 4, who, text))
        out.append("\n".join(lines))
    return "\n===\n".join(out) + "\n"


def paste_text(tickets):
    return "\n---\n".join(text for t in tickets for role, text in t["messages"] if role == "agent") + "\n"


def csv_wide(tickets):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["Case", "Opened", "Topic", "Contact", "Contact email", "Question", "Answer", "Handled by"])
    for t in tickets:
        cust = "\n\n".join(x for r, x in t["messages"] if r == "customer")
        rep = "\n\n".join(x for r, x in t["messages"] if r == "agent")
        w.writerow([t["id"], t["created"][:10], t["subject"], "%s %s" % (t["customer"]["first"], t["customer"]["last"]),
                    t["customer"]["email"], cust, rep, t["agent"]["full"]])
    return buf.getvalue()


def csv_long(tickets):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\n")
    w.writerow(["conversation_id", "created_at", "sender_type", "sender", "message"])
    for t in tickets:
        for role, text in t["messages"]:
            if role == "note":
                continue
            who = t["agent"]["full"] if role == "agent" else "%s %s" % (t["customer"]["first"], t["customer"]["last"])
            w.writerow([t["id"], t["created"][:10], "agent" if role == "agent" else "customer", who, text])
    return buf.getvalue()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=1) + "\n"


def counts(tickets, notes=True, customers=True):
    return {"tickets": len(tickets),
            "agent_replies": sum(1 for t in tickets for r, _ in t["messages"] if r == "agent"),
            "customer_messages": sum(1 for t in tickets for r, _ in t["messages"] if r == "customer") if customers else 0,
            "internal_notes": sum(1 for t in tickets for r, _ in t["messages"] if r == "note") if notes else 0}


# -------------------------------------------------------------- PII set

PII_TICKETS = [
    {"ticket_id": "88231", "source_format": "csv", "subject": "Order #QF-20931 for Oswin Thackeray",
     "customer": {"name": "Oswin Thackeray", "email": "oswin.thackeray77@postbox.example"},
     "agent": {"name": "Hollis Varga", "email": "hollis@quillfeather.example"},
     "tags": ["vip", "oswin-callback"],
     "messages": [
         {"role": "customer", "public": True, "author_name": "Oswin Thackeray", "author_email": "oswin.thackeray77@postbox.example",
          "text": "Hello,\n\nMy order #QF-20931 hasn't arrived. Tracking number 1Z999AA10123456784 shows nothing. "
                  "Please ship to 4417 Bramblewick Lane, Apt 12B, Asheville, NC 28801 instead. "
                  "You can ring me on (415) 555-0142 or +44 7700 900461, or write to o.thackeray@workmail.example. "
                  "I paid with the Visa ending in 4242, full number 4111 1111 1111 1111. "
                  "My wife Perpetua placed the order from 203.0.113.7 and her date of birth is 03/14/1987 for the age check.\n\n"
                  "Regards,\nOswin Thackeray\nThackeray & Daughters Joinery"},
         {"role": "agent", "public": True, "author_name": "Hollis Varga", "author_email": "hollis@quillfeather.example",
          "text": "Hi Oswin,\n\nThanks for your message. I've updated the address on order #QF-20931 and resent it today. "
                  "Delivery takes 3-5 business days and your Fountain Pen Kit will arrive by 12/18/2026. "
                  "I've refunded the $12.50 postage to your card, and you have 30 days to return it. "
                  "The new tracking link is https://track.courier.example/t/1Z999AA10123456784?email=oswin.thackeray77@postbox.example\n\n"
                  "Best,\nHollis Varga\nQuillfeather Support"},
         {"role": "agent", "public": False, "author_name": "Hollis Varga",
          "text": "Internal: customer Oswin Thackeray called from 415-555-0142, verified last four 4242."},
     ]},
    {"ticket_id": "88232", "source_format": "csv", "subject": "Refund",
     "customer": {"name": "", "email": ""},
     "agent": {"name": "Hollis Varga", "email": "hollis@quillfeather.example"},
     "messages": [
         {"role": "customer", "public": True, "author_name": "", "author_email": "",
          "text": "hi this is Marisol Etxeberria, I spoke to Hollis yesterday. my name is on the account as M Etxeberria. "
                  "Refund to IBAN GB29 NWBK 6016 1331 9268 19 please, reference REF8841207X. "
                  "Postcode is SW1A 2AA and my SSN is 078-05-1120 if you need it. Customer number 5550199881.\n\nthanks\nMarisol"},
         {"role": "agent", "public": True, "author_name": "Hollis Varga",
          "text": "Hi Marisol,\n\nI'm sorry for the delay. I've sent the refund of $64.00 today and it will reach you within 5 business days. "
                  "Will you let me know when it arrives? Our 2026 catalogue is out on Monday, and the Fountain Pen Kit is 10% off until 9am Friday.\n\n"
                  "Best,\nHollis"},
     ]},
    {"ticket_id": "88233", "source_format": "csv", "subject": "Gift for Grace",
     "customer": {"name": "Grace Will", "email": "gwill@postbox.example"},
     "agent": {"name": "Hollis Varga"},
     "messages": [
         {"role": "customer", "public": True, "author_name": "Grace Will",
          "text": "Can you add a note for my niece Clementine? I will pay extra. Call 020 7946 0958.\n\nGrace"},
         {"role": "agent", "public": True, "author_name": "Hollis Varga",
          "text": "Hi Grace,\n\nOf course. I will add the note to your order and it will ship on Tuesday. May I suggest the gift wrap as well? It is $4.00.\n\nBest,\nHollis"},
     ]},
]

PII_PLANTED = {
    "must_not_survive": [
        "Oswin", "Thackeray", "oswin.thackeray77@postbox.example", "o.thackeray@workmail.example", "QF-20931",
        "1Z999AA10123456784", "4417 Bramblewick Lane", "Bramblewick", "Apt 12B", "28801", "(415) 555-0142", "415-555-0142",
        "+44 7700 900461", "7700", "4242", "4111 1111 1111 1111", "4111", "Perpetua", "203.0.113.7", "03/14/1987",
        "Varga", "Marisol", "Etxeberria", "GB29 NWBK 6016 1331 9268 19", "NWBK", "REF8841207X", "SW1A 2AA", "078-05-1120",
        "5550199881", "track.courier.example", "Grace", "Clementine", "020 7946 0958", "88231", "88232", "postbox.example",
        "Internal:", "gwill",
    ],
    "must_survive": [
        "3-5 business days", "12/18/2026", "$12.50", "30 days", "$64.00", "5 business days", "2026", "10%", "9am",
        "Monday", "Friday", "Tuesday", "$4.00", "Fountain Pen Kit", "Quillfeather", "Hollis", "I will add the note",
        "Thanks for your message", "I'm sorry for the delay",
    ],
    "keep": "Quillfeather,Fountain Pen Kit",
    "expect_masked_at_least": {"EMAIL": 1, "PHONE": 3, "ORDER_NO": 2, "TRACKING_NO": 1, "ADDRESS": 1, "CARD": 1, "CARD_LAST4": 1,
                               "NAME": 6, "IP": 1, "DOB": 1, "IBAN": 1, "URL": 1, "POSTCODE": 1, "ID_NUMBER": 1},
}


def main():
    # example 1
    sm = build_tickets(SM, SM_PLAN, SM_AGENTS, SM_AGENT_CYCLE, SM_PRODUCTS, 7, 418200, "%d")
    d = os.path.join(ROOT, "evals", "fixtures", "voice-examples", "store")
    write(os.path.join(d, "input", "gorgias-messages.json"), dump(gorgias_api(sm)))
    write(os.path.join(d, "input", "gorgias-tickets.csv"), gorgias_csv(sm, "b", SM_PRODUCTS))
    write(os.path.join(d, "input", "profile.json"), dump({
        "business": {"name": "Your Store", "support_email": "hello@yourstore.example", "website": "https://yourstore.example",
                     "policy_url": "https://yourstore.example/returns", "reply_time": "1 business day"},
        "product_types": ["physical", "subscription"], "markets": ["us"], "platform": "shopify",
        "refund_window_days": 30, "refund_window_counts_from": "delivery",
        "refund_conditions": "Opened or unopened, within 30 days of delivery.", "return_shipping_paid_by": "business",
        "immediate_digital_access": False, "free_trial": False,
        "current_practice": "Agents send a prepaid label and refund when the parcel is scanned."}))
    # example 2
    la = build_tickets(LA, LA_PLAN, LA_AGENTS, LA_AGENT_CYCLE, LA_PRODUCTS, 23, 7100, "LA-%d", align=True)
    d2 = os.path.join(ROOT, "evals", "fixtures", "voice-examples", "academy")
    write(os.path.join(d2, "input", "helpscout-conversations.json"), dump(helpscout_json(la)))

    # format fixtures: the same twelve tickets in every layout
    base = sm[:12]
    f = os.path.join(ROOT, "evals", "fixtures", "formats")
    write(os.path.join(f, "gorgias-tickets-with-messages.json"), dump(gorgias_api(base)))
    write(os.path.join(f, "gorgias-messages-list.json"), dump(gorgias_api(base, flat=True)))
    write(os.path.join(f, "gorgias-tickets.jsonl"), "\n".join(json.dumps(x) for x in gorgias_api(base)) + "\n")
    for v in sorted(GORGIAS_VARIANTS):
        write(os.path.join(f, "gorgias-ticket-export-%s.csv" % v), gorgias_csv(base, v, SM_PRODUCTS))
    write(os.path.join(f, "zendesk-export.json"), zendesk_ndjson(base))
    write(os.path.join(f, "helpscout-conversations.json"), dump(helpscout_json(base)))
    write(os.path.join(f, "intercom-conversations.json"), dump(intercom_json(base)))
    write(os.path.join(f, "mailbox.mbox"), mbox_text(base))
    write(os.path.join(f, "transcript.txt"), transcript_text(base))
    write(os.path.join(f, "transcript-named.txt"), named_transcript_text(base))
    write(os.path.join(f, "pasted-replies.txt"), paste_text(base))
    write(os.path.join(f, "generic-wide.csv"), csv_wide(base))
    write(os.path.join(f, "generic-long-semicolon.csv"), csv_long(base))
    full = counts(base)
    nonotes = counts(base, notes=False)
    agent_names = ",".join(sorted(set(t["agent"]["full"] for t in base)))
    exp = {
        "first_reply_contains": base[0]["messages"][-1][1].split("\n\n")[1][:60] if base[0]["messages"][-1][0] == "agent" else
        [x for r, x in base[0]["messages"] if r == "agent"][0].split("\n\n")[1][:60],
        "cases": [
            {"file": "gorgias-tickets-with-messages.json", "format": "gorgias_api", "expect": full},
            {"file": "gorgias-messages-list.json", "format": "gorgias_api", "expect": full},
            {"file": "gorgias-tickets.jsonl", "format": "gorgias_api", "expect": full},
            {"file": "zendesk-export.json", "format": "zendesk_json", "expect": full},
            {"file": "helpscout-conversations.json", "format": "helpscout_json", "expect": full},
            {"file": "intercom-conversations.json", "format": "intercom_json", "expect": full},
            {"file": "mailbox.mbox", "format": "mbox", "args": ["--agent-domain", "team.example"], "expect": nonotes},
            {"file": "transcript.txt", "format": "transcript", "expect": nonotes},
            {"file": "transcript-named.txt", "format": "transcript", "args": ["--agent-names", agent_names], "expect": nonotes},
            {"file": "pasted-replies.txt", "format": "paste", "expect": {"tickets": nonotes["agent_replies"], "agent_replies": nonotes["agent_replies"], "customer_messages": 0, "internal_notes": 0}},
            {"file": "generic-wide.csv", "format": "csv", "args": ["--map", "ticket_id=Case", "--map", "customer_message=Question", "--map", "agent_reply=Answer", "--map", "agent_name=Handled by", "--map", "customer_name=Contact", "--map", "customer_email=Contact email", "--map", "subject=Topic"],
             "expect": {"tickets": len(base), "agent_replies": len(base), "customer_messages": len(base), "internal_notes": 0}},
            {"file": "generic-long-semicolon.csv", "format": "csv", "args": ["--map", "body=message", "--map", "role=sender_type", "--map", "author_name=sender", "--map", "ticket_id=conversation_id"], "expect": nonotes},
        ],
        "gorgias_ticket_csv": [{"file": "gorgias-ticket-export-%s.csv" % v, "tickets": len(base), "custom_fields": len(GORGIAS_VARIANTS[v]),
                                "has_contact_reason": "Ticket Field: Contact reason" in GORGIAS_VARIANTS[v]} for v in sorted(GORGIAS_VARIANTS)],
    }
    write(os.path.join(f, "expected.json"), dump(exp))

    p = os.path.join(ROOT, "evals", "fixtures", "pii")
    write(os.path.join(p, "tickets.raw.jsonl"), "\n".join(json.dumps(t, ensure_ascii=False) for t in PII_TICKETS) + "\n")
    write(os.path.join(p, "planted.json"), dump(PII_PLANTED))
    print("Wrote examples (%d and %d tickets), %d format fixtures, PII fixture." % (len(sm), len(la), len(exp["cases"]) + 4))


if __name__ == "__main__":
    main()
