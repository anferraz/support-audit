# Column mapping for a generic CSV

Run `python3 scripts/ingest.py export.csv --columns` to see the header row, then pass one `--map field="Column name"` per field.

One row per ticket:

    --map ticket_id="Case" --map customer_message="Question" --map agent_reply="Answer"
    --map agent_name="Handled by" --map customer_name="Contact" --map customer_email="Contact email"
    --map subject="Topic" --map created="Opened" --map tags="Labels"

One row per message:

    --map ticket_id="conversation_id" --map body="message" --map role="sender_type" --map author_name="sender"

Map the name and email columns even though the guide never shows them: that is how the redaction step learns which names to mask.
