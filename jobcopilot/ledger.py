from __future__ import annotations

import csv
import hashlib
import sqlite3
from pathlib import Path
from typing import Any

from .db import utc_now


VALID_DIRECTIONS = {"in", "out"}


def add_source(
    conn: sqlite3.Connection,
    *,
    name: str,
    kind: str = "other",
    currency: str = "INR",
) -> int:
    cursor = conn.execute(
        "INSERT INTO income_sources (name, kind, currency, created_at) VALUES (?, ?, ?, ?)",
        (name.strip(), kind.strip(), currency.upper(), utc_now()),
    )
    conn.commit()
    return int(cursor.lastrowid)


def list_sources(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return list(conn.execute("SELECT * FROM income_sources ORDER BY name"))


def resolve_source(conn: sqlite3.Connection, value: str) -> int | None:
    if not value:
        return None
    if value.isdigit():
        row = conn.execute("SELECT id FROM income_sources WHERE id = ?", (int(value),)).fetchone()
        return int(row["id"]) if row else None
    row = conn.execute(
        "SELECT id FROM income_sources WHERE lower(name) = lower(?)", (value.strip(),)
    ).fetchone()
    return int(row["id"]) if row else None


def add_entry(
    conn: sqlite3.Connection,
    *,
    entry_date: str,
    entry_type: str,
    direction: str,
    amount: float,
    currency: str = "INR",
    source_id: int | None = None,
    note: str = "",
    external_id: str | None = None,
) -> int:
    direction = direction.lower().strip()
    if direction not in VALID_DIRECTIONS:
        raise ValueError("direction must be 'in' or 'out'")
    if amount < 0:
        raise ValueError("amount must be non-negative; use direction for sign")
    cursor = conn.execute(
        """
        INSERT OR IGNORE INTO ledger_entries
            (source_id, entry_date, entry_type, direction, amount, currency, note, external_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            source_id,
            entry_date,
            entry_type,
            direction,
            round(float(amount), 2),
            currency.upper(),
            note,
            external_id,
            utc_now(),
        ),
    )
    conn.commit()
    if cursor.rowcount == 0:
        return 0
    return int(cursor.lastrowid or 0)


def _row_external_id(source_id: int | None, row: dict[str, str]) -> str:
    raw = "|".join(
        [
            str(source_id or ""),
            row.get("date", ""),
            row.get("type", ""),
            row.get("direction", ""),
            row.get("amount", ""),
            row.get("currency", ""),
            row.get("note", ""),
        ]
    )
    return "csv:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def import_csv(conn: sqlite3.Connection, source_id: int | None, path: Path | str) -> dict[str, int]:
    path = Path(path)
    inserted = 0
    skipped = 0
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"date", "type", "direction", "amount"}
        if not reader.fieldnames or not required.issubset({name.strip() for name in reader.fieldnames}):
            raise ValueError(
                "CSV must contain columns: date,type,direction,amount (optional: currency,note,external_id)"
            )
        for raw in reader:
            row = {(key or "").strip(): (value or "").strip() for key, value in raw.items()}
            if not row.get("date") or not row.get("amount"):
                skipped += 1
                continue
            external_id = row.get("external_id") or _row_external_id(source_id, row)
            entry_id = add_entry(
                conn,
                entry_date=row["date"],
                entry_type=row.get("type") or "other",
                direction=row.get("direction") or "in",
                amount=float(row["amount"]),
                currency=row.get("currency") or "INR",
                source_id=source_id,
                note=row.get("note") or "",
                external_id=external_id,
            )
            if entry_id:
                inserted += 1
            else:
                skipped += 1
    return {"inserted": inserted, "skipped": skipped}


def list_entries(
    conn: sqlite3.Connection,
    *,
    source_id: int | None = None,
    month: str | None = None,
    limit: int = 100,
) -> list[sqlite3.Row]:
    clauses: list[str] = []
    params: list[Any] = []
    if source_id is not None:
        clauses.append("e.source_id = ?")
        params.append(source_id)
    if month:
        clauses.append("substr(e.entry_date, 1, 7) = ?")
        params.append(month)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    params.append(limit)
    return list(
        conn.execute(
            f"""
            SELECT e.*, coalesce(s.name, '(unassigned)') AS source_name
            FROM ledger_entries e
            LEFT JOIN income_sources s ON s.id = e.source_id
            {where}
            ORDER BY e.entry_date DESC, e.id DESC
            LIMIT ?
            """,
            params,
        )
    )


def earnings_summary(
    conn: sqlite3.Connection,
    *,
    source_id: int | None = None,
    month: str | None = None,
) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []
    if source_id is not None:
        clauses.append("e.source_id = ?")
        params.append(source_id)
    if month:
        clauses.append("substr(e.entry_date, 1, 7) = ?")
        params.append(month)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""

    by_currency: dict[str, dict[str, float]] = {}
    for row in conn.execute(
        f"""
        SELECT currency,
               sum(CASE WHEN direction = 'in' THEN amount ELSE 0 END) AS money_in,
               sum(CASE WHEN direction = 'out' THEN amount ELSE 0 END) AS money_out
        FROM ledger_entries e
        {where}
        GROUP BY currency
        ORDER BY currency
        """,
        params,
    ):
        money_in = round(float(row["money_in"] or 0), 2)
        money_out = round(float(row["money_out"] or 0), 2)
        by_currency[row["currency"]] = {
            "in": money_in,
            "out": money_out,
            "net": round(money_in - money_out, 2),
        }

    by_source: list[dict[str, Any]] = []
    for row in conn.execute(
        f"""
        SELECT coalesce(s.name, '(unassigned)') AS source_name,
               e.currency,
               sum(CASE WHEN direction = 'in' THEN amount ELSE 0 END) AS money_in,
               sum(CASE WHEN direction = 'out' THEN amount ELSE 0 END) AS money_out
        FROM ledger_entries e
        LEFT JOIN income_sources s ON s.id = e.source_id
        {where}
        GROUP BY source_name, e.currency
        ORDER BY source_name, e.currency
        """,
        params,
    ):
        money_in = round(float(row["money_in"] or 0), 2)
        money_out = round(float(row["money_out"] or 0), 2)
        by_source.append(
            {
                "source": row["source_name"],
                "currency": row["currency"],
                "in": money_in,
                "out": money_out,
                "net": round(money_in - money_out, 2),
            }
        )

    return {"by_currency": by_currency, "by_source": by_source, "month": month, "source_id": source_id}
