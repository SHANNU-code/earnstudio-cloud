from __future__ import annotations

import json
import sqlite3
from typing import Any

from .db import utc_now
from .scoring import score_job


def add_job(
    conn: sqlite3.Connection,
    *,
    title: str,
    company: str,
    location: str,
    description: str,
    url: str = "",
    source: str = "manual",
) -> int:
    cursor = conn.execute(
        """
        INSERT INTO jobs (title, company, location, url, source, description, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (title, company, location, url, source, description, utc_now()),
    )
    conn.commit()
    return int(cursor.lastrowid)


def get_job(conn: sqlite3.Connection, job_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()


def list_jobs(conn: sqlite3.Connection, limit: int = 50) -> list[sqlite3.Row]:
    return list(
        conn.execute(
            "SELECT id, title, company, location, score, recommendation, created_at "
            "FROM jobs ORDER BY id DESC LIMIT ?",
            (limit,),
        )
    )


def analyze_job(conn: sqlite3.Connection, job_id: int, profile: dict[str, Any]) -> dict[str, Any]:
    row = get_job(conn, job_id)
    if row is None:
        raise ValueError(f"Job {job_id} not found")
    job = dict(row)
    analysis = score_job(profile, job)
    conn.execute(
        "UPDATE jobs SET score = ?, recommendation = ?, analysis_json = ? WHERE id = ?",
        (
            analysis["score"],
            analysis["recommendation"],
            json.dumps(analysis, ensure_ascii=False),
            job_id,
        ),
    )
    conn.commit()
    return analysis


def job_as_dict(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    if data.get("analysis_json"):
        try:
            data["analysis"] = json.loads(data["analysis_json"])
        except json.JSONDecodeError:
            data["analysis"] = None
    return data
