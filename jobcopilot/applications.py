from __future__ import annotations

import json
import sqlite3

from .db import utc_now


APPLICATION_STATUSES = [
    "prepared",
    "ready",
    "submitted",
    "assessment",
    "interview",
    "offer",
    "hired",
    "rejected",
    "withdrawn",
    "ghosted",
]


def list_applications(conn: sqlite3.Connection, limit: int = 50) -> list[sqlite3.Row]:
    return list(
        conn.execute(
            """
            SELECT a.id, a.job_id, a.status, a.packet_dir, a.created_at, a.submitted_at, a.notes,
                   j.title, j.company
            FROM applications a
            JOIN jobs j ON j.id = a.job_id
            ORDER BY a.id DESC
            LIMIT ?
            """,
            (limit,),
        )
    )


def status_counts(conn: sqlite3.Connection) -> dict[str, int]:
    return {
        row["status"]: int(row["n"])
        for row in conn.execute("SELECT status, count(*) AS n FROM applications GROUP BY status")
    }


def update_application_status(
    conn: sqlite3.Connection,
    application_id: int,
    status: str,
    *,
    note: str = "",
) -> bool:
    status = status.strip().lower()
    if status not in APPLICATION_STATUSES:
        raise ValueError("status must be one of: " + ", ".join(APPLICATION_STATUSES))
    row = conn.execute("SELECT job_id, status FROM applications WHERE id = ?", (application_id,)).fetchone()
    if row is None:
        return False
    submitted_at = utc_now() if status == "submitted" else None
    conn.execute(
        """
        UPDATE applications
        SET status = ?,
            notes = CASE WHEN ? = '' THEN notes ELSE ? END,
            submitted_at = COALESCE(?, submitted_at)
        WHERE id = ?
        """,
        (status, note, note, submitted_at, application_id),
    )
    conn.execute(
        "INSERT INTO events (kind, payload_json, created_at) VALUES (?, ?, ?)",
        (
            "application_status",
            json.dumps(
                {
                    "application_id": application_id,
                    "job_id": row["job_id"],
                    "from": row["status"],
                    "to": status,
                    "note": note,
                },
                ensure_ascii=False,
            ),
            utc_now(),
        ),
    )
    conn.commit()
    return True
