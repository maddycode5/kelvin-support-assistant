from datetime import date, datetime


def render(r: dict) -> str | None:
    hi = r["language"] != "English"
    if r["action"] == "REQUEST_CLARIFICATION":
        return (
            "Kripya apna poora service ticket number check karke bhejein. ID documents na bhejein."
            if hi
            else "Could you check and share your complete service ticket number? Please leave out personal documents."
        )
    if r["action"] not in {"DRAFT_REPLY", "GROUP_FOLLOW_UP"}:
        return None
    key = r["ticket_id"]
    if r["ticket_status"] == "SCHEDULED":
        day = date.fromisoformat(r["visit_date"]).strftime("%d %B %Y")
        a, b = [
            datetime.strptime(t, "%H:%M").strftime("%I:%M %p").lstrip("0")
            for t in r["visit_slot"].split("-")
        ]
        if hi:
            return f"Hamare record mein {key} ki visit {day} ko {a} se {b} ke beech scheduled hai. Exact arrival time ka live update available nahi hai."
        return f"Our schedule shows a visit for {key} on {day} between {a} and {b}. This is a planned window. We don’t have live arrival information."
    if r["ticket_status"] == "UNASSIGNED":
        return (
            f"Intezaar ke liye maaf kijiye. Hamare record mein {key} ke liye technician abhi assign nahi hua hai."
            if hi
            else f"Sorry for the wait. Our records show that a technician has yet to be assigned to {key}."
        )
    if r["ticket_status"] == "AWAITING_PART":
        return (
            f"Hamare record ke mutabik {key} ke liye part ka intezaar hai. Delivery date available nahi hai."
            if hi
            else f"Sorry for the delay. Our records show that {key} is awaiting a part. We don’t have a delivery date."
        )
    return None
