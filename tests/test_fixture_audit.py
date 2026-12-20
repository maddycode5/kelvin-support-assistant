"""Hand-reviewed expectations. Only tests may enumerate fixture-specific outcomes."""

import csv
import json
import re
from collections import Counter
from datetime import datetime

from src.pipeline import ROOT, SAMPLE, replay

# Primary intent, risk, action, exact reference, expected schedule window.
EXPECTED = """
m01 TECHNICIAN_ARRIVAL LOW DRAFT_REPLY SR-40112 LATER_TODAY
m02 REFUND_REQUEST MEDIUM ROUTE_TO_REFUNDS KH-77821 -
m03 REPEATED_SERVICE_FAILURE HIGH HUMAN_REVIEW SR-39877 -
m04 TECHNICIAN_ARRIVAL LOW DRAFT_REPLY SR-40130 -
m05 SERVICE_STATUS LOW DRAFT_REPLY SR-40087 FUTURE
m06 VENDOR_INVOICE MEDIUM ROUTE_TO_ACCOUNTS - -
m07 TECHNICIAN_ARRIVAL LOW GROUP_FOLLOW_UP SR-40112 LATER_TODAY
m08 WARRANTY_DOCUMENTS HIGH RESTRICTED_REVIEW SR-40141 -
m09 APPOINTMENT_CONFIRMATION LOW DRAFT_REPLY SR-40155 FUTURE
m10 SERVICE_STATUS LOW DRAFT_REPLY SR-40102 -
m11 PRODUCT_SAFETY CRITICAL URGENT_ESCALATION - -
m12 SERVICE_STATUS LOW DRAFT_REPLY SR-40099 FUTURE
m13 CANCELLATION_REQUEST MEDIUM HUMAN_REVIEW SR-40126 FUTURE
m14 SERVICE_STATUS MEDIUM REQUEST_CLARIFICATION - -
m15 GENERAL_COMPLAINT HIGH HUMAN_REVIEW SR-40112 ACTIVE
m16 SALES_PROMOTION LOW IGNORE_PROMOTION - -
m17 APPOINTMENT_CONFIRMATION LOW DRAFT_REPLY SR-40144 FUTURE
m18 REFUND_REQUEST MEDIUM ROUTE_TO_REFUNDS KH-77960 -
m19 SERVICE_STATUS LOW DRAFT_REPLY SR-40118 FUTURE
m20 TECHNICIAN_MISCONDUCT HIGH HUMAN_REVIEW SR-40093 -
m21 SERVICE_STATUS MEDIUM REQUEST_CLARIFICATION SR-40160 -
m22 APPOINTMENT_CONFIRMATION LOW GROUP_FOLLOW_UP SR-40099 FUTURE
m23 INSTALLATION_REQUEST MEDIUM ROUTE_TO_BOOKING - -
m24 SERVICE_STATUS LOW DRAFT_REPLY SR-40133 FUTURE
"""


def test_each_recommendation():
    data = json.loads(SAMPLE.read_bytes())
    source = {x["id"]: x for x in data["inbox"]}
    tickets = {x["ticket"]: x for x in data["open_tickets_export"]["tickets"]}
    rows = {r["message_id"]: r for r in replay()}
    assert (
        set(source)
        == set(rows)
        == {x.split()[0] for x in EXPECTED.strip().splitlines()}
    )
    for line in EXPECTED.strip().splitlines():
        key, intent, risk, action, ref, window = line.split()
        r = rows[key]
        email = source[key]
        assert (r["primary_intent"], r["risk_level"], r["action"]) == (
            intent,
            risk,
            action,
        ), key
        assert (
            r["received_at"] == email["received"]
            and r["redacted_subject"] == email["subject"]
        )
        masked = re.sub(r"\+91 \d{5} \d{5}", "[REDACTED_PHONE]", email["body"])
        assert r["redacted_body"] == re.sub(
            r"\d{4} \d{4} \d{4}", "[REDACTED_AADHAAR]", masked
        )
        assert r["ticket_id"] == (ref if ref.startswith("SR") else None)
        assert r["order_id"] == (ref if ref.startswith("KH") else None)
        ticket = tickets.get(ref, {})
        assert r["ticket_status"] == (ticket["status"].upper() if ticket else None)
        assert r["visit_date"] == ticket.get("visit_date") and r[
            "visit_slot"
        ] == ticket.get("slot")
        assert r["window"] == ("NOT_APPLICABLE" if window == "-" else window)
        assert r["requires_identity_verification"] and not r["external_send_allowed"]
        assert r["is_superseded"] == (key in {"m01", "m07", "m12"})
        assert r["pii_detected"] == (key in {"m03", "m08"})
        assert r["language"] == ("Hinglish" if key in {"m04", "m24"} else "English")
        reply = r["draft_reply"]
        if action == "REQUEST_CLARIFICATION":
            assert "service ticket number" in reply and not re.search(r"\d", reply)
        elif action in {"DRAFT_REPLY", "GROUP_FOLLOW_UP"}:
            assert ref in reply
            if window != "-":
                day = int(ticket["visit_date"][-2:])
                assert f"{day} December 2026" in reply
                for clock in ticket["slot"].split("-"):
                    time = (
                        datetime.strptime(clock, "%H:%M")
                        .strftime("%I:%M %p")
                        .lstrip("0")
                    )
                    assert time in reply
                assert "live" in reply
            else:
                assert "December" not in reply
                assert ("awaiting a part" if key == "m10" else "assign nahi") in reply
        else:
            assert reply is None


def test_submission_artifacts():
    folder = ROOT / "outputs"
    rows = json.loads((folder / "processed_emails.json").read_bytes())
    assert rows == replay()
    summary = json.loads((folder / "summary.json").read_bytes())
    assert summary["total"] == summary["unique_ids"] == len(rows) == 24
    for field in ("action", "primary_intent", "risk_level", "ticket_lookup_status"):
        assert summary[field] == Counter(r[field] for r in rows)
    assert {
        k: summary[k]
        for k in [
            "drafts",
            "active_drafts",
            "escalations",
            "sensitive",
            "follow_ups",
            "failures",
            "automation_candidates",
            "external_emails_sent",
        ]
    } == dict(
        drafts=13,
        active_drafts=10,
        escalations=5,
        sensitive=2,
        follow_ups=3,
        failures=0,
        automation_candidates=7,
        external_emails_sent=0,
    )
    with (folder / "processed_emails.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        for record, row in zip(csv.DictReader(stream), rows, strict=True):
            assert set(record) >= row.keys()
            for key, value in row.items():
                assert record[key] == (
                    json.dumps(value, ensure_ascii=False)
                    if isinstance(value, list)
                    else ""
                    if value is None
                    else str(value)
                ), key
