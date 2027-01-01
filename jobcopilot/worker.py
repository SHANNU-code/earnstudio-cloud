from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

from .db import connect, utc_now
from .orchestrator import Orchestrator


def enqueue_task(conn: sqlite3.Connection, agent: str, task: str) -> int:
    cursor = conn.execute(
        "INSERT INTO agent_tasks (agent, task, status, created_at) VALUES (?, ?, 'queued', ?)",
        (agent.strip().lower(), task.strip(), utc_now()),
    )
    conn.commit()
    return int(cursor.lastrowid)


def list_tasks(conn: sqlite3.Connection, limit: int = 50) -> list[sqlite3.Row]:
    return list(conn.execute("SELECT * FROM agent_tasks ORDER BY id DESC LIMIT ?", (limit,)))


def cancel_task(conn: sqlite3.Connection, task_id: int) -> bool:
    cursor = conn.execute(
        "UPDATE agent_tasks SET status = 'cancelled', finished_at = ? "
        "WHERE id = ? AND status IN ('queued', 'running')",
        (utc_now(), task_id),
    )
    conn.commit()
    return cursor.rowcount > 0


class AgentWorker(threading.Thread):
    """A single-threaded 24/7 advisory task worker.

    It only runs the orchestrator, which produces text. It cannot submit an
    application, send an email, move money or change a live store.
    """

    def __init__(
        self,
        db_path: Path | str,
        orchestrator: Orchestrator,
        *,
        poll_seconds: float = 5.0,
    ) -> None:
        super().__init__(name="jobcopilot-agent-worker", daemon=True)
        self.db_path = Path(db_path)
        self.orchestrator = orchestrator
        self.poll_seconds = max(1.0, float(poll_seconds))
        self.stop_event = threading.Event()
        self._conn: sqlite3.Connection | None = None

    def stop(self) -> None:
        self.stop_event.set()

    def _connection(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = connect(self.db_path)
        return self._conn

    def run(self) -> None:
        conn = self._connection()
        # Recover honestly from a crash: do not silently rerun a half-finished task.
        conn.execute(
            "UPDATE agent_tasks SET status = 'failed', error = ?, finished_at = ? "
            "WHERE status = 'running'",
            ("Server restarted while the task was running. Review and retry.", utc_now()),
        )
        conn.commit()
        while not self.stop_event.is_set():
            row = conn.execute(
                "SELECT * FROM agent_tasks WHERE status = 'queued' ORDER BY id LIMIT 1"
            ).fetchone()
            if row is None:
                self.stop_event.wait(self.poll_seconds)
                continue
            task_id = int(row["id"])
            conn.execute(
                "UPDATE agent_tasks SET status = 'running', started_at = ? WHERE id = ? AND status = 'queued'",
                (utc_now(), task_id),
            )
            conn.commit()
            result = self.orchestrator.run_agent(str(row["agent"]), str(row["task"]))
            status = "done" if result.source != "error" else "failed"
            conn.execute(
                "UPDATE agent_tasks SET status = ?, result = ?, error = ?, finished_at = ? WHERE id = ?",
                (status, result.reply, result.error, utc_now(), task_id),
            )
            conn.commit()
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def snapshot(self) -> dict[str, Any]:
        # Called from HTTP threads, so never reuse the worker thread's connection.
        conn = connect(self.db_path)
        try:
            counts = {
                row["status"]: int(row["n"])
                for row in conn.execute("SELECT status, count(*) AS n FROM agent_tasks GROUP BY status")
            }
        finally:
            conn.close()
        return {"running": self.is_alive(), "counts": counts}
