"""OMEGA Hub API - one authenticated status + safe-control endpoint for the Android app.

Used by the OMEGA Android APK "Monitor" screen / voice commands:
  GET  /api/hub           -> live snapshot: server, EarnStudio, Agent Team, OMEGA Desktop
  POST /api/hub/command   -> safe controls only (CSRF protected, session required)

What the command endpoint can do (advisory only, same rules as the EarnStudio UI):
  - enqueue an Agent Team draft task   (action=agent_task)
  - run the queue now                  (action=run_queue)
  - switch the background worker ON/OFF (action=worker)
  - send a text command to OMEGA Desktop on this PC (action=omega_say)
  - add a task to OMEGA Desktop skills (action=omega_task)

It never logs in to any website, never pays, never publishes, never edits OS
settings and never exposes secrets. Reads are read-only; OMEGA Desktop is
probed on loopback only.
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import socket
import threading
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

import agent_workers

try:
    from jobcopilot.safety import scan_sensitive_identifiers as _scan_sensitive
except Exception:  # pragma: no cover - safety module always present in app
    _scan_sensitive = None

OMEGA_DESKTOP_URL = os.environ.get("OMEGA_DESKTOP_URL", "http://127.0.0.1:8099").rstrip("/")
_LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")

# Host helpers bound by bind() from app.py
ApiError = None
storage = None


def bind(host_ns):
    global ApiError, storage
    for key in ("ApiError", "storage"):
        if key in host_ns:
            globals()[key] = host_ns[key]


def _err(message, status=400):
    if ApiError is not None:
        return ApiError(message, status)
    return ValueError(message)


def _sensitive(text):
    if _scan_sensitive is None:
        return False
    try:
        return bool(_scan_sensitive(text or ""))
    except Exception:
        return False


def _omega_request(path, payload=None, timeout=2.0):
    """Call the local OMEGA Desktop web dashboard (loopback). Returns (ok, dict_or_error)."""
    url = OMEGA_DESKTOP_URL + path
    headers = {"Accept": "application/json"}
    try:
        from urllib.parse import urlsplit
        host = (urlsplit(OMEGA_DESKTOP_URL).hostname or "").lower()
        if host in _LOOPBACK_HOSTS:
            headers["Host"] = urlsplit(OMEGA_DESKTOP_URL).netloc or "127.0.0.1:8099"
    except Exception:
        pass
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if payload is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(200000).decode("utf-8", "replace")
        parsed = json.loads(raw) if raw.strip() else {}
        return True, parsed if isinstance(parsed, (dict, list)) else {"value": parsed}
    except urllib.error.HTTPError as exc:
        return False, "OMEGA Desktop answered HTTP %s" % exc.code
    except Exception as exc:  # noqa: BLE001 - unreachable is a normal state
        return False, "OMEGA Desktop is not reachable (%s)" % type(exc).__name__


def _safe_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def snapshot():
    """Build the read-only hub snapshot. Never raises for missing services."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    team = {"agents": [], "totals": {"tasks": 0, "ready_for_review": 0, "published": 0},
            "worker_on": False, "kinds": {}}
    try:
        team = agent_workers.team_summary()
    except Exception as exc:  # noqa: BLE001
        team["error"] = "Agent Team summary failed (%s)" % type(exc).__name__

    tasks = []
    counts = {}
    try:
        for t in agent_workers.list_tasks(40):
            st = str(t.get("status") or "unknown")
            counts[st] = counts.get(st, 0) + 1
        for t in agent_workers.list_tasks(12):
            tasks.append({
                "id": _safe_int(t.get("id")),
                "agent": str(t.get("agent") or ""),
                "kind": str(t.get("kind") or ""),
                "title": str(t.get("title") or "")[:140],
                "status": str(t.get("status") or ""),
                "updated_at": str(t.get("updated_at") or ""),
            })
    except Exception as exc:  # noqa: BLE001
        counts["error"] = str(type(exc).__name__)

    income = {"entries": 0, "received_total": 0.0, "pending_total": 0.0}
    try:
        for row in storage.list_income():
            amt = float(row.get("amount") or 0)
            income["entries"] += 1
            if (row.get("status") or "received") == "pending":
                income["pending_total"] += amt
            else:
                income["received_total"] += amt
    except Exception as exc:  # noqa: BLE001
        income["error"] = type(exc).__name__

    goals = []
    try:
        for g in storage.list_goals():
            goals.append({
                "title": str(g.get("title") or "")[:100],
                "target": float(g.get("target_amount") or 0),
                "starting": float(g.get("starting_amount") or 0),
                "deadline": str(g.get("deadline") or ""),
            })
    except Exception:
        pass

    omega = {"up": False, "state": "offline", "agent": "", "reply": "", "heard": "", "model": False, "uptime": 0}
    ok, info = _omega_request("/api/status", timeout=1.5)
    if ok and isinstance(info, dict):
        omega = {
            "up": True,
            "state": str(info.get("state") or "idle")[:40],
            "agent": str(info.get("agent") or "omega")[:20],
            "reply": str(info.get("reply") or "")[:300],
            "heard": str(info.get("heard") or "")[:200],
            "model": bool(info.get("model")),
            "uptime": _safe_int(info.get("uptime")),
            "music": str(info.get("music") or "")[:120],
        }
    elif not ok:
        omega["error"] = str(info)[:160]

    try:
        du = shutil.disk_usage(str(Path.home().anchor or "C:\\"))
        disk = {"free_gb": round(du.free / (1024 ** 3), 1), "total_gb": round(du.total / (1024 ** 3), 1)}
    except Exception:
        disk = {}

    alerts = []
    if not omega.get("up"):
        alerts.append("OMEGA Desktop (port 8099) is not running on the PC.")
    if not team.get("worker_on"):
        alerts.append("Agent Team worker is OFF - queued tasks will not run.")
    ready = _safe_int((team.get("totals") or {}).get("ready_for_review"))
    if ready:
        alerts.append("%d draft(s) are ready for your review." % ready)
    queued = counts.get("queued", 0)
    if queued and team.get("worker_on"):
        alerts.append("%d task(s) queued and waiting for the worker." % queued)

    return {
        "ok": True,
        "generated_at": now,
        "server": {
            "host": socket.gethostname(),
            "os": "%s %s" % (platform.system(), platform.release()),
            "python": platform.python_version(),
            "disk": disk,
        },
        "earnstudio": {
            "up": True,
            "worker_on": bool(team.get("worker_on")),
            "income": income,
            "goals": goals,
        },
        "team": {
            "agents": [
                {"name": a.get("name"), "role": a.get("role"), "counts": a.get("counts", {}), "done": a.get("done", 0)}
                for a in (team.get("agents") or [])
            ],
            "totals": team.get("totals") or {},
            "counts": counts,
            "kinds": {k: {"label": v.get("label"), "agent": v.get("agent"), "targets": v.get("targets", [])}
                      for k, v in (team.get("kinds") or {}).items()},
            "tasks": tasks,
        },
        "omega_desktop": omega,
        "alerts": alerts,
    }


def h_hub_get(handler, m, body, session):
    handler._send_json(snapshot())


def h_hub_command(handler, m, body, session):
    action = str(body.get("action") or "").strip().lower()
    if action == "agent_task":
        agent = str(body.get("agent") or "").strip()[:20]
        kind = str(body.get("kind") or "").strip().lower()[:30]
        title = str(body.get("title") or "").strip()
        brief = str(body.get("brief") or "").strip()[:3000]
        target = str(body.get("target") or "").strip()[:30]
        if _sensitive(" ".join([title, brief])):
            raise _err("Remove identity/bank data (Aadhaar/PAN/account/OTP) before queueing.", 400)
        try:
            task = agent_workers.create_task(agent, kind, title, brief, target)
        except ValueError as exc:
            raise _err(str(exc), 400)
        handler._send_json({"ok": True, "task": {k: task.get(k) for k in
                            ("id", "agent", "kind", "title", "status", "created_at")}}, 201)
        return

    if action == "run_queue":
        def _run():
            try:
                agent_workers.process_queue(limit=5)
            except Exception:  # noqa: BLE001 - background errors stay in task rows
                pass
        threading.Thread(target=_run, daemon=True, name="hub-run-queue").start()
        handler._send_json({"ok": True, "started": True, "worker_on": agent_workers.worker_on()})
        return

    if action == "worker":
        on = bool(body.get("on"))
        handler._send_json({"ok": True, "worker_on": agent_workers.set_worker_on(on)})
        return

    if action == "omega_say":
        text = str(body.get("text") or "").strip()[:800]
        if not text:
            raise _err("Say what OMEGA Desktop should do.", 400)
        if _sensitive(text):
            raise _err("Remove identity/bank data before sending to OMEGA Desktop.", 400)
        ok, res = _omega_request("/api/say", {"text": text}, timeout=4.0)
        if not ok:
            raise _err(str(res), 503)
        handler._send_json({"ok": True, "forwarded": True,
                            "message": "Sent to OMEGA Desktop on this PC. Its reply appears in the Monitor screen."})
        return

    if action == "omega_task":
        title = str(body.get("title") or "").strip()[:160]
        agent = str(body.get("agent") or "omega").strip().lower()[:20]
        notes = str(body.get("notes") or "").strip()[:1000]
        if not title:
            raise _err("Give the task a title.", 400)
        if _sensitive(title + " " + notes):
            raise _err("Remove identity/bank data before adding the task.", 400)
        ok, res = _omega_request("/api/skills/tasks/add",
                                 {"title": title, "agent": agent or "omega", "notes": notes}, timeout=4.0)
        if not ok:
            raise _err(str(res), 503)
        if isinstance(res, dict) and res.get("ok") is False:
            raise _err(str(res.get("error") or "OMEGA Desktop refused the task."), 400)
        handler._send_json({"ok": True, "result": res})
        return

    raise _err("Unknown hub action. Use: agent_task, run_queue, worker, omega_say, omega_task.", 400)


HUB_ROUTES = [
    ("GET", r"^/api/hub$", h_hub_get, True, False),
    ("POST", r"^/api/hub/command$", h_hub_command, True, True),
]
