from __future__ import annotations

import email
import imaplib
import re
import sqlite3
from email.header import decode_header
from email.message import Message
from typing import Any, Iterable

from .db import utc_now


CLASSIFICATIONS = {
    "interview": [
        r"\binterview\b",
        r"\bschedule\b.*\b(call|meeting)\b",
        r"\bavailability\b",
    ],
    "assessment": [
        r"\bassessment\b",
        r"\bcoding\s+(test|challenge)\b",
        r"\btest\s+link\b",
        r"\bhome\s+assignment\b",
    ],
    "offer": [r"\boffer\b", r"\bjob\s+offer\b", r"\bemployment\s+contract\b"],
    "rejection": [
        r"\bunfortunately\b",
        r"\bnot\s+(?:been\s+)?selected\b",
        r"\bno\s+longer\s+consider\b",
        r"\bunsuccessful\b",
    ],
    "verification": [
        r"\bverify\b.*\bemail\b",
        r"\bconfirmation\s+(?:link|code)\b",
        r"\bone[- ]time\s+(?:code|password)\b",
        r"\b2fa\b",
    ],
    "receipt": [
        r"\bapplication\s+(?:received|submitted|confirmation)\b",
        r"\bthank\s+you\s+for\s+(?:applying|your\s+application)\b",
        r"\bwe\s+received\s+your\s+application\b",
    ],
    "risk": [
        r"\b(?:processing|registration|training|visa|agency)\s+fee\b",
        r"\bpay\b.*\b(?:fee|deposit)\b",
        r"\bwestern\s+union\b",
        r"\b(?:bitcoin|crypto)\s+(?:payment|wallet)\b",
        r"\bwhats\s*app\b.*\bonly\b",
    ],
}


def _decode(value: str | None) -> str:
    if not value:
        return ""
    parts = []
    for chunk, charset in decode_header(value):
        if isinstance(chunk, bytes):
            parts.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            parts.append(chunk)
    return "".join(parts)


def _message_text(message: Message, limit: int = 4000) -> str:
    if message.is_multipart():
        for part in message.walk():
            if part.get_content_type() == "text/plain" and "attachment" not in str(
                part.get("Content-Disposition", "")
            ):
                payload = part.get_payload(decode=True)
                if payload:
                    return payload.decode(part.get_content_charset() or "utf-8", errors="replace")[:limit]
        return ""
    payload = message.get_payload(decode=True)
    if payload:
        return payload.decode(message.get_content_charset() or "utf-8", errors="replace")[:limit]
    return str(message.get_payload())[:limit]


def classify_email(subject: str, body: str = "") -> str:
    text = f"{subject}\n{body}".lower()
    # Risk wins over everything else.
    order = ["risk", "interview", "assessment", "offer", "rejection", "verification", "receipt"]
    for classification in order:
        for pattern in CLASSIFICATIONS[classification]:
            if re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL):
                return classification
    return "other"


def message_to_record(message: Message, raw_uid: str = "") -> dict[str, Any]:
    subject = _decode(message.get("Subject"))
    sender = _decode(message.get("From"))
    received = _decode(message.get("Date"))
    message_id = (message.get("Message-ID") or raw_uid or "").strip()
    body = _message_text(message)
    snippet = re.sub(r"\s+", " ", body).strip()[:600]
    return {
        "message_id": message_id,
        "subject": subject or "(no subject)",
        "sender": sender,
        "received_at": received,
        "classification": classify_email(subject, body),
        "snippet": snippet,
    }


def scan_imap(
    *,
    host: str,
    user: str,
    password: str,
    port: int = 993,
    folder: str = "INBOX",
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Read-only inbox scan. Messages are never marked as read or deleted."""
    records: list[dict[str, Any]] = []
    with imaplib.IMAP4_SSL(host, port) as client:
        client.login(user, password)
        client.select(folder, readonly=True)
        status, data = client.search(None, "ALL")
        if status != "OK":
            return records
        uids = data[0].split()[-limit:]
        for uid in reversed(uids):
            status, fetched = client.fetch(uid, "(RFC822)")
            if status != "OK" or not fetched:
                continue
            raw = next((part[1] for part in fetched if isinstance(part, tuple)), None)
            if not raw:
                continue
            message = email.message_from_bytes(raw)
            records.append(message_to_record(message, raw_uid=uid.decode("ascii", errors="ignore")))
    return records


def save_emails(conn: sqlite3.Connection, records: Iterable[dict[str, Any]]) -> int:
    inserted = 0
    for record in records:
        cursor = conn.execute(
            """
            INSERT OR IGNORE INTO emails
                (message_id, subject, sender, received_at, classification, snippet, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.get("message_id"),
                record.get("subject", ""),
                record.get("sender", ""),
                record.get("received_at", ""),
                record.get("classification", "other"),
                record.get("snippet", ""),
                utc_now(),
            ),
        )
        inserted += int(cursor.rowcount > 0)
    conn.commit()
    return inserted


def list_emails(conn: sqlite3.Connection, limit: int = 50) -> list[sqlite3.Row]:
    return list(
        conn.execute(
            "SELECT id, subject, sender, received_at, classification, created_at "
            "FROM emails ORDER BY id DESC LIMIT ?",
            (limit,),
        )
    )
