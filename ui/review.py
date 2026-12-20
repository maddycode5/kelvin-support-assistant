import streamlit as st

from src import database as db
from src.classifier import RULES
from src.validation import valid, variants


def detail(r: dict, current: dict, reviewer: str) -> None:
    mid = r["message_id"]
    version = current.get("event", 0)
    key = f"{mid}-{version}"

    def record(status: str, **kwargs) -> None:
        try:
            if status in {"Edited", "Approved"}:
                kwargs["text"] = st.session_state[editor_key]
            db.save(
                r,
                status,
                session_db=st.session_state.get("demo_db"),
                version=version,
                reviewer=reviewer,
                **kwargs,
            )
            st.session_state["review_focus"] = mid
            st.session_state["review_notice"] = f"{mid} · {status} · Saved"
        except ValueError as exc:
            st.error(str(exc))

    left, right = st.columns([0.95, 1.2])
    with left, st.container(border=True):
        st.caption(f"{mid}   /   {r['language']}   /   {r['received_at']}")
        st.text(r["redacted_subject"])
        st.text(r["redacted_body"])
        if r["pii_types"]:
            st.warning(" · ".join(r["pii_types"]))
        st.divider()
        st.markdown("**Conversation**")
        st.write(
            "Earlier messages · " + (", ".join(r["related_message_ids"]) or "None")
        )
        if r["is_follow_up"]:
            st.caption("Probable match only. Verify the sender separately.")
        st.markdown("**Service record**")
        st.write(
            " · ".join(
                str(r[k])
                for k in [
                    "ticket_id",
                    "ticket_lookup_status",
                    "ticket_status",
                    "visit_date",
                    "visit_slot",
                    "window",
                    "order_id",
                ]
                if r[k] and r[k] != "NOT_APPLICABLE"
            )
            or "No applicable record"
        )
        st.caption(f"Snapshot · {r['ticket_exported_at']}")
    with right, st.container(border=True):
        st.badge(
            r["risk_level"],
            color="red"
            if r["priority"] <= 2
            else "orange"
            if r["priority"] == 3
            else "green",
        )
        st.markdown(
            "**"
            + r["effective_intent"].replace("_", " ").title()
            + "** · "
            + r["assigned_team"]
        )
        st.write(r["action"].replace("_", " ").title() + " · " + r["decision_reason"])
        st.caption(" / ".join(r["triggered_rules"]))
        if current.get("correction"):
            st.warning(
                "Original classification · "
                + r["primary_intent"]
                + " · Draft approval blocked"
            )
        if r["is_superseded"]:
            st.info("Superseded by " + r["superseded_by"])
        if (
            r["draft_reply"]
            and not current.get("correction")
            and r["review_status"] != "Escalated"
        ):
            st.markdown("**Suggested reply**")
            st.write(r["draft_reply"])
            st.caption(
                f"{r['validation_status']} · {r['draft_source']} · Verify identity before any future use"
            )
        if db.eligible(r, current):
            options = variants(r)
            initial = current.get("edited_reply") or r["draft_reply"]
            chosen = st.selectbox(
                "Approved opening",
                options,
                index=options.index(initial),
                format_func=lambda x: "Direct"
                if x == options[0]
                else x[: -len(options[0])],
                key="opening" + key,
            )
            editor_key = "body" + key + str(options.index(chosen))
            text = st.text_area(
                "Editable draft",
                chosen,
                height=150,
                key=editor_key,
            )
            ok = valid(r, text)
            if not ok:
                st.warning(
                    "Only the listed openings with the original factual text pass validation."
                )
            a, b, c = st.columns(3)
            a.button(
                "Approve draft",
                disabled=not ok,
                type="primary",
                on_click=record,
                args=("Approved",),
                key="approve" + key,
            )
            b.button(
                "Save edit",
                disabled=not ok or text == initial,
                on_click=record,
                args=("Edited",),
                key="save" + key,
            )
            c.button("Reject", on_click=record, args=("Rejected",))
        elif current.get("edited_reply") and r["review_status"] == "Approved":
            st.info("Saved · " + current["edited_reply"])
        st.caption("Approval records a review decision and never sends email.")
        a, b = st.columns(2)
        a.button(
            "Escalate",
            on_click=record,
            args=("Escalated",),
            key="escalate" + key,
            disabled=current.get("status") == "Escalated",
        )
        b.button(
            "Mark reviewed",
            on_click=record,
            args=("Reviewed",),
            key="reviewed" + key,
            disabled=current.get("status") in {"Reviewed", "Approved", "Rejected"},
        )
        with st.expander("Correct classification"):
            intent = st.selectbox(
                "Corrected intent",
                [x for x in [*RULES, "UNKNOWN"] if x != r["primary_intent"]],
                index=None,
                placeholder="Choose the correct intent",
                key="intent" + key,
            )
            reason = st.selectbox("Correction reason", db.REASONS, key="reason" + key)
            st.button(
                "Save correction",
                disabled=not intent or intent == current.get("correction"),
                key="correct" + key,
                on_click=record,
                args=("Corrected",),
                kwargs={"correction": intent, "reason": reason},
            )
        st.button(
            "Reset review decision",
            key="reset" + key,
            disabled=not version or current.get("status") == "Pending",
            on_click=record,
            args=("Pending",),
        )
