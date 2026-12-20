import re
import unicodedata

PATTERNS = {
    "EMAIL": r"[\w.+%-]+@[\w.-]+\.\w+",
    "PASSPORT": r"\b[A-Z]\d{7}\b",
    "CARD": r"(?<![\d+])\d{4}(?:[ -]?\d{4}){3}(?!\d)",
    "AADHAAR": r"(?<![\d+])\d{4}[ .-]?\d{4}[ .-]?\d{4}(?!\d)",
    "PHONE": r"(?<!\d)(?:(?:\+?91[ -]?|0)?[6-9](?:[ .()-]*\d){9}|\+\d(?:[ .()-]*\d){7,14})(?!\d)",
    "PAN": r"\b[A-Z]{5}\d{4}[A-Z]\b",
}


def clean(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(
        "".join(
            c
            for c in unicodedata.normalize("NFKC", value)
            if unicodedata.category(c) not in {"Cf", "Cs"}
            and (c.isspace() or unicodedata.category(c) != "Cc")
        ).split()
    )


def redact(value: object) -> tuple[str, list[str]]:
    s = clean(value)
    flags = []
    for kind, pattern in PATTERNS.items():
        s, n = re.subn(pattern, f"[REDACTED_{kind}]", s, flags=re.I)
        if n or f"[REDACTED_{kind}]" in s:
            flags.append(kind)
    if re.search(
        r"\baadh?aar?|passport|identity proof|id (proof|card)|pan card|identity document|आधार",
        s,
        re.I,
    ):
        flags.append("IDENTITY_DOCUMENT")
    if re.search(r"\battach\w*|\benclosed\b", s, re.I):
        flags.append("ATTACHMENT_MENTION")
    return s, flags
