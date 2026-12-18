from __future__ import annotations

import os
import re

_PATTERNS = [
    re.compile(r"(?<![A-Za-z])sk-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"(?i)authorization\s*:\s*bearer\s+[^\s\"'\\]+"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9_\-\.]{16,}"),
    re.compile(r"pk-lf-[A-Za-z0-9\-]{8,}|sk-lf-[A-Za-z0-9\-]{8,}"),
    re.compile(r"(?i)(?<![A-Za-z])(api[_-]?key|secret)(?![A-Za-z])\s*[=:]\s*[A-Za-z0-9_\-]{12,}"),
]
REPLACEMENT = "[REDACTED]"


def scrub(text: str) -> str:
    if not text:
        return text
    for env in ("LITELLM_API_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_PUBLIC_KEY"):
        val = os.environ.get(env)
        if val and len(val) >= 6:
            text = text.replace(val, REPLACEMENT)
    for pat in _PATTERNS:
        text = pat.sub(REPLACEMENT, text)
    return text


def find_secrets(text: str) -> list[str]:
    hits = []
    for pat in _PATTERNS:
        hits.extend(m.group(0)[:12] + "..." for m in pat.finditer(text))
    return hits


PAN_RE = re.compile(r"\b(?:\d[ -]?){13,19}\b")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
EXAMPLE_DOMAINS = ("example.com", "example.org", "example.net", "example.test", "test", "invalid")


def luhn_ok(digits: str) -> bool:
    d = [int(c) for c in digits if c.isdigit()]
    if len(d) < 13:
        return False
    total = 0
    for i, n in enumerate(reversed(d)):
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def personal_data_hits(text: str) -> list[str]:
    hits = []
    for m in PAN_RE.finditer(text):
        if luhn_ok(m.group(0)):
            hits.append("PAN-shaped:" + m.group(0)[-4:])
    for m in EMAIL_RE.finditer(text):
        dom = m.group(1).lower()
        if not any(dom == d or dom.endswith("." + d) for d in EXAMPLE_DOMAINS):
            hits.append("email:" + dom)
    return hits
