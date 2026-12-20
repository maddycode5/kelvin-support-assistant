"""Optional loopback-only selection between prevalidated greetings."""

import http.client
import json
import os
from urllib.parse import urlsplit

from .validation import valid, variants

MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:1b")
ENABLED = os.getenv("USE_LLM", "false").lower() == "true"


def request(path: str, payload: dict | None = None) -> dict:
    url = urlsplit(os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"))
    if url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Local endpoints only")
    conn = http.client.HTTPConnection(
        url.hostname,
        url.port or 11434,
        timeout=min(15, max(0.1, float(os.getenv("OLLAMA_TIMEOUT", "3")))),
    )
    try:
        conn.request(
            "POST" if payload else "GET",
            path,
            json.dumps(payload) if payload else None,
            {"Content-Type": "application/json"},
        )
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("Unavailable")
        obj = json.loads(response.read(65536))
        if not isinstance(obj, dict):
            raise ValueError("Invalid response")
        return obj
    finally:
        conn.close()


FAILURES = (
    ValueError,
    OSError,
    http.client.HTTPException,
    TypeError,
    KeyError,
    RecursionError,
)


def available() -> bool:
    try:
        return any(
            isinstance(x, dict) and x.get("name") == MODEL
            for x in request("/api/tags")["models"]
        )
    except FAILURES:
        return False


def assist(row: dict) -> None:
    if (
        not ENABLED
        or not row["automation_candidate"]
        or not valid(row, row["draft_reply"])
    ):
        return
    options = variants(row)
    try:
        reply = request(
            "/api/generate",
            dict(
                model=MODEL,
                stream=False,
                format={
                    "type": "object",
                    "properties": {"choice": {"type": "integer", "enum": [0, 1, 2]}},
                    "required": ["choice"],
                    "additionalProperties": False,
                },
                prompt=f"Select a polite opening for {row['primary_intent']} in {row['language']}. 0 direct, 1 greeting, 2 thanks. Return JSON choice only.",
            ),
        )
        parsed = json.loads(reply["response"])
        if (
            not isinstance(parsed, dict)
            or set(parsed) != {"choice"}
            or type(parsed["choice"]) is not int
            or parsed["choice"] not in range(3)
        ):
            raise ValueError()
        text = options[parsed["choice"]]
        if not valid(row, text):
            raise ValueError()
        row.update(draft_reply=text, draft_source="MODEL_SELECTED_TEMPLATE")
    except FAILURES:
        row["draft_source"] = "TEMPLATE_FALLBACK"
