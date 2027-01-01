"""Read-only always-on monitor for Job Copilot.

Produces a small, honest status snapshot so the user can step back and see
what needs attention. It never acts, sends or spends on its own.
"""
from __future__ import annotations

import threading
from typing import Any, Callable

from .db import utc_now
from .pipeline import pipeline_summary


def monitor_snapshot(
    conn,
    *,
    profile: dict[str, Any] | None = None,
    worker: dict[str, Any] | None = None,
    ollama: dict[str, Any] | None = None,
    profile_issues: list[str] | None = None,
    pipeline: dict[str, Any] | None = None,
) -> dict[str, Any]:
    worker = worker or {}
    ollama = ollama or {}
    profile_issues = list(profile_issues or [])
    alerts: list[str] = []
    next_actions: list[str] = []

    if not worker.get("running"):
        alerts.append("24/7 worker is not running; queued tasks will wait.")
        next_actions.append("Start the app or run the worker to process queued tasks.")
    counts = worker.get("counts") if isinstance(worker.get("counts"), dict) else {}
    failed = int(counts.get("failed", 0) or 0)
    if failed:
        alerts.append(f"{failed} queued task(s) failed and need review.")
    queued = int(counts.get("queued", 0) or 0)
    if queued:
        next_actions.append(f"{queued} task(s) are queued for the worker.")

    if not ollama.get("available"):
        alerts.append("Ollama is offline; agents will only return fallback checklists.")
        next_actions.append("Start the local Ollama server, then refresh.")
    elif ollama.get("model_installed") is False:
        alerts.append("Configured Ollama model is not installed.")
        next_actions.append("Pick an installed model in the Local model panel.")
    elif not ollama.get("models"):
        alerts.append("No Ollama models are installed.")
        next_actions.append("Pull a small local model (zero API cost).")

    if pipeline is None:
        pipeline = pipeline_summary(conn)
    if pipeline.get("overdue"):
        alerts.append(f"{pipeline['overdue']} lead follow-up(s) are overdue.")
        next_actions.append("Open Clients and contact the overdue leads today.")
    elif pipeline.get("follow_ups_due"):
        next_actions.append(f"{pipeline['follow_ups_due']} lead follow-up(s) are due today.")

    if profile_issues:
        alerts.append(f"{len(profile_issues)} profile issue(s) are limiting answer quality.")
        next_actions.append("Fill in your real profile fields (no passwords or ID numbers).")
    if not (profile or {}).get("name"):
        next_actions.append("Add your real name and skills to the profile for grounded advice.")

    if not next_actions:
        next_actions.append("All clear. Ask an assistant for the next smallest income action.")
    return {
        "status": "attention" if alerts else "ok",
        "alerts": alerts,
        "next_actions": next_actions,
        "pipeline": pipeline,
        "counts": counts,
        "checked_at": utc_now(),
        "advisory_only": True,
    }


class MonitorWatcher(threading.Thread):
    """Background read-only watchdog.

    Recomputes the monitor snapshot on an interval and calls ``on_change`` only
    when the status, alerts or next actions change. It never sends, submits,
    spends or edits anything; it only observes and reports.
    """

    def __init__(
        self,
        snapshot_fn: Callable[[], dict[str, Any]],
        on_change: Callable[[dict[str, Any]], None] | None = None,
        *,
        interval_seconds: float = 30.0,
    ) -> None:
        super().__init__(name="jobcopilot-monitor-watcher", daemon=True)
        self.snapshot_fn = snapshot_fn
        self.on_change = on_change
        self.interval_seconds = max(2.0, float(interval_seconds or 30.0))
        self.stop_event = threading.Event()
        self.last_snapshot: dict[str, Any] | None = None
        self._last_signature: tuple[Any, ...] | None = None

    @staticmethod
    def _signature(snapshot: dict[str, Any]) -> tuple[Any, ...]:
        return (
            snapshot.get("status"),
            tuple(snapshot.get("alerts") or []),
            tuple(snapshot.get("next_actions") or []),
        )

    def check_once(self) -> dict[str, Any]:
        snapshot = self.snapshot_fn()
        signature = self._signature(snapshot)
        if signature != self._last_signature:
            self._last_signature = signature
            self.last_snapshot = snapshot
            if self.on_change is not None:
                self.on_change(snapshot)
        return snapshot

    def run(self) -> None:
        while not self.stop_event.is_set():
            try:
                self.check_once()
            except Exception:  # noqa: BLE001 - a monitor failure must never crash the app
                pass
            self.stop_event.wait(self.interval_seconds)

    def stop(self) -> None:
        self.stop_event.set()
