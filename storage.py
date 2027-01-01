"""Local SQLite storage for EarnStudio.

Everything lives in ./data/earnstudio.db on this computer.
All queries are parameterised. No telemetry, no third-party services.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("EARNSTUDIO_DATA", str(BASE_DIR / "data")))
DB_PATH = DATA_DIR / "earnstudio.db"

PBKDF2_ITERATIONS = 390_000
SESSION_TTL_SECONDS = 7 * 24 * 3600

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  name TEXT NOT NULL,
  business_name TEXT NOT NULL DEFAULT '',
  upi_id TEXT NOT NULL DEFAULT '',
  email TEXT NOT NULL DEFAULT '',
  phone TEXT NOT NULL DEFAULT '',
  pw_salt TEXT NOT NULL,
  pw_hash TEXT NOT NULL,
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY,
  csrf TEXT NOT NULL,
  created_at REAL NOT NULL,
  expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS goals (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  category TEXT NOT NULL DEFAULT 'other',
  target_amount REAL NOT NULL CHECK (target_amount >= 0),
  starting_amount REAL NOT NULL DEFAULT 0 CHECK (starting_amount >= 0),
  deadline TEXT,
  note TEXT NOT NULL DEFAULT '',
  created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS income (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  date TEXT NOT NULL,
  amount REAL NOT NULL CHECK (amount > 0),
  source TEXT NOT NULL DEFAULT '',
  client TEXT NOT NULL DEFAULT '',
  platform TEXT NOT NULL DEFAULT '',
  method TEXT NOT NULL DEFAULT 'UPI',
  status TEXT NOT NULL DEFAULT 'received' CHECK (status IN ('received', 'pending')),
  goal_id INTEGER REFERENCES goals(id) ON DELETE SET NULL,
  notes TEXT NOT NULL DEFAULT '',
  created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS leads (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  contact TEXT NOT NULL DEFAULT '',
  platform TEXT NOT NULL DEFAULT '',
  service TEXT NOT NULL DEFAULT '',
  value REAL NOT NULL DEFAULT 0,
  stage TEXT NOT NULL DEFAULT 'lead',
  next_followup TEXT,
  notes TEXT NOT NULL DEFAULT '',
  created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS invoices (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  number TEXT NOT NULL UNIQUE,
  client_name TEXT NOT NULL,
  client_contact TEXT NOT NULL DEFAULT '',
  issue_date TEXT NOT NULL,
  due_date TEXT,
  items TEXT NOT NULL DEFAULT '[]',
  notes TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'draft',
  created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS plan_progress (
  task_id TEXT PRIMARY KEY,
  done INTEGER NOT NULL DEFAULT 1,
  updated_at REAL NOT NULL
);
"""


def _connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


def init_db() -> None:
    conn = _connect()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


def _all(sql: str, params=()):
    conn = _connect()
    try:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def _one(sql: str, params=()):
    conn = _connect()
    try:
        row = conn.execute(sql, params).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def _run(sql: str, params=()) -> int:
    conn = _connect()
    try:
        with conn:
            cur = conn.execute(sql, params)
            return cur.lastrowid or cur.rowcount
    finally:
        conn.close()


# --------------------------------------------------------------------------
# Password hashing & sessions
# --------------------------------------------------------------------------
def hash_password(password: str, salt: str | None = None):
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ITERATIONS
    )
    return salt, dk.hex()


def verify_password(password: str, salt: str, expected_hex: str) -> bool:
    _, calc = hash_password(password, salt)
    return hmac.compare_digest(calc, expected_hex)


def user_exists() -> bool:
    return _one("SELECT id FROM users WHERE id = 1") is not None


def get_user():
    return _one("SELECT * FROM users WHERE id = 1")


def create_user(name: str, password: str) -> None:
    salt, pw_hash = hash_password(password)
    now = time.time()
    _run(
        "INSERT INTO users (id, name, pw_salt, pw_hash, created_at, updated_at) "
        "VALUES (1, ?, ?, ?, ?, ?)",
        (name, salt, pw_hash, now, now),
    )


def set_password(password: str) -> None:
    salt, pw_hash = hash_password(password)
    _run(
        "UPDATE users SET pw_salt = ?, pw_hash = ?, updated_at = ? WHERE id = 1",
        (salt, pw_hash, time.time()),
    )


def update_profile(name, business_name, upi_id, email, phone) -> None:
    _run(
        "UPDATE users SET name = ?, business_name = ?, upi_id = ?, email = ?, "
        "phone = ?, updated_at = ? WHERE id = 1",
        (name, business_name, upi_id, email, phone, time.time()),
    )


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session():
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(24)
    now = time.time()
    _run(
        "INSERT INTO sessions (token_hash, csrf, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (_token_hash(token), csrf, now, now + SESSION_TTL_SECONDS),
    )
    # Housekeeping: drop expired sessions.
    _run("DELETE FROM sessions WHERE expires_at <= ?", (now,))
    return token, csrf


def get_session(token: str):
    if not token or len(token) > 200:
        return None
    th = _token_hash(token)
    row = _one("SELECT * FROM sessions WHERE token_hash = ?", (th,))
    if not row:
        return None
    if row["expires_at"] <= time.time():
        _run("DELETE FROM sessions WHERE token_hash = ?", (th,))
        return None
    row["token_hash"] = th
    return row


def delete_session_by_hash(token_hash: str) -> None:
    _run("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))


def delete_all_sessions() -> None:
    _run("DELETE FROM sessions")


def delete_other_sessions(token_hash: str) -> None:
    """Keep the caller's session, end every other active session."""
    _run("DELETE FROM sessions WHERE token_hash != ?", (token_hash,))


# --------------------------------------------------------------------------
# Goals
# --------------------------------------------------------------------------
GOAL_SELECT = """
SELECT g.*,
       ROUND(g.starting_amount + COALESCE((
         SELECT SUM(i.amount) FROM income i
         WHERE i.goal_id = g.id AND i.status = 'received'
       ), 0), 2) AS saved_amount
FROM goals g
"""


def list_goals():
    return _all(
        GOAL_SELECT
        + " ORDER BY CASE g.category WHEN 'fees' THEN 0 WHEN 'laptop' THEN 1 "
          "WHEN 'phone' THEN 2 ELSE 3 END, g.id"
    )


def get_goal(goal_id: int):
    return _one(GOAL_SELECT + " WHERE g.id = ?", (goal_id,))


def goal_exists(goal_id: int) -> bool:
    return _one("SELECT id FROM goals WHERE id = ?", (goal_id,)) is not None


def create_goal(data: dict) -> int:
    return _run(
        "INSERT INTO goals (title, category, target_amount, starting_amount, deadline, note, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            data["title"], data["category"], data["target_amount"],
            data["starting_amount"], data["deadline"], data["note"], time.time(),
        ),
    )


def update_goal(goal_id: int, data: dict) -> None:
    _run(
        "UPDATE goals SET title = ?, category = ?, target_amount = ?, starting_amount = ?, "
        "deadline = ?, note = ? WHERE id = ?",
        (
            data["title"], data["category"], data["target_amount"],
            data["starting_amount"], data["deadline"], data["note"], goal_id,
        ),
    )


def delete_goal(goal_id: int) -> None:
    _run("DELETE FROM goals WHERE id = ?", (goal_id,))


# --------------------------------------------------------------------------
# Income
# --------------------------------------------------------------------------
def list_income():
    return _all(
        "SELECT i.*, g.title AS goal_title FROM income i "
        "LEFT JOIN goals g ON g.id = i.goal_id "
        "ORDER BY i.date DESC, i.id DESC"
    )


def get_income(income_id: int):
    return _one(
        "SELECT i.*, g.title AS goal_title FROM income i "
        "LEFT JOIN goals g ON g.id = i.goal_id WHERE i.id = ?",
        (income_id,),
    )


def create_income(data: dict) -> int:
    return _run(
        "INSERT INTO income (date, amount, source, client, platform, method, status, goal_id, notes, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            data["date"], data["amount"], data["source"], data["client"],
            data["platform"], data["method"], data["status"], data["goal_id"],
            data["notes"], time.time(),
        ),
    )


def update_income(income_id: int, data: dict) -> None:
    _run(
        "UPDATE income SET date = ?, amount = ?, source = ?, client = ?, platform = ?, "
        "method = ?, status = ?, goal_id = ?, notes = ? WHERE id = ?",
        (
            data["date"], data["amount"], data["source"], data["client"],
            data["platform"], data["method"], data["status"], data["goal_id"],
            data["notes"], income_id,
        ),
    )


def delete_income(income_id: int) -> None:
    _run("DELETE FROM income WHERE id = ?", (income_id,))


# --------------------------------------------------------------------------
# Leads (client pipeline)
# --------------------------------------------------------------------------
def list_leads():
    return _all(
        "SELECT * FROM leads ORDER BY (next_followup IS NULL), next_followup ASC, id DESC"
    )


def get_lead(lead_id: int):
    return _one("SELECT * FROM leads WHERE id = ?", (lead_id,))


def create_lead(data: dict) -> int:
    return _run(
        "INSERT INTO leads (name, contact, platform, service, value, stage, next_followup, notes, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            data["name"], data["contact"], data["platform"], data["service"],
            data["value"], data["stage"], data["next_followup"], data["notes"],
            time.time(),
        ),
    )


def update_lead(lead_id: int, data: dict) -> None:
    _run(
        "UPDATE leads SET name = ?, contact = ?, platform = ?, service = ?, value = ?, "
        "stage = ?, next_followup = ?, notes = ? WHERE id = ?",
        (
            data["name"], data["contact"], data["platform"], data["service"],
            data["value"], data["stage"], data["next_followup"], data["notes"], lead_id,
        ),
    )


def delete_lead(lead_id: int) -> None:
    _run("DELETE FROM leads WHERE id = ?", (lead_id,))


# --------------------------------------------------------------------------
# Invoices
# --------------------------------------------------------------------------
def _decorate_invoice(row: dict) -> dict:
    try:
        items = json.loads(row.get("items") or "[]")
    except (ValueError, TypeError):
        items = []
    if not isinstance(items, list):
        items = []
    row["items"] = items
    row["total"] = round(
        sum(float(it.get("qty", 0)) * float(it.get("rate", 0)) for it in items if isinstance(it, dict)), 2
    )
    return row


def list_invoices():
    return [_decorate_invoice(r) for r in _all("SELECT * FROM invoices ORDER BY id DESC")]


def get_invoice(invoice_id: int):
    row = _one("SELECT * FROM invoices WHERE id = ?", (invoice_id,))
    return _decorate_invoice(row) if row else None


def create_invoice(data: dict) -> int:
    conn = _connect()
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO invoices (number, client_name, client_contact, issue_date, due_date, "
                "items, notes, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    "pending-" + secrets.token_hex(6), data["client_name"], data["client_contact"],
                    data["issue_date"], data["due_date"], json.dumps(data["items"]),
                    data["notes"], data["status"], time.time(),
                ),
            )
            invoice_id = cur.lastrowid
            conn.execute("UPDATE invoices SET number = ? WHERE id = ?", (f"INV-{invoice_id:04d}", invoice_id))
        return invoice_id
    finally:
        conn.close()


def update_invoice(invoice_id: int, data: dict) -> None:
    _run(
        "UPDATE invoices SET client_name = ?, client_contact = ?, issue_date = ?, due_date = ?, "
        "items = ?, notes = ?, status = ? WHERE id = ?",
        (
            data["client_name"], data["client_contact"], data["issue_date"], data["due_date"],
            json.dumps(data["items"]), data["notes"], data["status"], invoice_id,
        ),
    )


def delete_invoice(invoice_id: int) -> None:
    _run("DELETE FROM invoices WHERE id = ?", (invoice_id,))


# --------------------------------------------------------------------------
# Plan progress
# --------------------------------------------------------------------------
def list_tasks():
    return [r["task_id"] for r in _all("SELECT task_id FROM plan_progress WHERE done = 1 ORDER BY task_id")]


def set_task(task_id: str, done: bool) -> None:
    if done:
        _run(
            "INSERT INTO plan_progress (task_id, done, updated_at) VALUES (?, 1, ?) "
            "ON CONFLICT(task_id) DO UPDATE SET done = 1, updated_at = excluded.updated_at",
            (task_id, time.time()),
        )
    else:
        _run("DELETE FROM plan_progress WHERE task_id = ?", (task_id,))


# --------------------------------------------------------------------------
# Export (user data backup, no secrets)
# --------------------------------------------------------------------------
def export_all() -> dict:
    user = get_user() or {}
    return {
        "app": "EarnStudio",
        "exported_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "profile": {
            "name": user.get("name", ""),
            "business_name": user.get("business_name", ""),
            "upi_id": user.get("upi_id", ""),
            "email": user.get("email", ""),
            "phone": user.get("phone", ""),
        },
        "goals": list_goals(),
        "income": list_income(),
        "leads": list_leads(),
        "invoices": list_invoices(),
        "plan_done": list_tasks(),
    }
