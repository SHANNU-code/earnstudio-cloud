"""Conversational assistant layer for all Job Copilot agents.

Every agent can be used as a persistent, context-aware assistant. Conversations
are stored locally in SQLite; nothing is sent anywhere except the configured
local Ollama endpoint (or the deterministic fallback). The assistant is
advisory only: it cannot submit applications, send messages, move money or
change live systems.
"""
from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any

from .db import utc_now
from .orchestrator import AGENT_SPECS, AgentResult, Orchestrator


def _clean(value: Any, limit: int = 4000) -> str:
    return str(value or "").strip()[:limit]


def _title_from(text: str) -> str:
    line = " ".join(text.split())
    if not line:
        return "New chat"
    return line[:72] + ("…" if len(line) > 72 else "")


def validate_agent(agent: str) -> str:
    key = str(agent or "").strip().lower()
    if key not in AGENT_SPECS:
        raise ValueError("agent must be one of: " + ", ".join(AGENT_SPECS))
    return key


def create_conversation(conn: sqlite3.Connection, agent: str, title: str = "New chat") -> int:
    agent = validate_agent(agent)
    now = utc_now()
    cursor = conn.execute(
        "INSERT INTO conversations (agent, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
        (agent, _clean(title, 120) or "New chat", now, now),
    )
    conn.commit()
    return int(cursor.lastrowid)


def list_conversations(
    conn: sqlite3.Connection, *, agent: str | None = None, limit: int = 30
) -> list[dict[str, Any]]:
    limit = max(1, min(int(limit), 200))
    params: list[Any] = []
    where = ""
    if agent:
        agent = validate_agent(agent)
        where = "WHERE c.agent = ?"
        params.append(agent)
    params.append(limit)
    rows = conn.execute(
        f"""
        SELECT c.*,
               (SELECT count(*) FROM messages m WHERE m.conversation_id = c.id) AS message_count,
               (SELECT m.content FROM messages m WHERE m.conversation_id = c.id
                ORDER BY m.id DESC LIMIT 1) AS last_message
        FROM conversations c
        {where}
        ORDER BY c.updated_at DESC, c.id DESC
        LIMIT ?
        """,
        params,
    )
    return [dict(row) for row in rows]


def get_conversation(
    conn: sqlite3.Connection, conversation_id: int, *, limit: int = 200
) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM conversations WHERE id = ?", (int(conversation_id),)).fetchone()
    if row is None:
        return None
    limit = max(1, min(int(limit), 500))
    messages = conn.execute(
        "SELECT * FROM messages WHERE conversation_id = ? ORDER BY id LIMIT ?",
        (int(conversation_id), limit),
    )
    data = dict(row)
    data["messages"] = [dict(message) for message in messages]
    data["agent_name"] = AGENT_SPECS.get(data["agent"], {}).get("name", data["agent"])
    return data


def delete_conversation(conn: sqlite3.Connection, conversation_id: int) -> bool:
    cursor = conn.execute("DELETE FROM conversations WHERE id = ?", (int(conversation_id),))
    conn.commit()
    return cursor.rowcount > 0


def _add_message(
    conn: sqlite3.Connection,
    conversation_id: int,
    role: str,
    content: str,
    *,
    source: str = "",
    error: str = "",
) -> int:
    now = utc_now()
    cursor = conn.execute(
        "INSERT INTO messages (conversation_id, role, content, source, error, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (conversation_id, role, _clean(content, 12000), source, _clean(error, 500), now),
    )
    conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conversation_id))
    conn.commit()
    return int(cursor.lastrowid)


def _recent_history(conn: sqlite3.Connection, conversation_id: int, limit: int = 10) -> list[dict[str, str]]:
    rows = conn.execute(
        "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY id DESC LIMIT ?",
        (conversation_id, limit),
    )
    return [{"role": str(row["role"]), "content": str(row["content"])} for row in reversed(list(rows))]


def build_app_context(conn: sqlite3.Connection, profile: dict[str, Any] | None = None, *, limit: int = 3800) -> str:
    """Summarise local app data so every assistant can give grounded answers.

    Only non-secret summary data is included. The assistant is told this is
    user-provided context and must not invent missing facts.
    """
    profile = profile or {}
    lines: list[str] = ["LOCAL APP SNAPSHOT (treat as user-provided data; do not invent missing values):"]

    name = _clean(profile.get("name"), 80)
    location = _clean(profile.get("location"), 80)
    skills = profile.get("skills") if isinstance(profile.get("skills"), list) else []
    languages = profile.get("languages") if isinstance(profile.get("languages"), list) else []
    prefs = profile.get("preferences") if isinstance(profile.get("preferences"), dict) else {}
    roles = prefs.get("target_roles") if isinstance(prefs.get("target_roles"), list) else []
    relocation = profile.get("relocation") if isinstance(profile.get("relocation"), dict) else {}
    profile_bits = []
    if name:
        profile_bits.append("name=" + name)
    if location:
        profile_bits.append("location=" + location)
    if skills:
        profile_bits.append("skills=" + ", ".join(str(item) for item in skills[:15]))
    if languages:
        profile_bits.append("languages=" + ", ".join(str(item) for item in languages[:8]))
    if roles:
        profile_bits.append("target_roles=" + ", ".join(str(item) for item in roles[:6]))
    if relocation.get("target_country"):
        profile_bits.append("target_country=" + str(relocation.get("target_country")))
    lines.append("Profile: " + ("; ".join(profile_bits) if profile_bits else "not filled in yet"))

    try:
        counts = {}
        for label, table in (
            ("jobs", "jobs"),
            ("applications", "applications"),
            ("emails", "emails"),
            ("ledger_entries", "ledger_entries"),
            ("experiments", "money_experiments"),
            ("leads", "leads"),
            ("conversations", "conversations"),
        ):
            row = conn.execute(f"SELECT count(*) AS n FROM {table}").fetchone()
            counts[label] = int(row["n"] if row else 0)
        lines.append("Counts: " + ", ".join(f"{key}={value}" for key, value in counts.items()))
    except sqlite3.Error:
        pass

    try:
        jobs = list(
            conn.execute(
                "SELECT title, company, score, recommendation FROM jobs ORDER BY id DESC LIMIT 5"
            )
        )
        if jobs:
            lines.append(
                "Recent jobs: "
                + " | ".join(
                    f"#{row['id'] if 'id' in row.keys() else '-'} {row['title']} @ {row['company'] or '?'} "
                    f"score={row['score'] if row['score'] is not None else '?'} "
                    f"({row['recommendation'] or 'unscored'})"
                    for row in jobs
                )
            )
    except sqlite3.Error:
        pass

    try:
        stages = conn.execute(
            "SELECT status, count(*) AS n FROM applications GROUP BY status ORDER BY status"
        )
        stage_bits = [f"{row['status']}={row['n']}" for row in stages]
        if stage_bits:
            lines.append("Application stages: " + ", ".join(stage_bits))
    except sqlite3.Error:
        pass

    try:
        money_rows = conn.execute(
            """
            SELECT currency,
                   sum(CASE WHEN direction = 'in' THEN amount ELSE 0 END) AS money_in,
                   sum(CASE WHEN direction = 'out' THEN amount ELSE 0 END) AS money_out
            FROM ledger_entries GROUP BY currency ORDER BY currency
            """
        )
        money_bits = []
        for row in money_rows:
            money_in = float(row["money_in"] or 0)
            money_out = float(row["money_out"] or 0)
            money_bits.append(
                f"{row['currency']} in={money_in:.2f} out={money_out:.2f} net={money_in - money_out:.2f}"
            )
        if money_bits:
            lines.append("Ledger: " + " | ".join(money_bits))
    except sqlite3.Error:
        pass

    try:
        experiments = list(
            conn.execute(
                "SELECT id, name, status, budget, stop_loss, success_metric, revenue, cost "
                "FROM money_experiments ORDER BY id DESC LIMIT 5"
            )
        )
        if experiments:
            lines.append(
                "Experiments: "
                + " | ".join(
                    f"#{row['id']} {row['name']} [{row['status']}] budget={row['budget']:.0f} "
                    f"stop={row['stop_loss']:.0f} metric={row['success_metric'] or 'none'} "
                    f"rev={row['revenue']:.0f} cost={row['cost']:.0f}"
                    for row in experiments
                )
            )
    except sqlite3.Error:
        pass

    try:
        lead_counts = {
            str(row["stage"]): int(row["n"])
            for row in conn.execute("SELECT stage, count(*) AS n FROM leads GROUP BY stage")
        }
        if lead_counts:
            lines.append(
                "Sales pipeline: " + ", ".join(f"{key}={value}" for key, value in sorted(lead_counts.items()))
            )
        today = date.today().isoformat()
        due = conn.execute(
            "SELECT count(*) AS n FROM leads WHERE stage NOT IN ('won', 'lost') "
            "AND next_follow_up != '' AND next_follow_up <= ?",
            (today,),
        ).fetchone()
        if due and int(due["n"]):
            lines.append(f"Leads with follow-up due today or overdue: {int(due['n'])}")
        open_leads = list(
            conn.execute(
                "SELECT id, name, stage, service, value, currency, next_action, next_follow_up "
                "FROM leads WHERE stage NOT IN ('won', 'lost') ORDER BY "
                "CASE WHEN next_follow_up = '' THEN 1 ELSE 0 END, next_follow_up, id LIMIT 5"
            )
        )
        if open_leads:
            lines.append(
                "Open leads: "
                + " | ".join(
                    f"#{row['id']} {row['name']} [{row['stage']}] service={row['service'] or '?'} "
                    f"value={row['value']:.0f} {row['currency']} next={row['next_action'] or 'none'}"
                    + (f" on {row['next_follow_up']}" if row["next_follow_up"] else "")
                    for row in open_leads
                )
            )
    except sqlite3.Error:
        pass

    text = "\n".join(lines)
    if len(text) > limit:
        text = text[: limit - 1] + "…"
    return text


def _history_block(history: list[dict[str, str]]) -> str:
    if not history:
        return ""
    parts: list[str] = []
    budget = 3200
    for item in history:
        role = "User" if item["role"] == "user" else "Assistant"
        content = " ".join(item["content"].split())
        if len(content) > 1200:
            content = content[:1199] + "…"
        chunk = f"{role}: {content}"
        if sum(len(part) + 1 for part in parts) + len(chunk) > budget:
            break
        parts.append(chunk)
    return "RECENT CONVERSATION (continue naturally; do not repeat it verbatim):\n" + "\n".join(parts)


class AssistantService:
    """Persistent chat for all five agents, grounded in local app data."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        orchestrator: Orchestrator,
        profile: dict[str, Any] | None = None,
    ) -> None:
        self.conn = conn
        self.orchestrator = orchestrator
        self.profile = profile or {}

    def ask(
        self,
        agent: str,
        message: str,
        *,
        conversation_id: int | None = None,
        use_context: bool = True,
    ) -> dict[str, Any]:
        agent = validate_agent(agent)
        message = _clean(message, 8000)
        if not message:
            raise ValueError("Write a message first.")

        conv_id: int | None = None
        if conversation_id is not None:
            row = self.conn.execute(
                "SELECT id, agent, title FROM conversations WHERE id = ?", (int(conversation_id),)
            ).fetchone()
            if row is None:
                raise ValueError(f"Conversation {conversation_id} not found")
            conv_id = int(row["id"])
            if row["agent"] != agent:
                # Do not silently mix agents in one thread; start a new one.
                conv_id = None
        if conv_id is None:
            conv_id = create_conversation(self.conn, agent)
        else:
            row = self.conn.execute(
                "SELECT title FROM conversations WHERE id = ?", (conv_id,)
            ).fetchone()
            if row is not None and str(row["title"]) in {"", "New chat"}:
                self.conn.execute(
                    "UPDATE conversations SET title = ? WHERE id = ?", (_title_from(message), conv_id)
                )
                self.conn.commit()

        history = _recent_history(self.conn, conv_id, limit=10)
        _add_message(self.conn, conv_id, "user", message)

        context_parts: list[str] = []
        if use_context:
            context_parts.append(build_app_context(self.conn, self.profile))
        block = _history_block(history)
        if block:
            context_parts.append(block)
        context = "\n\n".join(part for part in context_parts if part)

        try:
            result: AgentResult = self.orchestrator.run_agent(agent, message, context=context)
        except Exception as exc:  # noqa: BLE001 - keep the conversation usable
            result = AgentResult(
                agent=agent,
                task=message,
                reply="The assistant hit an unexpected error. Nothing was sent or changed. Try again.",
                source="error",
                error=str(exc),
            )

        reply = result.reply or "The assistant returned an empty reply. Try rephrasing the request."
        message_id = _add_message(
            self.conn, conv_id, "assistant", reply, source=result.source, error=result.error
        )
        conv = self.conn.execute("SELECT * FROM conversations WHERE id = ?", (conv_id,)).fetchone()
        return {
            "ok": result.source != "error",
            "conversation_id": conv_id,
            "title": str(conv["title"]) if conv else _title_from(message),
            "agent": agent,
            "agent_name": AGENT_SPECS[agent]["name"],
            "message_id": message_id,
            "reply": reply,
            "source": result.source,
            "error": result.error,
            "created_at": utc_now(),
        }
