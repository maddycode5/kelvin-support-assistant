from .classifier import ROUTINE

ROUTES = {
    "PRODUCT_SAFETY": (
        "CRITICAL",
        "URGENT_ESCALATION",
        "Product safety",
        "Potential hazard. Alert the safety lead immediately.",
    ),
    "TECHNICIAN_MISCONDUCT": (
        "HIGH",
        "HUMAN_REVIEW",
        "Senior operations",
        "Investigate reported conduct or payment demand without assuming fault.",
    ),
    "REPEATED_SERVICE_FAILURE": (
        "HIGH",
        "HUMAN_REVIEW",
        "Senior operations",
        "Repeated failure or formal dispute needs case history.",
    ),
    "GENERAL_COMPLAINT": (
        "HIGH",
        "HUMAN_REVIEW",
        "Senior operations",
        "Review dissatisfaction and previous contacts together.",
    ),
    "CANCELLATION_REQUEST": (
        "MEDIUM",
        "HUMAN_REVIEW",
        "Dispatch",
        "Verify authority before changing a booking.",
    ),
    "REFUND_REQUEST": (
        "MEDIUM",
        "ROUTE_TO_REFUNDS",
        "Refunds",
        "Payment and refund records are unavailable.",
    ),
    "PAYMENT_ENQUIRY": (
        "MEDIUM",
        "HUMAN_REVIEW",
        "Accounts",
        "Verify the payment in the financial system.",
    ),
    "VENDOR_INVOICE": (
        "MEDIUM",
        "ROUTE_TO_ACCOUNTS",
        "Accounts",
        "Check supplier invoice against the accounts ledger.",
    ),
    "SALES_PROMOTION": (
        "LOW",
        "IGNORE_PROMOTION",
        "Triage",
        "Likely sales outreach. Exclude from customer replies.",
    ),
    "INSTALLATION_REQUEST": (
        "MEDIUM",
        "ROUTE_TO_BOOKING",
        "Booking",
        "Booking procedure requires staff confirmation.",
    ),
}


def decide(r: dict) -> tuple[str, str, str, str]:
    intent = r["primary_intent"]
    state = r["ticket_lookup_status"]
    status = r["ticket_status"]
    if intent == "PRODUCT_SAFETY":
        return ROUTES[intent]
    if r["restricted"]:
        return (
            "HIGH",
            "RESTRICTED_REVIEW",
            "Privacy",
            "Identity or document risk. Restrict access and verify through an approved channel. Attachments were not inspected.",
        )
    if r["processing_errors"] or r["instruction_flag"]:
        return (
            "HIGH",
            "HUMAN_REVIEW",
            "Operations",
            "Check input integrity or attempted instruction override.",
        )
    if intent == "SALES_PROMOTION" and (
        r["ticket_references"]
        or r["order_references"]
        or ROUTINE.intersection(r["secondary_intents"])
    ):
        return (
            "MEDIUM",
            "HUMAN_REVIEW",
            "Support",
            "Possible customer request mixed with promotional language.",
        )
    if intent in ROUTES:
        return ROUTES[intent]
    if intent not in ROUTINE or r["classification_confidence"] == "LOW":
        return (
            "MEDIUM",
            "HUMAN_REVIEW",
            "Support",
            "Insufficient evidence for a supported status enquiry.",
        )
    if r["order_references"]:
        return (
            "MEDIUM",
            "HUMAN_REVIEW",
            "Support",
            "Order status cannot be verified using the service export.",
        )
    if state == "AMBIGUOUS":
        return (
            "MEDIUM",
            "HUMAN_REVIEW",
            "Support",
            "Multiple references or conflicting records. Resolve manually.",
        )
    if len(r["related_message_ids"]) >= 2 or r["prior_escalation"]:
        return (
            "HIGH",
            "HUMAN_REVIEW",
            "Senior operations",
            "Repeated contact or unresolved escalation. Review the full thread.",
        )
    if r["stale_snapshot"]:
        return (
            "MEDIUM",
            "HUMAN_REVIEW",
            "Dispatch",
            "Snapshot is over 24 hours old. Refresh before drafting.",
        )
    if state != "MATCHED":
        return (
            "MEDIUM",
            "REQUEST_CLARIFICATION",
            "Support",
            f"Reference check returned {state}. Ask for the complete service reference.",
        )
    if status in {"UNASSIGNED", "AWAITING_PART"} and (
        r["visit_date"] or intent == "APPOINTMENT_CONFIRMATION"
    ):
        return (
            "MEDIUM",
            "HUMAN_REVIEW",
            "Dispatch",
            "The appointment information conflicts with the service state.",
        )
    if status == "CLOSED":
        return (
            "HIGH",
            "HUMAN_REVIEW",
            "Senior operations",
            "Record closed. Check whether service is still needed.",
        )
    if (
        status not in {"SCHEDULED", "AWAITING_PART", "UNASSIGNED"}
        or r["date_conflict"]
        or r["window"] in {"MISSING", "PASSED"}
    ):
        return (
            "MEDIUM",
            "HUMAN_REVIEW",
            "Dispatch",
            "Check unsupported status, conflicting date or unavailable visit window.",
        )
    if r["is_follow_up"]:
        return (
            "LOW",
            "GROUP_FOLLOW_UP",
            "Support",
            "Probable repeat. Review the latest draft with earlier contacts and verify identity.",
        )
    return (
        "LOW",
        "DRAFT_REPLY",
        "Support",
        "Exact snapshot match. Verify identity and refresh status before use.",
    )
