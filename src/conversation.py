"""Link earlier contacts conservatively. Never copy a ticket from a thread."""

import re
from datetime import datetime, timedelta

from .classifier import ROUTINE

EXCLUDED = {"SALES_PROMOTION", "VENDOR_INVOICE"}
CHANGES = {
    "PRODUCT_SAFETY",
    "GENERAL_COMPLAINT",
    "TECHNICIAN_MISCONDUCT",
    "CANCELLATION_REQUEST",
    "REPEATED_SERVICE_FAILURE",
    "REFUND_REQUEST",
}


class Conversations:
    def __init__(self) -> None:
        self.latest: dict[tuple, dict] = {}

    def link(self, row: dict, sender: str, thread: str, when: datetime | None) -> None:
        intent = row["primary_intent"]
        state = row["ticket_lookup_status"]
        ticket = row["ticket_id"]
        if (
            not when
            or row["processing_errors"]
            or intent in EXCLUDED
            or state in {"AMBIGUOUS", "INVALID_FORMAT"}
            or not (ticket or thread)
        ):
            return
        # Never bridge known and missing senders. Provider thread IDs override subjects.
        key = (sender, thread, ticket if not thread else None)
        old = self.latest.get(key)
        if old:
            gap = when - datetime.fromisoformat(old["received_at"])
            related = (
                thread
                or (
                    row["normalized_subject"]
                    and row["normalized_subject"] == old["normalized_subject"]
                )
                or intent in ROUTINE
                and old["primary_intent"] in ROUTINE
                or intent in CHANGES
                or old["primary_intent"] in CHANGES
                or old["priority"] <= 2
                or row["restricted"]
                or row["reply_depth"]
                or re.search(
                    r"\bagain\b|follow.?up|earlier mail", row["redacted_body"], re.I
                )
            )
            conflict = ticket and old["ticket_id"] and ticket != old["ticket_id"]
            if related and not conflict and gap <= timedelta(days=7):
                row.update(
                    related_message_ids=old["related_message_ids"]
                    + [old["message_id"]],
                    conversation_group_id=old["conversation_group_id"],
                    is_follow_up=True,
                    prior_escalation=old["priority"] <= 2
                    or old["prior_escalation"]
                    or old["primary_intent"] in CHANGES,
                )
                if old["draft_reply"]:
                    old.update(
                        is_superseded=True,
                        automation_candidate=False,
                        superseded_by=row["message_id"],
                    )
            elif not conflict and gap <= timedelta(days=7):
                # An unrelated topic must not displace the existing contact.
                return
        self.latest[key] = row
