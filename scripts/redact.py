"""Remove personal details from review text before it is stored or shared.

Usage:
    python3 scripts/redact.py "text"          # prints redacted text
    echo "text" | python3 scripts/redact.py -  # reads stdin
"""
from __future__ import annotations

import re
import sys

TOKEN = "[REDACTED]"

_PATTERNS = [
    # Emails and UPI IDs (name@okaxis, 98xxxxxx@ybl)
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+(?:\.[A-Za-z]{2,})?"),
    # Amazon order IDs: 402-1234567-1234567
    re.compile(r"\b\d{3}-\d{7}-\d{7}\b"),
    # Flipkart order IDs: OD + 15-20 digits
    re.compile(r"\bOD\d{12,20}\b", re.IGNORECASE),
    # Generic order / tracking / AWB refs: "order #A1B2C3D4", "order id: 12345678"
    re.compile(r"(?i)\b(?:order|awb|tracking|invoice|ref)\b\s*(?:no\.?|number|id|#)?\s*[:#-]?\s*(?=[A-Z0-9-]*\d)[A-Z0-9-]{6,}\b"),
    # Card-like numbers (13-19 digits, spaces/dashes allowed)
    re.compile(r"\b(?:\d[ -]?){13,19}\b"),
    # Indian phone numbers: +91 / 0 prefix optional, 10 digits starting 6-9
    re.compile(r"(?<!\d)(?:\+?91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"),
    # Aadhaar-like 12 digits in 4-4-4
    re.compile(r"\b\d{4}[\s-]\d{4}[\s-]\d{4}\b"),
    # PAN
    re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
]


def redact(text: str) -> str:
    if not text:
        return text
    out = text
    for pat in _PATTERNS:
        out = pat.sub(TOKEN, out)
    # collapse repeated tokens
    out = re.sub(r"(\[REDACTED\]\s*){2,}", TOKEN + " ", out)
    return out


def has_pii(text: str) -> bool:
    return redact(text) != text


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    src = sys.stdin.read() if sys.argv[1] == "-" else " ".join(sys.argv[1:])
    print(redact(src))
