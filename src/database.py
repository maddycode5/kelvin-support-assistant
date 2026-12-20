"""Append-only review events. Latest event is the local decision."""

import os
import sqlite3
from contextlib import closing, nullcontext
from datetime import datetime, timezone
from pathlib import Path

from .classifier import RULES
from .decision import ROUTES
from .pipeline import ROOT
from .validation import valid

DB = Path(os.getenv("KELVIN_DB", ROOT / "reviews.sqlite3"))
REASONS = ["Missed intent", "Incorrect priority", "Language nuance", "New context"]


def connect(*, memory: bool = False) -> sqlite3.Connection:
    db = (
        sqlite3.connect(":memory:", check_same_thread=False)
        if memory
        else sqlite3.connect(DB)
    )
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS audit (
 event INTEGER PRIMARY KEY, message_id TEXT, previous TEXT, status TEXT,
 reviewed_at TEXT, reviewer TEXT, edited_reply TEXT, correction TEXT, reason TEXT)""")
    return db


def history(session_db: sqlite3.Connection | None = None) -> list[dict]:
    with (
        nullcontext(session_db) if session_db is not None else closing(connect())
    ) as db:
        return [dict(x) for x in db.execute("SELECT * FROM audit ORDER BY event")]


def reviewed(row: dict, event: dict) -> dict:
    """Apply the latest local state without weakening any original safety decision."""
    correction = event.get("correction")
    status = event.get("status", "Pending")
    item = dict(
        row,
        review_status=status,
        correction=correction,
        edited_reply=event.get("edited_reply"),
        effective_intent=correction or row["primary_intent"],
    )
    if row["is_superseded"] and status == "Pending":
        item["review_status"] = "Superseded"
    if correction or status == "Escalated":
        item["requires_human_review"] = True
        if item["priority"] > 2 or correction == "PRODUCT_SAFETY":
            risk, action, team, reason = ROUTES.get(
                correction,
                (
                    "HIGH",
                    "HUMAN_REVIEW",
                    "Senior operations",
                    "Reviewer requested a second assessment.",
                ),
            )
            if risk not in {"HIGH", "CRITICAL"}:
                risk, action, team, reason = (
                    "HIGH",
                    "HUMAN_REVIEW",
                    "Senior operations",
                    "Check the revised classification before proceeding.",
                )
            item.update(
                risk_level=risk,
                priority=1 if risk == "CRITICAL" else 2,
                action=action,
                assigned_team=team,
                decision_reason=reason,
            )
        item["triggered_rules"] = [*row["triggered_rules"], "REVIEW_OVERRIDE"]
    if correction or status in {"Rejected", "Escalated", "Reviewed"}:
        item["automation_candidate"] = False
    item["needs_review"] = item["requires_human_review"] and item["review_status"] in {
        "Pending",
        "Edited",
        "Corrected",
        "Escalated",
    }
    item["draft_available"] = eligible(item, event)
    return item


def eligible(row: dict, current: dict) -> bool:
    return bool(
        row["draft_reply"]
        and not row["is_superseded"]
        and not current.get("correction")
        and current.get("status")
        not in {"Escalated", "Rejected", "Approved", "Reviewed"}
        and valid(row, row["draft_reply"])
    )


def save(
    row: dict,
    status: str,
    text: str = "",
    correction: str = "",
    reason: str = "",
    reviewer: str = "Local",
    version: int = 0,
    session_db: sqlite3.Connection | None = None,
) -> None:
    if status not in {
        "Approved",
        "Edited",
        "Rejected",
        "Reviewed",
        "Escalated",
        "Corrected",
        "Pending",
    } or reviewer not in {"Local", "Operator A", "Operator B", "Supervisor"}:
        raise ValueError("Invalid action")
    with (
        nullcontext(session_db) if session_db is not None else closing(connect()) as db,
        db,
    ):
        db.execute("BEGIN IMMEDIATE")
        old = dict(
            db.execute(
                "SELECT * FROM audit WHERE message_id=? ORDER BY event DESC LIMIT 1",
                (row["message_id"],),
            ).fetchone()
            or {}
        )
        if old.get("event", 0) != version:
            raise ValueError("Review changed. Refresh and try again.")
        if status in {"Edited", "Approved", "Rejected"} and not eligible(row, old):
            raise ValueError("Draft blocked")
        if status in {"Edited", "Approved"} and not valid(row, text):
            raise ValueError(
                "Choose a verified wording option before saving or approving."
            )
        if status == "Edited" and text == (
            old.get("edited_reply") or row["draft_reply"]
        ):
            raise ValueError("Choose a different opening before saving.")
        if status == old.get("status", "Pending") and status not in {
            "Edited",
            "Corrected",
        }:
            raise ValueError("Decision already recorded.")
        if status == "Corrected":
            if (
                correction not in [*RULES, "UNKNOWN"]
                or reason not in REASONS
                or correction == row["primary_intent"]
            ):
                raise ValueError("Choose a different intent and a correction reason.")
        else:
            correction = old.get("correction") if status != "Pending" else None
            reason = None
        edited = (
            text
            if status in {"Edited", "Approved"}
            else None
            if status == "Pending"
            else old.get("edited_reply")
        )
        db.execute(
            "INSERT INTO audit VALUES(NULL,?,?,?,?,?,?,?,?)",
            (
                row["message_id"],
                old.get("status", "Pending"),
                status,
                datetime.now(timezone.utc).isoformat(),
                reviewer,
                edited,
                correction,
                reason,
            ),
        )
