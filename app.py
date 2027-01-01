#!/usr/bin/env python3
"""EarnStudio - local-only earnings & freelance toolkit server.

Run:  python app.py              -> http://127.0.0.1:8765 (opens browser)
      python app.py --port 9000 --no-browser
      python app.py --lan        -> also reachable from trusted devices on your Wi-Fi
      python app.py --host IP    -> bind to one private interface only (e.g. Tailscale IP)

Security model:
  * binds to 127.0.0.1 by default (nothing exposed to the internet)
  * one local account, password hashed with PBKDF2-HMAC-SHA256 (390k iterations)
  * HttpOnly + SameSite=Strict session cookie, server-side session store
  * CSRF token required on every state-changing API call
  * login rate limiting
  * parameterised SQL, strict input validation, request size limit
  * strict Content-Security-Policy, zero third-party requests
"""
from __future__ import annotations

import argparse
import base64
import binascii
import csv
import datetime as dt
import hmac
import html
import json
import math
import os
import re
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from http import cookies as http_cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import storage
import omega_ops  # noqa: F811 - functions accessed as omega_ops.function_name
import agent_workers  # noqa: F811 - EarnStudio Agent Team background workers
import copilot_api  # Job Copilot / Money Lab / Store-preview API merged from the pendrive merged build
import hub_api  # Monitor & control hub for the OMEGA Android app (/api/hub, /api/hub/command)

VERSION = "1.0.0"
DEFAULT_PORT = 8765
MAX_BODY_BYTES = 256 * 1024
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
# Local data folder (same folder storage.py uses; holds earnstudio.db and, when uploaded, payment_qr.<ext>).
DATA_DIR = storage.DATA_DIR
# The owner's own static Portfolio site. Only pay.html, pay-qr.<ext> and one marked footer link
# in index.html are ever written here, and only when the owner clicks the button in Settings.
# Tests point this at a temporary copy of Portfolio via EARNSTUDIO_PORTFOLIO_DIR.
PORTFOLIO_DIR = Path(os.environ.get("EARNSTUDIO_PORTFOLIO_DIR", str(BASE_DIR.parent / "Portfolio")))

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "font-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; "
    "frame-ancestors 'none'"
)

STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/content.js": ("content.js", "application/javascript; charset=utf-8"),
    "/prompts.js": ("prompts.js", "application/javascript; charset=utf-8"),
    "/app-core.js": ("app-core.js", "application/javascript; charset=utf-8"),
    "/app-money.js": ("app-money.js", "application/javascript; charset=utf-8"),
    "/app-more.js": ("app-more.js", "application/javascript; charset=utf-8"),
    "/agents": ("agents.html", "text/html; charset=utf-8"),
    "/agents.html": ("agents.html", "text/html; charset=utf-8"),
    "/agents.css": ("agents.css", "text/css; charset=utf-8"),
    "/agents.js": ("agents.js", "application/javascript; charset=utf-8"),
    "/chatbot-demo": ("chatbot-demo.html", "text/html; charset=utf-8"),
    "/chatbot-demo.html": ("chatbot-demo.html", "text/html; charset=utf-8"),
    "/chatbots": ("chatbots.html", "text/html; charset=utf-8"),
    "/chatbots.html": ("chatbots.html", "text/html; charset=utf-8"),
    "/chatbots.css": ("chatbots.css", "text/css; charset=utf-8"),
    "/chatbots.js": ("chatbots.js", "application/javascript; charset=utf-8"),
    "/chatbot": ("chatbot.html", "text/html; charset=utf-8"),
    "/chatbot.html": ("chatbot.html", "text/html; charset=utf-8"),
    "/chatbot.css": ("chatbot.css", "text/css; charset=utf-8"),
    "/chatbot.js": ("chatbot.js", "application/javascript; charset=utf-8"),
    "/books": ("books.html", "text/html; charset=utf-8"),
    "/books.html": ("books.html", "text/html; charset=utf-8"),
    "/books.css": ("books.css", "text/css; charset=utf-8"),
    "/books.js": ("books.js", "application/javascript; charset=utf-8"),
    "/workers": ("workers.html", "text/html; charset=utf-8"),
    "/workers.html": ("workers.html", "text/html; charset=utf-8"),
    "/workers.css": ("workers.css", "text/css; charset=utf-8"),
    "/workers.js": ("workers.js", "application/javascript; charset=utf-8"),
    "/omega": ("omega.html", "text/html; charset=utf-8"),
    "/omega.html": ("omega.html", "text/html; charset=utf-8"),
    "/omega.css": ("omega.css", "text/css; charset=utf-8"),
    "/omega.js": ("omega.js", "application/javascript; charset=utf-8"),
}

# Agent Hub data written by ..\Anand\agents\hub.py (read-only from EarnStudio).
ANAND_WEB_DATA = BASE_DIR.parent / "Anand" / "agents" / "web_data.json"
# Chatbot configs written by "python hub.py chatbot ..." into output\chatbots\<slug>\config.json
# (read-only from EarnStudio; nothing else inside that folder is ever served).
CHATBOTS_DIR = BASE_DIR.parent / "Anand" / "agents" / "output" / "chatbots"

# Book Studio (merged into EarnStudio\bookstudio; only read, never written, by this server).
BOOKSTUDIO_DIR = BASE_DIR / "bookstudio"
BOOKSTUDIO_CATALOGUE = BOOKSTUDIO_DIR / "CATALOGUE.csv"
BOOKSTUDIO_BOOKS_DIR = BOOKSTUDIO_DIR / "books"
BOOKSTUDIO_DOCS_DIR = BOOKSTUDIO_DIR / "docs"
# Fixed URL key -> one whitelisted preview image per built book. Nothing else inside
# bookstudio\ is ever served over HTTP (no arbitrary paths, no PDFs, no scripts).
BOOKSTUDIO_PREVIEWS = {
    "front-cover": "rendered/00-front-cover.png",
    "contact-sheet": "preview/contact-sheet.png",
    "etsy-hero": "dist/Etsy/Etsy-Listing-Images/01-hero.png",
}
BOOK_STATUSES = ("ready_to_upload", "in_review", "idea")


class ApiError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# --------------------------------------------------------------------------
# Input validation helpers
# --------------------------------------------------------------------------
def clean_text(value, max_len: int, required: bool = False, field: str = "Field") -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ApiError(f"{field} must be text.")
    value = value.strip()
    if required and not value:
        raise ApiError(f"{field} is required.")
    if len(value) > max_len:
        raise ApiError(f"{field} is too long (maximum {max_len} characters).")
    return value


def clean_amount(value, field: str, minimum: float = 0.0, maximum: float = 1_000_000_000.0,
                 exclusive_min: bool = False) -> float:
    if value is None or value == "" or isinstance(value, bool):
        raise ApiError(f"{field} is required.")
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise ApiError(f"{field} must be a number.")
    if not math.isfinite(num):
        raise ApiError(f"{field} must be a number.")
    if exclusive_min and num <= minimum:
        raise ApiError(f"{field} must be greater than {minimum:g}.")
    if not exclusive_min and num < minimum:
        raise ApiError(f"{field} cannot be negative.")
    if num > maximum:
        raise ApiError(f"{field} is too large.")
    return round(num, 2)


def clean_date(value, field: str, required: bool = False):
    if value is None or value == "":
        if required:
            raise ApiError(f"{field} is required.")
        return None
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value.strip()):
        raise ApiError(f"{field} must be a valid date (YYYY-MM-DD).")
    value = value.strip()
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        raise ApiError(f"{field} must be a valid date (YYYY-MM-DD).")
    return value


def clean_id(value, field: str = "ID") -> int:
    if isinstance(value, bool) or value is None or value == "":
        raise ApiError(f"Invalid {field}.")
    try:
        num = int(value)
    except (TypeError, ValueError):
        raise ApiError(f"Invalid {field}.")
    if num <= 0 or num > 2_000_000_000:
        raise ApiError(f"Invalid {field}.")
    return num


def clean_optional_goal_id(value):
    if value is None or value == "":
        return None
    gid = clean_id(value, "goal")
    if not storage.goal_exists(gid):
        raise ApiError("Selected goal no longer exists.")
    return gid


def clean_password(value) -> str:
    if not isinstance(value, str):
        raise ApiError("Password is required.")
    if len(value) < 8:
        raise ApiError("Password must be at least 8 characters.")
    if len(value) > 128:
        raise ApiError("Password is too long (maximum 128 characters).")
    return value


# --------------------------------------------------------------------------
# Payment QR & Portfolio pay-page helpers (local only, fixed file names)
# --------------------------------------------------------------------------
QR_EXTS = ("png", "jpg", "webp")
QR_MIME = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}
QR_MIME_TO_EXT = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}
QR_MAX_BYTES = 128 * 1024
QR_PREFIX = "payment_qr"

PAY_PAGE_MARKER = "<!-- generated-by-earnstudio-pay-page -->"
PAY_LINK_START = "<!-- earnstudio-pay-link-start -->"
PAY_LINK_END = "<!-- earnstudio-pay-link-end -->"
PAY_LINK_BLOCK = PAY_LINK_START + '<a href="pay.html">Pay via UPI</a>' + PAY_LINK_END
PAY_INDEX_ANCHOR = '<a href="workspace.html"'


def _qr_sniff_ext(data: bytes):
    """Return the image extension implied by magic bytes, or None."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def _qr_status():
    """Return {"ext", "path", "version"} for the newest stored QR file, or None.

    Only the fixed whitelist of file names under DATA_DIR is ever examined, so this
    is safe when DATA_DIR (or the QR file) does not exist yet.
    """
    best = None
    for ext in QR_EXTS:
        path = DATA_DIR / f"{QR_PREFIX}.{ext}"
        try:
            if path.is_symlink() or not path.is_file():
                continue
            mtime = path.stat().st_mtime_ns
        except OSError:
            continue
        if best is None or mtime > best["version"]:
            best = {"ext": ext, "path": path, "version": mtime}
    return best


def _qr_stored_paths() -> list:
    """Return [(ext, path)] for every allowed QR file currently present."""
    found = []
    for ext in QR_EXTS:
        path = DATA_DIR / f"{QR_PREFIX}.{ext}"
        try:
            if path.is_file() or path.is_symlink():
                found.append((ext, path))
        except OSError:
            continue
    return found


def _decode_qr_data_url(value):
    """Validate a base64 image data URL for the QR slot. Returns (ext, bytes).

    Error messages are fixed strings and never echo the submitted value.
    """
    if not isinstance(value, str) or not value:
        raise ApiError("Choose a PNG, JPEG or WebP QR image first.", 400)
    if len(value) > 400_000:
        raise ApiError("QR image is too large (maximum 128 KB).", 400)
    if not value.startswith("data:") or "," not in value:
        raise ApiError("QR image must be sent as a base64 image data URL.", 400)
    header, payload = value.split(",", 1)
    if not header.endswith(";base64"):
        raise ApiError("QR image must be base64 encoded.", 400)
    declared_ext = QR_MIME_TO_EXT.get(header[5:-7].strip().lower())
    if declared_ext is None:
        raise ApiError("QR image must be a PNG, JPEG or WebP image. SVG, GIF and other files are not accepted.", 400)
    if not payload or len(payload) % 4 != 0 or not re.fullmatch(r"[A-Za-z0-9+/]+={0,2}", payload):
        raise ApiError("QR image data is not valid base64.", 400)
    try:
        data = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError):
        raise ApiError("QR image data is not valid base64.", 400)
    if not data:
        raise ApiError("QR image is empty.", 400)
    if len(data) > QR_MAX_BYTES:
        raise ApiError("QR image is too large (maximum 128 KB).", 400)
    actual_ext = _qr_sniff_ext(data)
    if actual_ext is None:
        raise ApiError("This file is not a valid PNG, JPEG or WebP image. SVG, GIF, HTML and other files are not accepted.", 400)
    if actual_ext != declared_ext:
        raise ApiError("Image type does not match the file contents. Upload a real PNG, JPEG or WebP QR image.", 400)
    return actual_ext, data


def _atomic_write_bytes(path: Path, data: bytes, mtime_ns=None) -> None:
    """Write bytes atomically: temp file in the same folder, then os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        if mtime_ns is not None:
            os.utime(tmp_path, ns=(mtime_ns, mtime_ns))
        os.replace(tmp_path, path)
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _atomic_write_text(path: Path, text: str) -> None:
    _atomic_write_bytes(path, text.encode("utf-8"))


PAY_PAGE_TEMPLATE = """<!DOCTYPE html>
<!-- generated-by-earnstudio-pay-page -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pay via UPI - %%TITLE%%</title>
<style>
  * { box-sizing: border-box; }
  html { -webkit-text-size-adjust: 100%; }
  body { margin: 0; font-family: system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif; background: #f0fdfa; color: #0f172a; line-height: 1.55; }
  .wrap { max-width: 540px; margin: 0 auto; padding: 26px 16px 44px; }
  .card { background: #ffffff; border: 1px solid #ccfbf1; border-radius: 18px; padding: 22px 18px; box-shadow: 0 10px 30px rgba(15, 118, 110, .10); }
  .eyebrow { margin: 0 0 4px; color: #0f766e; font-size: 13px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }
  h1 { margin: 0 0 4px; font-size: 26px; line-height: 1.2; color: #0f172a; overflow-wrap: anywhere; }
  .owner { margin: 0 0 18px; color: #475569; font-size: 15px; }
  .qr-box { display: flex; justify-content: center; background: #f8fafc; border: 1px dashed #99f6e4; border-radius: 16px; padding: 16px; }
  .qr-box img { display: block; width: 100%; max-width: 260px; height: auto; aspect-ratio: 1 / 1; object-fit: contain; background: #ffffff; border-radius: 10px; }
  .upi { margin: 16px 0 0; text-align: center; }
  .upi-label { display: block; font-size: 12px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: #64748b; margin-bottom: 4px; }
  .upi-id { display: inline-block; font-size: 19px; font-weight: 800; color: #0f766e; background: #f0fdfa; border: 1px solid #99f6e4; border-radius: 10px; padding: 7px 14px; overflow-wrap: anywhere; }
  h2 { margin: 24px 0 8px; font-size: 16px; color: #0f172a; }
  ol { margin: 0; padding-left: 22px; color: #334155; font-size: 15px; }
  li { margin-bottom: 6px; }
  .note { margin: 18px 0 0; background: #fffbeb; border: 1px solid #fde68a; border-radius: 12px; padding: 12px 14px; font-size: 14px; color: #78350f; }
  .note b { color: #92400e; }
  .back { display: inline-block; margin-top: 22px; color: #0f766e; font-weight: 700; text-decoration: none; font-size: 15px; }
  .back:hover, .back:focus { text-decoration: underline; }
  .foot { margin: 16px 0 0; text-align: center; color: #64748b; font-size: 12.5px; }
  @media (min-width: 600px) { .wrap { padding-top: 46px; } .card { padding: 30px 28px; } }
</style>
</head>
<body>
<main class="wrap">
  <section class="card">
    <p class="eyebrow">Pay via UPI</p>
    <h1>%%TITLE%%</h1>
    <p class="owner">%%OWNER%%</p>
    <div class="qr-box"><img src="%%QR%%" alt="UPI QR code" width="260" height="260"></div>
    <p class="upi"><span class="upi-label">UPI ID</span><span class="upi-id">%%UPI%%</span></p>
    <h2>How to pay</h2>
    <ol>
      <li>Scan with any UPI app or use the UPI ID above.</li>
      <li>Pay only for agreed work.</li>
      <li>Payment is confirmed only after it appears in my UPI app.</li>
    </ol>
    <p class="note"><b>Please note:</b> a screenshot alone is not confirmation of payment. Work is delivered only after the payment shows up in my own UPI app. This page is static and cannot check or verify payments.</p>
    <a class="back" href="index.html">&larr; Back to the main page</a>
  </section>
  <p class="foot">Static page generated locally with EarnStudio. No scripts, no tracking.</p>
</main>
</body>
</html>
"""


def _build_pay_html(display_name: str, owner_line: str, upi_id: str, qr_ext: str) -> str:
    """Build the static Portfolio pay page: embedded CSS, no scripts, no external resources."""
    return (
        PAY_PAGE_TEMPLATE
        .replace("%%TITLE%%", html.escape(display_name))
        .replace("%%OWNER%%", html.escape(owner_line))
        .replace("%%UPI%%", html.escape(upi_id, quote=True))
        .replace("%%QR%%", html.escape(f"pay-qr.{qr_ext}", quote=True))
    )


def _strip_pay_link(index_html: str) -> str:
    """Remove the marked EarnStudio pay-link block (and any stray markers) from index HTML."""
    out = index_html
    while True:
        start = out.find(PAY_LINK_START)
        end = out.find(PAY_LINK_END)
        if start == -1 and end == -1:
            break
        if start != -1 and (end == -1 or start < end):
            if end == -1:
                out = out[:start] + out[start + len(PAY_LINK_START):]
            else:
                out = out[:start] + out[end + len(PAY_LINK_END):]
        else:
            out = out[:end] + out[end + len(PAY_LINK_END):]
    return out


def _link_pay_page(index_path: Path) -> bool:
    """Insert the pay.html link block before the workspace.html anchor in Portfolio index.html.

    Leaves the block alone (or normalises it) when the markers already exist. Never touches
    unrelated index content. Returns True when the generated block is present afterwards.
    """
    try:
        original = index_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    start = original.find(PAY_LINK_START)
    end = original.find(PAY_LINK_END)
    if start != -1 and end != -1 and start < end:
        updated = original[:start] + PAY_LINK_BLOCK + original[end + len(PAY_LINK_END):]
        # Drop any stray duplicate markers outside the canonical block.
        tail = updated[start + len(PAY_LINK_BLOCK):]
        if PAY_LINK_START in tail or PAY_LINK_END in tail:
            tail = _strip_pay_link(tail)
            updated = updated[:start + len(PAY_LINK_BLOCK)] + tail
    else:
        cleaned = original.replace(PAY_LINK_START, "").replace(PAY_LINK_END, "")
        if PAY_INDEX_ANCHOR in cleaned:
            updated = cleaned.replace(PAY_INDEX_ANCHOR, PAY_LINK_BLOCK + PAY_INDEX_ANCHOR, 1)
        else:
            updated = cleaned
    if updated != original:
        try:
            _atomic_write_text(index_path, updated)
        except OSError:
            return False
    return PAY_LINK_BLOCK in updated


def public_profile(user: dict) -> dict:
    qr = _qr_status()
    has_qr = qr is not None
    return {
        "name": user.get("name", ""),
        "business_name": user.get("business_name", ""),
        "upi_id": user.get("upi_id", ""),
        "email": user.get("email", ""),
        "phone": user.get("phone", ""),
        "has_qr": has_qr,
        "qr_version": qr["version"] if qr else 0,
        "pay_page_ready": bool((user.get("upi_id") or "").strip() and has_qr),
    }


# --------------------------------------------------------------------------
# Field validators per resource
# --------------------------------------------------------------------------
GOAL_CATEGORIES = ("fees", "laptop", "phone", "other")
LEAD_STAGES = ("lead", "contacted", "proposal", "negotiating", "won", "lost")
INVOICE_STATUSES = ("draft", "sent", "paid")


def goal_fields(body: dict) -> dict:
    category = body.get("category") or "other"
    if category not in GOAL_CATEGORIES:
        raise ApiError("Invalid goal category.")
    target = clean_amount(body.get("target_amount"), "Target amount", minimum=0.0)
    if target <= 0:
        raise ApiError("Target amount must be greater than 0.")
    return {
        "title": clean_text(body.get("title"), 80, True, "Goal title"),
        "category": category,
        "target_amount": target,
        "starting_amount": clean_amount(body.get("starting_amount") or 0, "Already saved", minimum=0.0),
        "deadline": clean_date(body.get("deadline"), "Deadline"),
        "note": clean_text(body.get("note"), 500, False, "Note"),
    }


def income_fields(body: dict) -> dict:
    status = body.get("status") or "received"
    if status not in ("received", "pending"):
        raise ApiError("Invalid payment status.")
    return {
        "date": clean_date(body.get("date"), "Date", required=True),
        "amount": clean_amount(body.get("amount"), "Amount", minimum=0.0, exclusive_min=True),
        "source": clean_text(body.get("source"), 80, True, "Source / service"),
        "client": clean_text(body.get("client"), 80, False, "Client name"),
        "platform": clean_text(body.get("platform"), 60, False, "Platform"),
        "method": clean_text(body.get("method") or "UPI", 40, False, "Payment method"),
        "status": status,
        "goal_id": clean_optional_goal_id(body.get("goal_id")),
        "notes": clean_text(body.get("notes"), 500, False, "Notes"),
    }


def lead_fields(body: dict) -> dict:
    stage = body.get("stage") or "lead"
    if stage not in LEAD_STAGES:
        raise ApiError("Invalid pipeline stage.")
    return {
        "name": clean_text(body.get("name"), 80, True, "Client name"),
        "contact": clean_text(body.get("contact"), 80, False, "Contact"),
        "platform": clean_text(body.get("platform"), 60, False, "Platform"),
        "service": clean_text(body.get("service"), 100, False, "Service"),
        "value": clean_amount(body.get("value") or 0, "Quoted value", minimum=0.0),
        "stage": stage,
        "next_followup": clean_date(body.get("next_followup"), "Follow-up date"),
        "notes": clean_text(body.get("notes"), 500, False, "Notes"),
    }


def invoice_fields(body: dict) -> dict:
    status = body.get("status") or "draft"
    if status not in INVOICE_STATUSES:
        raise ApiError("Invalid invoice status.")
    issue_date = clean_date(body.get("issue_date"), "Issue date", required=True)
    due_date = clean_date(body.get("due_date"), "Due date")
    if due_date and due_date < issue_date:
        raise ApiError("Due date cannot be before the issue date.")

    raw_items = body.get("items")
    if not isinstance(raw_items, list) or not raw_items:
        raise ApiError("Add at least one invoice item.")
    if len(raw_items) > 25:
        raise ApiError("An invoice can have at most 25 items.")
    items = []
    total = 0.0
    for idx, it in enumerate(raw_items, start=1):
        if not isinstance(it, dict):
            raise ApiError(f"Item {idx} is invalid.")
        desc = clean_text(it.get("desc"), 120, True, f"Item {idx} description")
        qty = clean_amount(it.get("qty"), f"Item {idx} quantity", minimum=0.0, maximum=10000.0, exclusive_min=True)
        rate = clean_amount(it.get("rate"), f"Item {idx} rate", minimum=0.0, maximum=10_000_000.0)
        items.append({"desc": desc, "qty": qty, "rate": rate})
        total += qty * rate
    if total > 1_000_000_000:
        raise ApiError("Invoice total is too large.")

    return {
        "client_name": clean_text(body.get("client_name"), 80, True, "Client name"),
        "client_contact": clean_text(body.get("client_contact"), 80, False, "Client contact"),
        "issue_date": issue_date,
        "due_date": due_date,
        "items": items,
        "notes": clean_text(body.get("notes"), 800, False, "Notes"),
        "status": status,
    }


# --------------------------------------------------------------------------
# Login rate limiting (per client address)
# --------------------------------------------------------------------------
_login_lock = threading.Lock()
_login_failures: dict[str, dict] = {}
MAX_LOGIN_FAILURES = 5
LOCKOUT_SECONDS = 120


def _login_locked_for(ip: str) -> int:
    with _login_lock:
        rec = _login_failures.get(ip)
        if not rec:
            return 0
        remaining = rec.get("locked_until", 0) - time.time()
        return int(math.ceil(remaining)) if remaining > 0 else 0


def _record_login_failure(ip: str) -> None:
    with _login_lock:
        now = time.time()
        rec = _login_failures.get(ip, {"count": 0, "locked_until": 0})
        if now - rec.get("first_at", 0) > 600:
            rec = {"count": 0, "locked_until": 0}
        if "first_at" not in rec:
            rec["first_at"] = now
        rec["count"] += 1
        if rec["count"] >= MAX_LOGIN_FAILURES:
            rec["locked_until"] = now + LOCKOUT_SECONDS
            rec["count"] = 0
            rec["first_at"] = now
        _login_failures[ip] = rec


def _clear_login_failures(ip: str) -> None:
    with _login_lock:
        _login_failures.pop(ip, None)


# --------------------------------------------------------------------------
# Route handlers
# --------------------------------------------------------------------------
def h_status(handler, m, body, session):
    handler._send_json({
        "app": "EarnStudio",
        "version": VERSION,
        "setup_required": not storage.user_exists(),
    })


def h_setup(handler, m, body, session):
    if storage.user_exists():
        raise ApiError("Account already set up. Please sign in.", 409)
    name = clean_text(body.get("name"), 60, True, "Your name")
    password = clean_password(body.get("password"))
    storage.create_user(name, password)
    token, csrf = storage.create_session()
    handler._set_session_cookie(token)
    handler._send_json({"profile": public_profile(storage.get_user()), "csrf": csrf})


def h_login(handler, m, body, session):
    ip = handler.client_address[0]
    locked = _login_locked_for(ip)
    if locked:
        raise ApiError(f"Too many attempts. Try again in {locked} seconds.", 429)
    user = storage.get_user()
    if not user:
        raise ApiError("No account yet. Reload the page to create one.", 409)
    password = body.get("password")
    if not isinstance(password, str) or not storage.verify_password(password, user["pw_salt"], user["pw_hash"]):
        _record_login_failure(ip)
        raise ApiError("Incorrect password.", 401)
    _clear_login_failures(ip)
    token, csrf = storage.create_session()
    handler._set_session_cookie(token)
    handler._send_json({"profile": public_profile(user), "csrf": csrf})


def h_logout(handler, m, body, session):
    storage.delete_session_by_hash(session["token_hash"])
    handler._clear_session_cookie()
    handler._send_json({"ok": True})


def h_logout_others(handler, m, body, session):
    storage.delete_other_sessions(session["token_hash"])
    handler._send_json({"ok": True})


def h_me(handler, m, body, session):
    handler._send_json({"profile": public_profile(storage.get_user() or {}), "csrf": session["csrf"]})


def h_change_password(handler, m, body, session):
    user = storage.get_user()
    current = body.get("current_password")
    if not isinstance(current, str) or not storage.verify_password(current, user["pw_salt"], user["pw_hash"]):
        raise ApiError("Current password is incorrect.", 401)
    new_password = clean_password(body.get("new_password"))
    storage.set_password(new_password)
    storage.delete_all_sessions()
    token, csrf = storage.create_session()
    handler._set_session_cookie(token)
    handler._send_json({"ok": True, "csrf": csrf})


def h_profile_update(handler, m, body, session):
    name = clean_text(body.get("name"), 60, True, "Your name")
    business_name = clean_text(body.get("business_name"), 80, False, "Business name")
    upi_id = clean_text(body.get("upi_id"), 80, False, "UPI ID")
    if upi_id and not re.fullmatch(r"[A-Za-z0-9._\-]{2,64}@[A-Za-z][A-Za-z0-9.]{1,40}", upi_id):
        raise ApiError("UPI ID looks invalid. Example: name@bank")
    email = clean_text(body.get("email"), 120, False, "Email")
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ApiError("Email address looks invalid.")
    phone = clean_text(body.get("phone"), 20, False, "Phone")
    if phone and not re.fullmatch(r"\+?[0-9][0-9 \-]{5,18}", phone):
        raise ApiError("Phone number looks invalid.")
    storage.update_profile(name, business_name, upi_id, email, phone)
    handler._send_json({"profile": public_profile(storage.get_user() or {})})


# --- Payment QR (stored locally as data\payment_qr.<ext>) & Portfolio pay page ---
def h_payment_qr_get(handler, m, body, session):
    qr = _qr_status()
    if qr is None:
        raise ApiError("No payment QR uploaded.", 404)
    try:
        data = qr["path"].read_bytes()
    except OSError:
        raise ApiError("Payment QR could not be read. Upload it again.", 500)
    handler._send_bytes(data, QR_MIME[qr["ext"]], cache="no-store")


def h_payment_qr_put(handler, m, body, session):
    ext, data = _decode_qr_data_url(body.get("data_url"))
    old = _qr_status()
    old_version = old["version"] if old else 0
    # Strictly newer timestamp (100 ns units) so the preview URL / qr_version changes on every upload.
    version = max(time.time_ns(), old_version) + 10_000_000
    target = DATA_DIR / f"{QR_PREFIX}.{ext}"
    try:
        _atomic_write_bytes(target, data, mtime_ns=version)
    except OSError:
        raise ApiError("Could not save the QR image on this computer.", 500)
    # Keep exactly one QR variant: remove the other allowed extensions after the new file is in place.
    for other_ext, other_path in _qr_stored_paths():
        if other_ext == ext:
            continue
        try:
            other_path.unlink()
        except OSError:
            pass
    handler._send_json({"ok": True, "profile": public_profile(storage.get_user() or {})})


def h_payment_qr_delete(handler, m, body, session):
    failed = False
    for _ext, path in _qr_stored_paths():
        try:
            path.unlink()
        except OSError:
            failed = True
    if failed:
        raise ApiError("Could not remove the QR image. Close any program using the file and try again.", 500)
    handler._send_json({"ok": True, "profile": public_profile(storage.get_user() or {})})


def h_portfolio_pay_page_create(handler, m, body, session):
    user = storage.get_user() or {}
    upi_id = (user.get("upi_id") or "").strip()
    if not upi_id:
        raise ApiError("Save your UPI ID in Settings first.", 400)
    qr = _qr_status()
    if qr is None:
        raise ApiError("Upload your UPI QR code first.", 400)
    try:
        qr_bytes = qr["path"].read_bytes()
    except OSError:
        raise ApiError("Payment QR could not be read. Upload it again.", 500)

    ext = qr["ext"]
    owner_name = (user.get("name") or "").strip()
    business_name = (user.get("business_name") or "").strip()
    display_name = business_name or owner_name or "My work"
    owner_label = owner_name or display_name
    if business_name and business_name != owner_label:
        owner_label = f"{owner_label} \u00b7 {business_name}"
    page_html = _build_pay_html(
        display_name=display_name,
        owner_line=f"Pay {owner_label} directly through UPI for agreed work.",
        upi_id=upi_id,
        qr_ext=ext,
    )
    try:
        PORTFOLIO_DIR.mkdir(parents=True, exist_ok=True)
        # Copy the QR first, then write the page that references it.
        _atomic_write_bytes(PORTFOLIO_DIR / f"pay-qr.{ext}", qr_bytes)
        _atomic_write_text(PORTFOLIO_DIR / "pay.html", page_html)
    except OSError:
        raise ApiError("Could not write the pay page into the Portfolio folder.", 500)
    # Copy QR: keep only the current extension variant.
    for other_ext in QR_EXTS:
        if other_ext == ext:
            continue
        stale = PORTFOLIO_DIR / f"pay-qr.{other_ext}"
        try:
            if stale.is_file() or stale.is_symlink():
                stale.unlink()
        except OSError:
            pass

    linked = _link_pay_page(PORTFOLIO_DIR / "index.html")
    result = {"ok": True, "page": "pay.html", "linked": linked}
    if not linked:
        result["message"] = (
            "pay.html was created in your Portfolio folder, but it was not linked from index.html "
            "(index.html is missing, unreadable, or has no workspace.html link). "
            "Add a link to pay.html yourself if you want visitors to find it."
        )
    handler._send_json(result)


def h_portfolio_pay_page_delete(handler, m, body, session):
    page_removed = False
    pay_html = PORTFOLIO_DIR / "pay.html"
    try:
        if pay_html.is_file():
            text = pay_html.read_text(encoding="utf-8", errors="replace")
            if PAY_PAGE_MARKER in text:
                pay_html.unlink()
                page_removed = True
    except OSError:
        pass
    for ext in QR_EXTS:
        stale = PORTFOLIO_DIR / f"pay-qr.{ext}"
        try:
            if stale.is_file() or stale.is_symlink():
                stale.unlink()
        except OSError:
            pass
    link_removed = False
    index_path = PORTFOLIO_DIR / "index.html"
    try:
        original = index_path.read_text(encoding="utf-8")
        updated = _strip_pay_link(original)
        if updated != original:
            _atomic_write_text(index_path, updated)
            link_removed = True
    except (OSError, UnicodeDecodeError):
        pass
    handler._send_json({"ok": True, "page_removed": page_removed, "link_removed": link_removed})


# --- Goals ---
def h_goals_list(handler, m, body, session):
    handler._send_json(storage.list_goals())


def h_goals_create(handler, m, body, session):
    data = goal_fields(body)
    gid = storage.create_goal(data)
    handler._send_json(storage.get_goal(gid), 201)


def h_goals_update(handler, m, body, session):
    gid = clean_id(m.group("id"))
    if not storage.goal_exists(gid):
        raise ApiError("Goal not found.", 404)
    storage.update_goal(gid, goal_fields(body))
    handler._send_json(storage.get_goal(gid))


def h_goals_delete(handler, m, body, session):
    gid = clean_id(m.group("id"))
    if not storage.goal_exists(gid):
        raise ApiError("Goal not found.", 404)
    storage.delete_goal(gid)
    handler._send_json({"ok": True})


# --- Income ---
def h_income_list(handler, m, body, session):
    handler._send_json(storage.list_income())


def h_income_create(handler, m, body, session):
    data = income_fields(body)
    iid = storage.create_income(data)
    handler._send_json(storage.get_income(iid), 201)


def h_income_update(handler, m, body, session):
    iid = clean_id(m.group("id"))
    if not storage.get_income(iid):
        raise ApiError("Income entry not found.", 404)
    storage.update_income(iid, income_fields(body))
    handler._send_json(storage.get_income(iid))


def h_income_delete(handler, m, body, session):
    iid = clean_id(m.group("id"))
    if not storage.get_income(iid):
        raise ApiError("Income entry not found.", 404)
    storage.delete_income(iid)
    handler._send_json({"ok": True})


# --- Leads ---
def h_leads_list(handler, m, body, session):
    handler._send_json(storage.list_leads())


def h_leads_create(handler, m, body, session):
    data = lead_fields(body)
    lid = storage.create_lead(data)
    handler._send_json(storage.get_lead(lid), 201)


def h_leads_update(handler, m, body, session):
    lid = clean_id(m.group("id"))
    if not storage.get_lead(lid):
        raise ApiError("Client not found.", 404)
    storage.update_lead(lid, lead_fields(body))
    handler._send_json(storage.get_lead(lid))


def h_leads_delete(handler, m, body, session):
    lid = clean_id(m.group("id"))
    if not storage.get_lead(lid):
        raise ApiError("Client not found.", 404)
    storage.delete_lead(lid)
    handler._send_json({"ok": True})


# --- Invoices ---
def h_invoices_list(handler, m, body, session):
    handler._send_json(storage.list_invoices())


def h_invoices_create(handler, m, body, session):
    data = invoice_fields(body)
    iid = storage.create_invoice(data)
    handler._send_json(storage.get_invoice(iid), 201)


def h_invoices_update(handler, m, body, session):
    iid = clean_id(m.group("id"))
    if not storage.get_invoice(iid):
        raise ApiError("Invoice not found.", 404)
    storage.update_invoice(iid, invoice_fields(body))
    handler._send_json(storage.get_invoice(iid))


def h_invoices_delete(handler, m, body, session):
    iid = clean_id(m.group("id"))
    if not storage.get_invoice(iid):
        raise ApiError("Invoice not found.", 404)
    storage.delete_invoice(iid)
    handler._send_json({"ok": True})


# --- Plan tasks ---
def h_tasks_list(handler, m, body, session):
    handler._send_json({"done": storage.list_tasks()})


def h_tasks_toggle(handler, m, body, session):
    task_id = body.get("task_id")
    if not isinstance(task_id, str) or not re.fullmatch(r"plan-\d{1,3}", task_id):
        raise ApiError("Invalid task id.")
    num = int(task_id.split("-")[1])
    if num < 1 or num > 200:
        raise ApiError("Invalid task id.")
    storage.set_task(task_id, bool(body.get("done")))
    handler._send_json({"done": storage.list_tasks()})


# --- Export ---
def h_export(handler, m, body, session):
    data = json.dumps(storage.export_all(), ensure_ascii=False, indent=2).encode("utf-8")
    handler._send_bytes(
        data,
        "application/json; charset=utf-8",
        extra_headers=[("Content-Disposition", 'attachment; filename="earnstudio-backup.json"')],
    )


def h_agents_list(handler, m, body, session):
    """Return the Agent Hub snapshot built by Anand\\agents\\hub.py (read-only)."""
    try:
        data = json.loads(ANAND_WEB_DATA.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ApiError("Agent Hub has not been built yet. Run: python Anand\\agents\\hub.py run", 404)
    except (OSError, ValueError):
        raise ApiError("Agent Hub data is unreadable. Rebuild it with: python Anand\\agents\\hub.py run", 500)
    handler._send_json(data)


# --- Chatbots (generated by ..\Anand\agents\hub.py chatbot, read-only) ---
CHATBOT_SLUG_RE = re.compile(r"^[a-z0-9-]{1,60}$")
CHATBOT_CONFIG_ERROR = (
    "Chatbot configuration is unreadable. Rebuild it with: python hub.py chatbot --name \"...\" --slug \"...\" --faq \"Question|Answer\""
)


def _clean_chatbot_faqs(raw) -> list:
    """Return a normalised [{q, a}] list; raise ValueError when malformed."""
    if not isinstance(raw, list):
        raise ValueError("faqs must be a list")
    out = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("faq entry must be an object")
        q, a = item.get("q"), item.get("a")
        if not isinstance(q, str) or not isinstance(a, str):
            raise ValueError("faq entry needs text q and a")
        q, a = q.strip(), a.strip()
        if not q or not a:
            raise ValueError("faq entry is empty")
        out.append({"q": q[:500], "a": a[:4000]})
    if not out:
        raise ValueError("faqs is empty")
    return out


def _chatbot_config_path(slug: str):
    """Resolve <chatbots dir>/<slug>/config.json, refusing anything outside that folder."""
    if not isinstance(slug, str) or not CHATBOT_SLUG_RE.fullmatch(slug):
        return None
    try:
        root = CHATBOTS_DIR.resolve()
        folder = (root / slug).resolve()
        target = (folder / "config.json").resolve()
    except OSError:
        return None
    # Reject symlinks / junctions that escape the chatbots folder or the slug folder.
    if folder.parent != root or target.parent != folder or target.name != "config.json":
        return None
    return target


def _read_chatbot_config(slug: str):
    """Return (config, None) on success or (None, (message, status_code))."""
    path = _chatbot_config_path(slug)
    if path is None or not path.is_file():
        return None, ("Chatbot not found.", 404)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None, (CHATBOT_CONFIG_ERROR, 500)
    if not isinstance(raw, dict):
        return None, (CHATBOT_CONFIG_ERROR, 500)
    try:
        faqs = _clean_chatbot_faqs(raw.get("faqs"))
    except ValueError:
        return None, (CHATBOT_CONFIG_ERROR, 500)
    raw_name, raw_note = raw.get("name"), raw.get("note")
    name = raw_name.strip() if isinstance(raw_name, str) and raw_name.strip() else slug
    note = raw_note.strip() if isinstance(raw_note, str) else ""
    return {"name": name[:120], "slug": slug, "faqs": faqs, "note": note[:300]}, None


def h_chatbots_list(handler, m, body, session):
    """List every generated chatbot folder (read fresh; missing folder = empty list)."""
    chatbots = []
    try:
        entries = sorted(CHATBOTS_DIR.iterdir(), key=lambda p: p.name.lower()) if CHATBOTS_DIR.is_dir() else []
    except OSError:
        entries = []
    for entry in entries:
        if not CHATBOT_SLUG_RE.fullmatch(entry.name):
            continue
        cfg, _err = _read_chatbot_config(entry.name)
        if cfg is None:
            continue  # folders without a valid config.json are skipped, never fatal
        chatbots.append({
            "slug": cfg["slug"],
            "name": cfg["name"],
            "faq_count": len(cfg["faqs"]),
            "note": cfg["note"],
        })
    handler._send_json({
        "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "count": len(chatbots),
        "chatbots": chatbots,
    })


def h_chatbot_detail(handler, m, body, session):
    """Return one chatbot's parsed config.json (validated slug, never an arbitrary file)."""
    slug = m.group(1)
    if not CHATBOT_SLUG_RE.fullmatch(slug):
        raise ApiError("Invalid chatbot slug.", 400)
    cfg, err = _read_chatbot_config(slug)
    if cfg is None:
        raise ApiError(err[0], err[1])
    handler._send_json(cfg)


# --- Book Studio (inside EarnStudio\bookstudio, read-only) ---
def _book_row(raw: dict) -> dict:
    """Normalise one CSV row to {column: string}."""
    return {str(k): ("" if v is None else str(v)) for k, v in raw.items() if k is not None}


def _find_book_folder(sku: str):
    """Return the built-book folder under bookstudio\\books for this SKU, or None."""
    sku = (sku or "").strip()
    if not sku or not BOOKSTUDIO_BOOKS_DIR.is_dir():
        return None
    try:
        # Matches real directory names only (never joins the CSV value into a path).
        candidates = sorted(
            p for p in BOOKSTUDIO_BOOKS_DIR.iterdir()
            if p.is_dir() and (p.name == sku or p.name.startswith(sku + "-"))
        )
    except OSError:
        return None
    return candidates[0] if candidates else None


def _book_preview_path(folder: str, key: str):
    """Resolve one whitelisted preview image inside bookstudio\\books, or None."""
    rel = BOOKSTUDIO_PREVIEWS.get(key)
    if not rel or not folder or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,80}", folder):
        return None
    try:
        books_root = BOOKSTUDIO_BOOKS_DIR.resolve()
        target = (books_root / folder / rel).resolve()
        target.relative_to(books_root)
    except (OSError, ValueError):
        return None
    return target if target.is_file() else None


def _bookstudio_docs() -> list:
    """Markdown guides shipped with Book Studio (docs\\*.md, plus guides\\*.md if present)."""
    docs = []
    for prefix, folder in (("", BOOKSTUDIO_DOCS_DIR), ("guides/", BOOKSTUDIO_DIR / "guides")):
        try:
            files = sorted((p for p in folder.glob("*.md") if p.is_file()), key=lambda p: p.name.lower())
        except OSError:
            files = []
        docs.extend(prefix + p.name for p in files)
    return docs


def h_books_list(handler, m, body, session):
    """Return the Book Studio catalogue (read fresh from bookstudio\\CATALOGUE.csv)."""
    if not BOOKSTUDIO_CATALOGUE.is_file():
        raise ApiError("Book Studio catalogue not found (bookstudio\\CATALOGUE.csv is missing).", 404)
    try:
        with BOOKSTUDIO_CATALOGUE.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames:
                raise ValueError("catalogue has no header row")
            books = []
            for raw in reader:
                row = _book_row(raw)
                if any(v.strip() for v in row.values()):
                    books.append(row)
    except (OSError, UnicodeDecodeError, csv.Error, ValueError):
        raise ApiError("Book Studio catalogue is unreadable. Check bookstudio\\CATALOGUE.csv.", 500)

    counts = {"total": len(books), "ready_to_upload": 0, "in_review": 0, "idea": 0, "other": 0}
    built_books = []
    for row in books:
        status = (row.get("status") or "").strip().lower()
        if status in BOOK_STATUSES:
            counts[status] += 1
        else:
            counts["other"] += 1
        if status not in ("ready_to_upload", "in_review"):
            continue
        sku = (row.get("sku") or "").strip()
        folder = _find_book_folder(sku)
        preview_images = []
        file_count = 0
        if folder is not None:
            try:
                file_count = sum(1 for p in folder.rglob("*") if p.is_file())
            except OSError:
                file_count = 0
            for key in BOOKSTUDIO_PREVIEWS:
                if _book_preview_path(folder.name, key) is not None:
                    preview_images.append(f"/bookstudio-asset/{urllib.parse.quote(folder.name)}/{key}")
        built_books.append({
            "sku": sku,
            "folder": folder.name if folder is not None else "",
            "title": (row.get("title") or "").strip(),
            "type": (row.get("type") or "").strip(),
            "audience": (row.get("audience") or "").strip(),
            "status": status,
            "kdp_price_usd": (row.get("kdp_price_usd") or "").strip(),
            "etsy_price_usd": (row.get("etsy_price_usd") or "").strip(),
            "notes": (row.get("notes") or "").strip(),
            "preview_images": preview_images,
            "file_count": file_count,
            "folder_exists": folder is not None,
        })

    handler._send_json({
        "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": "bookstudio/CATALOGUE.csv",
        "counts": counts,
        "books": books,
        "built_books": built_books,
        "docs": _bookstudio_docs(),
    })


def h_bookstudio_asset(handler, m, body, session):
    """Serve one whitelisted preview image from bookstudio\\books (signed-in users only)."""
    path = _book_preview_path(m.group("folder"), m.group("key"))
    if path is None:
        raise ApiError("Preview image not found.", 404)
    try:
        data = path.read_bytes()
    except OSError:
        raise ApiError("Preview image is unreadable.", 500)
    handler._send_bytes(data, "image/png", cache="private, max-age=300")


# --------------------------------------------------------------------------
# OMEGA Studio API handlers
# --------------------------------------------------------------------------

def h_omega_runbooks(handler, m, body, session):
    """Return the list of OMEGA runbooks."""
    rb = omega_ops.get_runbooks()
    handler._send_json({"runbooks": dict(rb)})


def h_omega_runbook_detail(handler, m, body, session):
    """Return details for one runbook."""
    runbook_id = m.group(1)
    rb = omega_ops.get_runbook(runbook_id)
    if rb is None:
        raise ApiError("Runbook not found.", 404)
    handler._send_json(rb)


def h_omega_step_status(handler, m, body, session):
    """Update a step status (and optional note) in the runbooks state."""
    runbook_id = body.get("runbook_id")
    step_id = body.get("step_id")
    status = body.get("status")
    if not isinstance(runbook_id, str) or not isinstance(step_id, str) or not isinstance(status, str):
        raise ApiError("runbook_id, step_id and status are required.", 400)
    runbook_id, step_id, status = runbook_id.strip(), step_id.strip(), status.strip()
    if not runbook_id or not step_id or not status:
        raise ApiError("runbook_id, step_id and status are required.", 400)
    note = body.get("note")
    if note is not None and not isinstance(note, str):
        raise ApiError("note must be text.", 400)
    if status not in omega_ops.STEP_STATUSES:
        raise ApiError("status must be one of: todo, doing, done, blocked.", 400)
    if omega_ops.get_runbook(runbook_id) is None:
        raise ApiError("Runbook not found.", 404)
    if not any(step["id"] == step_id for step in omega_ops.RUNBOOKS[runbook_id]["steps"]):
        raise ApiError("Step not found in this runbook.", 400)
    if not omega_ops.update_step_status(runbook_id, step_id, status, note):
        raise ApiError("Failed to update step status.", 500)
    saved = omega_ops.get_step_status(runbook_id, step_id)
    handler._send_json({"ok": True, "runbook_id": runbook_id, "step_id": step_id,
                        "status": saved["status"], "note": saved["note"]})


def h_omega_browser_status(handler, m, body, session):
    """Return the OMEGA browser bridge status, tabs, pending plans and audit tail."""
    handler._send_json(omega_ops.OmegaBrowser().status())


def h_omega_browser_launch(handler, m, body, session):
    """Launch (or connect to) the OMEGA browser on port 9334 with its dedicated profile."""
    browser_name = body.get("browser")
    if browser_name is not None and not isinstance(browser_name, str):
        raise ApiError("browser must be text.", 400)
    handler._send_json(omega_ops.OmegaBrowser().launch(browser=browser_name))


def h_omega_tabs(handler, m, body, session):
    """List open browser tabs."""
    browser = omega_ops.OmegaBrowser()
    result = browser.list_tabs()
    handler._send_json(result)


def h_omega_open_url(handler, m, body, session):
    """Open a URL in a browser tab."""
    url = body.get("url")
    tab_id = body.get("tab_id", None)
    if not url:
        raise ApiError("url is required.", 400)
    browser = omega_ops.OmegaBrowser()
    result = browser.open_url(url, tab_id)
    handler._send_json(result)


def h_omega_read_page(handler, m, body, session):
    """Read page title/text (read-only)."""
    tab_id = body.get("tab_id")
    if not tab_id:
        raise ApiError("tab_id is required.", 400)
    browser = omega_ops.OmegaBrowser()
    result = browser.read_page(tab_id)
    handler._send_json(result)


def h_omega_screenshot(handler, m, body, session):
    """Capture screenshot of a tab."""
    tab_id = body.get("tab_id")
    if not tab_id:
        raise ApiError("tab_id is required.", 400)
    browser = omega_ops.OmegaBrowser()
    result = browser.screenshot(tab_id)
    handler._send_json(result)


def h_omega_plan_click(handler, m, body, session):
    """Plan a click action."""
    tab_id = body.get("tab_id")
    text_or_selector = body.get("text_or_selector")
    if not tab_id or not text_or_selector:
        raise ApiError("tab_id and text_or_selector are required.", 400)
    browser = omega_ops.OmegaBrowser()
    result = browser.plan_click(tab_id, text_or_selector)
    handler._send_json(result)


def h_omega_plan_type(handler, m, body, session):
    """Plan a typing action (never on password / OTP / card / bank / ID fields)."""
    tab_id = body.get("tab_id")
    label_or_selector = body.get("label_or_selector")
    text = body.get("text", "")
    if not isinstance(tab_id, str) or not tab_id or not isinstance(label_or_selector, str) or not label_or_selector:
        raise ApiError("tab_id and label_or_selector are required.", 400)
    if text is None:
        text = ""
    if not isinstance(text, str):
        raise ApiError("text must be a string.", 400)
    handler._send_json(omega_ops.OmegaBrowser().plan_type(tab_id, label_or_selector, text))


def h_omega_run_plan(handler, m, body, session):
    """Execute a planned action after owner approval (approved must be true)."""
    plan_id = body.get("plan_id")
    if not isinstance(plan_id, str) or not plan_id:
        raise ApiError("plan_id is required.", 400)
    handler._send_json(omega_ops.OmegaBrowser().run_plan(plan_id, approved=body.get("approved") is True))


def _omega_deploy_slug(body):
    """Validate the deploy slug body field (non-empty string, slug format)."""
    slug = body.get("slug") if isinstance(body, dict) else None
    if not isinstance(slug, str) or not slug.strip():
        raise ApiError("slug is required.", 400)
    slug = slug.strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,40}", slug):
        raise ApiError("slug is invalid.", 400)
    return slug


def h_omega_deploy_preflight(handler, m, body, session):
    """Read-only presence/size check for a Deploy Kit slug (never returns contents)."""
    handler._send_json(omega_ops.deploy_preflight(_omega_deploy_slug(body)))


def h_omega_deploy_kit(handler, m, body, session):
    """Build a staged Deploy Kit folder for owner upload (OMEGA never publishes)."""
    handler._send_json(omega_ops.build_deploy_kit(_omega_deploy_slug(body)))


def h_omega_hub(handler, m, body, session):
    """Return a safe read-only summary of the local Agents Hub snapshot."""
    handler._send_json(omega_ops.get_hub_summary())


def h_omega_screenshot_get(handler, m, body, session):
    """Serve a locally saved OMEGA screenshot (PNG, from data/omega/screenshots only)."""
    name = m.group(1)
    base = omega_ops.SCREENSHOT_DIR.resolve()
    target = (base / name).resolve()
    if target.parent != base or not target.is_file():
        raise ApiError("Screenshot not found.", 404)
    try:
        data = target.read_bytes()
    except OSError:
        raise ApiError("Screenshot is unreadable.", 500)
    handler._send_bytes(data, "image/png", cache="private, max-age=60")


# --- Agent Team workers (seven agents producing work in background) ---
def h_agents_team(handler, m, body, session):
    handler._send_json({"team": agent_workers.team_summary(), "tasks": agent_workers.list_tasks(60)})


def h_agents_team_create(handler, m, body, session):
    try:
        task = agent_workers.create_task(
            body.get("agent", ""), body.get("kind", ""), body.get("title", ""),
            body.get("brief", ""), body.get("target", ""))
    except ValueError as exc:
        raise ApiError(str(exc), 400)
    handler._send_json(task, 201)


def h_agents_team_run(handler, m, body, session):
    threading.Thread(target=agent_workers.process_queue, kwargs={"limit": 10}, daemon=True).start()
    handler._send_json({"started": True, "worker_on": agent_workers.worker_on()})


def h_agents_team_worker(handler, m, body, session):
    on = bool(body.get("on"))
    handler._send_json({"worker_on": agent_workers.set_worker_on(on)})


def h_agents_team_status(handler, m, body, session):
    task_id = clean_id(m.group("id"))
    status = (body.get("status") or "").strip()
    income_id = body.get("income_id")
    if not isinstance(income_id, int):
        income_id = None
    try:
        task = agent_workers.set_status(task_id, status, body.get("publish_url", ""), income_id)
    except ValueError as exc:
        raise ApiError(str(exc), 400)
    handler._send_json(task)


def h_agents_team_file(handler, m, body, session):
    task_id = clean_id(m.group("id"))
    found = agent_workers.serve_file(task_id)
    if not found:
        raise ApiError("No file deliverable for this task.", 404)
    path, ctype = found
    handler._send_bytes(path.read_bytes(), ctype, cache="private, max-age=60")


ROUTES = [
    ("GET", r"^/api/status$", h_status, False, False),
    ("POST", r"^/api/setup$", h_setup, False, False),
    ("POST", r"^/api/login$", h_login, False, False),
    ("POST", r"^/api/logout$", h_logout, True, True),
    ("POST", r"^/api/logout-others$", h_logout_others, True, True),
    ("GET", r"^/api/me$", h_me, True, False),
    ("POST", r"^/api/change-password$", h_change_password, True, True),
    ("PUT", r"^/api/profile$", h_profile_update, True, True),
    ("GET", r"^/api/payment-qr$", h_payment_qr_get, True, False),
    ("PUT", r"^/api/payment-qr$", h_payment_qr_put, True, True),
    ("DELETE", r"^/api/payment-qr$", h_payment_qr_delete, True, True),
    ("POST", r"^/api/portfolio-pay-page$", h_portfolio_pay_page_create, True, True),
    ("DELETE", r"^/api/portfolio-pay-page$", h_portfolio_pay_page_delete, True, True),
    ("GET", r"^/api/goals$", h_goals_list, True, False),
    ("POST", r"^/api/goals$", h_goals_create, True, True),
    ("PUT", r"^/api/goals/(?P<id>\d+)$", h_goals_update, True, True),
    ("DELETE", r"^/api/goals/(?P<id>\d+)$", h_goals_delete, True, True),
    ("GET", r"^/api/income$", h_income_list, True, False),
    ("POST", r"^/api/income$", h_income_create, True, True),
    ("PUT", r"^/api/income/(?P<id>\d+)$", h_income_update, True, True),
    ("DELETE", r"^/api/income/(?P<id>\d+)$", h_income_delete, True, True),
    ("GET", r"^/api/leads$", h_leads_list, True, False),
    ("POST", r"^/api/leads$", h_leads_create, True, True),
    ("PUT", r"^/api/leads/(?P<id>\d+)$", h_leads_update, True, True),
    ("DELETE", r"^/api/leads/(?P<id>\d+)$", h_leads_delete, True, True),
    ("GET", r"^/api/invoices$", h_invoices_list, True, False),
    ("POST", r"^/api/invoices$", h_invoices_create, True, True),
    ("PUT", r"^/api/invoices/(?P<id>\d+)$", h_invoices_update, True, True),
    ("DELETE", r"^/api/invoices/(?P<id>\d+)$", h_invoices_delete, True, True),
    ("GET", r"^/api/tasks$", h_tasks_list, True, False),
    ("POST", r"^/api/tasks/toggle$", h_tasks_toggle, True, True),
    ("GET", r"^/api/agents$", h_agents_list, True, False),
    ("GET", r"^/api/agents-team$", h_agents_team, True, False),
    ("POST", r"^/api/agents-team/tasks$", h_agents_team_create, True, True),
    ("POST", r"^/api/agents-team/run$", h_agents_team_run, True, True),
    ("POST", r"^/api/agents-team/worker$", h_agents_team_worker, True, True),
    ("POST", r"^/api/agents-team/tasks/(?P<id>\d+)/status$", h_agents_team_status, True, True),
    ("GET", r"^/api/agents-team/tasks/(?P<id>\d+)/file$", h_agents_team_file, True, False),
    ("GET", r"^/api/chatbots$", h_chatbots_list, True, False),
    ("GET", r"^/api/chatbots/([a-z0-9-]{1,60})$", h_chatbot_detail, True, False),
    ("GET", r"^/api/books$", h_books_list, True, False),
    ("GET", r"^/bookstudio-asset/(?P<folder>[A-Za-z0-9][A-Za-z0-9._-]{0,80})/(?P<key>front-cover|contact-sheet|etsy-hero)$",
     h_bookstudio_asset, True, False),
    ("GET", r"^/api/export$", h_export, True, False),
    # OMEGA Studio APIs
    ("GET", r"^/api/omega/runbooks$", h_omega_runbooks, True, False),
    ("GET", r"^/api/omega/runbooks/([a-z0-9-]+)$", h_omega_runbook_detail, True, False),
    ("POST", r"^/api/omega/step-status$", h_omega_step_status, True, True),
    ("GET", r"^/api/omega/browser-status$", h_omega_browser_status, True, False),
    ("POST", r"^/api/omega/browser-launch$", h_omega_browser_launch, True, True),
    ("GET", r"^/api/omega/tabs$", h_omega_tabs, True, False),
    ("POST", r"^/api/omega/open-url$", h_omega_open_url, True, True),
    ("POST", r"^/api/omega/read-page$", h_omega_read_page, True, True),
    ("POST", r"^/api/omega/screenshot$", h_omega_screenshot, True, True),
    ("GET", r"^/api/omega/screenshot/([A-Za-z0-9._-]+\.png)$", h_omega_screenshot_get, True, False),
    ("POST", r"^/api/omega/plan-click$", h_omega_plan_click, True, True),
    ("POST", r"^/api/omega/plan-type$", h_omega_plan_type, True, True),
    ("POST", r"^/api/omega/run-plan$", h_omega_run_plan, True, True),
    ("POST", r"^/api/omega/deploy-preflight$", h_omega_deploy_preflight, True, True),
    ("POST", r"^/api/omega/deploy-kit$", h_omega_deploy_kit, True, True),
    ("GET", r"^/api/omega/hub$", h_omega_hub, True, False),
]

# Job Copilot / Money Lab / Store features merged from the pendrive merged build.
# copilot_api handlers use the same ApiError / clean_* / storage helpers as this module.
copilot_api.bind(globals())
hub_api.bind(globals())
ROUTES = ROUTES + copilot_api.COPILOT_ROUTES + hub_api.HUB_ROUTES
COMPILED_ROUTES = [(method, re.compile(pattern), fn, auth, csrf) for method, pattern, fn, auth, csrf in ROUTES]


# --------------------------------------------------------------------------
# HTTP handler
# --------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = "EarnStudio"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    # -- low level helpers -------------------------------------------------
    def _origin_ok(self) -> bool:
        origin = self.headers.get("Origin")
        if not origin:
            return True
        host = self.headers.get("Host", "")
        try:
            return urllib.parse.urlsplit(origin).netloc.lower() == host.lower()
        except ValueError:
            return False

    def _send_bytes(self, data: bytes, content_type: str, status: int = 200,
                    extra_headers=None, cache: str = "no-store", csp: str | None = None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Content-Security-Policy", csp or CSP)
        for key, value in (extra_headers or []):
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _send_json(self, obj, status: int = 200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send_bytes(data, "application/json; charset=utf-8", status)

    def _set_session_cookie(self, token: str):
        self._pending_cookie = (
            f"es_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={storage.SESSION_TTL_SECONDS}"
        )

    def _clear_session_cookie(self):
        self._pending_cookie = "es_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"

    # -- request parsing ---------------------------------------------------
    def _read_json_body(self):
        raw_length = self.headers.get("Content-Length")
        try:
            length = int(raw_length or 0)
        except ValueError:
            self.close_connection = True
            raise ApiError("Invalid request.", 400)
        if length < 0:
            self.close_connection = True
            raise ApiError("Invalid request.", 400)
        if length > MAX_BODY_BYTES:
            self.close_connection = True
            raise ApiError("Request is too large.", 413)
        if length == 0:
            return {}
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            self.close_connection = True
            raise ApiError("Content-Type must be application/json.", 415)
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.close_connection = True
            raise ApiError("Invalid JSON body.", 400)
        if not isinstance(data, dict):
            self.close_connection = True
            raise ApiError("JSON body must be an object.", 400)
        return data

    def _current_session(self):
        raw_cookie = self.headers.get("Cookie") or ""
        try:
            jar = http_cookies.SimpleCookie(raw_cookie)
        except http_cookies.CookieError:
            return None
        morsel = jar.get("es_session")
        if not morsel or not morsel.value:
            return None
        return storage.get_session(morsel.value)

    def _serve_static(self, path: str):
        filename, content_type = STATIC_FILES[path]
        file_path = (STATIC_DIR / filename).resolve()
        if not file_path.is_file() or file_path.parent != STATIC_DIR.resolve():
            raise ApiError("Not found.", 404)
        data = file_path.read_bytes()
        cache = "no-store" if filename.endswith(".html") else "no-cache"
        self._send_bytes(data, content_type, cache=cache)

    def _serve_copilot_ui(self, rel: str):
        """Serve the merged Job Copilot single-page UI from static/copilot/ (whitelisted files only)."""
        allowed = {
            "": ("index.html", "text/html; charset=utf-8"),
            "index.html": ("index.html", "text/html; charset=utf-8"),
            "style.css": ("style.css", "text/css; charset=utf-8"),
            "content.js": ("content.js", "application/javascript; charset=utf-8"),
            "prompts.js": ("prompts.js", "application/javascript; charset=utf-8"),
            "app-core.js": ("app-core.js", "application/javascript; charset=utf-8"),
            "app-money.js": ("app-money.js", "application/javascript; charset=utf-8"),
            "app-more.js": ("app-more.js", "application/javascript; charset=utf-8"),
        }
        if rel not in allowed:
            raise ApiError("Not found.", 404)
        filename, content_type = allowed[rel]
        base = (STATIC_DIR / "copilot").resolve()
        file_path = (base / filename).resolve()
        if not file_path.is_file() or file_path.parent != base:
            raise ApiError("Not found.", 404)
        data = file_path.read_bytes()
        cache = "no-store" if filename.endswith(".html") else "no-cache"
        self._send_bytes(data, content_type, cache=cache)

    def _serve_store(self, path: str):
        """Read-only storefront preview at /store/ (static files only; no secrets, no traversal)."""
        if path == "/store":
            self._send_bytes(b"", "text/plain; charset=utf-8", status=302,
                             extra_headers=[("Location", "/store/")])
            return
        rel = path[len("/store/"):]
        if not rel or rel.endswith("/"):
            rel += "index.html"
        parts = rel.split("/")
        if "\\" in rel or "\x00" in rel or any(
            not p or p in (".", "..") or p.startswith(".") for p in parts
        ):
            raise ApiError("Not found.", 404)
        filename = parts[-1]
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        content_type = copilot_api.STORE_CONTENT_TYPES.get(ext)
        if not content_type:
            raise ApiError("Not found.", 404)
        if filename.lower() in ("products.json", "config.json"):
            raise ApiError("Not found.", 404)
        site_root = Path(copilot_api.STORE_SITE_DIR).resolve()
        target = (site_root / rel).resolve()
        try:
            target.relative_to(site_root)
        except ValueError:
            raise ApiError("Not found.", 404)
        if not target.is_file():
            raise ApiError("Not found.", 404)
        self._send_bytes(target.read_bytes(), content_type, cache="no-store",
                         csp=copilot_api.STORE_CSP)

    # -- dispatch ----------------------------------------------------------
    def _dispatch(self, method: str):
        self._pending_cookie = None
        try:
            path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
            if method in ("GET", "HEAD") and path in STATIC_FILES:
                self._serve_static(path)
                return
            if method in ("GET", "HEAD") and (path == "/store" or path.startswith("/store/")):
                self._serve_store(path)
                return
            if method in ("GET", "HEAD") and (path == "/copilot" or path.startswith("/copilot/")):
                self._serve_copilot_ui(path[len("/copilot/"):] if path.startswith("/copilot/") else "")
                return
            if not path.startswith("/api/") and not path.startswith("/bookstudio-asset/"):
                raise ApiError("Not found.", 404)
            if method in ("POST", "PUT", "PATCH", "DELETE") and not self._origin_ok():
                raise ApiError("Cross-origin request blocked.", 403)

            body = {}
            if method in ("POST", "PUT", "PATCH", "DELETE"):
                body = self._read_json_body()

            session = self._current_session()
            for route_method, pattern, fn, auth_required, csrf_required in COMPILED_ROUTES:
                if route_method != method:
                    continue
                match = pattern.match(path)
                if not match:
                    continue
                if auth_required and not session:
                    raise ApiError("Please sign in.", 401)
                if csrf_required and method != "GET":
                    token = self.headers.get("X-CSRF-Token", "")
                    if not token or not hmac.compare_digest(token, session["csrf"]):
                        raise ApiError("Security token missing or invalid. Refresh the page and try again.", 403)
                fn(self, match, body, session)
                return
            raise ApiError("Not found.", 404)
        except ApiError as exc:
            self._send_json({"error": str(exc)}, exc.status)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:  # noqa: BLE001 - never leak internals to the client
            print(f"[error] {method} {self.path}: {type(exc).__name__}: {exc}", file=sys.stderr)
            try:
                self._send_json({"error": "Something went wrong on the server."}, 500)
            except OSError:
                pass

    def end_headers(self):
        pending = getattr(self, "_pending_cookie", None)
        if pending:
            self.send_header("Set-Cookie", pending)
            self._pending_cookie = None
        super().end_headers()

    def do_GET(self):
        self._dispatch("GET")

    def do_HEAD(self):
        self._dispatch("HEAD")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def log_message(self, fmt, *args):  # keep console quiet; errors are printed explicitly
        return


class EarnServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    parser = argparse.ArgumentParser(description="EarnStudio local server")
    parser.add_argument("--port", type=int, default=int(os.environ.get("EARNSTUDIO_PORT", DEFAULT_PORT)))
    parser.add_argument("--lan", action="store_true",
                        help="Allow other devices on your local Wi-Fi to connect (only on trusted networks)")
    parser.add_argument("--host", default=None,
                        help="Bind to one specific IP address instead (e.g. your Tailscale IP 100.x.y.z, "
                             "or 127.0.0.1). Safer than --lan when using Tailscale.")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the browser automatically")
    parser.add_argument("--no-copilot-worker", action="store_true",
                        help="Do not start the advisory Job Copilot task worker (/api/agent-tasks)")
    parser.add_argument("--copilot-worker", action="store_true",
                        help="Start the advisory Job Copilot task worker (/api/agent-tasks)")
    args = parser.parse_args()

    storage.init_db()
    agent_workers.init_db()
    copilot_api.init_state()
    if args.copilot_worker and not args.no_copilot_worker:
        copilot_api.start_worker()
        print("Job Copilot advisory worker: ON (only drafts text; owner approves everything)")
    if agent_workers.worker_on():
        agent_workers.start_background()
        print("Agent Team background worker: ON (queued tasks will be produced automatically)")
    host = args.host or ("0.0.0.0" if args.lan else "127.0.0.1")
    try:
        server = EarnServer((host, args.port), Handler)
    except OSError as exc:
        print(f"Could not start on {host}:{args.port}: {exc}")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{args.port}/api/status", timeout=2) as resp:
                info = json.loads(resp.read().decode("utf-8"))
            if info.get("app") == "EarnStudio":
                print(f"EarnStudio is already running: http://127.0.0.1:{args.port}")
                print("Opening it in your browser. Close the other server window to stop it.")
                if not args.no_browser:
                    webbrowser.open(f"http://127.0.0.1:{args.port}")
                return
        except Exception:
            pass
        print("Tip: another program may be using this port. Try: python app.py --port 8766")
        sys.exit(1)

    local_host = "127.0.0.1" if host in ("0.0.0.0", "::", "127.0.0.1") else host
    url = f"http://{local_host}:{args.port}"
    print("EarnStudio is running")
    print(f"  Open in browser: {url}")
    if args.lan and not args.host:
        print(f"  LAN mode ON - devices on this Wi-Fi can open http://<this-PC-IP>:{args.port}")
        print("  Only use LAN mode on a trusted network.")
    elif args.host and host not in ("127.0.0.1",):
        print(f"  Bound ONLY to {host}:{args.port} - reachable from that private network (e.g. Tailscale),")
        print("  not from other Wi-Fi devices. Keep the tunnel/VPN app running.")
    print("  Press Ctrl+C to stop. Data is saved on this computer.")
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped. Your data is saved in ./data/earnstudio.db")
    finally:
        copilot_api.stop_worker()
        server.server_close()


if __name__ == "__main__":
    main()
