import json
import re
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

from src import llm_adapter as model
from src.exporter import spreadsheet, summary
from src.pipeline import ROOT

from .review import detail


def chart(rows: list, key: str, title: str) -> None:
    with st.container(border=True):
        st.markdown("**" + title + "**")
        data = pd.Series(
            [r[key].replace("_", " ").title() for r in rows]
        ).value_counts()
        for label, count in data.items():
            st.progress(float(count / len(rows)), text=f"{label}  ·  {count}")


def table(rows: list, fields: str) -> None:
    df = pd.DataFrame(rows).reindex(columns=fields.split())
    df.columns = [k.replace("_", " ").title() for k in df.columns]
    st.dataframe(df, hide_index=True, width="stretch")


def overview(rows: list) -> None:
    s = summary(rows)
    metrics = [
        ("Emails", s["total"]),
        (
            "Active drafts",
            sum(r["draft_available"] for r in rows),
        ),
        (
            "Awaiting review",
            sum(r["needs_review"] for r in rows),
        ),
        ("Critical", s["risk_level"].get("CRITICAL", 0)),
        ("Sensitive", s["sensitive"]),
        ("Follow-ups", s["follow_ups"]),
    ]
    for col, (label, value) in zip(st.columns(6), metrics):
        col.metric(label, value, border=True)
    st.subheader("Priority cases")
    table(
        [r for r in rows if r["priority"] <= 2],
        "message_id risk_level redacted_subject assigned_team review_status",
    )
    a, b = st.columns(2)
    with a:
        chart(rows, "effective_intent", "Customer intent")
    with b:
        chart(rows, "risk_level", "Risk distribution")
        chart(rows, "action", "Recommended action")


FILTERS = {
    "risk_level": "Risk Level",
    "effective_intent": "Intent",
    "action": "Action",
    "ticket_status": "Ticket Status",
    "language": "Language",
    "review_status": "Review Status",
    "pii_detected": "Sensitive information",
    "is_follow_up": "Follow-up",
}


def reset_search() -> None:
    st.session_state["inbox_search"] = ""
    for field in FILTERS:
        st.session_state["filter_" + field] = []


def workspace(rows: list, page: str, latest: dict, reviewer: str) -> None:
    focus = st.session_state.pop("review_focus", None)
    if page == "Inbox":
        base = rows
        q = (
            st.text_input(
                "Search inbox",
                placeholder="Search by subject, message, ticket or order",
                key="inbox_search",
            )
            .strip()
            .casefold()
        )
        q = re.sub(r"\b(sr|kh)[ -]?(\d{5})\b", r"\1-\2", q)
        rows = [
            r
            for r in rows
            if q
            in " ".join(
                str(r[k] or "")
                for k in [
                    "message_id",
                    "redacted_subject",
                    "redacted_body",
                    "ticket_id",
                    "order_id",
                ]
            ).casefold()
        ]
        with st.expander("Filters"):
            cols = st.columns(4)
            for i, (k, label) in enumerate(FILTERS.items()):
                options = sorted({str(r[k]) for r in base})
                key = "filter_" + k
                if k == "review_status":
                    options = sorted(
                        set(options)
                        | {
                            "Pending",
                            "Approved",
                            "Edited",
                            "Rejected",
                            "Escalated",
                            "Corrected",
                            "Reviewed",
                            "Superseded",
                        }
                    )
                values = cols[i % 4].multiselect(
                    label,
                    options,
                    key=key,
                    format_func=lambda v: {
                        "None": "No match",
                        "True": "Yes",
                        "False": "No",
                    }.get(v, v),
                )
                if values:
                    rows = [r for r in rows if str(r[k]) in values]
        active = sum(bool(st.session_state["filter_" + k]) for k in FILTERS)
        st.button(
            "Clear search and filters",
            on_click=reset_search,
            disabled=not (active or q),
        )
        if active:
            st.caption(f"Active filters · {active}")
        table(
            rows,
            "message_id received_at redacted_subject effective_intent ticket_id risk_level action review_status",
        )
    elif page == "Escalations":
        rows = [
            r
            for r in rows
            if r["priority"] <= 2
            or r["review_status"] == "Escalated"
            or r["assigned_team"] in {"Refunds", "Accounts"}
            or r["correction"]
        ]
        table(rows, "priority message_id assigned_team decision_reason review_status")
    else:
        rows = [r for r in rows if r["needs_review"]]
    if not rows:
        st.info("No matching messages.")
        return
    by_id = {r["message_id"]: r for r in rows}
    # Streamlit rebuilds a selector when its options are reordered.
    selector = "select" + page
    if focus in by_id:
        st.session_state[selector] = focus
    mid = st.selectbox(
        f"Open message · {len(rows)} " + ("result" if len(rows) == 1 else "results"),
        list(by_id),
        format_func=lambda x: f"{x}   /   {by_id[x]['redacted_subject']}",
        key=selector,
    )
    st.caption("Local decision · " + by_id[mid]["review_status"])
    detail(by_id[mid], latest.get(mid, {}), reviewer)


def analytics(rows: list, events: list) -> None:
    drafts = [r for r in rows if r["draft_reply"] and not r["is_superseded"]]
    reviewed = [r for r in drafts if r["review_status"] in {"Approved", "Rejected"}]

    def rate(n, d):
        return f"{n / d:.0%}" if d else "—"

    values = [
        (
            "Approval",
            rate(
                sum(r["review_status"] == "Approved" for r in reviewed), len(reviewed)
            ),
        ),
        (
            "Draft edits",
            rate(
                sum(
                    bool(r["edited_reply"] and r["edited_reply"] != r["draft_reply"])
                    for r in drafts
                ),
                len(drafts),
            ),
        ),
        (
            "Escalation",
            rate(
                sum(
                    r["priority"] <= 2 or r["review_status"] == "Escalated"
                    for r in rows
                ),
                len(rows),
            ),
        ),
        (
            "Future coverage",
            rate(
                sum(r["automation_candidate"] for r in rows),
                len(rows),
            ),
        ),
    ]
    for col, (label, v) in zip(st.columns(4), values):
        col.metric(label, v, border=True)
    st.caption(
        "Approval uses current approvals and rejections. Edits compare the latest saved text to each non-superseded suggestion. Escalation counts high and critical cases, including elevated reviews. Future coverage excludes rejected, corrected and escalated drafts."
    )
    st.info(
        f"Illustration · {len(drafts) * 2} minutes saved if each current draft takes 2 fewer minutes than manual composition. No timing data collected."
    )
    a, b = st.columns(2)
    with a:
        chart(rows, "primary_intent", "Original categories")
    with b:
        chart(rows, "review_status", "Review outcomes")
    st.subheader("Corrections")
    table(
        [e for e in events if e["status"] == "Corrected"],
        "message_id correction reason reviewer reviewed_at",
    )


def settings(rows: list) -> None:
    enabled = model.ENABLED and "demo_db" not in st.session_state
    st.write(f"Fictional sample · data/client-inbox.json · {len(rows)} messages")
    st.write(
        "Mode · "
        + ("Local greeting selection" if enabled else "Deterministic templates")
    )
    st.write(f"Ollama · {model.MODEL} · " + ("Enabled" if enabled else "Disabled"))
    if "demo_db" not in st.session_state and st.button("Check local availability"):
        st.write("Model available" if model.available() else "Model unavailable")

    def rerun():
        st.session_state.pop("rows", None)
        st.session_state["replayed"] = True

    st.button("Rerun processing", on_click=rerun)
    if st.session_state.pop("replayed", False):
        st.success(f"Reprocessed {len(rows)} messages. Review history retained.")
    st.caption(
        "Replay retains local reviews. Exports contain redacted recommendations and current review decisions."
    )
    files = {
        "reviews.json": json.dumps(rows, indent=2, ensure_ascii=False).encode("utf8"),
        "reviews.csv": spreadsheet(rows).encode("utf-8-sig"),
    }
    st.download_button(
        "Download JSON",
        files["reviews.json"],
        "reviews.json",
        "application/json",
        on_click="ignore",
    )
    st.download_button(
        "Download CSV",
        files["reviews.csv"],
        "reviews.csv",
        "text/csv",
        on_click="ignore",
    )
    if "demo_db" not in st.session_state and st.button(
        "Save both files locally",
        help="Use this if the browser blocks downloads. Creates a new folder under local_exports in the project.",
    ):
        folder = (
            ROOT
            / "local_exports"
            / datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
        )
        try:
            folder.mkdir(parents=True)
            for name, content in files.items():
                (folder / name).write_bytes(content)
        except OSError:
            st.error(
                "Could not save both files. Check folder permissions and free space."
            )
        else:
            st.success(
                f"Saved reviews.json and reviews.csv in local_exports/{folder.name}"
            )
