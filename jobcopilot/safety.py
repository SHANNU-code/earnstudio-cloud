from __future__ import annotations

import re
from typing import Any


# These are filtering aids, not a guarantee that a job is legitimate.
RED_FLAG_RULES: list[dict[str, Any]] = [
    {
        "id": "no_visa_sponsorship",
        "severity": "high",
        "label": "No visa or permit sponsorship",
        "patterns": [
            r"no\s+(?:visa|work\s+permit|residence\s+permit)[^.\n]{0,50}(?:sponsor|available|provided|accepted)",
            r"(?:work|residence)\s+permits?\s+(?:are\s+)?not\s+accepted",
            r"visa\s+sponsorship\s+(?:is\s+)?not\s+(?:available|offered|provided)",
            r"cannot\s+sponsor\s+(?:a\s+)?visa",
        ],
        "why": "A non-EU applicant normally needs employer sponsorship for this route.",
    },
    {
        "id": "must_already_reside",
        "severity": "high",
        "label": "Must already live or have accommodation in the country",
        "patterns": [
            r"must\s+(?:already\s+)?(?:live|reside|be\s+located|have\s+(?:a\s+)?(?:work\s+permit|residence\s+permit))",
            r"only\s+available\s+to\s+candidates\s+with\s+(?:their\s+)?own\s+accommodation",
            r"own\s+accommodation\s+in\s+the\s+netherlands",
            r"already\s+(?:living|residing)\s+in",
        ],
        "why": "The employer is filtering for people who already have legal residence or housing.",
    },
    {
        "id": "eu_eea_only",
        "severity": "high",
        "label": "EU/EEA citizenship or residence required",
        "patterns": [
            r"\bEU/?EEA\b[^.\n]{0,40}\b(?:citizens?|passport|residents?|nationals?)\s*(?:only)?",
            r"european\s+union\s+citizens?\s+only",
            r"must\s+hold\s+(?:an?\s+)?eu\s+passport",
        ],
        "why": "The role appears closed to non-EU applicants without existing residence rights.",
    },
    {
        "id": "upfront_fee",
        "severity": "high",
        "label": "Upfront fee or deposit mentioned",
        "patterns": [
            r"\b(?:deposit|processing|registration|training|placement|visa|agency)\s+fee\b",
            r"\bupfront\s+fee\b",
            r"\bfee\b[^.\n]{0,30}\b(?:upfront|before\s+you\s+start|to\s+secure)\b",
            r"pay[^.\n]{0,40}\b(?:fee|deposit|money|amount)\b",
            r"send[^.\n]{0,40}\b(?:money|payment|deposit)\b",
            r"western\s+union|money\s*gram|gift\s+card",
        ],
        "why": "Legitimate employers do not ask a candidate to pay for a job or visa.",
    },
    {
        "id": "whatsapp_only",
        "severity": "low",
        "label": "WhatsApp-only or DM-only contact",
        "patterns": [
            r"whats\s*app\s*only",
            r"(?:contact|apply)\s+(?:only\s+)?(?:via|on)\s+whats\s*app",
            r"dm\s+me\s+for\s+(?:details|application)",
        ],
        "why": "A weak signal on its own, but common in informal and scam postings.",
    },
    {
        "id": "unpaid_or_commission_only",
        "severity": "medium",
        "label": "Unpaid or commission-only work",
        "patterns": [
            r"\bunpaid\b",
            r"commission[- ]only",
            r"earn\s+only\s+if\s+you\s+sell",
            r"training\s+is\s+unpaid",
        ],
        "why": "Confirm that this is legal and workable with a residence permit.",
    },
    {
        "id": "personal_documents_early",
        "severity": "medium",
        "label": "Asks for sensitive documents before a verified process",
        "patterns": [
            r"(?:send|share|upload)[^.\n]{0,50}(?:passport|aadhaar|pan\s+card|bank\s+(?:details|account))",
            r"(?:passport|bank\s+details)\s+(?:is\s+)?(?:required|mandatory)\s+(?:to\s+apply|before\s+interview)",
        ],
        "why": "Verify the employer and never send originals or bank details early.",
    },
]


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def scan_red_flags(text: str) -> list[dict[str, str]]:
    haystack = normalize(text)
    findings: list[dict[str, str]] = []
    for rule in RED_FLAG_RULES:
        for pattern in rule["patterns"]:
            if re.search(pattern, haystack, flags=re.IGNORECASE):
                findings.append(
                    {
                        "id": rule["id"],
                        "severity": rule["severity"],
                        "label": rule["label"],
                        "why": rule["why"],
                        "evidence": pattern,
                    }
                )
                break
    return findings


def has_blocking_flag(findings: list[dict[str, str]]) -> bool:
    return any(item["severity"] == "high" for item in findings)


def visa_signal(text: str) -> str:
    """Classify sponsorship language as positive, negative or unknown."""
    haystack = normalize(text)
    negative = [
        r"no\s+visa\s+sponsorship",
        r"visa\s+sponsorship\s+(?:is\s+)?not\s+(?:available|offered|provided)",
        r"cannot\s+sponsor",
        r"not\s+able\s+to\s+sponsor",
        r"without\s+(?:visa|permit)\s+sponsorship",
        r"must\s+have\s+(?:an?\s+)?existing\s+(?:work\s+permit|residence\s+permit)",
    ]
    if any(re.search(pattern, haystack) for pattern in negative):
        return "negative"
    positive = [
        r"visa\s+sponsorship",
        r"sponsor(?:ship)?\s+(?:is\s+)?available",
        r"we\s+sponsor",
        r"relocation\s+(?:support|package)",
        r"work\s+permit\s+(?:support|assistance)",
        r"international\s+candidates?\s+(?:are\s+)?welcome",
    ]
    if any(re.search(pattern, haystack) for pattern in positive):
        return "positive"
    return "unknown"


SENSITIVE_IDENTIFIER_RULES: list[tuple[str, str]] = [
    ("Aadhaar-like number", r"\b\d{4}\s?\d{4}\s?\d{4}\b"),
    ("PAN", r"\b[A-Z]{5}\d{4}[A-Z]\b"),
    ("IFSC", r"\b[A-Z]{4}0[A-Z0-9]{6}\b"),
    ("bank account", r"\b(?:account|a/c|acct)[^\d]{0,20}\d{9,18}\b"),
    ("card-like number", r"\b(?:\d[ -]*?){13,19}\b"),
    ("CVV/PIN", r"\b(?:cvv|cvc|pin)[^\d]{0,10}\d{3,6}\b"),
]


def scan_sensitive_identifiers(text: str) -> list[str]:
    """Return labels for identity/bank data that should never enter the app.

    This is deliberately conservative and may flag a long order number. That is
    acceptable: ask the user to remove it rather than storing financial data.
    """
    found: list[str] = []
    for label, pattern in SENSITIVE_IDENTIFIER_RULES:
        if re.search(pattern, text or "", flags=re.IGNORECASE):
            found.append(label)
    return sorted(set(found))


def redact_sensitive(text: str) -> str:
    """Best-effort redaction for logs and agent prompts."""
    text = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", "[EMAIL]", text)
    text = re.sub(r"(?<!\d)(?:\+?\d[\d\s-]{8,}\d)(?!\d)", "[PHONE]", text)
    text = re.sub(r"\b[A-Z]{5}\d{4}[A-Z]\b", "[PAN]", text)
    text = re.sub(r"\b\d{4}\s?\d{4}\s?\d{4}\b", "[AADHAAR-LIKE]", text)
    text = re.sub(r"\b[A-Z]{4}0[A-Z0-9]{6}\b", "[IFSC]", text)
    return text
