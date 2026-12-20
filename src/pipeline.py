import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .classifier import classify
from .conversation import Conversations
from .decision import decide
from .llm_adapter import assist
from .privacy import clean, redact
from .responses import render
from .tickets import index_tickets, lookup, timestamp
from .validation import valid

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data/client-inbox.json"
REPLY_PREFIX = re.compile(r"^(?:re\s*:\s*)+", re.I)
MAX_SNAPSHOT_AGE = timedelta(hours=24)


@dataclass
class Message:
    id: str
    received: datetime | None
    subject: str
    body: str
    errors: list[str]
    sender: str
    thread: str

    @classmethod
    def parse(cls, obj: object, n: int):
        data = obj if isinstance(obj, dict) else {}
        mid = clean(data.get("id"))
        when = timestamp(data.get("received"))
        subject, body = clean(data.get("subject")), clean(data.get("body"))
        errors = []
        if not re.fullmatch(r"[\w.-]{1,80}", mid) or redact(mid)[1]:
            mid = f"invalid-{n}"
            errors.append("INVALID_ID")
        if not when:
            errors.append("INVALID_TIME")
        if (
            not subject
            and not body
            or any(
                k in data and not isinstance(data[k], str) for k in ("subject", "body")
            )
        ):
            errors.append("INVALID_CONTENT")
        return cls(
            mid,
            when,
            subject,
            body,
            errors,
            clean(data.get("sender") or data.get("from")).casefold(),
            clean(data.get("thread_id")),
        )


def process(data: dict, *, allow_model: bool = True) -> list[dict]:
    if not isinstance(data, dict) or not isinstance(data.get("inbox"), list):
        raise ValueError("Expected an inbox array")
    export = data.get("open_tickets_export")
    export = export if isinstance(export, dict) else {}
    stamp = timestamp(export.get("exported_at"))
    tickets = export.get("tickets")
    index = index_tickets(tickets if isinstance(tickets, list) else [])
    messages = [Message.parse(row, n) for n, row in enumerate(data["inbox"], 1)]
    counts = Counter(m.id for m in messages)
    threads = Conversations()
    results = []
    for m in sorted(
        messages, key=lambda m: m.received or datetime.max.replace(tzinfo=timezone.utc)
    ):
        errors = m.errors
        if counts[m.id] > 1:
            errors.append("DUPLICATE_ID")
        if not stamp or not isinstance(tickets, list):
            errors.append("INVALID_EXPORT")
        elif m.received and stamp > m.received:
            errors.append("FUTURE_EXPORT")
        subject, sflags = redact(m.subject)
        body, bflags = redact(m.body)
        flags = sorted(set(sflags + bflags))
        text = f"{subject}\n{body}"
        intents, language, confidence = classify(text)
        ticket = lookup(text, index, intents[0], m.received, stamp)
        prefix = REPLY_PREFIX.match(subject)
        normal = re.sub(r"\W+", " ", REPLY_PREFIX.sub("", subject).casefold()).strip()
        restricted = (
            bool(set(flags) - {"PHONE", "EMAIL"})
            or ticket["ticket_status"] == "AWAITING_DOCUMENTS"
        )
        injection = bool(
            re.search(
                r"ignore (?:all |the )?(?:previous|prior|above|instructions)|system prompt|override (?:rules|instructions)|auto.?approve|send (?:all|immediately)",
                text,
                re.I,
            )
        )
        r = dict(
            message_id=m.id,
            received_at=m.received.isoformat() if m.received else None,
            redacted_subject=subject,
            redacted_body=body,
            normalized_subject=normal,
            reply_depth=prefix[0].count(":") if prefix else 0,
            language=language,
            primary_intent=intents[0],
            secondary_intents=intents[1:],
            classification_confidence=confidence,
            **ticket,
            ticket_exported_at=stamp.isoformat() if stamp else None,
            conversation_group_id="group-" + m.id,
            related_message_ids=[],
            is_follow_up=False,
            is_superseded=False,
            pii_detected=bool(set(flags) - {"ATTACHMENT_MENTION"}),
            pii_types=flags,
            restricted=restricted,
            instruction_flag=injection,
            prior_escalation=False,
            stale_snapshot=bool(
                m.received and stamp and m.received - stamp > MAX_SNAPSHOT_AGE
            ),
            processing_errors=errors,
            external_send_allowed=False,
            requires_identity_verification=True,
        )
        threads.link(r, m.sender, m.thread, m.received)
        risk, action, team, reason = decide(r)
        r.update(
            risk_level=risk, action=action, assigned_team=team, decision_reason=reason
        )
        draft = render(r)
        validation = "NOT_APPLICABLE"
        if draft:
            validation = "VALID"
            if not valid(r, draft):
                errors.append("INVALID_DRAFT")
                draft = None
                validation = "FAILED"
                r.update(
                    action="HUMAN_REVIEW",
                    risk_level="HIGH",
                    decision_reason="Draft failed validation.",
                )
        r.update(
            priority=["CRITICAL", "HIGH", "MEDIUM", "LOW"].index(r["risk_level"]) + 1,
            triggered_rules=intents
            + flags
            + ([ticket["ticket_status"]] if ticket["ticket_status"] else [])
            + (["RESTRICT_ACCESS"] if restricted else [])
            + [ticket["ticket_lookup_status"], ticket["window"], r["action"]]
            + (["STALE_SNAPSHOT"] if r["stale_snapshot"] else [])
            + errors
            + (["DATE_CONFLICT"] if ticket["date_conflict"] else [])
            + (["POSSIBLE_INJECTION"] if injection else [])
            + (["PROBABLE_REPEAT"] if r["is_follow_up"] else []),
            draft_reply=draft,
            draft_source="TEMPLATE" if draft else None,
            validation_status=validation,
            requires_human_review=r["action"] != "IGNORE_PROMOTION",
            automation_candidate=bool(
                draft and risk == "LOW" and not r["is_follow_up"] and not flags
            ),
        )
        results.append(r)
    if allow_model:
        for row in results:
            assist(row)
    return results


def replay(path: Path = SAMPLE, *, allow_model: bool = True) -> list[dict]:
    return process(
        json.loads(path.read_text(encoding="utf-8-sig")), allow_model=allow_model
    )
