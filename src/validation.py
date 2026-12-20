from .decision import decide
from .privacy import redact
from .responses import render


def variants(r: dict) -> list[str]:
    if (
        r["restricted"]
        or r["risk_level"] in {"HIGH", "CRITICAL"}
        or r["processing_errors"]
        or r["is_superseded"]
        or r["external_send_allowed"]
        or not r["requires_identity_verification"]
        or decide(r)[:2] != (r["risk_level"], r["action"])
    ):
        return []
    if r["action"] != "REQUEST_CLARIFICATION" and (
        r["ticket_lookup_status"] != "MATCHED"
        or r["date_conflict"]
        or r["window"] in {"PASSED", "MISSING"}
    ):
        return []
    base = render(r)
    if not base or redact(base)[1]:
        return []
    greetings = (
        ["Hello,", "Thanks for reaching out."]
        if r["language"] == "English"
        else ["Namaste,", "Message ke liye dhanyavaad."]
    )
    return [base] + [prefix + " " + base for prefix in greetings]


def valid(r: dict, text: str) -> bool:
    return bool(text and text in variants(r))
