# Best practices

`best-practice-gaps.md` compares the team's replies with the practices below. Each practice has a metric that `metrics.py` measures on the team's own replies, and at least one public source that was fetched and read on 2026-12-23. A claim with no fetched source is marked UNVERIFIED. An UNVERIFIED practice is never ranked as a gap and is never stated as fact.

These practices are about how a reply reads to the customer and what it tells them. They are not about refund, cancellation or dispute policy. Policy belongs to the owner and is reported in `decisions.md`.

The macros and the voice card keep the team's own voice by default. A practice is used in them only when the owner lists its id in `"best_practices"` in `macros.json`.

## How gaps are ranked

Score = weight x share of replies with the gap. The weight (3 high, 2 medium, 1 low) is this tool's judgement of how much the gap costs the customer. It is not a sourced number. A gap is shown when at least two replies have it and its share passes the practice's threshold (one reply is enough for a password). Every gap shows one real sentence and a rewrite that keeps its facts.

## Practices

| Practice id | Gap metric | Weight | What the replies are measured on | Sources |
|---|---|---|---|---|
| `time_on_promise` | `bp.promise_without_time` | 3 | Replies that promise an update or an action ("we'll get back to you", "you'll receive") and give no day, date or number of days. N is the replies that make such a promise. An offer in an "if" clause ("if it hasn't arrived, I'll ...") is not counted as a promise | B3, B4 |
| `alternative_on_refusal` | `bp.refusal_without_alternative` | 3 | Replies that say no ("we can't", "we are unable to", "not eligible") with no other option in the reply ("however", "instead", "you can", "once it arrives"). N is the replies with a refusal | B5 |
| `no_repeat_questions` | `bp.asks_for_given_detail` | 3 | Replies that ask for an order number or email after the customer already gave it in the ticket. N is the replies where the customer had given one | B7 |
| `no_passwords` | `bp.password_in_reply` | 3 | Replies where redaction masked a password ("Password: ...") | B9 |
| `sign_name` | `signoff.no_agent_name` | 2 | Replies whose sign-off has no person's name. The helpdesk may show the agent's name in the From line: this counts the reply text only | B1 |
| `first_person` | `person.we_only` | 2 | Replies that say "we" and never "I" | B2 |
| `thanks_for_patience` | `bp.delay_sorry_without_thanks` | 1 | Replies that apologise for a wait and do not thank the customer for it. N is the replies that apologise for a wait | B6 |
| `plain_phrases` | `bp.stock_service_phrase` | 1 | Replies with "apologize for any inconvenience" or "unfortunately" | B5 |
| `short_paragraphs` | `bp.long_paragraph` | 1 | Replies with a paragraph over 60 words. The 60-word line is this tool's choice | B8 |

Not ranked, because no fetched source sets the rule:

- Apologising twice or more in one reply (`apology.twice_plus`). UNVERIFIED. It stays in the voice guide under "Worth reconsidering".
- "Reach out", "kindly", "do not hesitate" and the other stiff phrases in `rules.json`. UNVERIFIED. They stay in the voice guide as phrases the team uses or does not use.

## Sources

| ID | Source | URL | Read | What it says that this tool uses |
|---|---|---|---|---|
| B1 | Gao, Rui and Sun, "The Power of Identity Cues in Text-Based Customer Service: Evidence from Twitter", MIS Quarterly 47(3), 2023, pp. 983-1014 | https://aisel.aisnet.org/misq/vol47/iss3/5 | 2026-12-23 | "the presence of identity cues improved service outcomes by enhancing customers' perceived levels of trust and empathy". The cue studied includes the agent's name in the reply |
| B2 | Packard, Moore and McFerran, "(I'm) Happy to Help (You): The Impact of Personal Pronoun Use in Customer-Firm Interactions", Journal of Marketing Research 55(4), 2018 | https://www.msi.org/working-papers/how-can-i-help-you-the-impact-of-personal-pronoun-use-in-customerfirm-agent-interactions/ and https://www.ualberta.ca/en/folio/2018/07/theres-no-i-in-team-but-there-is-in-sales-new-research-shows.html | 2026-12-23 | "increased self-references to 'me' and 'I' on the part of the firm agent are more beneficial". The university summary: "When the firm agent says 'I,' customers believe this person feels more empathy for them and has more agency". The study covers one-to-one service replies |
| B3 | Packard and Berger, "How Concrete Language Shapes Customer Satisfaction", Journal of Consumer Research, 2021 | https://knowledge.wharton.upenn.edu/article/how-language-boosts-customer-satisfaction/ | 2026-12-23 | "when sales agents use concrete language, they make customers feel seen, heard, and valued". The delivery example sets "It will arrive at your door" against "It'll arrive there soon" |
| B4 | Blake Thorne, Atlassian Statuspage blog, 2017 | https://www.atlassian.com/blog/statuspage/customer-service-email | 2026-12-23 | "One of the best things you can do in these auto-replies is let the customer know when a response can be expected." |
| B5 | Help Scout, customer service phrases | https://www.helpscout.com/blog/customer-service-phrases/ | 2026-12-23 | "Instead of focusing on what you can't do for a customer, focus on what you can do." It lists "Unfortunately, I can't do that for you." and "Our apologies for any inconvenience this may cause." among phrases to avoid, and says "Say exactly what you are apologizing for and what you're doing to solve the issue." |
| B6 | You, Yang, Wang and Deng, "When and Why Saying 'Thank You' Is Better Than Saying 'Sorry' in Redressing Service Failures", Journal of Marketing 84(2), 2020, pp. 133-150 | https://www.ama.org/2020/03/24/why-you-should-say-thank-you-and-not-sorry-after-most-service-failures/ | 2026-12-23 | "saying 'thank you' is more effective at restoring consumer satisfaction than saying 'sorry.'" Limits from the same page: severe failures need compensation, and the effect fades when the failure was already put right. That is why the practice keeps the apology and adds the thanks |
| B7 | Zendesk CX Trends 2026 press release, 2025-11-18 | https://www.zendesk.com/newsroom/press-releases/contextual-intelligence-becomes-the-new-standard-for-exceptional-customer-experience-in-2026/ | 2026-12-23 | "74% are frustrated when they have to repeat information." and "81% want agents to continue the conversation without backtracking." Survey of over 11,000 people |
| B8 | Nielsen Norman Group, "How People Read Online: New and Old Findings", 2020-04-05 | https://www.nngroup.com/articles/how-people-read-online/ | 2026-12-23 | People rarely read online and are "far more likely to scan than read word for word". Advice to put the key point first and break text into chunks |
| B9 | OWASP Forgot Password Cheat Sheet | https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html | 2026-12-23 | "do not send the password in the email!" It recommends single-use reset links that expire |
| B10 | Stripe Docs, measuring disputes | https://docs.stripe.com/disputes/measuring | 2026-12-23 | "All disputes, whether you win or lose them, count toward your dispute rate" and "The credit card processing industry standard recognizes dispute activity above 0.75% as excessive". Used for the business reason in the risk rules of `decisions.md`, not for a gap |
| B11 | Stripe, introduction to payment disputes | https://stripe.com/ie/guides/introduction-to-payment-disputes | 2026-12-23 | A dispute "charges you a fee, which includes a fee from the card network", and "Network fines can reach $50 to $150 per dispute" for businesses in monitoring programmes. Used for the risk rules, not for a gap |

## What this does not do

- It does not judge refund, cancellation or dispute handling. Those are the owner's rules.
- It does not rewrite whole replies. Each gap shows one sentence, rewritten with the same facts. A time or a number the team has not confirmed is written `[CONFIRM: ...]`.
- The weights and thresholds are this tool's own. The sources back the practice, not the number.
