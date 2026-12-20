import csv
import io
import json
from collections import Counter
from pathlib import Path


def summary(rows: list[dict]) -> dict:
    def count(key):
        return sum(bool(r[key]) for r in rows)

    return dict(
        total=len(rows),
        unique_ids=len({r["message_id"] for r in rows}),
        **{
            key: dict(Counter(r[key] for r in rows))
            for key in [
                "primary_intent",
                "risk_level",
                "action",
                "ticket_lookup_status",
            ]
        },
        drafts=count("draft_reply"),
        active_drafts=sum(
            bool(r["draft_reply"]) and not r["is_superseded"] for r in rows
        ),
        escalations=sum(r["priority"] <= 2 for r in rows),
        sensitive=count("pii_detected"),
        follow_ups=count("is_follow_up"),
        missing_references=sum(r["ticket_lookup_status"] == "MISSING" for r in rows),
        invalid_references=sum(
            r["ticket_lookup_status"] == "INVALID_FORMAT" for r in rows
        ),
        absent_records=sum(r["ticket_lookup_status"] == "NOT_FOUND" for r in rows),
        automation_candidates=count("automation_candidate"),
        failures=count("processing_errors"),
        external_emails_sent=0,
    )


def cell(value: object) -> object:
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def spreadsheet(rows: list[dict]) -> str:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(
        stream,
        fieldnames=list(dict.fromkeys(k for r in rows for k in r)) or ["message_id"],
    )
    writer.writeheader()
    for row in rows:
        writer.writerow({k: cell(v) for k, v in row.items()})
    return stream.getvalue()


def export(rows: list[dict], folder: Path) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    metrics = summary(rows)
    for name, data in [("processed_emails", rows), ("summary", metrics)]:
        (folder / f"{name}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
    (folder / "processed_emails.csv").write_text(
        spreadsheet(rows), encoding="utf-8-sig", newline=""
    )
    return metrics
