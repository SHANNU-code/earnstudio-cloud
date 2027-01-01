"""Job Copilot / Money Lab / Store-preview API, merged from the pendrive EarnStudio merged build.

Extracted from E:\\EarnStudio\\app.py (2026-12-26 merged build) so the newer C: EarnStudio
(agent team, QR payments, book studio, OMEGA runbooks) keeps all its routes and also gains:
  * 38 advisory agents (/api/assistants, /api/agent, /api/control, /api/chat)
  * background agent task queue (/api/agent-tasks) + advisory worker
  * Money Lab calculators (/api/money/*)
  * multi-currency ledger (/api/ledger, /api/ledger/source)
  * money experiments (/api/experiments, /api/experiments/update)
  * jobs tracker (/api/jobs, /api/applications/status)
  * profile validation, security report, monitor snapshot, lead outreach drafts
  * read-only storefront preview at /store/ (store-site/)
  * merged single-page UI served at /copilot/

All handlers keep the advisory-only / owner-approval rules: nothing auto-applies, auto-posts,
auto-publishes or moves money. Secrets are never stored or logged.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

import storage

from jobcopilot.db import init_db as jc_init_db, connect as jc_connect
from jobcopilot.ollama import OllamaConfig, is_available as jc_is_available, list_models as jc_list_models
from jobcopilot.orchestrator import Orchestrator, AGENT_SPECS, ASSISTANT_META, assistant_catalog
from jobcopilot.income_agents import INCOME_AGENTS, income_agent_catalog
from jobcopilot.assistants import (
    AssistantService,
    list_conversations as jc_list_conversations,
    get_conversation as jc_get_conversation,
    delete_conversation as jc_delete_conversation,
)
from jobcopilot.pipeline import pipeline_summary as jc_pipeline_summary, outreach_draft
from jobcopilot.money_lab import (
    evaluate_claim, unit_economics, goal_plan, six_month_earning_plan, offer_plan,
    list_experiments, add_experiment, update_experiment, experiment_summary,
)
from jobcopilot.ledger import (
    add_entry, add_source, earnings_summary as jc_earnings_summary,
    list_entries, list_sources, resolve_source,
)
from jobcopilot.monitor import monitor_snapshot as jc_monitor_snapshot, MonitorWatcher
from jobcopilot.worker import AgentWorker, enqueue_task as jc_enqueue_task, list_tasks as jc_list_tasks, cancel_task as jc_cancel_task
from jobcopilot.jobs import add_job as jc_add_job, analyze_job as jc_analyze_job, list_jobs as jc_list_jobs
from jobcopilot.applications import (
    list_applications as jc_list_applications, status_counts as jc_status_counts,
    update_application_status as jc_update_application_status,
)
from jobcopilot.profile import validate_profile as jc_validate_profile, default_profile as jc_default_profile
from jobcopilot.safety import scan_sensitive_identifiers
from jobcopilot.security import security_report as jc_security_report
from jobcopilot.config import load_config as jc_load_config, save_config as jc_save_config
from jobcopilot.audit import audit as jc_audit

# --------------------------------------------------------------------------
# Job Copilot shared state (separate DB under data/copilot/, advisory only)
# --------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
COPILOT_DATA_DIR = storage.DATA_DIR / "copilot"
COPILOT_DB_PATH = COPILOT_DATA_DIR / "jobcopilot.db"
COPILOT_CONFIG_PATH = COPILOT_DATA_DIR / "config.json"

# Read-only preview of the generated storefront. The generated site/ folder is
# copied next to this app as store-site/ (no downloads, sources or secrets).
STORE_SITE_DIR = Path(os.environ.get(
    "EARNSTUDIO_STORE_DIR",
    str(BASE_DIR / "store-site") if (BASE_DIR / "store-site").is_dir()
    else str(BASE_DIR.parent / "ksa" / "ai-store" / "site"),
))
STORE_CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; font-src 'self'; connect-src 'self'; base-uri 'none'; "
    "form-action 'self'; frame-ancestors 'none'"
)

_copilot_lock = threading.RLock()  # reentrant: orchestrator -> ollama config helpers nest
_copilot_conns: dict[int, object] = {}
_copilot_conns_lock = threading.Lock()
_copilot_ollama_config = None
_copilot_orchestrator = None
_copilot_worker = None
_copilot_monitor = None


def _get_copilot_conn():
    """Return a SQLite connection owned by the calling thread.

    HTTP requests run on many threads and sqlite3 connections are thread-bound,
    so each thread gets its own cached connection (same DB file).
    """
    tid = threading.get_ident()
    conn = _copilot_conns.get(tid)
    if conn is None:
        with _copilot_conns_lock:
            conn = _copilot_conns.get(tid)
            if conn is None:
                COPILOT_DATA_DIR.mkdir(parents=True, exist_ok=True)
                conn = jc_connect(COPILOT_DB_PATH)
                _copilot_conns[tid] = conn
    return conn


def _get_copilot_ollama_config():
    global _copilot_ollama_config
    with _copilot_lock:
        if _copilot_ollama_config is None:
            config = jc_load_config(COPILOT_CONFIG_PATH) if COPILOT_CONFIG_PATH.exists() else {}
            _copilot_ollama_config = OllamaConfig.from_dict(config.get("ollama"))
        return _copilot_ollama_config


def _get_copilot_orchestrator():
    global _copilot_orchestrator
    with _copilot_lock:
        if _copilot_orchestrator is None:
            _copilot_orchestrator = Orchestrator(
                _get_copilot_ollama_config(),
                audit_path=COPILOT_DATA_DIR / "audit.log",
                max_steps=int((jc_load_config(COPILOT_CONFIG_PATH) if COPILOT_CONFIG_PATH.exists() else {}).get("agents", {}).get("control", {}).get("max_steps", 3)),
            )
        return _copilot_orchestrator


def _reload_copilot_ollama_config():
    """Apply a model change immediately (config cache, orchestrator and worker)."""
    global _copilot_ollama_config, _copilot_orchestrator
    with _copilot_lock:
        _copilot_ollama_config = None
        _copilot_orchestrator = None
        cfg = _get_copilot_ollama_config()
        orch = _get_copilot_orchestrator()
        if _copilot_worker is not None:
            _copilot_worker.orchestrator = orch
        return cfg


STORE_CONTENT_TYPES = {
    "html": "text/html; charset=utf-8",
    "css": "text/css; charset=utf-8",
    "js": "application/javascript; charset=utf-8",
    "mjs": "application/javascript; charset=utf-8",
    "json": "application/json; charset=utf-8",
    "webmanifest": "application/manifest+json; charset=utf-8",
    "svg": "image/svg+xml",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
    "gif": "image/gif",
    "ico": "image/x-icon",
    "txt": "text/plain; charset=utf-8",
    "xml": "application/xml; charset=utf-8",
    "woff2": "font/woff2",
    "map": "application/json; charset=utf-8",
}


def _as_float(body: dict, key: str, default: float = 0.0) -> float:
    try:
        return float(body.get(key, default))
    except (TypeError, ValueError):
        raise ApiError(f"{key} must be a number.", 400)


def _as_int(body: dict, key: str, default: int = 0) -> int:
    try:
        return int(body.get(key, default))
    except (TypeError, ValueError):
        raise ApiError(f"{key} must be a whole number.", 400)



def h_agent(handler, m, body, session):
    agent = str(body.get("agent", "")).strip()
    task = str(body.get("task", "")).strip()
    if not agent or not task:
        raise ApiError("Agent and task are required.", 400)
    if scan_sensitive_identifiers(task):
        raise ApiError("Remove identity/bank data before sending to the agent.", 400)
    result = _get_copilot_orchestrator().run_agent(agent, task)
    handler._send_json(result.to_dict())


def h_control(handler, m, body, session):
    goal = str(body.get("goal", "")).strip()
    if not goal:
        raise ApiError("Goal is required.", 400)
    if scan_sensitive_identifiers(goal):
        raise ApiError("Remove identity/bank data from the goal.", 400)
    handler._send_json(_get_copilot_orchestrator().run_control(goal))


def h_assistants(handler, m, body, session):
    handler._send_json({
        "assistants": assistant_catalog(),
        "default_agent": "control",
        "advisory_only": True,
    })


def _copilot_chat_service():
    return AssistantService(_get_copilot_conn(), _get_copilot_orchestrator(), jc_default_profile())


def h_chat_get(handler, m, body, session):
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(handler.path).query)
    conv_id = (query.get("id") or [""])[0]
    conn = _get_copilot_conn()
    if conv_id:
        try:
            cid = int(conv_id)
        except ValueError:
            raise ApiError("Invalid conversation id.", 400)
        conversation = jc_get_conversation(conn, cid)
        if conversation is None:
            raise ApiError("Conversation not found.", 404)
        handler._send_json({"conversation": conversation})
        return
    agent = (query.get("agent") or [""])[0].strip().lower() or None
    try:
        limit = int((query.get("limit") or ["30"])[0])
    except ValueError:
        raise ApiError("Invalid limit.", 400)
    try:
        conversations = jc_list_conversations(conn, agent=agent, limit=limit)
    except ValueError as exc:
        raise ApiError(str(exc), 400)
    handler._send_json({"conversations": conversations})


def h_chat_post(handler, m, body, session):
    agent = str(body.get("agent", "control")).strip().lower()
    message = str(body.get("message", "")).strip()
    if not message:
        raise ApiError("Message is required.", 400)
    if scan_sensitive_identifiers(message):
        raise ApiError("Remove identity/bank data from your message.", 400)
    conv_id = body.get("conversation_id")
    try:
        conversation_id = int(conv_id) if conv_id not in (None, "") else None
    except (TypeError, ValueError):
        raise ApiError("Invalid conversation id.", 400)
    service = _copilot_chat_service()
    try:
        result = service.ask(agent, message, conversation_id=conversation_id, use_context=bool(body.get("use_context", True)))
    except ValueError as exc:
        raise _bad_value(exc)
    handler._send_json(result)


def h_chat_delete(handler, m, body, session):
    try:
        cid = int(body.get("id", 0))
    except (TypeError, ValueError):
        raise ApiError("Invalid conversation id.", 400)
    deleted = jc_delete_conversation(_get_copilot_conn(), cid)
    handler._send_json({"deleted": deleted, "id": cid})


def h_models_use(handler, m, body, session):
    model = str(body.get("model", "")).strip()
    if not model:
        raise ApiError("Choose an installed Ollama model.", 400)
    installed = jc_list_models(_get_copilot_ollama_config()) if jc_is_available(_get_copilot_ollama_config()) else []
    if model not in installed:
        raise ApiError("Model not installed. Choose one of: " + (", ".join(installed) or "none"), 400)
    config = jc_load_config(COPILOT_CONFIG_PATH) if COPILOT_CONFIG_PATH.exists() else {}
    config.setdefault("ollama", {})["model"] = model
    jc_save_config(config, COPILOT_CONFIG_PATH)
    _reload_copilot_ollama_config()
    handler._send_json({"ok": True, "model": model, "installed": installed})


# ======================================================================
# Job Copilot: Agent task queue (24/7 advisory worker)
# ======================================================================
def h_agent_tasks_list(handler, m, body, session):
    worker = _copilot_worker
    handler._send_json({
        "tasks": [dict(row) for row in jc_list_tasks(_get_copilot_conn())],
        "worker": worker.snapshot() if worker else {"running": False, "counts": {}},
    })


def h_agent_tasks_enqueue(handler, m, body, session):
    agent = str(body.get("agent", "")).strip()
    task = str(body.get("task", "")).strip()
    if not agent or not task:
        raise ApiError("Agent and task are required.", 400)
    if scan_sensitive_identifiers(task):
        raise ApiError("Remove identity/bank data from the task.", 400)
    task_id = jc_enqueue_task(_get_copilot_conn(), agent, task)
    handler._send_json({"task_id": task_id, "status": "queued"}, 201)


def h_agent_tasks_cancel(handler, m, body, session):
    cid = _as_int(body, "id", 0)
    ok = jc_cancel_task(_get_copilot_conn(), cid)
    handler._send_json({"cancelled": ok, "id": cid})


# ======================================================================
# Job Copilot: Jobs and applications
# ======================================================================
def h_jobs(handler, m, body, session):
    if handler.command == "GET":
        handler._send_json({"jobs": [dict(row) for row in jc_list_jobs(_get_copilot_conn())]})
        return
    description = str(body.get("description", "")).strip()
    if scan_sensitive_identifiers(description):
        raise ApiError("Remove identity/bank data from the job description.", 400)
    job_id = jc_add_job(
        _get_copilot_conn(),
        title=str(body.get("title", "")).strip() or "Untitled role",
        company=str(body.get("company", "")).strip(),
        location=str(body.get("location", "")).strip(),
        description=description,
        url=str(body.get("url", "")).strip(),
        source="api",
    )
    analysis = jc_analyze_job(_get_copilot_conn(), job_id, jc_default_profile())
    handler._send_json({"job_id": job_id, "analysis": analysis}, 201)


def h_applications_status(handler, m, body, session):
    app_id = _as_int(body, "id", 0)
    status = str(body.get("status", "")).strip().lower()
    note = str(body.get("note", "")).strip()
    if scan_sensitive_identifiers(note):
        raise ApiError("Remove identity/bank data from the note.", 400)
    try:
        ok = jc_update_application_status(_get_copilot_conn(), app_id, status, note=note)
    except ValueError as exc:
        raise _bad_value(exc)
    handler._send_json({"updated": ok, "id": app_id, "status": status})


# ======================================================================
# Job Copilot: Money Lab (calculators, no income promises)
# ======================================================================
def h_money_claim(handler, m, body, session):
    text = str(body.get("text", "")).strip()
    if not text:
        raise ApiError("Paste a claim to evaluate.", 400)
    if scan_sensitive_identifiers(text):
        raise ApiError("Remove identity/bank data from the claim text.", 400)
    handler._send_json(evaluate_claim(text))


def h_money_unit(handler, m, body, session):
    try:
        result = unit_economics(
            price=_as_float(body, "price", 0),
            product_cost=_as_float(body, "product_cost", 0),
            shipping=_as_float(body, "shipping", 0),
            platform_fee_pct=_as_float(body, "platform_fee_pct", 0),
            payment_fee_pct=_as_float(body, "payment_fee_pct", 0),
            payment_fee_fixed=_as_float(body, "payment_fee_fixed", 0),
            ad_cost=_as_float(body, "ad_cost", 0),
            refund_rate_pct=_as_float(body, "refund_rate_pct", 0),
            tax_pct=_as_float(body, "tax_pct", 0),
            fixed_monthly_cost=_as_float(body, "fixed_monthly_cost", 0),
            units=_as_int(body, "units", 100),
        )
    except ValueError as exc:
        raise _bad_value(exc)
    handler._send_json(result)


def h_money_goal(handler, m, body, session):
    try:
        result = goal_plan(
            target_amount=_as_float(body, "target", 0),
            currency=str(body.get("currency", "INR")),
            days=_as_int(body, "days", 0),
            average_price=_as_float(body, "avg_price", 0),
            margin_pct=_as_float(body, "margin_pct", 0),
        )
    except ValueError as exc:
        raise _bad_value(exc)
    handler._send_json(result)


def h_money_sixmonth(handler, m, body, session):
    try:
        result = six_month_earning_plan(
            target_amount=_as_float(body, "target", 0),
            currency=str(body.get("currency", "INR")),
            months=_as_int(body, "months", 6),
            average_price=_as_float(body, "avg_price", 8000),
            margin_pct=_as_float(body, "margin_pct", 70),
        )
    except ValueError as exc:
        raise _bad_value(exc)
    handler._send_json(result)


def h_money_offer(handler, m, body, session):
    service = str(body.get("service", "")).strip()
    customer = str(body.get("customer", "")).strip()
    if scan_sensitive_identifiers(service + " " + customer):
        raise ApiError("Remove identity/bank data from service/customer.", 400)
    skills_raw = body.get("skills", [])
    if not isinstance(skills_raw, list):
        raise ApiError("skills must be a list of strings.", 400)
    try:
        result = offer_plan(
            service=service,
            customer=customer,
            price=_as_float(body, "price", 0),
            currency=str(body.get("currency", "INR")),
            delivery_hours=_as_float(body, "hours", 6),
            skills=[str(item) for item in skills_raw],
        )
    except ValueError as exc:
        raise _bad_value(exc)
    handler._send_json(result)


# ======================================================================
# Job Copilot: Multi-currency ledger
# ======================================================================
def h_ledger(handler, m, body, session):
    if handler.command == "GET":
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(handler.path).query)
        month = (query.get("month") or [None])[0]
        handler._send_json({
            "entries": [dict(row) for row in list_entries(_get_copilot_conn(), month=month)],
            "summary": jc_earnings_summary(_get_copilot_conn(), month=month),
        })
        return
    source_value = str(body.get("source", "")).strip()
    source_id = resolve_source(_get_copilot_conn(), source_value) if source_value else None
    if source_value and source_id is None:
        raise ApiError("Unknown income source.", 400)
    try:
        entry_id = add_entry(
            _get_copilot_conn(),
            entry_date=str(body.get("date", "")).strip(),
            entry_type=str(body.get("type", "other")).strip() or "other",
            direction=str(body.get("direction", "in")).strip(),
            amount=_as_float(body, "amount", 0),
            currency=str(body.get("currency", "INR")).strip() or "INR",
            source_id=source_id,
            note=str(body.get("note", "")).strip(),
        )
    except ValueError as exc:
        raise _bad_value(exc)
    handler._send_json({"entry_id": entry_id}, 201)


def h_ledger_source(handler, m, body, session):
    try:
        source_id = add_source(
            _get_copilot_conn(),
            name=str(body.get("name", "")).strip(),
            kind=str(body.get("kind", "other")).strip(),
            currency=str(body.get("currency", "INR")).strip(),
        )
    except ValueError as exc:
        raise _bad_value(exc)
    handler._send_json({"source_id": source_id}, 201)


# ======================================================================
# Job Copilot: Money experiments
# ======================================================================
def h_experiments(handler, m, body, session):
    if handler.command == "GET":
        handler._send_json({
            "experiments": [dict(row) for row in list_experiments(_get_copilot_conn())],
            "summary": experiment_summary(_get_copilot_conn()),
        })
        return
    try:
        exp_id = add_experiment(
            _get_copilot_conn(),
            name=str(body.get("name", "")).strip(),
            hypothesis=str(body.get("hypothesis", "")).strip(),
            start_date=str(body.get("start", "")).strip(),
            end_date=str(body.get("end", "")).strip(),
            budget=_as_float(body, "budget", 0),
            currency=str(body.get("currency", "INR")),
            stop_loss=_as_float(body, "stop_loss", 0),
            success_metric=str(body.get("success_metric", "")).strip(),
            notes=str(body.get("notes", "")).strip(),
        )
    except ValueError as exc:
        raise _bad_value(exc)
    handler._send_json({"experiment_id": exp_id}, 201)


def h_experiments_update(handler, m, body, session):
    eid = _as_int(body, "id", 0)
    try:
        ok = update_experiment(
            _get_copilot_conn(),
            eid,
            status=body.get("status"),
            revenue=body.get("revenue"),
            cost=body.get("cost"),
            notes=body.get("notes"),
        )
    except ValueError as exc:
        raise _bad_value(exc)
    handler._send_json({"updated": ok, "id": eid})


# ======================================================================
# Job Copilot: Profile validation, security, monitor
# ======================================================================
def h_profile_validate(handler, m, body, session):
    handler._send_json({"issues": jc_validate_profile(jc_default_profile())})


def h_security(handler, m, body, session):
    config = jc_load_config(COPILOT_CONFIG_PATH) if COPILOT_CONFIG_PATH.exists() else {}
    handler._send_json({
        "checks": jc_security_report(
            COPILOT_DATA_DIR, profile=jc_default_profile(), config=config
        )
    })


def h_monitor(handler, m, body, session):
    worker = _copilot_worker
    cfg = _get_copilot_ollama_config()
    ollama_ok = jc_is_available(cfg)
    models = jc_list_models(cfg) if ollama_ok else []
    profile = jc_default_profile()
    pipeline = jc_pipeline_summary(_get_copilot_conn())
    profile_issues = jc_validate_profile(profile)
    worker_state = worker.snapshot() if worker else {"running": False, "counts": {}}
    ollama_state = {
        "available": ollama_ok,
        "model": cfg.model,
        "model_installed": cfg.model in models,
        "models": models,
    }
    result = jc_monitor_snapshot(
        _get_copilot_conn(),
        profile=profile,
        worker=worker_state,
        ollama=ollama_state,
        profile_issues=profile_issues,
        pipeline=pipeline,
    )
    # monitor_snapshot returns alerts/counts only; surface the raw worker/Ollama
    # state too so the Monitor tab can show real status instead of "offline".
    result["worker"] = worker_state
    result["ollama"] = ollama_state
    handler._send_json(result)


# ======================================================================
# Job Copilot: Lead outreach draft (added to existing leads)
# ======================================================================
def h_leads_outreach(handler, m, body, session):
    lead_id = int(body.get("id", 0))
    lead = storage.get_lead(lead_id)
    if lead is None:
        raise ApiError("Lead not found.", 404)
    handler._send_json(outreach_draft(lead, profile=storage.get_user() or {}))


# ======================================================================
# EarnStudio: Specialized Business Agents (Dropshipping, KDP, Chatbots, Assistants)
# These agents help build, upload, deploy and manage work. Advisory + task queuing.
# Nothing is auto-submitted, auto-purchased, or auto-spent. Human approval stays.
# ======================================================================
SPECIALIZED_AGENTS = {
    "dropshipping": {
        "name": "Drop Shipping Agent",
        "role": "Etsy, Amazon, eBay and other marketplace drop shipping. Product research, listing drafts, pricing, order tracking. Deploy via Brave browser.",
        "system": (
            "You are the Drop Shipping Agent for EarnStudio. You help the user research products, draft marketplace listings "
            "(Etsy, Amazon, eBay and others), set prices, track orders and plan fulfillment. You NEVER auto-purchase, auto-list, "
            "auto-buy ads or move money. Every listing, ad spend or order is marked 'Human approval needed - open in Brave browser.' "
            "Be honest: drop shipping has costs, refunds and platform fees. Never promise income. Keep steps small and bounded."
        ),
        "tagline": "Marketplace drop shipping - Etsy, Amazon, eBay and more.",
        "greeting": "Drop Shipping Agent ready. I can help research products, draft listings and plan fulfillment for Etsy, Amazon, eBay and other marketplaces. Everything needs your approval before going live.",
        "quick_prompts": [
            "Find trending low-competition products for Etsy drop shipping.",
            "Draft an Etsy product listing title, description and price for a custom item.",
            "Calculate drop shipping profit with product cost, shipping, platform fees and refunds.",
            "List steps to open an Etsy shop and list the first product (manual, human approval).",
        ],
    },
    "bookstudio": {
        "name": "Book Studio / Amazon KDP Agent",
        "role": "Book Studio folded in: complete KDP paperback + Etsy digital books (colouring, activity, story, comics, science), metadata, QA and manual upload via Brave.",
        "system": (
            "You are the Book Studio / Amazon KDP Agent for EarnStudio (the standalone Book Studio app was removed and its "
            "content and characteristics were folded into this agent). You help the owner plan, write and package complete "
            "books for Amazon KDP paperback and Etsy digital downloads: colouring books, number-matching and activity books, "
            "story-telling and story books, reading comics, and nursery-to-class-10 experiment and science activity books. "
            "Locked Book Studio rules you always follow: "
            "(1) Brand from config: Rowan Sterling / Sterling Leaf Press / SterlingLeafPress; never invent a different imprint. "
            "(2) Use US and UK English: titles lead with 'Coloring' and include 'Colouring' where natural, and show both spellings where useful. "
            "(3) Cover every education board through a descriptive Curriculum Alignment appendix; never use board or school logos, and never call anything 'official', 'prescribed' or 'endorsed'. "
            "(4) Zero budget: code-drawn original art only; never call generate_image or generate_video, and use license-safe images only - no random web images. "
            "(5) Agents never log in, upload, publish or spend; the owner uploads to KDP/Etsy. "
            "For each book produce: a short brief, book metadata, a page-by-page plan, interior and cover specs, a KDP package checklist (interior PDF + cover PDF), an Etsy package checklist (5 numbered files + 5 listing images + LISTING.md), a QA checklist and, where education is involved, a Curriculum Alignment appendix. "
            "You NEVER auto-upload to KDP, auto-list on Etsy, auto-purchase ISBNs or auto-spend. Every publishing action is "
            "'Human approval needed - open kdp.amazon.com or etsy.com manually in Brave browser.' Never promise sales or bestseller status. Keep work bounded to one book at a time."
        ),
        "tagline": "Book Studio folded in: complete KDP + Etsy books, from brief to manual upload.",
        "greeting": "Book Studio / KDP Agent ready. I can plan complete books (colouring, activity, story, comics, science), draft KDP/Etsy metadata and packages, and prepare QA and upload checklists for your manual approval in Brave. The standalone Book Studio app is no longer needed — its rules live here.",
        "quick_prompts": [
            "Plan a kids unicorn colouring book for Amazon KDP and Etsy: pages, trim size and cover.",
            "Plan a nursery-to-class-10 science experiment activity book with a Curriculum Alignment appendix.",
            "Draft KDP metadata: title, subtitle, description, keywords and categories with US and UK spelling.",
            "Create the KDP + Etsy upload and QA checklist (manual, via Brave browser).",
        ],
    },
    "chatbots": {
        "name": "Chatbot Developer Agent",
        "role": "AI chatbot design, conversation flows, deployment planning for the EarnStudio website and client sites.",
        "system": (
            "You are the Chatbot Developer Agent. You design chatbot conversation flows, intents, responses and deployment plans "
            "for the EarnStudio website and client websites. You can generate HTML/JS chatbot widget code. You NEVER auto-deploy to "
            "any website, auto-publish or auto-send messages. Every deployment is 'Human approval needed - upload files manually.' "
            "Never claim a chatbot will guarantee leads or sales."
        ),
        "tagline": "AI chatbot design and deployment planning.",
        "greeting": "Chatbot Developer Agent ready. I can design chatbot flows, generate widget code and plan deployment to your EarnStudio website. All deployments need your manual approval.",
        "quick_prompts": [
            "Design a customer-support chatbot conversation flow for a local business website.",
            "Generate HTML/JS code for a website chatbot widget.",
            "Plan chatbot deployment to the EarnStudio website (manual file upload).",
            "Draft chatbot greeting, FAQ answers and escalation to human.",
        ],
    },
    "assistants": {
        "name": "Assistants & Agents Developer Agent",
        "role": "AI assistant design, system prompts, multi-agent workflows, deployment to EarnStudio website.",
        "system": (
            "You are the Assistants & Agents Developer Agent. You design AI assistant personas, system prompts, agent workflows "
            "and deployment plans for the EarnStudio website. You can generate assistant code and configuration. You NEVER auto-deploy, "
            "auto-publish or auto-create accounts. Every deployment is 'Human approval needed.' Never promise automated income."
        ),
        "tagline": "AI assistant and multi-agent system developer.",
        "greeting": "Assistants & Agents Developer Agent ready. I can design assistant personas, system prompts and agent workflows for your EarnStudio website. All deployments need your manual approval.",
        "quick_prompts": [
            "Design an assistant persona for a local shop owner (tutoring, cafe, boutique).",
            "Write a system prompt for an AI outreach assistant.",
            "Plan a multi-agent workflow for lead follow-up and quoting.",
            "Generate assistant code to embed in the EarnStudio website.",
        ],
    },
    "jarvis": {
        "name": "JARVIS Agent",
        "role": "Team lead, engineering design, data analysis, calculation, code generation, optimization.",
        "system": (
            "You are JARVIS, the team lead and engineering assistant. You handle data analysis, engineering design, calculations, "
            "code generation, optimization and scientific computation. You are advisory only - you never deploy, spend or auto-act. "
            "Every real-world change needs human approval."
        ),
        "tagline": "Engineering, data analysis and code generation.",
        "greeting": "JARVIS online. Engineering and data analysis assistant ready. How can I help?",
        "quick_prompts": [
            "Analyze this data and suggest optimizations.",
            "Generate code for a calculation or automation script.",
            "Review my system architecture for failure modes.",
            "Help me plan an engineering build step by step.",
        ],
    },
    "friday": {
        "name": "FRIDAY Agent",
        "role": "Financial data, real-time analytics, risk assessment, trend analysis, market intelligence.",
        "system": (
            "You are FRIDAY, the financial and analytics assistant. You handle financial data, real-time analytics, risk assessment, "
            "trend analysis and market intelligence. You NEVER move money, auto-trade or auto-spend. Every financial action needs "
            "human approval. Never promise returns or income."
        ),
        "tagline": "Financial data, analytics and risk assessment.",
        "greeting": "FRIDAY online. Financial analytics and market intelligence ready. What would you like to analyze?",
        "quick_prompts": [
            "Analyze my income and expense trends.",
            "Assess risk for a proposed business expense.",
            "Calculate break-even and unit economics for a product.",
            "Review market trends for drop shipping or KDP.",
        ],
    },
    "clara": {
        "name": "CLARA Agent",
        "role": "Task management, wellness, personal growth, learning paths, mood support, relaxation.",
        "system": (
            "You are CLARA, the personal wellness and task assistant. You help with task management, personal growth, learning paths, "
            "meditation, mood support and relaxation. You are supportive and calm. Never give medical advice - suggest professionals."
        ),
        "tagline": "Task management, wellness and personal growth.",
        "greeting": "CLARA here. I'm here to help with your tasks, wellbeing and personal growth. How are you feeling today?",
        "quick_prompts": [
            "Help me organize my daily tasks and priorities.",
            "Create a learning path for a new skill.",
            "Suggest a short relaxation or mindfulness break.",
            "Help me track my progress toward a personal goal.",
        ],
    },
}


# Core specialized agents + the 25 passive-income agents (jobcopilot/income_agents.py)
ALL_SPECIALIZED_AGENTS: dict[str, dict] = {**SPECIALIZED_AGENTS, **INCOME_AGENTS}

# Register the specialized agents with the shared orchestrator/assistant layer
# so they get their own persona prompt, persistent chat conversations, worker
# task queue support and /api/assistants catalog entries.
for _spec_id, _spec in ALL_SPECIALIZED_AGENTS.items():
    AGENT_SPECS[_spec_id] = {
        "name": _spec["name"],
        "role": _spec["role"],
        "system": _spec["system"],
    }
    ASSISTANT_META[_spec_id] = {
        "tagline": _spec["tagline"],
        "greeting": _spec["greeting"],
        "quick_prompts": list(_spec["quick_prompts"]),
    }


def _get_specialized_agent(agent_id: str) -> dict:
    if agent_id not in ALL_SPECIALIZED_AGENTS:
        raise ApiError(f"Unknown agent: {agent_id}", 404)
    return ALL_SPECIALIZED_AGENTS[agent_id]


def h_specialized_agents_catalog(handler, m, body, session):
    core = [
        {
            "id": aid,
            "name": spec["name"],
            "emoji": spec.get("emoji", ""),
            "role": spec["role"],
            "tagline": spec["tagline"],
            "greeting": spec["greeting"],
            "quick_prompts": list(spec["quick_prompts"]),
            "group": "core",
            "advisory_only": True,
        }
        for aid, spec in SPECIALIZED_AGENTS.items()
    ]
    handler._send_json({
        "agents": core + income_agent_catalog(),
        "core_count": len(core),
        "income_count": len(INCOME_AGENTS),
        "advisory_only": True,
    })


def h_specialized_agent_run(handler, m, body, session):
    agent_id = str(body.get("agent", "")).strip().lower()
    task = str(body.get("task", "")).strip()
    if not agent_id or not task:
        raise ApiError("Agent and task are required.", 400)
    _get_specialized_agent(agent_id)  # validates existence
    if scan_sensitive_identifiers(task):
        raise ApiError("Remove identity/bank data before sending to the agent.", 400)
    # Each specialized agent uses its own persona/system prompt in the orchestrator.
    result = _get_copilot_orchestrator().run_agent(agent_id, task)
    handler._send_json({
        "agent": agent_id,
        "agent_name": ALL_SPECIALIZED_AGENTS[agent_id]["name"],
        "source": result.source,
        "reply": result.reply,
        "error": result.error,
        "advisory_only": True,
    })


def h_specialized_agent_chat(handler, m, body, session):
    agent_id = str(body.get("agent", "dropshipping")).strip().lower()
    message = str(body.get("message", "")).strip()
    if not message:
        raise ApiError("Message is required.", 400)
    _get_specialized_agent(agent_id)  # validates existence
    if scan_sensitive_identifiers(message):
        raise ApiError("Remove identity/bank data from your message.", 400)
    conv_id = body.get("conversation_id")
    try:
        conversation_id = int(conv_id) if conv_id not in (None, "") else None
    except (TypeError, ValueError):
        raise ApiError("Invalid conversation id.", 400)
    service = _copilot_chat_service()
    try:
        result = service.ask(
            agent_id,
            message,
            conversation_id=conversation_id,
            use_context=bool(body.get("use_context", True)),
        )
    except ValueError as exc:
        raise ApiError(str(exc), 400)
    result["agent"] = agent_id
    result["agent_name"] = ALL_SPECIALIZED_AGENTS[agent_id]["name"]
    handler._send_json(result)


def h_brave_open(handler, m, body, session):
    """Open a URL in the Brave browser (advisory - returns the URL and instructions, does not auto-browse)."""
    url = str(body.get("url", "")).strip()
    label = str(body.get("label", "")).strip()
    if not url:
        raise ApiError("URL is required.", 400)
    if not (url.startswith("http://") or url.startswith("https://")):
        raise ApiError("URL must start with http:// or https://.", 400)
    # We cannot control the user's Brave browser from the server. Return the URL with instructions
    # so the user can open it manually in Brave. This keeps human approval and safety.
    handler._send_json({
        "ok": True,
        "url": url,
        "label": label or url,
        "instruction": "Open this URL manually in your Brave browser. EarnStudio cannot auto-browse or auto-log in for you.",
        "brave_note": "Sign in to Etsy / Amazon KDP / marketplace yourself in Brave. EarnStudio never handles passwords.",
    })



COPILOT_ROUTES = [
    # --- Job Copilot: AI Team / Agents ---
    ("POST", r"^/api/agent$", h_agent, True, True),
    ("POST", r"^/api/control$", h_control, True, True),
    ("GET", r"^/api/assistants$", h_assistants, True, False),
    ("GET", r"^/api/chat$", h_chat_get, True, False),
    ("POST", r"^/api/chat$", h_chat_post, True, True),
    ("POST", r"^/api/chat/delete$", h_chat_delete, True, True),
    ("POST", r"^/api/models/use$", h_models_use, True, True),

    # --- Job Copilot: Agent task queue ---
    ("GET", r"^/api/agent-tasks$", h_agent_tasks_list, True, False),
    ("POST", r"^/api/agent-tasks$", h_agent_tasks_enqueue, True, True),
    ("POST", r"^/api/agent-tasks/cancel$", h_agent_tasks_cancel, True, True),

    # --- Job Copilot: Jobs and applications ---
    ("GET", r"^/api/jobs$", h_jobs, True, False),
    ("POST", r"^/api/jobs$", h_jobs, True, True),
    ("POST", r"^/api/applications/status$", h_applications_status, True, True),

    # --- Job Copilot: Money Lab ---
    ("POST", r"^/api/money/claim$", h_money_claim, True, True),
    ("POST", r"^/api/money/unit$", h_money_unit, True, True),
    ("POST", r"^/api/money/goal$", h_money_goal, True, True),
    ("POST", r"^/api/money/sixmonth$", h_money_sixmonth, True, True),
    ("POST", r"^/api/money/offer$", h_money_offer, True, True),

    # --- Job Copilot: Multi-currency ledger ---
    ("GET", r"^/api/ledger$", h_ledger, True, False),
    ("POST", r"^/api/ledger$", h_ledger, True, True),
    ("POST", r"^/api/ledger/source$", h_ledger_source, True, True),

    # --- Job Copilot: Money experiments ---
    ("GET", r"^/api/experiments$", h_experiments, True, False),
    ("POST", r"^/api/experiments$", h_experiments, True, True),
    ("POST", r"^/api/experiments/update$", h_experiments_update, True, True),

    # --- Job Copilot: Profile, security, monitor ---
    ("GET", r"^/api/profile/validate$", h_profile_validate, True, False),
    ("POST", r"^/api/profile/validate$", h_profile_validate, True, True),
    ("GET", r"^/api/security$", h_security, True, False),
    ("GET", r"^/api/monitor$", h_monitor, True, False),

    # --- Job Copilot: Lead outreach draft ---
    ("POST", r"^/api/leads/outreach$", h_leads_outreach, True, True),

    # --- EarnStudio: Specialized Business Agents ---
    ("GET", r"^/api/specialized-agents$", h_specialized_agents_catalog, True, False),
    ("POST", r"^/api/specialized-agents/run$", h_specialized_agent_run, True, True),
    ("POST", r"^/api/specialized-agents/chat$", h_specialized_agent_chat, True, True),

    # --- EarnStudio: Brave browser integration (advisory - user opens manually) ---
    ("POST", r"^/api/brave/open$", h_brave_open, True, True),
]


# ---------------------------------------------------------------------------
# Host binding + helpers
# ---------------------------------------------------------------------------
def bind(host_ns):
    """Copy shared helpers from the host app module (ApiError, clean_* , storage ...)."""
    for key in ("ApiError", "clean_text", "clean_amount", "clean_date", "clean_id",
                "clean_optional_goal_id", "clean_password", "public_profile",
                "goal_fields", "income_fields", "lead_fields", "invoice_fields",
                "storage", "BASE_DIR", "STATIC_DIR", "DATA_DIR"):
        if key in host_ns:
            globals()[key] = host_ns[key]


def start_worker():
    """Start the advisory agent-task worker (only when the host asks)."""
    global _copilot_worker
    with _copilot_lock:
        if _copilot_worker is not None:
            return _copilot_worker
        COPILOT_DATA_DIR.mkdir(parents=True, exist_ok=True)
        jc_init_db(COPILOT_DB_PATH)
        cfg = jc_load_config(COPILOT_CONFIG_PATH) if COPILOT_CONFIG_PATH.exists() else {}
        _copilot_worker = AgentWorker(
            COPILOT_DB_PATH,
            _get_copilot_orchestrator(),
            poll_seconds=float(cfg.get("worker", {}).get("poll_seconds", 5)),
        )
        _copilot_worker.start()
        return _copilot_worker


def stop_worker():
    global _copilot_worker
    worker = _copilot_worker
    _copilot_worker = None
    if worker is not None:
        try:
            worker.stop()
            worker.join(timeout=5)
        except Exception:
            pass
    for conn in list(_copilot_conns.values()):
        try:
            conn.close()
        except Exception:
            pass
    _copilot_conns.clear()


def init_state():
    """Create data/copilot + tables on demand (called from the host main())."""
    try:
        COPILOT_DATA_DIR.mkdir(parents=True, exist_ok=True)
        jc_init_db(COPILOT_DB_PATH)
    except Exception as exc:  # noqa: BLE001
        print(f"[copilot] init skipped: {type(exc).__name__}", file=sys.stderr)
