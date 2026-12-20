"""Holdout examples with different references, dates, offsets and conversation histories."""

import json

import pytest

from src.exporter import spreadsheet
from src.pipeline import process
from src.validation import valid


def batch(
    *bodies,
    when="2028-02-28T19:30:00Z",
    day="2028-02-29",
    slot="09:15-11:45",
    status="scheduled",
):
    inbox = []
    for i, body in enumerate(bodies):
        msg = {"id": f"q{i}", "received": when, "subject": "", "body": body}
        if isinstance(body, dict):
            msg.update(body)
        inbox.append(msg)
    ticket = dict(ticket="SR-81234", status=status, visit_date=day, slot=slot)
    return process(
        {
            "inbox": inbox,
            "open_tickets_export": {
                "exported_at": "2028-02-28T12:20:00+05:30",
                "tickets": [ticket],
            },
        }
    )


STATUS = "SR-81234 status"


@pytest.mark.parametrize(
    "phrase",
    [
        "plug is melting",
        "short circuit",
        "gas is leaking",
        "electric current lag raha hai",
        "धुआं निकल रहा है",
        "chingaari nikal rahi hai",
        "flames in the motor",
    ],
)
def test_hazard_beats_routine(phrase):
    r = batch(STATUS + " " + phrase)[0]
    assert r["action"] == "URGENT_ESCALATION" and not r["draft_reply"]


@pytest.mark.parametrize(
    "phrase,intent",
    [
        ("technician demanded extra fees", "TECHNICIAN_MISCONDUCT"),
        ("technician asked for more money", "TECHNICIAN_MISCONDUCT"),
        ("do baar repair kiya phir bhi kharab", "REPEATED_SERVICE_FAILURE"),
        ("paisa wapas kab milega", "REFUND_REQUEST"),
        ("visit postpone kar do", "CANCELLATION_REQUEST"),
        ("कृपया रद्द करें", "CANCELLATION_REQUEST"),
        ("repaired three times and still faulty", "REPEATED_SERVICE_FAILURE"),
        ("I need to change my appointment", "CANCELLATION_REQUEST"),
    ],
)
def test_competing_intent(phrase, intent):
    r = batch(STATUS + " " + phrase)[0]
    assert r["primary_intent"] == intent and not r["draft_reply"]


@pytest.mark.parametrize(
    "phrase",
    [
        "order KH-87654 status",
        "status on my payment",
        "service status for invoice KH-12345",
        "special offer question about " + STATUS,
    ],
)
def test_unclear_business_domain(phrase):
    r = batch(phrase)[0]
    assert r["requires_human_review"] and not r["draft_reply"]


@pytest.mark.parametrize(
    "label,secret",
    [
        ("Passport number", "Z1234567"),
        ("Aadhaar", "2345.6789.0123"),
        ("PAN", "ABCPE1234X"),
        ("mobile", "+91-98765-43210"),
        ("email", "someone+alias@example.org"),
        ("card", "4111 1111 1111 1111"),
    ],
)
def test_sensitive_export(label, secret):
    rows = batch(f"{STATUS} {label} {secret}")
    for output in [json.dumps(rows), spreadsheet(rows)]:
        assert secret not in output
    assert rows[0]["ticket_id"] == "SR-81234"
    assert rows[0]["pii_detected"] and not rows[0]["automation_candidate"]


def test_separate_fields_are_not_a_reference():
    assert not batch({"subject": "Status SR", "body": "81234"})[0]["ticket_id"]


@pytest.mark.parametrize(
    "ref",
    [
        "SR-81234.56",
        "SR-81234_3",
        "SR-81234–7",
        "SR-81234/7",
        "SR-81234/81235",
        "SR-81234 SR-11111",
    ],
)
def test_invalid_suffix(ref):
    row = batch("status " + ref)[0]
    assert not row["ticket_status"] and "29 February" not in (row["draft_reply"] or "")


def test_offset_and_leap_day():
    r = batch(STATUS + " today")[0]
    assert r["window"] == "LATER_TODAY" and "29 February 2028" in r["draft_reply"]
    assert batch(STATUS, when="2028-02-29T03:45:00Z")[0]["window"] == "ACTIVE"
    assert batch(STATUS, when="2028-02-29T06:15:00Z")[0]["window"] == "PASSED"
    assert not batch(STATUS + " tomorrow")[0]["draft_reply"]


@pytest.mark.parametrize(
    "condition",
    [
        {"slot": "24:00-25:00"},
        {"slot": None},
        {"day": None},
        {"slot": "12:00-09:00"},
        {"when": "2028-02-28T09:00:00+05:30"},
    ],
)
def test_unusable_schedule(condition):
    assert not batch(STATUS, **condition)[0]["draft_reply"]


def test_no_promotion_suppression():
    a, b = batch(STATUS, {"subject": "Re: status", "body": "Free trial SR-81234"})
    assert not a["is_superseded"] and not b["is_follow_up"]


def test_identity_bridge():
    a, b, c = batch(
        {"body": STATUS, "sender": "one@example.test"},
        STATUS,
        {"body": STATUS, "sender": "two@example.test"},
    )
    assert not a["is_superseded"] and not c["is_follow_up"]


def test_cancellation_persists():
    a, b, c = batch(STATUS, "Please cancel SR-81234", STATUS)
    assert a["is_superseded"] and not b["draft_reply"] and not c["draft_reply"]


def test_followup_without_reference():
    a, b = batch(
        {"subject": "Update", "body": STATUS, "thread_id": "t"},
        {
            "subject": "Re: Update",
            "body": "Smoke coming from the unit",
            "thread_id": "t",
        },
    )
    assert (
        a["is_superseded"] and b["related_message_ids"] == ["q0"] and b["priority"] == 1
    )
    assert not b["ticket_id"]


@pytest.mark.parametrize("claim", ["2028-03-01", "08:15-10:15"])
def test_conflicting_visit(claim):
    row = batch(STATUS + " appointment " + claim)[0]
    assert row["date_conflict"] and not row["draft_reply"]


@pytest.mark.parametrize("status", ["unassigned", "awaiting_part"])
def test_inconsistent_status(status):
    assert not batch(STATUS, status=status)[0]["draft_reply"]


def test_stale_snapshot():
    assert not batch(STATUS, when="2028-03-10T00:00:00Z", day="2028-03-12")[0][
        "draft_reply"
    ]


def test_draft_blocks_tampering():
    row = batch(STATUS)[0]
    for change in [
        dict(primary_intent="PRODUCT_SAFETY"),
        dict(ticket_id="SR-99999"),
        dict(instruction_flag=True),
        dict(is_superseded=True),
        dict(external_send_allowed=True),
    ]:
        assert not valid(row | change, row["draft_reply"])


def test_personal_data_not_repeated_in_errors():
    rows = batch(
        {"id": "someone@example.org", "body": "=SUM(2,5)", "received": "bad time"}
    )
    assert rows[0]["processing_errors"] and "someone" not in json.dumps(rows)
    assert "'=SUM" in spreadsheet(rows)
