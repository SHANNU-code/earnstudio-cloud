"""Zero-cost client and outreach pipeline for earning through services.

Track real leads from first contact to payment in SQLite, and generate plain
outreach drafts for the user to review and send manually. Nothing is sent,
called, submitted or paid automatically.
"""
from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any

from .db import utc_now


LEAD_STAGES = ["lead", "contacted", "replied", "meeting", "proposal", "won", "lost"]
OPEN_STAGES = [stage for stage in LEAD_STAGES if stage not in {"won", "lost"}]


def _text(value: Any, limit: int = 2000) -> str:
    return str(value or "").strip()[:limit]


def _stage(value: str) -> str:
    stage = _text(value, 30).lower() or "lead"
    if stage not in LEAD_STAGES:
        raise ValueError("stage must be one of: " + ", ".join(LEAD_STAGES))
    return stage


def _money(value: Any) -> float:
    amount = float(value or 0)
    if amount < 0:
        raise ValueError("value must be non-negative")
    return round(amount, 2)


def _currency(value: Any) -> str:
    currency = _text(value, 8).upper() or "USD"
    if not currency.isalpha() or not 3 <= len(currency) <= 5:
        raise ValueError("currency must be a 3-5 letter code such as USD or INR")
    return currency


def _date(value: Any) -> str:
    raw = _text(value, 20)
    if not raw:
        return ""
    try:
        return date.fromisoformat(raw).isoformat()
    except ValueError as exc:
        raise ValueError("next_follow_up must be YYYY-MM-DD or empty") from exc


def add_lead(
    conn: sqlite3.Connection,
    *,
    name: str,
    contact: str = "",
    channel: str = "",
    service: str = "",
    stage: str = "lead",
    value: float = 0,
    currency: str = "USD",
    next_action: str = "",
    next_follow_up: str = "",
    notes: str = "",
) -> int:
    name = _text(name, 160)
    if not name:
        raise ValueError("Lead name is required")
    now = utc_now()
    cursor = conn.execute(
        """
        INSERT INTO leads
            (name, contact, channel, service, stage, value, currency, next_action,
             next_follow_up, notes, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            name,
            _text(contact, 200),
            _text(channel, 80),
            _text(service, 200),
            _stage(stage),
            _money(value),
            _currency(currency),
            _text(next_action, 300),
            _date(next_follow_up),
            _text(notes, 2000),
            now,
            now,
        ),
    )
    conn.commit()
    return int(cursor.lastrowid)


def list_leads(conn: sqlite3.Connection, *, stage: str | None = None, limit: int = 100) -> list[sqlite3.Row]:
    limit = max(1, min(int(limit), 500))
    if stage:
        stage = _stage(stage)
        return list(
            conn.execute(
                "SELECT * FROM leads WHERE stage = ? ORDER BY "
                "CASE WHEN next_follow_up = '' THEN 1 ELSE 0 END, next_follow_up, id DESC LIMIT ?",
                (stage, limit),
            )
        )
    return list(
        conn.execute(
            "SELECT * FROM leads ORDER BY "
            "CASE WHEN stage IN ('won', 'lost') THEN 1 ELSE 0 END, "
            "CASE WHEN next_follow_up = '' THEN 1 ELSE 0 END, next_follow_up, id DESC LIMIT ?",
            (limit,),
        )
    )


def get_lead(conn: sqlite3.Connection, lead_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM leads WHERE id = ?", (int(lead_id),)).fetchone()


def update_lead(conn: sqlite3.Connection, lead_id: int, **fields: Any) -> bool:
    allowed = {
        "name", "contact", "channel", "service", "stage", "value", "currency",
        "next_action", "next_follow_up", "notes",
    }
    unknown = set(fields) - allowed
    if unknown:
        raise ValueError("Unknown lead field(s): " + ", ".join(sorted(unknown)))
    row = get_lead(conn, lead_id)
    if row is None:
        return False
    updates: list[str] = []
    values: list[Any] = []
    for key, raw in fields.items():
        if raw is None:
            continue
        if key == "name":
            value = _text(raw, 160)
            if not value:
                raise ValueError("Lead name cannot be empty")
        elif key == "stage":
            value = _stage(str(raw))
        elif key == "value":
            value = _money(raw)
        elif key == "currency":
            value = _currency(raw)
        elif key == "next_follow_up":
            value = _date(raw)
        elif key == "next_action":
            value = _text(raw, 300)
        elif key == "notes":
            value = _text(raw, 2000)
        elif key == "contact":
            value = _text(raw, 200)
        elif key == "channel":
            value = _text(raw, 80)
        elif key == "service":
            value = _text(raw, 200)
        else:  # pragma: no cover - guarded by allowed
            continue
        updates.append(f"{key} = ?")
        values.append(value)
    if not updates:
        return True
    updates.append("updated_at = ?")
    values.append(utc_now())
    values.append(int(lead_id))
    conn.execute(f"UPDATE leads SET {', '.join(updates)} WHERE id = ?", values)
    conn.commit()
    return True


def delete_lead(conn: sqlite3.Connection, lead_id: int) -> bool:
    cursor = conn.execute("DELETE FROM leads WHERE id = ?", (int(lead_id),))
    conn.commit()
    return cursor.rowcount > 0


def pipeline_summary(conn: sqlite3.Connection) -> dict[str, Any]:
    rows = list(conn.execute("SELECT * FROM leads"))
    by_stage = {stage: 0 for stage in LEAD_STAGES}
    won_by_currency: dict[str, float] = {}
    open_by_currency: dict[str, float] = {}
    today = date.today().isoformat()
    due = 0
    overdue = 0
    for row in rows:
        stage = str(row["stage"])
        by_stage[stage] = by_stage.get(stage, 0) + 1
        currency = str(row["currency"] or "USD")
        value = float(row["value"] or 0)
        if stage == "won":
            won_by_currency[currency] = round(won_by_currency.get(currency, 0.0) + value, 2)
        elif stage in OPEN_STAGES:
            open_by_currency[currency] = round(open_by_currency.get(currency, 0.0) + value, 2)
            follow = str(row["next_follow_up"] or "")
            if follow and follow <= today:
                due += 1
                if follow < today:
                    overdue += 1
    return {
        "total": len(rows),
        "by_stage": by_stage,
        "won_by_currency": won_by_currency,
        "open_by_currency": open_by_currency,
        "follow_ups_due": due,
        "overdue": overdue,
        "stages": LEAD_STAGES,
    }


def outreach_draft(lead: sqlite3.Row | dict[str, Any], profile: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return editable outreach drafts. No invented claims, no automatic sending."""
    data = dict(lead)
    profile = profile or {}
    name = _text(data.get("name"), 160) or "there"
    first = name.split()[0] if name != "there" else "there"
    service = _text(data.get("service"), 200) or "small AI automation"
    sender = _text(profile.get("name"), 120) or "[Your name]"
    channel = _text(data.get("channel"), 80)
    service_short = service.lower()
    subject = f"Quick idea for {name}: {service}"
    first_message = (
        f"Hi {first},\n\n"
        f"I build small, fixed-scope {service_short}s for businesses that want to remove repetitive "
        f"admin work. I came across {name} and thought a simple version could save your team time "
        f"every week.\n\n"
        "I can show a short demo first, before you commit to anything. Would you be open to a "
        "15-minute call this week?\n\n"
        f"{sender}\n"
        "[Add your real website, portfolio or phone only if you want to share it.]"
    )
    follow_up = (
        f"Hi {first},\n\n"
        f"Just following up on my note about {service}. If the timing is not right, no problem at all. "
        "If it is useful, I can send a one-page scope with the exact deliverables, price and delivery "
        "time before any work starts.\n\n"
        f"{sender}"
    )
    proposal_outline = [
        "1. Problem: describe the manual workflow in one or two sentences.",
        "2. Scope: list exactly what the automation will and will not do.",
        "3. Deliverables: code or configuration, documentation, a short handover call.",
        "4. Timeline: start date, review point and delivery date.",
        f"5. Price: {data.get('currency') or 'USD'} {float(data.get('value') or 0):.0f} "
        "(state what is included and whether revisions are included).",
        "6. Acceptance: a concrete test the user can run to confirm it works.",
        "7. Data and safety: no passwords, OTPs, bank or ID numbers needed; human approval before any external action.",
        "8. Payment: agree milestones in writing; never ask for a fee to 'unlock' work.",
    ]
    return {
        "lead_id": int(data.get("id") or 0),
        "name": name,
        "channel": channel,
        "service": service,
        "subject": subject,
        "first_message": first_message,
        "follow_up": follow_up,
        "proposal_outline": proposal_outline,
        "disclaimer": (
            "Draft only. Replace bracketed placeholders, verify every claim, and send manually "
            "from your own email. The app never sends outreach."
        ),
    }
