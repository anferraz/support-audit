# Voice mode

`/support-voice voice <file>` writes the older set of files from the same redacted tickets: a voice guide, the facts agents state differently, decision rules, gaps against published practice, saved replies (macros) and a 200-word voice card. Run it after the audit, or alone. Steps 0 to 2 are the ones in `SKILL.md` (intake, `prepare.py`, the redaction stop). Add `--holdout` to `prepare.py` if you want the side-by-side test in step 9: it sets five tickets aside, so run the audit first, without it.

## Step 3: read

Read `metrics.json`, `voice-guide.draft.md`, `inconsistencies.draft.md`, `best-practice-gaps.draft.md`, `macros.draft.json`, and then `tickets.redacted.jsonl` in full. The held-out tickets are not in it: their questions are in `holdout-questions.json`, for step 9, and their real replies are in `.local/`, which you never open.

`prepare.py` removes text nobody on the ticket wrote before it masks anything: store contact-form fields, review-app and platform notification wrappers, quoted earlier emails, "Sent from my iPhone" lines, helpdesk footers and surveys, and messages sent twice. The counts are at the end of `redaction-report.md`.

Under 20 replies, `small_sample` is true: every rule is low confidence, there is no side-by-side test, and the guide says so at the top. Under 3 replies of a ticket type there is no macro for it. If `other_language_replies` is above zero, say that only the main language was measured.

## Step 4: voice guide

Read `references/voice-guide-template.md`. Write `support-voice-out/voice-guide.md` from the draft.

- Every rule is a `###` heading with the evidence line copied exactly from the draft or from `metrics.json`: `Evidence: n of N replies. Metric: \`id\`. Confidence: level.` and two quoted replies with ticket IDs, copied character for character from the redacted file.
- You may reword a heading, merge two metrics under one rule, drop a rule that says nothing, and add one or two plain sentences. You may not change a count, raise a confidence level, or state a habit that has no metric.
- No adjectives without evidence. "Friendly and professional" is not a rule. "Opens with Hi {first name}, in 36 of 45 replies" is.
- When agents differ, describe the majority voice and put the minority habits under "Worth reconsidering". The owner chooses, not you.

## Step 5: inconsistencies

Write `inconsistencies.md` from the draft. For each conflict, replace the `[DRAFT]` line with one or two sentences: is this a real conflict, or do the values apply to different cases? Then read the replies yourself for conflicts the script cannot see (a yes in one reply and a no in another), and add them under a heading that says they were found by reading, with a quote from each side. Keep the closing note that the script wrote. Read `references/ticket-taxonomy.md` when a ticket's type looks wrong or a conflict depends on the type.

## Step 6: decisions, how the team decides

Macros say what to write. An AI agent also needs to know what to decide: when a refund is granted after the window, when it becomes store credit, when a ticket goes to a manager. Read `references/decision-vocabulary.md` first.

```bash
python3 "$SKILL_DIR/scripts/decisions.py" candidates support-voice-out/tickets.redacted.jsonl --out support-voice-out
```

It writes `decisions.draft.json`: one record per ticket whose agent replies use decision words, and the two vocabularies. Copy it to `decisions.json`. Then read each candidate ticket in full and fill in its record.

- `decision` and `conditions` come from the vocabulary, or `"other: what"` in a few plain words.
- Record only conditions the ticket text shows. "Six weeks ago" shows the order is old. Silence about the box does not show it was unopened.
- `agent_reason_quote` is the reason the agent stated ("because ...", "since ...", "as a one-time exception ..."), copied exactly. If the agent gave none, leave it `""`. Never write a reason the agent did not state, even an obvious one.
- `customer_quote` is the customer's words that show the situation, copied exactly.
- Two decisions in one ticket get two records. A candidate with no decision gets `"none"`.

```bash
python3 "$SKILL_DIR/scripts/decisions.py" tally --dir support-voice-out
```

It refuses a record whose ticket does not exist or is held out, whose values are off the vocabulary, or whose quote is not in that ticket. Fix `decisions.json` and run it again. Then it writes `decisions.md`: each decision with the conditions behind it and the reasons stated, a table by condition, "Same situation, different decision" and "Same situation, same decision".

You may add one or two plain sentences per decision type, each on its own line starting with `Note: `. A note has no numbers. Change nothing else in the file: `check.py` compares it line by line with what the tally writes. A conflict under "Same situation, different decision" is for the owner to settle. Do not pick a side.

**Risk rules.** A ticket with `mentions_bank`, `legal_threat` or `regulator_complaint` goes under "Risk rules", not under the situation sections. A team that refuses a cancellation until the customer mentions a chargeback, then cancels, is following a rule with a business reason (dispute fees and dispute-rate limits), not being inconsistent. Report it the way the tally does: "Risk rule: when X, the team does Y", the count, the same request without that mention, and the owner's choice (confirm it as a rule, and optionally offer the same outcome earlier). No moral judgement and no advice against the rule, in any file. Write as an operations consultant working for the owner.

## Step 6b: best-practice gaps

Read `references/best-practices.md`. Write `best-practice-gaps.md` from the draft: keep every gap the script ranked, in its order, with its evidence and source lines. For each, replace the `After:` draft with a rewrite of the `Before` sentence that follows the practice and keeps every number, date, link and variable. Use `[CONFIRM: ...]` for a time or number the team has not stated. You may swap the `Before` sentence for another real one from the same gap, copied exactly. You may add a "Found by reading" section, each point with a quote. Gaps are about how replies read (sign-off, times, alternatives, stock phrases, repeated questions, clarity), never about policy.

## Step 7: macros

Read `references/macro-variables.md` before writing any macro. Copy `macros.draft.json` to `macros.json` and write a `body` for each type worth a macro (5 to 10 when the data supports it, fewer when it does not).

- Write from the `source_refs` replies: the team's own structure and phrases, in the voice of the guide.
- Use neutral tokens only: `{customer_first_name}`, `{agent_first_name}`, `{order_number}`, `{tracking_url}` and the others listed in the draft. The script converts them.
- A number or policy goes in only if at least 2 replies state it, or the refund policy on file does. Anything else, and every fact listed in `inconsistencies.md`, is written `[CONFIRM: what]`.
- With a refund-policy profile: the return window in a macro is the profile's, one window, one number. Refund decisions (approve, deny, partial) belong to the `refund-policy` skill's own `macros.md`. Do not rewrite them here.
- A macro states a decision rule ("we refund damaged items after the window") only when `decisions.md` lists it under "Same situation, same decision". A situation under "different decision" is written `[CONFIRM: what to decide when ...]`.
- A customer who mentions their bank gets a reply that offers the faster fix and nothing else: the outcome the risk rule gives, when the owner has confirmed it, otherwise `[CONFIRM: ...]`. No threats, no fees, no blame. A dispute already filed with the bank is not a macro: point to the `chargeback-reply` skill.
- Macros keep the team's voice. A best practice goes into them only if the owner lists its id in `"best_practices"` in `macros.json` (default `[]`). `check.py` then enforces it.

```bash
python3 "$SKILL_DIR/scripts/macros.py" build --dir support-voice-out --platform gorgias
```

## Step 8: voice card

Write `voice-card.md`: 200 words at most, imperative, usable as a system prompt by itself. Greeting, sign-off, length, person, punctuation, structure, apology rule, phrases never used, and the instruction not to state policy from memory. If `decisions.md` exists, one line may state a decision rule from "Same situation, same decision". A risk rule goes in only once the owner has confirmed it. Until then the card says to pass those tickets to a person, as it does for every other decision.

## Step 9: side-by-side test

If `holdout-questions.json` exists: write a reply to each question using only the guide and the card, and save them as `holdout-replies.json` (`{"replies": [{"id": ..., "reply": ...}]}`). Then:

```bash
python3 "$SKILL_DIR/scripts/holdout.py" reveal --dir support-voice-out
```

It refuses until every question has a reply, then writes `side-by-side.md` with the real replies next to yours. Add what it shows under `## Reading`, misses first. Do not score yourself.

## Step 10: check

```bash
python3 "$SKILL_DIR/scripts/check.py" all --dir support-voice-out [--profile refund-policy-pack/profile.json]
```

It fails a guide rule with no evidence line, a count or confidence level that differs from `metrics.json`, a quote that is not in the named ticket's agent replies, a table row with no metric, personal data in any output file, a macro variable that is not in the platform's documentation, a number in a macro that fewer than 2 replies state, a return window that differs from the policy on file, a threat, accusation or blame in a macro, a voice card over 200 words, a `decisions.json` record that the tally would refuse, a `decisions.md` that differs from what the tally writes or has a number in a note, a best-practice gap missing, out of order, with a wrong count, an unverified source, a `Before` sentence not in the ticket or an `After` that changes a fact, a `side-by-side.md` that does not match the replies, and a `[DRAFT]` left anywhere.

Fix every error by changing the text, never by editing `metrics.json`. For `decisions.md`, fix `decisions.json` and run the tally again. Do not present files that have not passed.

## What to show

1. **Voice guide**: the We are / We are not table and the five strongest rules, with the path to the full file.
2. **Inconsistencies**: every conflict, one line each. This comes before macros because it decides what the macros can say.
3. **How the team decides**: the decisions table, every risk rule for the owner to confirm, every "Same situation, different decision" in one line with its ticket IDs, and the rules that held every time. Counts copied from `decisions.md`.
4. **Best-practice gaps**: the top three, each with its count, one before and after, and its source.
5. **Macros**: the list, with what each still needs (`[FILL]`, `[CONFIRM]`), and the path.
6. **Side-by-side test**, if run.
7. **Before you use these**: resolve every `[CONFIRM]`, confirm or change each risk rule, settle every "different decision", and choose which best practices the macros should follow.

Files: `voice-guide.md`, `inconsistencies.md`, `decisions.md`, `best-practice-gaps.md`, `macros.md`, `macros.<platform>.json`, `voice-card.md`, `side-by-side.md`, plus the working files.

## Rules that apply to voice mode

- **No invented policy.** A macro states only what replies or the policy on file state. The rest is `[CONFIRM]`.
- **Variables come from `macro-variables.md`.** Never write a helpdesk variable from memory.
- **Decisions come from the ticket.** A condition or reason goes in `decisions.json` only if the ticket text shows it. A reason the agent did not state is recorded as no reason.
- **The owner decides.** Conflicts, minority habits, risk rules and different decisions in the same situation are reported, not resolved.
