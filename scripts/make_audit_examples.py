#!/usr/bin/env python3
"""Write the two synthetic ticket exports behind the audit examples, and the reading of each.

Everything here is invented. There is no business behind either export, no customer and no agent: the
tickets were written for this file. The businesses have no name ("Your Store", "Your Academy"), nobody in
the tickets has one, and emails use the reserved .example domain.

For each example the script writes:
  examples/<name>/input/tickets.csv            the export (ticket_id, role, created_at, body)
  examples/<name>/output/audit.coding.json     the reading: ticket types, lists of ticket IDs, quotes, findings

The rest of each output folder is written by the skill's own scripts (see examples/README.md).

Usage: python3 scripts/make_audit_examples.py
"""

import csv
import json
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def Q(s):
    return s.replace("<<", "\u201c").replace(">>", "\u201d")


class Export(object):
    def __init__(self):
        self.rows = []
        self.tags = {}
        self.n = 0

    def add(self, tags, *messages):
        """messages: ("c", text) or ("a", text), in order. Returns the ticket ID the skill will give it."""
        self.n += 1
        tid = "T-%04d" % self.n
        day = 3 + (self.n * 7) % 12
        for i, (role, text) in enumerate(messages):
            self.rows.append(["%d" % (5000 + self.n), "customer" if role == "c" else "agent",
                              "2026-03-%02dT%02d:%02d:00Z" % (day, 9 + i, (self.n * 13) % 60), text])
        for t in tags.split():
            self.tags.setdefault(t, []).append(tid)
        return tid

    def ids(self, *tags):
        out = []
        for t in tags:
            for x in self.tags.get(t, []):
                if x not in out:
                    out.append(x)
        return sorted(out)

    def write(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ticket_id", "role", "created_at", "body"])
            w.writerows(self.rows)


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


# ------------------------------------------------------------------ store

TRANSIT = ("Hi there,\n\nThank you for checking in, and apologies for the wait. Your order is already on its way. We do not have an exact "
           "delivery date yet, but we have asked the carrier to move it along. You can follow it on the tracking page, which updates "
           "once the parcel is close to you.\n\nLet us know if you need anything else.\n\nBest regards,")
BACKLOG = ("Hi there,\n\nThank you for your patience. There has been a short delay in packing because of a backlog after the spring sale. "
           "Your order is next in line and will leave our warehouse this week. You will get an email with the tracking link as soon as "
           "it ships.\n\nBest regards,")
SCAN = ("Hi there,\n\nThanks for your message. The tracking page shows only a label because the carrier has not scanned the parcel yet. "
        "That first scan happens when the parcel reaches their depot, and the page fills in from there.\n\nBest regards,")
KEEP = ("Hi there,\n\nThank you for letting us know. Would you be open to keeping the lamp and accepting a %d%% partial refund instead of "
        "sending it back? Let me know if that works for you and I will process it right away.\n\nBest regards,")
PHOTO = ("Hi there,\n\nI am sorry the lamp was not right for you. Before we set up the return, please send us a photo of the lamp with "
         "everything that came in the box.\n\nBest regards,")
FINAL = ("Hi there,\n\nThank you for the photo. Before you send it back, we would like to make one last offer: we can refund 40% of the "
         "order and you keep the lamp. If you would still prefer to return it, just say so.\n\nBest regards,")
ADDRESS = ("Hi there,\n\nNo problem. Please send the lamp to our returns desk at the address on the returns page. Return postage is not "
           "prepaid, so please keep the receipt. We will refund you once the parcel has arrived and been checked.\n\nBest regards,")
SHIPPED = ("Hi there,\n\nI am sorry, but we are not able to cancel this order because it has already left our warehouse. Once it "
           "arrives you are welcome to return it.\n\nBest regards,")
WINDOW = ("Hi there,\n\nI am sorry, but orders can only be cancelled within 1 hour of being placed, and this one is past that point. "
          "Once it arrives you are welcome to return it.\n\nBest regards,")
CANCELLED = ("Hi there,\n\nYour order has been cancelled as requested and the full amount has been refunded to your original payment "
             "method. It can take a few working days to show.\n\nBest regards,")
VIDEO = ("Hi there,\n\nI am sorry the lamp is not working. So we can send a replacement quickly, could you share a short video that "
         "shows the lamp plugged in and the switch being pressed?\n\nBest regards,")
RESET = ("Hi there,\n\nSorry about the trouble. Please hold the switch down for ten seconds to reset the lamp, then charge it with the "
         "cable from the box for two hours.\n\nBest regards,")
REPLACE = ("Hi there,\n\nThank you for the video. I can see the lamp is faulty, so I have arranged a free replacement. You will get a "
           "tracking link by email when it ships.\n\nBest regards,")


def store():
    e = Export()
    ask = ["Hi, where is my order #%d? I ordered ten days ago.", "Can you tell me when order #%d will arrive?",
           "Any news on my order #%d? Thanks.", "Hello, I am still waiting for order #%d. Where is it?",
           "Where is my parcel? Order #%d."]
    # 26 delivery tickets
    for i in range(9):
        e.add("wismo transit", ("c", ask[i % 5] % (48200 + i)), ("a", TRANSIT))
    for i in range(4):
        e.add("wismo transit label", ("c", "The tracking page for order #%d still only says a label was created. Has it shipped at all?" % (48300 + i)), ("a", TRANSIT))
    e.add("wismo label scan", ("c", "Tracking for order #48310 has said label created for a week now. What is going on?"), ("a", SCAN))
    for i, promise in enumerate(["your site said delivery takes 3-5 days", "the product page said 2-3 days", "your site said delivery takes 3-5 days"]):
        e.add("wismo backlog promise", ("c", "I ordered on the 1st and %s. It has been two weeks. Order #%d." % (promise, 48400 + i)), ("a", BACKLOG))
    e.add("wismo transit promise again", ("c", "The checkout said next day delivery and I have heard nothing. I wrote on Monday and got no reply. Order #48410, you can reach me at shopper48410@mail.example."), ("a", TRANSIT))
    for i in range(3):
        e.add("wismo backlog", ("c", ask[i] % (48500 + i)), ("a", BACKLOG))
    for i in range(3):
        e.add("wismo backlog again", ("c", "This is my second email about order #%d. Nobody has answered the first one. Where is it?" % (48600 + i)), ("a", BACKLOG))
    e.add("wismo again late10", ("c", "I wrote last week about order #48700 and still have no answer. It was a birthday present and the birthday has passed."),
          ("a", "Hi there,\n\nI am very sorry for the wait and for the missed birthday. Your order was delivered to the depot this morning. As an apology I have asked our billing team to refund 10% of the order.\n\nBest regards,"))
    e.add("wismo latecode", ("c", "Order #48701 arrived nine days late. I am not impressed."),
          ("a", "Hi there,\n\nI am sorry your order arrived late. I can offer a 15% discount code for your next order as an apology.\n\nBest regards,"))
    # 12 returns
    for i in range(4):
        e.add("return keep20 first_keep", ("c", "The lamp is dimmer than I expected. I would like to return it. Order #%d." % (49000 + i)), ("a", KEEP % 20))
    e.add("return keep40 first_keep", ("c", "I would like to send the lamp back please, it does not suit the room. Order #49010."), ("a", KEEP % 40))
    e.add("return keep20 photo final address first_keep accepted_no",
          ("c", "Please can I return my lamp? Order #49020."), ("a", KEEP % 20),
          ("c", "No thank you, I would rather return it."), ("a", PHOTO),
          ("c", "Photo attached."), ("a", FINAL),
          ("c", "I would still like to return it."), ("a", ADDRESS))
    e.add("return photo final accepted40 first_photo",
          ("c", "I want to return the lamp from order #49030."), ("a", PHOTO),
          ("c", "Here is the photo."), ("a", FINAL),
          ("c", "OK, I will take the 40% and keep it."))
    e.add("return photo final address first_photo",
          ("c", "How do I return order #49040? The colour is wrong for us."), ("a", PHOTO),
          ("c", "Photo attached."), ("a", FINAL),
          ("c", "No, I want to return it."), ("a", ADDRESS))
    e.add("return photo first_photo", ("c", "I need to return this lamp. Order #49050."), ("a", PHOTO))
    for i in range(2):
        e.add("return address first_address", ("c", "Please send me the return details for order #%d." % (49060 + i)), ("a", ADDRESS))
    e.add("return first_question", ("c", "I would like a refund for order #49070, the lamp is not what I wanted."),
          ("a", "Hi there,\n\nI am sorry to hear that. May I ask what you were hoping for? If it is the brightness, the dial on the base has three settings.\n\nBest regards,"))
    # 10 cancellations
    for i in range(4):
        e.add("cancel c_shipped", ("c", "Please cancel order #%d, I ordered the wrong size." % (50000 + i)), ("a", SHIPPED))
    e.add("cancel c_window", ("c", "Please cancel my order #50010. I placed it this morning."), ("a", WINDOW))
    e.add("cancel c_window c_minutes", ("c", "I placed order #50011 twenty minutes ago by mistake. Please cancel it."), ("a", WINDOW),
          ("c", "That makes no sense. I placed the order at 9:10 and wrote to you at 9:30."))
    for i in range(3):
        e.add("cancel c_done", ("c", "I would like to cancel order #%d please." % (50020 + i)), ("a", CANCELLED))
    e.add("cancel c_unaddressed transit", ("c", "It is taking too long. Please cancel order #50030 and refund me."), ("a", TRANSIT))
    # 7 faults
    for i in range(3):
        e.add("fault f_video", ("c", "The lamp from order #%d does not switch on. Can I get a refund?" % (51000 + i)), ("a", VIDEO))
    e.add("fault f_video f_replaced", ("c", "My lamp flickers and then goes off. Order #51010."), ("a", VIDEO),
          ("c", "Video attached."), ("a", REPLACE))
    e.add("fault f_reset f_video f_replaced", ("c", "The lamp stopped charging after two days. Order #51020. I would like my money back."), ("a", RESET),
          ("c", "I tried that. It still does not charge."), ("a", VIDEO),
          ("c", "Here is the video."), ("a", REPLACE))
    for i in range(2):
        e.add("fault f_reset", ("c", "The lamp will not turn on at all. Order #%d." % (51030 + i)), ("a", RESET))
    # 5 others
    e.add("other", ("c", "Do you ship to Canada?"), ("a", "Hi there,\n\nYes, we ship to Canada. Delivery takes 7-10 working days.\n\nBest regards,"))
    e.add("other", ("c", "Is the lamp safe to leave on overnight?"), ("a", "Hi there,\n\nYes, it is. The lamp switches itself off after eight hours.\n\nBest regards,"))
    e.add("other unsub", ("c", "Please take me off your mailing list."), ("a", "Hi there,\n\nThank you so much for your order. Let us know if you need anything else.\n\nBest regards,"))
    e.add("other", ("c", "Can I change the delivery address on order #52000?"), ("a", "Hi there,\n\nI have updated the address for you.\n\nBest regards,"))
    e.add("other", ("c", "Do you sell spare cables?"), ("a", "Hi there,\n\nNot at the moment, but any cable of the same type will work.\n\nBest regards,"))
    e.write(os.path.join(ROOT, "examples", "store", "input", "tickets.csv"))

    I = e.ids
    of = {}
    for ty in ("wismo", "return", "cancel", "fault", "other"):
        for tid in I(ty):
            of[tid] = ty
    one = lambda tag: I(tag)[0]
    coding = {
        "brand": "Your Store", "business": "ecom",
        "types": {"labels": {"wismo": "Where is my order", "return": "Return for a refund", "cancel": "Cancel an order",
                             "fault": "Faulty item", "other": "Other"},
                  "of": dict(sorted(of.items()))},
        "counts": [
            {"name": "again", "tickets": I("again")},
            {"name": "label", "pattern": "label", "role": "customer", "in": "type:wismo"},
            {"name": "label_told_on_its_way", "pattern": "already on its way", "role": "agent", "first_reply": True, "in": "label"},
            {"name": "label_explained", "from": "label", "minus": ["label_told_on_its_way"]},
            {"name": "promise", "tickets": I("promise")},
            {"name": "keep_20", "pattern": "20% partial refund", "role": "agent"},
            {"name": "keep_40", "pattern": "40% partial refund|refund 40%", "role": "agent"},
            {"name": "keep_any", "any_of": ["keep_20", "keep_40"]},
            {"name": "return_no_offer", "from": "type:return", "minus": ["keep_any"]},
            {"name": "return_photo", "pattern": "send us a photo", "role": "agent", "in": "type:return"},
            {"name": "return_final", "pattern": "one last offer", "role": "agent", "in": "type:return"},
            {"name": "return_address", "pattern": "returns desk", "role": "agent", "in": "type:return"},
            {"name": "return_first_offer", "pattern": "Would you be open to keeping", "role": "agent", "in": "type:return"},
            {"name": "cancel_shipped", "tickets": I("c_shipped")},
            {"name": "cancel_window", "tickets": I("c_window")},
            {"name": "cancel_refused", "any_of": ["cancel_shipped", "cancel_window"]},
            {"name": "fault_reset", "pattern": "reset the lamp", "role": "agent", "in": "type:fault"},
            {"name": "fault_video", "pattern": "short video", "role": "agent", "in": "type:fault"},
            {"name": "fault_replaced", "pattern": "free replacement", "role": "agent", "in": "type:fault"},
            {"name": "fault_refund_asked", "pattern": "refund|money back", "role": "customer", "in": "type:fault"},
            {"name": "fault_refund_in_reply", "pattern": "refund", "role": "agent", "in": "type:fault"},
            {"name": "late_offer", "tickets": I("late10", "latecode")},
        ],
        "evidence": [
            Q("<<Would you be open to keeping the lamp and accepting a 40% partial refund instead of sending it back?>> [{}]".format(one("keep40"))),
            Q("<<The checkout said next day delivery and I have heard nothing.>> [{}]".format(I("promise")[-1])),
            Q("<<the product page said 2-3 days>> [{}]".format(I("promise")[1])),
        ],
        "summary": {
            "title": "Most of Your Store's replies are already written. The requests that cost money get a different answer from one ticket to the next.",
            "kpis": [{"value": "26 of 60", "label": "tickets ask where an order is"},
                     {"value": "60 of 69", "label": "replies are one of 12 paragraphs the team reuses"},
                     {"value": "20% or 40%", "label": "of the order offered back if the customer keeps the lamp, in 8 tickets"},
                     {"value": "3 outcomes", "label": "for 10 requests to cancel an order"}],
            "findings": [
                {"section": "mix", "head": "Nearly half the queue is one question.", "body": "26 of 60 tickets ask where an order is. 4 customers quote a delivery time back, and they quote three different ones.",
                 "detail": "5 customers were writing for the second time."},
                {"section": "reused", "head": "Most replies are already written.", "body": "60 of 69 replies are a paragraph the team reuses. One went out 15 times.",
                 "detail": "It also went to a customer who asked to cancel, and to 4 customers who asked why tracking showed only a label."},
                {"section": "paths", "head": "A return goes through up to four steps before a refund.", "body": "An offer to keep the lamp for 20% back, a photo, a last offer of 40%, then a return the customer pays to post.",
                 "detail": "One paragraph offered 20% to 5 customers and 40% to another. 4 customers with a faulty lamp asked for a refund and no reply mentions one."},
                {"section": "outcomes", "head": "The same request ends differently.", "body": "Of 10 customers who asked to cancel, 6 were refused, 3 were refunded and 1 got a reply about delivery.",
                 "detail": "The refusals give two cut-offs: 1 hour after ordering, and once shipped."},
                {"section": "next", "head": "Next step.", "body": "Four decisions for the owner settle the answers that change.", "detail": ""}]},
        "mix": {
            "title": "Nearly half of the tickets ask where an order is, and the answer is the same paragraph almost every time",
            "facts_heading": "Where the delivery tickets start",
            "facts": [
                {"set": "again", "head": "customers were writing for the second time", "body": "Each says an earlier message got no answer.",
                 "quote": Q("<<This is my second email about order>> [{}]".format(I("again")[1]))},
                {"set": "label", "head": "customers say tracking shows only a label", "body": "4 were told the order is on its way. 1 got the reply that explains the first carrier scan.",
                 "quote": Q("<<still only says a label was created>> [{}]".format(I("label")[0]))},
                {"set": "promise", "head": "customers quote a delivery time back", "body": "They quote three: next day, 2-3 days and 3-5 days.",
                 "quote": Q("<<your site said delivery takes 3-5 days>> [{}]".format(I("promise")[0]))}],
            "takeaway": "**These tickets start before support.** The delivery time is on the site and the label status is on the tracking page."},
        "reused": {
            "title": "60 of 69 replies are one of 12 paragraphs the team reuses, and one of them went out 15 times",
            "labels": {"P01": Q("<<Your order is already on its way.>> [{}]".format(I("transit")[0])),
                       "P02": Q("<<There has been a short delay in packing because of a backlog after the spring sale.>> [{}]".format(I("backlog")[0])),
                       "P03": Q("<<Would you be open to keeping the lamp>> [{}] for 20% or 40% back".format(I("keep20")[0]))},
            "note": "The keep-the-lamp paragraph went out with 20% five times and with 40% once.",
            "mismatch": [
                {"customer": Q("<<Please cancel order>> ... <<and refund me.>> [{}]".format(one("c_unaddressed"))),
                 "team": Q("The 15-reply paragraph: <<Your order is already on its way.>> [{}] It does not mention the cancellation.".format(one("c_unaddressed")))},
                {"customer": Q("<<still only says a label was created>> [{}]".format(I("label")[0])),
                 "team": Q("The same paragraph. A reply that explains the label exists and went to one customer: <<the carrier has not scanned the parcel yet>> [{}]".format(one("scan")))},
                {"customer": Q("<<Please take me off your mailing list.>> [{}]".format(one("unsub"))),
                 "team": Q("<<Thank you so much for your order. Let us know if you need anything else.>> [{}]".format(one("unsub")))}],
            "takeaway": "**The delivery tickets need one lookup and a paragraph that already exists.** An AI agent trained on these replies also learns the three on the right."},
        "paths": {
            "title": "A return is met with 20% to keep the lamp, then a photo, then 40%. A fault gets a replacement after a video, and no refund.",
            "paths": [
                {"heading": "A customer wants to return the lamp", "set": "type:return", "steps": [
                    {"label": "Offer 20% or 40% to keep it", "set": "return_first_offer", "text": Q("<<Would you be open to keeping the lamp and accepting a 20% partial refund>> [{}]".format(I("keep20")[0]))},
                    {"label": "Ask for a photo of everything", "set": "return_photo", "text": Q("<<please send us a photo of the lamp with everything that came in the box>> [{}]".format(I("photo")[0]))},
                    {"label": "Make \"one last offer\" of 40%", "set": "return_final", "text": Q("<<we can refund 40% of the order and you keep the lamp>> [{}]".format(I("final")[0]))},
                    {"label": "Return it, customer pays postage", "set": "return_address", "text": Q("<<Return postage is not prepaid, so please keep the receipt.>> [{}]".format(I("address")[0]))}],
                 "note": "**The order changes.** 3 customers were asked for the photo with no offer first. 2 were sent the return address in the first reply, with no offer and no photo."},
                {"heading": "A customer reports a fault", "set": "type:fault", "steps": [
                    {"label": "Send the reset steps", "set": "fault_reset", "text": Q("<<Please hold the switch down for ten seconds to reset the lamp>> [{}]".format(I("f_reset")[0]))},
                    {"label": "Ask for a video", "set": "fault_video", "text": Q("<<could you share a short video that shows the lamp plugged in>> [{}]".format(I("f_video")[0]))},
                    {"label": "Video in: a free replacement", "set": "fault_replaced", "text": Q("<<I can see the lamp is faulty, so I have arranged a free replacement.>> [{}]".format(I("f_replaced")[0]))},
                    {"label": "Refund: not mentioned", "set": "fault_refund_asked", "count_label": "4 asked, 0 offered", "text": Q("<<Can I get a refund?>> [{}]".format(I("f_video")[0]))}]}],
            "takeaway": "**How the team arrives at the decision:** whether the customer still wants to return after each offer, and whether a video shows the fault."},
        "outcomes": {
            "title": "10 customers asked to cancel an order and got three different outcomes",
            "groups": [
                {"heading": "10 requests to cancel, by what the team did",
                 "outcomes": {"Refused": "cancel_refused", "Cancelled and refunded": I("c_done"), "Reply was about delivery": I("c_unaddressed")},
                 "reasons": {"heading": "Reason given in the 6 refusals", "rows": [
                     {"label": "Already shipped", "set": "cancel_shipped", "text": Q("<<because it has already left our warehouse>> [{}]".format(I("c_shipped")[0]))},
                     {"label": "1-hour window passed", "set": "cancel_window", "text": Q("<<orders can only be cancelled within 1 hour of being placed>> [{}]".format(I("c_window")[0]))}]},
                 "note": Q("One customer refused under the 1-hour window writes: <<I placed the order at 9:10 and wrote to you at 9:30.>> [{}]".format(one("c_minutes")))},
                {"heading": "12 requests to return, by the first reply",
                 "outcomes": {"20% to keep it": [x for x in I("first_keep") if x in I("keep20")], "Photo request": I("first_photo"), "Return address": I("first_address"),
                              "40% to keep it": [x for x in I("first_keep") if x in I("keep40") and x not in I("keep20")], "A question": I("first_question")}}],
            "narrow_heading": "A narrower request with more than one answer",
            "narrow": [],
            "takeaway": "**The same request gets between three and five different answers here.** A new hire or an AI agent reading these tickets cannot tell which one is the rule."},
        "next": {
            "title": "Four decisions settle the answers that change, and the reused replies can come off the team's desk now",
            "decisions": [
                {"question": "Until when can an order be cancelled?", "shows": "Replies give two cut-offs: 1 hour after ordering, and once shipped. 6 of 10 requests refused, 3 refunded."},
                {"question": "Who is offered 20% and who is offered 40%?", "shows": "5 tickets at 20%, 4 at 40%. One paragraph offered 20% five times and 40% once. 4 of 12 return requests got no offer."},
                {"question": "Does a faulty lamp ever get a refund?", "shows": "4 customers asked. No reply to a fault mentions a refund. 2 got a replacement."},
                {"question": "What does the team offer when an order is late?", "shows": "10% back in one ticket, a 15% code in another."}],
            "boxes": [
                {"heading": "Ready to hand over", "text": "51 of 60 tickets were first answered with a paragraph the team had already written. 23 of them are delivery tickets."},
                {"heading": "What this audit covers", "text": "The two decision paths with the most tickets, returns and faults."}]},
    }
    coding["outcomes"].pop("narrow_heading")
    write_json(os.path.join(ROOT, "examples", "store", "output", "audit.coding.json"), coding)
    return e


# ----------------------------------------------------------------- academy

ACCESS = ("Hi there,\n\nThanks for reaching out. Your login is the email you used at checkout. I have sent a new password link to that "
          "address, and it works for 24 hours. Once you are in, the lessons are under My Courses.\n\nTalk soon,")
REFUND_14 = ("Hi there,\n\nThank you for your message. Our refund window is 14 days from the day you joined, and your purchase is past "
             "that, so I am not able to refund it. What I can do is book you a call with a coach to get you unstuck.\n\nTalk soon,")
REFUND_OK = ("Hi there,\n\nI am sorry the course was not for you. You are inside the 14 days, so I have refunded your payment in full. "
             "It can take a few working days to show.\n\nTalk soon,")
CALL_FIRST = ("Hi there,\n\nI am sorry to hear that. Before I process anything, may I ask what is not working for you? Many members "
              "find that a call with a coach helps, and I can book one for you this week.\n\nTalk soon,")


def academy():
    e = Export()
    for i in range(9):
        e.add("access acc_link", ("c", ["I cannot log in to the course.", "My password does not work.", "I paid yesterday and never got a login.",
                                        "The login page says my email is not recognised.", "How do I get into the lessons?"][i % 5]), ("a", ACCESS))
    e.add("access acc_link again", ("c", "I still cannot get in. This is the third time I am asking."), ("a", ACCESS))
    e.add("access", ("c", "The videos in module two will not load."), ("a", "Hi there,\n\nThanks for flagging it. The videos in module two are back up now.\n\nTalk soon,"))
    e.add("access", ("c", "I lost access after my card was renewed."), ("a", "Hi there,\n\nI have switched your access back on.\n\nTalk soon,"))
    for i in range(3):
        e.add("refund r_call r_first_call", ("c", ["I would like a refund. The course is not what I expected.", "Please refund me, I do not have the time for this.",
                                                    "Can I get my money back? I am not getting results."][i]), ("a", CALL_FIRST))
    e.add("refund r_call r_first_call r_done r_in14", ("c", "I want a refund please. I joined last week."), ("a", CALL_FIRST),
          ("c", "No thank you, I just want the refund."), ("a", REFUND_OK))
    for i in range(3):
        e.add("refund r_done r_in14", ("c", "I joined %s days ago and it is not for me. Please refund my payment." % ["three", "five", "ten"][i]), ("a", REFUND_OK))
    for i in range(2):
        e.add("refund r_refused r_14 r_call", ("c", "I would like to cancel and get a refund. I joined %s." % ["last month", "three weeks ago"][i]), ("a", REFUND_14))
    e.add("refund r_refused r_30 r_call", ("c", "Please refund me. I bought the course six weeks ago and have not opened it."),
          ("a", "Hi there,\n\nThank you for your message. Refunds are available for 30 days after purchase, and your purchase is past that, so I am not able to refund it. I can book you a call with a coach to help you get started.\n\nTalk soon,"))
    e.add("refund r_done r_late", ("c", "I joined five weeks ago and I want my money back. I never used it."),
          ("a", "Hi there,\n\nI am sorry it was not for you. I have refunded your payment in full as a one-time exception.\n\nTalk soon,"))
    for i in range(7):
        e.add("lesson", ("c", ["In lesson four, which template do I start with?", "Is the hook lesson before or after the editing lesson?",
                               "Where is the worksheet for lesson six?", "Does the posting schedule apply to short videos too?",
                               "Lesson three mentions a checklist. Where is it?", "Can I skip module one if I already post daily?",
                               "Which lesson covers thumbnails?"][i]),
              ("a", ["Hi there,\n\nStart with the first template in the lesson four folder.\n\nTalk soon,", "Hi there,\n\nThe hook lesson comes first.\n\nTalk soon,",
                     "Hi there,\n\nThe worksheet is under the video, in Downloads.\n\nTalk soon,", "Hi there,\n\nYes, it applies to short videos as well.\n\nTalk soon,",
                     "Hi there,\n\nThe checklist is under the video, in Downloads.\n\nTalk soon,", "Hi there,\n\nYou can, but the first module sets up the rest.\n\nTalk soon,",
                     "Hi there,\n\nThumbnails are in lesson nine.\n\nTalk soon,"][i]))
    for i in range(3):
        e.add("billing", ("c", ["I was charged twice this month.", "Can I get an invoice for my payment?", "Can I move to the monthly plan?"][i]),
              ("a", ["Hi there,\n\nI can see the second charge and have reversed it.\n\nTalk soon,", "Hi there,\n\nYour invoice is attached.\n\nTalk soon,",
                     "Hi there,\n\nI have moved you to the monthly plan from your next payment.\n\nTalk soon,"][i]))
    e.add("other", ("c", "Do you have an affiliate programme?"), ("a", "Hi there,\n\nNot yet. We will announce it in the community when we do.\n\nTalk soon,"))
    e.add("other", ("c", "Thank you for the live session yesterday."), ("a", "Hi there,\n\nGlad you enjoyed it.\n\nTalk soon,"))
    e.write(os.path.join(ROOT, "examples", "academy", "input", "tickets.csv"))

    I = e.ids
    of = {}
    for ty in ("access", "refund", "lesson", "billing", "other"):
        for tid in I(ty):
            of[tid] = ty
    coding = {
        "brand": "Your Academy", "business": "course",
        "types": {"labels": {"access": "Cannot log in or lost access", "refund": "Refund request", "lesson": "Question about a lesson",
                             "billing": "Billing", "other": "Other"},
                  "of": dict(sorted(of.items()))},
        "counts": [
            {"name": "access_link", "pattern": "new password link", "role": "agent", "in": "type:access"},
            {"name": "refund_call", "pattern": "call with a coach", "role": "agent", "in": "type:refund"},
            {"name": "refund_done", "tickets": I("r_done")},
            {"name": "refund_refused", "tickets": I("r_refused")},
            {"name": "window_14", "pattern": "14 days", "role": "agent"},
            {"name": "window_30", "pattern": "30 days", "role": "agent"},
            {"name": "refused_14", "tickets": I("r_14")},
            {"name": "refused_30", "tickets": I("r_30")},
            {"name": "refund_late_done", "tickets": I("r_late")},
            {"name": "refund_in_window", "tickets": I("r_in14")},
        ],
        "evidence": [],
        "summary": {
            "title": "A third of Your Academy's tickets are members who cannot log in, and the refund window is 14 days in 6 replies and 30 days in 1.",
            "kpis": [{"value": "12 of 35", "label": "tickets are a member who cannot log in"},
                     {"value": "10 of 12", "label": "of them got the same paragraph back"},
                     {"value": "14 or 30", "label": "days to ask for a refund, depending on the reply"}],
            "findings": [
                {"section": "mix", "head": "A third of the queue is access.", "body": "12 of 35 tickets are a member who cannot log in or lost access. 10 got the same paragraph with a new password link.", "detail": ""},
                {"section": "paths", "head": "A refund request is met with a call before a refund.", "body": "7 of 11 refund requests were offered a call with a coach. 5 were refunded and 3 were refused.",
                 "detail": "The refusals name two windows: 14 days in 2 replies, 30 days in 1. One member past both was refunded."},
                {"section": "next", "head": "Next step.", "body": "Three decisions for the owner settle the answers that change.", "detail": ""}]},
        "mix": {
            "title": "A third of the tickets are members who cannot log in, and 10 of the 12 got the same paragraph",
            "note": Q("One member writes: <<This is the third time I am asking.>> [{}]".format(I("again")[0])),
            "facts": [], "takeaway": ""},
        "reused": {"title": "", "labels": {}, "note": "", "mismatch": [], "takeaway": ""},
        "paths": {
            "title": "A refund request is offered a call first. Inside 14 days it is refunded, and past that the answer depends on the reply.",
            "paths": [
                {"heading": "A member asks for a refund", "set": "type:refund", "steps": [
                    {"label": "Offer a call with a coach", "set": "refund_call", "text": Q("<<Many members find that a call with a coach helps, and I can book one for you this week.>> [{}]".format(I("r_first_call")[0]))},
                    {"label": "Inside 14 days: refund in full", "set": "refund_in_window", "text": Q("<<You are inside the 14 days, so I have refunded your payment in full.>> [{}]".format(I("r_in14")[0]))},
                    {"label": "Past the window: refuse", "set": "refund_refused", "text": Q("<<Our refund window is 14 days from the day you joined>> [{}]\n<<Refunds are available for 30 days after purchase>> [{}]".format(I("r_14")[0], I("r_30")[0]))},
                    {"label": "Or refund anyway", "set": "refund_late_done", "text": Q("<<I have refunded your payment in full as a one-time exception.>> [{}]".format(I("r_late")[0]))}]}],
            "takeaway": "**How the team arrives at the decision:** how long ago the member joined. The replies give two answers for how long that is."},
        "outcomes": {
            "title": "",
            "groups": [
                {"heading": "11 refund requests, by how the ticket ended",
                 "outcomes": {"Refunded": "refund_done", "Offered a call, no answer yet": [x for x in I("r_first_call") if x not in I("r_done")], "Refused": "refund_refused"},
                 "reasons": {"heading": "Window named in the 3 refusals", "rows": [
                     {"label": "14 days", "set": "refused_14", "text": Q("<<Our refund window is 14 days from the day you joined>> [{}]".format(I("r_14")[0]))},
                     {"label": "30 days", "set": "refused_30", "text": Q("<<Refunds are available for 30 days after purchase>> [{}]".format(I("r_30")[0]))}]}}],
            "narrow": [], "takeaway": ""},
        "next": {
            "title": "Three decisions settle the answers that change",
            "decisions": [
                {"question": "Is the refund window 14 days or 30 days?", "shows": "14 days in 6 replies, 30 days in 1."},
                {"question": "Does a member past the window ever get a refund?", "shows": "3 were refused. 1 was refunded as a one-time exception."},
                {"question": "Is the call offered before every refund?", "shows": "7 of 11 refund requests were offered a call. 4 were not."}],
            "boxes": [{"heading": "What this audit covers", "text": "35 tickets is a small sample. The two request types with the most tickets are covered, access and refunds."}]},
    }
    write_json(os.path.join(ROOT, "examples", "academy", "output", "audit.coding.json"), coding)
    return e


if __name__ == "__main__":
    a, b = store(), academy()
    print("Wrote examples/store (%d tickets) and examples/academy (%d tickets)." % (a.n, b.n))
