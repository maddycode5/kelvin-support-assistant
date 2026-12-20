import re
from collections import defaultdict
from datetime import date, datetime

from .classifier import ROUTINE
from .privacy import clean

REF = re.compile(r"\b(SR|KH) *[‐‑–—-]? *([0-9]{5})(?!\w|[‐‑–—/-]\w|\.\d)", re.I)
STATUSES = {"SCHEDULED", "CLOSED", "UNASSIGNED", "AWAITING_PART", "AWAITING_DOCUMENTS"}


def conflicting_visit(text: str, day: date, slot: str, local: datetime) -> bool:
    """Compare explicit visit details conservatively in the export's local offset."""
    delta = (day - local.date()).days
    if re.search(r"\b(today|aaj)\b", text, re.I) and delta != 0:
        return True
    if re.search(r"\btomorrow\b", text, re.I) and delta != 1:
        return True
    for value in re.findall(r"\b\d{4}-\d{2}-\d{2}\b", text):
        if value != day.isoformat():
            return True
    for start, end in re.findall(
        r"\b(\d{1,2}:\d{2}) *(?:to|[-–]) *(\d{1,2}:\d{2})\b", text, re.I
    ):
        if f"{start.zfill(5)}-{end.zfill(5)}" != slot:
            return True
    return False


def timestamp(value: object) -> datetime | None:
    try:
        t = datetime.fromisoformat(clean(value))
        return t if t.tzinfo else None
    except ValueError:
        return None


def index_tickets(tickets: list) -> dict:
    index = defaultdict(list)
    for item in tickets:
        match = REF.fullmatch(
            clean(item.get("ticket")) if isinstance(item, dict) else ""
        )
        if match and match[1].upper() == "SR":
            index["SR-" + match[2]].append(item)
    return index


def lookup(
    text: str,
    index: dict,
    intent: str,
    received: datetime | None,
    exported: datetime | None,
) -> dict:
    refs = {prefix.upper() + "-" + num for prefix, num in REF.findall(text)}
    ids = sorted(x for x in refs if x.startswith("SR"))
    orders = sorted(refs - set(ids))
    malformed = re.search(r"\bsr(?=\b|\d)", REF.sub("", text), re.I)
    key = ids[0] if len(ids) == 1 else None
    records = index.get(key, [])
    if len(ids) > 1 or len(records) > 1 or (ids and malformed):
        state = "AMBIGUOUS"
    elif malformed:
        state = "INVALID_FORMAT"
    elif key:
        state = "MATCHED" if records else "NOT_FOUND"
    else:
        state = "MISSING" if intent in ROUTINE else "NOT_APPLICABLE"
    ticket = records[0] if state == "MATCHED" else {}
    status = clean(ticket.get("status")).upper()
    out = dict(
        ticket_id=key,
        ticket_references=ids,
        order_id=orders[0] if len(orders) == 1 else None,
        order_references=orders,
        ticket_lookup_status=state,
        ticket_status=(status if status in STATUSES else "UNKNOWN") if ticket else None,
        visit_date=None,
        visit_slot=None,
        window="MISSING" if status == "SCHEDULED" else "NOT_APPLICABLE",
        date_conflict=False,
    )
    try:
        day = date.fromisoformat(clean(ticket.get("visit_date")))
        slot = clean(ticket.get("slot"))
        if not re.fullmatch(r"\d\d:\d\d-\d\d:\d\d", slot):
            return out
        start, end = [
            datetime.fromisoformat(f"{day}T{part}") for part in slot.split("-")
        ]
        if end <= start:
            return out
        out.update(visit_date=day.isoformat(), visit_slot=slot)
        if received and exported and status == "SCHEDULED":
            local = received.astimezone(exported.tzinfo).replace(tzinfo=None)
            out["window"] = (
                "PASSED"
                if local >= end
                else "ACTIVE"
                if local >= start
                else "LATER_TODAY"
                if day == local.date()
                else "FUTURE"
            )
            out["date_conflict"] = conflicting_visit(text, day, slot, local)
    except (ValueError, OverflowError):
        pass
    return out
