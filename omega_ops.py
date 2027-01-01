"""OMEGA Studio backend for EarnStudio.

Pure Python backend with:
  - Runbooks: built-in ops runbooks sourced from repo docs (owner-only steps marked).
  - OmegaBrowser: guarded CDP bridge for browser tasks (real Chrome DevTools Protocol
    over WebSocket). Fixed port 9334 + dedicated profile folder, URL allowlist,
    plan -> owner approval -> execute (TTL 180 s, single use), audit log.
  - Pure helper functions (URL validation, sensitive label detection,
    owner-only target detection) so they are unit-testable without a browser.

Honest limits:
  - OMEGA never logs in to any site, never types passwords/OTP/card/bank/UPI/Aadhaar/PAN,
    and never clicks Pay / Checkout / Place order / Delete account / Verify identity.
  - The owner signs in once in the OMEGA browser window; the dedicated profile keeps
    that session local to this PC.
  - Only http/https URLs on the business allowlist (plus localhost) can be opened.

Keep everything stdlib-first; websocket-client is used only when present and only
for talking to the local browser's CDP socket.
"""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# Module constants & paths
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
# Tests point EARNSTUDIO_DATA at a temp folder (same env var storage.py uses).
DATA_DIR = Path(os.environ.get("EARNSTUDIO_DATA", str(BASE_DIR / "data")))
BROWSER_DIR = DATA_DIR / "omega"
RUNBOOKS_STATE_FILE = BROWSER_DIR / "runbooks_state.json"
AUDIT_LOG_FILE = BROWSER_DIR / "audit.jsonl"
SCREENSHOT_DIR = BROWSER_DIR / "screenshots"
PROFILE_DIR = BROWSER_DIR / "browser_profile"
# Read-only Agents Hub snapshot (lives outside EarnStudio; never written by this module).
HUB_FILE = BASE_DIR.parent / "Anand" / "agents" / "web_data.json"


RUNBOOKS = {
    "rb-001": {
        "id": "rb-001",
        "title": "Publish pay page + portfolio to GitHub Pages",
        "category": "deploy",
        "summary": "Upload Portfolio index.html, pay.html and pay-qr.png via the repo's GitHub web UI; verify the public URL; all owner-only upload clicks.",
        "guardrails": [
            "Never upload client websites (Fiverr/Upwork buyers) or marketplace order pages.",
            "Only the owner's own Portfolio folder may be uploaded; UPI/QR values stay local.",
            "GitHub Pages publish is an explicit owner-approval step.",
        ],
        "steps": [
            {
                "id": "s-001",
                "text": "Upload Portfolio\\index.html to the GitHub repo (GitHub web UI).",
                "owner_only": True,
                "verify": "Check the public GitHub Pages URL returns 200 and contains the pay-link marker.",
            },
            {
                "id": "s-002",
                "text": "Upload Portfolio\\pay.html to the GitHub repo (GitHub web UI).",
                "owner_only": True,
                "verify": "Check the file exists at the public URL and the marker comment is present.",
            },
            {
                "id": "s-003",
                "text": "Upload Portfolio\\pay-qr.png to the GitHub repo (GitHub web UI).",
                "owner_only": True,
                "verify": "Check the image is accessible at the public URL.",
            },
            {
                "id": "s-004",
                "text": "Verify the public pay page URL renders the QR and UPI ID correctly.",
                "owner_only": True,
                "verify": "Open the public URL in a browser and confirm the UPI ID and QR image appear.",
            },
        ],
    },
    "rb-002": {
        "id": "rb-002",
        "title": "Publish extra Fiverr gigs from drafts",
        "category": "publish",
        "summary": "Source: Anand\\agents\\output\\revenue-sprint\\fiverr-gig-drafts.md + live gig URL from registry; note Fiverr only allows limited active gigs and drafts need owner review.",
        "guardrails": [
            "Never post to Fiverr on behalf of the owner.",
            "Drafts are owner-reviewed only; the owner clicks Publish.",
            "Fiverr limits the number of active gigs; keep within limits.",
            "No links, email, phone, UPI/QR, payment detail or off-platform contact in gig text.",
        ],
        "steps": [
            {
                "id": "s-010",
                "text": "Review the 3 extra gig drafts in Anand\\agents\\output\\revenue-sprint\\fiverr-gig-drafts.md.",
                "owner_only": True,
                "verify": "Read each gig draft; confirm all text is honest (no fake reviews/clients/income).",
            },
            {
                "id": "s-011",
                "text": "Edit drafts as needed (owner edits prices, delivery days, scope).",
                "owner_only": True,
                "verify": "Only the owner modifies the draft content.",
            },
            {
                "id": "s-012",
                "text": "Open Fiverr seller panel and publish each gig after owner review.",
                "owner_only": True,
                "verify": "Owner clicks Publish on each gig; verify gig appears under ACTIVE.",
            },
        ],
    },
    "rb-003": {
        "id": "rb-003",
        "title": "Gumroad resume pack",
        "category": "publish",
        "summary": "The resume pack was built by del-003 Passive Income Worker (3 templates + README + Gumroad listing draft). Owner creates Gumroad account and publishes.",
        "guardrails": [
            "Never create or edit a Gumroad account on behalf of the owner.",
            "Owner approves every listing, price and publish click.",
            "No income promises or 'get rich' claims in any listing.",
        ],
        "steps": [
            {
                "id": "s-020",
                "text": "Review the resume pack built by the Passive Income Worker: 3 HTML/CSS templates, README.txt, gumroad_listing_draft.md, previews.",
                "owner_only": True,
                "verify": "Check all template files exist and are honest (no fake badges/income).",
            },
            {
                "id": "s-021",
                "text": "Create / log in to your Gumroad account (owner only).",
                "owner_only": True,
                "verify": "Owner manages their own Gumroad credentials; OMEGA never touches passwords.",
            },
            {
                "id": "s-022",
                "text": "Upload the resume pack ZIP and set price/publication details on Gumroad (owner only).",
                "owner_only": True,
                "verify": "Owner sets the price, description and publishes the listing.",
            },
        ],
    },
    "rb-004": {
        "id": "rb-004",
        "title": "Etsy shop opening",
        "category": "setup",
        "summary": "Prepare Etsy shop: digital download listings, shop branding, payment setup. Etsy fees and ID verification handled by owner.",
        "guardrails": [
            "Never log in to Etsy on behalf of the owner.",
            "Shop creation, ID verification and payment setup are owner-only.",
            "Etsy allows only handmade, vintage or craft-supply items - generic dropshipping is NOT allowed.",
            "All pricing, tags and descriptions are owner-approved.",
        ],
        "steps": [
            {
                "id": "s-030",
                "text": "Plan Etsy shop name, branding and policy documents (owner only).",
                "owner_only": True,
                "verify": "Owner defines the shop name, visuals and policies.",
            },
            {
                "id": "s-031",
                "text": "Create / log in to Etsy seller account (owner only).",
                "owner_only": True,
                "verify": "Owner manages their own Etsy credentials; OMEGA never stores passwords.",
            },
            {
                "id": "s-032",
                "text": "Upload first digital listing with descriptions, 13 tags and prices (owner only).",
                "owner_only": True,
                "verify": "Owner uploads the file, sets the price and publishes the listing.",
            },
        ],
    },
    "rb-005": {
        "id": "rb-005",
        "title": "KDP upload (blocked until phone available)",
        "category": "blocked",
        "summary": "KDP identity verification needs a phone with a camera. Paused — no phone available yet. Content generation, cover/interior prep and listing drafts are ready from Book-Studio.",
        "guardrails": [
            "KDP is paused until the owner obtains a phone for identity verification.",
            "No KDP login or upload attempted by OMEGA.",
            "Content stays in EarnStudio\\bookstudio\\ ready for when phone is available.",
        ],
        "steps": [
            {
                "id": "s-040",
                "text": "Verify KDP is blocked — no phone available for identity verification.",
                "owner_only": True,
                "verify": "Check that the KDP upload step is marked blocked and no action is taken.",
            },
            {
                "id": "s-041",
                "text": "Wait until a phone is available, then re-run this runbook.",
                "owner_only": True,
                "verify": "Owner decides when to proceed; OMEGA does not auto-proceed.",
            },
        ],
    },
    "rb-006": {
        "id": "rb-006",
        "title": "Upwork profile/tax-ID step",
        "category": "setup",
        "summary": "Upwork profile completion and tax-ID step. Owner handles all account logins, verification and final submissions.",
        "guardrails": [
            "Never log in to Upwork on behalf of the owner.",
            "Profile completion and tax-ID entry are owner-only actions.",
            "Never upload ID documents or bank details via automation.",
        ],
        "steps": [
            {
                "id": "s-050",
                "text": "Review Upwork profile requirements and tax-ID requirements (owner only).",
                "owner_only": True,
                "verify": "Owner reads the official Upwork pages; OMEGA only shows the guardrails.",
            },
            {
                "id": "s-051",
                "text": "Complete profile and tax-ID entry in Upwork (owner only).",
                "owner_only": True,
                "verify": "Owner logs in and fills the forms; OMEGA never types passwords/OTPs/2FA.",
            },
        ],
    },
    "rb-007": {
        "id": "rb-007",
        "title": "Google Search Console sitemap recheck",
        "category": "seo",
        "summary": "Submit sitemap to Google Search Console for the portfolio site. Owner logs in to GSC manually.",
        "guardrails": [
            "Never log in to Google Search Console on behalf of the owner.",
            "Sitemap submission is an owner-approval gated step.",
            "No automated ranking guarantees are made.",
        ],
        "steps": [
            {
                "id": "s-060",
                "text": "Obtain the portfolio sitemap URL (based on the GitHub Pages public URL).",
                "owner_only": False,
                "verify": "OMEGA can compute the sitemap URL from the repo structure.",
            },
            {
                "id": "s-061",
                "text": "Log in to Google Search Console (owner only) and submit the sitemap.",
                "owner_only": True,
                "verify": "Owner logs in to GSC and submits the sitemap URL.",
            },
            {
                "id": "s-062",
                "text": "Check GSC indexing status after sitemap submission (owner only).",
                "owner_only": True,
                "verify": "Owner checks the GSC dashboard for indexing results.",
            },
        ],
    },
    "rb-008": {
        "id": "rb-008",
        "title": "Deploy the Portfolio pay page (GitHub Pages / Netlify)",
        "category": "deploy",
        "summary": "Stage Portfolio index.html, pay.html and pay-qr.png with the Deploy Kit, then the owner uploads them to GitHub Pages or Netlify by hand. OMEGA only stages a folder and can open the allowed site in the OMEGA browser; it never publishes.",
        "guardrails": [
            "OMEGA never uploads or publishes; the owner uploads/publishes via the host's site UI.",
            "Only the allowlisted Portfolio files (index.html, pay.html, pay-qr.png) are staged in the deploy kit.",
            "Never stage database, key, token or password-looking files for upload.",
            "Publish is an explicit owner-only step on GitHub Pages / Netlify.",
        ],
        "steps": [
            {
                "id": "s-070",
                "text": "Check the Portfolio files with Deploy Kit preflight (Check files for slug 'portfolio').",
                "owner_only": False,
                "verify": "Preflight reports index.html, pay.html and pay-qr.png present with sizes; no file contents are shown.",
            },
            {
                "id": "s-071",
                "text": "Build the deploy kit to stage copies of the Portfolio files under data/omega/deploy-kit/portfolio.",
                "owner_only": False,
                "verify": "The kit folder contains the copied files plus DEPLOY-NOTES.txt with the honest upload reminder.",
            },
            {
                "id": "s-072",
                "text": "Owner uploads index.html, pay.html and pay-qr.png from the deploy kit to GitHub Pages or Netlify via the site UI.",
                "owner_only": True,
                "verify": "Owner completes the upload/publish on the host; OMEGA does not upload or publish for them.",
            },
            {
                "id": "s-073",
                "text": "Open the public pay page and verify the pay link and QR image render correctly.",
                "owner_only": False,
                "verify": "The public pay page loads and shows the pay link and QR image as expected.",
            },
            {
                "id": "s-074",
                "text": "Mark this step done once the owner confirms the public pay page works.",
                "owner_only": False,
                "verify": "Owner confirms the live page works before the step is marked done.",
            },
        ],
    },
    "rb-009": {
        "id": "rb-009",
        "title": "Deploy an Agents Hub agent spec to repo + site",
        "category": "deploy",
        "summary": "Check Agents Hub status for the agent spec, stage a deploy kit for the chosen slug (for example 'resume-pack'), the owner uploads the staged spec/site files to the repo and publishes the site by hand, then verify the live URL and update hub status. OMEGA never auto-publishes.",
        "guardrails": [
            "OMEGA never auto-publishes; the owner publishes on the allowed host via its site UI.",
            "Only allowlisted static files for the chosen deploy slug are staged; no secrets or data files.",
            "Verify the live URL before updating hub status, and only after the owner confirms.",
            "No client or marketplace pages are deployed by this runbook.",
        ],
        "steps": [
            {
                "id": "s-080",
                "text": "Check Agents Hub status to confirm which agent / static site is ready to deploy.",
                "owner_only": False,
                "verify": "Hub status shows the chosen site/agent and its current state.",
            },
            {
                "id": "s-081",
                "text": "Stage the deploy kit for the site with the Deploy Kit (Build deploy kit for the chosen slug).",
                "owner_only": False,
                "verify": "The kit folder under data/omega/deploy-kit contains the allowlisted copies plus DEPLOY-NOTES.txt.",
            },
            {
                "id": "s-082",
                "text": "Owner uploads the staged spec/site files to the repo and publishes the site (GitHub Pages etc.) via the host's site UI.",
                "owner_only": True,
                "verify": "Owner completes upload/publish on the host; OMEGA does not publish for them.",
            },
            {
                "id": "s-083",
                "text": "Verify the live URL renders the deployed site correctly.",
                "owner_only": False,
                "verify": "The live URL loads and shows the expected page content.",
            },
            {
                "id": "s-084",
                "text": "Update the hub status once the owner confirms the live site works, then mark this step done.",
                "owner_only": True,
                "verify": "Hub status reflects the verified live URL after owner confirmation.",
            },
        ],
    },
}


# ---------------------------------------------------------------------------
# Helper: URL validation & allowlist
# ---------------------------------------------------------------------------

# Only these hosts can be opened or driven by the OMEGA browser bridge.
# Everything else is refused (no arbitrary web browsing through the bridge).
ALLOWED_HOSTS = frozenset({
    # local
    "127.0.0.1", "localhost", "::1",
    # owner's publishing / freelance sites
    "github.com", "www.github.com",
    "kdp.amazon.com", "sellercentral.amazon.com",
    "www.amazon.in", "www.amazon.com", "amazon.in", "amazon.com",
    "etsy.com", "www.etsy.com",
    "fiverr.com", "www.fiverr.com",
    "upwork.com", "www.upwork.com",
    "gumroad.com", "www.gumroad.com",
    "search.google.com",
})
ALLOWED_SUFFIXES = (".github.io",)  # owner's GitHub Pages (Portfolio)


def validate_url(url) -> bool:
    """Return True only for http/https URLs on the business allowlist or localhost.

    Pure function - no network, no browser, no side effects.
    Rejects credentials in the URL (user:pass@host) and whitespace/control chars.
    """
    if not isinstance(url, str):
        return False
    url = url.strip()
    if not url or len(url) > 2048:
        return False
    if any(ch.isspace() or ord(ch) < 32 for ch in url):
        return False
    try:
        parsed = urllib.parse.urlsplit(url)
        host = (parsed.hostname or "").lower().rstrip(".")
    except ValueError:
        return False
    if parsed.scheme.lower() not in ("http", "https"):
        return False
    if parsed.username or parsed.password:
        return False
    if not host:
        return False
    if host in ALLOWED_HOSTS:
        return True
    for suffix in ALLOWED_SUFFIXES:
        if host.endswith(suffix) and len(host) > len(suffix):
            return True
    return False


# ---------------------------------------------------------------------------
# Helper: sensitive label / owner-only target detection
# ---------------------------------------------------------------------------

PASSWORD_LIKE_RE = re.compile(
    r"(?i)\b(password|passcode|passphrase|secret|api[\s_-]?key|auth[\s_-]?token|access[\s_-]?token)\b"
)
CREDENTIAL_LIKE_RE = re.compile(
    r"(?i)(\botp\b|\bone[\s_-]?time[\s_-]?(code|password|pin)?\b|\bpin\b|\bcvv\b|\bcvc\b|"
    r"\bcard\s*(number|no\.?|details)?\b|\bexpiry\b|\baccount\s*(number|no\.?)\b|\bifsc\b|"
    r"\bupi\b|\baadhaar\b|\baadhar\b|\bpan\b|\bpassport\b|\bbank\b|\bkyc\b)"
)
PAY_CHECKOUT_LIKE_RE = re.compile(
    r"(?i)(\bplace[\s_-]?order\b|\bcheckout\b|\bbuy\b|\bconfirm[\s_-]?payment\b|\bpay\b|"
    r"\bsubmit[\s_-]?order\b|\bdelete[\s_-]?account\b|\bupload[\s_-]?id\b|"
    r"\bverify[\s_-]?identity\b|\bpurchase\b|\bwithdraw\b)"
)


def is_sensitive_label(text) -> bool:
    """Return True if text looks like a password / OTP / card / bank / ID / pay field."""
    if not isinstance(text, str) or not text.strip():
        return False
    return bool(
        PASSWORD_LIKE_RE.search(text)
        or CREDENTIAL_LIKE_RE.search(text)
        or PAY_CHECKOUT_LIKE_RE.search(text)
    )


# Actions that stay owner-only in the browser (OMEGA refuses them even with approval).
OWNER_ONLY_RE = re.compile(
    r"(?i)(\bpay\b|\bpayment|\bcheckout\b|\bplace\s+(an\s+)?order\b|\bsubmit\s+order\b|"
    r"\bbuy\b|\bpurchase\b|\bdelete\b|\bremove\s+account\b|\bconfirm\s+payment\b|\bwithdraw\b|"
    r"\bsave\s+password\b|\bverify\s+identity\b|\bidentity\s+verification\b|\bupload\s+(your\s+)?id\b|"
    r"\bkyc\b|\bpublish\b|\bsign\s*in\b|\blog\s*in\b|\bsign\s*up\b|\bcreate\s+(an\s+)?account\b|"
    r"\bconnect\s+bank\b|\blink\s+(a\s+)?(bank|account)\b|\bpay\s+now\b)"
)


def is_owner_only_target(text) -> bool:
    """Return True if the click/type target is an owner-only action."""
    if not isinstance(text, str) or not text.strip():
        return False
    return bool(OWNER_ONLY_RE.search(text))


# ---------------------------------------------------------------------------
# Small file helpers (atomic writes, lazy folder creation)
# ---------------------------------------------------------------------------

def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ensure_dir(path: Path) -> None:
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass


def _write_text_atomic(path: Path, text: str) -> None:
    _ensure_dir(path.parent)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


# ---------------------------------------------------------------------------
# Audit log (JSONL)
# ---------------------------------------------------------------------------

AUDIT_MAX_STRING = 200
_AUDIT_LOCK = threading.Lock()


def _audit(event: str, **fields) -> None:
    """Append one audit entry. Never pass secrets or typed text here."""
    entry = {"timestamp": _now_iso(), "event": event}
    for key, value in fields.items():
        if isinstance(value, str):
            entry[key] = value[:AUDIT_MAX_STRING]
        elif isinstance(value, (int, float, bool)) or value is None:
            entry[key] = value
        else:
            entry[key] = str(value)[:AUDIT_MAX_STRING]
    line = json.dumps(entry, ensure_ascii=False)
    with _AUDIT_LOCK:
        try:
            _ensure_dir(AUDIT_LOG_FILE.parent)
            with open(AUDIT_LOG_FILE, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except OSError:
            pass


def get_audit_tail(limit: int = 25) -> list:
    """Return the most recent audit entries (oldest first within the tail)."""
    try:
        lines = AUDIT_LOG_FILE.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for line in lines[-max(1, int(limit)):]:
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out


# ---------------------------------------------------------------------------
# Runbook state (atomic JSON read/write; note length capped)
# ---------------------------------------------------------------------------

STEP_STATUSES = ("todo", "doing", "done", "blocked")
NOTE_MAX = 220


def _sanitize_note(note) -> str:
    if not isinstance(note, str):
        return ""
    return note.strip()[:NOTE_MAX]


def _read_runbooks_state() -> dict:
    try:
        if RUNBOOKS_STATE_FILE.is_file():
            data = json.loads(RUNBOOKS_STATE_FILE.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def _write_runbooks_state(state: dict) -> None:
    clean = {}
    for key, value in state.items():
        if not isinstance(value, dict):
            continue
        status = value.get("status", "todo")
        clean[str(key)] = {
            "status": status if status in STEP_STATUSES else "todo",
            "note": _sanitize_note(value.get("note", "")),
        }
    _write_text_atomic(RUNBOOKS_STATE_FILE, json.dumps(clean, ensure_ascii=False, indent=2) + "\n")


def _enrich_runbook(runbook_id: str) -> dict | None:
    rb = RUNBOOKS.get(runbook_id)
    if rb is None:
        return None
    state = _read_runbooks_state()
    out = dict(rb)
    steps = []
    for step in rb["steps"]:
        entry = state.get(f"{runbook_id}:{step['id']}", {})
        merged = dict(step)
        status = entry.get("status", "todo")
        merged["status"] = status if status in STEP_STATUSES else "todo"
        merged["note"] = _sanitize_note(entry.get("note", ""))
        steps.append(merged)
    out["steps"] = steps
    return out


def get_runbooks() -> dict:
    """Return every runbook, with each step's saved status/note merged in."""
    return {rb_id: _enrich_runbook(rb_id) for rb_id in RUNBOOKS}


def get_runbook(runbook_id: str) -> dict | None:
    """Return one runbook (with statuses) or None."""
    return _enrich_runbook(runbook_id)


def get_runbook_steps(runbook_id: str) -> list | None:
    rb = _enrich_runbook(runbook_id)
    return None if rb is None else rb["steps"]


def update_step_status(runbook_id: str, step_id: str, status: str, note=None) -> bool:
    """Save the status (and optional note) of one step. Returns False if invalid."""
    rb = RUNBOOKS.get(runbook_id)
    if rb is None or status not in STEP_STATUSES:
        return False
    if not any(step["id"] == step_id for step in rb["steps"]):
        return False
    state = _read_runbooks_state()
    key = f"{runbook_id}:{step_id}"
    entry = state.get(key, {"status": "todo", "note": ""})
    entry["status"] = status
    if note is not None:
        entry["note"] = _sanitize_note(note)
    state[key] = {"status": entry["status"], "note": _sanitize_note(entry.get("note", ""))}
    _write_runbooks_state(state)
    _audit("step_status", runbook_id=runbook_id, step_id=step_id, status=status)
    return True


def get_step_status(runbook_id: str, step_id: str) -> dict:
    state = _read_runbooks_state()
    return state.get(f"{runbook_id}:{step_id}", {"status": "todo", "note": ""})


def get_all_step_statuses(runbook_id: str) -> dict:
    state = _read_runbooks_state()
    prefix = f"{runbook_id}:"
    return {key[len(prefix):]: value for key, value in state.items() if key.startswith(prefix)}


def get_next_actions() -> list:
    """All steps not yet done, blocked/todo first."""
    actions = []
    for rb_id in RUNBOOKS:
        for step in _enrich_runbook(rb_id)["steps"]:
            if step["status"] != "done":
                actions.append({
                    "runbook_id": rb_id,
                    "step_id": step["id"],
                    "text": step["text"],
                    "status": step["status"],
                    "note": step["note"],
                    "owner_only": bool(step.get("owner_only")),
                })
    order = {"blocked": 0, "todo": 1, "doing": 2}
    actions.sort(key=lambda a: order.get(a["status"], 9))
    return actions


def init_runbooks_state() -> dict:
    """Create a state file with every step at 'todo' (fresh reset)."""
    state = {}
    for rb_id, rb in RUNBOOKS.items():
        for step in rb["steps"]:
            state[f"{rb_id}:{step['id']}"] = {"status": "todo", "note": ""}
    _write_runbooks_state(state)
    return state


# ---------------------------------------------------------------------------
# Chrome DevTools Protocol helpers (HTTP discovery + WebSocket evaluate)
# ---------------------------------------------------------------------------

def _cdp_http(port: int, path: str, method: str = "GET", timeout: float = 3.0):
    """Call a local CDP HTTP endpoint on 127.0.0.1:port and return parsed JSON."""
    req = urllib.request.Request(f"http://127.0.0.1:{int(port)}{path}", method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    return json.loads(raw.decode("utf-8")) if raw else None


def _cdp_call(ws_url: str, method: str, params: dict | None = None, timeout: float = 15.0) -> dict:
    """One CDP request/response over a short-lived WebSocket connection."""
    try:
        import websocket  # websocket-client (already installed locally)
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise RuntimeError("websocket-client is not installed; cannot talk to the browser.") from exc
    ws = websocket.create_connection(ws_url, timeout=timeout, suppress_origin=True)
    try:
        ws.send(json.dumps({"id": 1, "method": method, "params": params or {}}))
        deadline = time.time() + timeout
        while time.time() < deadline:
            raw = ws.recv()
            if not raw:
                break
            try:
                msg = json.loads(raw)
            except (TypeError, ValueError):
                continue
            if isinstance(msg, dict) and msg.get("id") == 1:
                if "error" in msg:
                    err = msg["error"]
                    raise RuntimeError(str(err.get("message", err)) if isinstance(err, dict) else str(err))
                result = msg.get("result", {})
                return result if isinstance(result, dict) else {}
        raise RuntimeError(f"CDP {method} timed out")
    finally:
        try:
            ws.close()
        except Exception:  # noqa: BLE001
            pass


def _cdp_eval(ws_url: str, expression: str, timeout: float = 10.0) -> dict:
    """Evaluate JavaScript in a tab (Runtime.evaluate, returnByValue)."""
    return _cdp_call(
        ws_url,
        "Runtime.evaluate",
        {"expression": expression, "returnByValue": True, "awaitPromise": True, "userGesture": True},
        timeout=timeout,
    )


def _norm_url(url: str) -> tuple:
    """Normalise a URL to (scheme, host, path) for 'same page?' comparisons."""
    try:
        parts = urllib.parse.urlsplit(url or "")
    except ValueError:
        return ("", "", "")
    return (parts.scheme.lower(), (parts.netloc or "").lower(), parts.path.rstrip("/") or "/")


# JS: pages where OMEGA refuses to click/type (login, payment, verification, KYC...).
SENSITIVE_PAGE_WORDS = (
    "login", "signin", "sign-in", "log-in", "auth", "authorize", "oauth",
    "verify", "verification", "otp", "two-factor", "2fa",
    "checkout", "payment", "payments", "billing", "pay", "payout", "payouts",
    "wallet", "bank", "kyc", "confirm", "password", "reset", "register",
    "signup", "sign-up", "create-account", "onboarding", "identity",
)

# JS: look for password / OTP / card / bank / UPI / Aadhaar / PAN fields on the page.
SENSITIVE_FIELD_JS = r"""
(() => {
  const FIELD_WORDS = /(password|passcode|passphrase|otp|one[-_ ]?time|cvv|cvc|card|aadhaar|aadhar|\bpan\b|upi|ifsc|account[-_ ]?(number|no)|bank|kyc|secret|\bpin\b)/i;
  const els = Array.from(document.querySelectorAll('input, textarea, select'));
  for (const el of els) {
    const type = (el.getAttribute('type') || '').toLowerCase();
    const ac = (el.getAttribute('autocomplete') || '').toLowerCase();
    const meta = [type, ac, el.getAttribute('name'), el.id, el.getAttribute('placeholder'), el.getAttribute('aria-label')].filter(Boolean).join(' | ');
    if (type === 'password' || ac.includes('password') || ac.includes('cc-') || ac.includes('one-time-code') || FIELD_WORDS.test(meta)) {
      return JSON.stringify({sensitive: true, hint: (el.getAttribute('name') || el.id || type || 'field').slice(0, 40)});
    }
  }
  return JSON.stringify({sensitive: false, hint: ''});
})()
"""

# JS: click an element by CSS selector or visible text. __TARGET__ is replaced with a JSON string.
CLICK_JS = r"""
(() => {
  const target = __TARGET__;
  const norm = (s) => (s || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const visible = (el) => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  let el = null;
  try { el = document.querySelector(target); } catch (e) { el = null; }
  if (el && (!visible(el) || (el.tagName === 'INPUT' && (el.getAttribute('type') || '').toLowerCase() === 'password'))) {
    return JSON.stringify({found: false, error: 'Target is hidden or is a password field. Nothing was clicked.'});
  }
  if (!el) {
    const t = norm(target);
    const els = Array.from(document.querySelectorAll('button, a, input[type=submit], input[type=button], [role=button], [role=tab], label, summary'));
    let hits = els.filter(e => visible(e) && norm(e.innerText || e.value || e.getAttribute('aria-label') || '') === t);
    if (!hits.length) hits = els.filter(e => visible(e) && norm(e.innerText || e.value || e.getAttribute('aria-label') || '').includes(t));
    hits.sort((a, b) => norm(a.innerText || a.value || '').length - norm(b.innerText || b.value || '').length);
    el = hits[0] || null;
  }
  if (!el) return JSON.stringify({found: false, error: 'Element not found on the page. Nothing was clicked.'});
  el.scrollIntoView({block: 'center'});
  el.click();
  return JSON.stringify({found: true, clicked: true, tag: el.tagName, text: norm(el.innerText || el.value || el.getAttribute('aria-label') || '').slice(0, 80)});
})()
"""

# JS: focus an input and set its value (never on a sensitive field). __TARGET__ / __VALUE__ replaced.
TYPE_JS = r"""
(() => {
  const target = __TARGET__;
  const value = __VALUE__;
  const norm = (s) => (s || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const isSensitive = (el) => {
    const type = (el.getAttribute('type') || '').toLowerCase();
    const ac = (el.getAttribute('autocomplete') || '').toLowerCase();
    const meta = [type, ac, el.getAttribute('name'), el.id, el.getAttribute('placeholder'), el.getAttribute('aria-label')].filter(Boolean).join(' ');
    const words = /(password|passcode|passphrase|otp|one[-_ ]?time|cvv|cvc|card|aadhaar|aadhar|\bpan\b|upi|ifsc|account[-_ ]?(number|no)|bank|kyc|secret|\bpin\b)/i;
    return type === 'password' || ac.includes('password') || ac.includes('cc-') || ac.includes('one-time-code') || words.test(meta);
  };
  let el = null;
  try { el = document.querySelector(target); } catch (e) { el = null; }
  if (!el) {
    const t = norm(target);
    const fields = Array.from(document.querySelectorAll('input, textarea, [contenteditable="true"]'));
    el = fields.find(e => {
      const label = (e.labels && e.labels[0]) ? e.labels[0].innerText : '';
      const meta = [e.getAttribute('name'), e.id, e.getAttribute('placeholder'), e.getAttribute('aria-label'), label].map(norm).join(' | ');
      return meta.includes(t);
    }) || null;
  }
  if (!el) return JSON.stringify({found: false, error: 'Input field not found on the page. Nothing was typed.'});
  if (isSensitive(el)) return JSON.stringify({found: false, refused: true, error: 'Refused: that is a password / OTP / card / bank / ID field. OMEGA never types into these.'});
  el.focus();
  if (el.isContentEditable) {
    el.innerText = value;
  } else {
    const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const desc = Object.getOwnPropertyDescriptor(proto, 'value');
    if (desc && desc.set) desc.set.call(el, value); else el.value = value;
  }
  el.dispatchEvent(new Event('input', {bubbles: true}));
  el.dispatchEvent(new Event('change', {bubbles: true}));
  return JSON.stringify({found: true, typed: true, tag: el.tagName});
})()
"""


# ---------------------------------------------------------------------------
# Plans (module-level so plan -> approve -> run works across HTTP requests)
# ---------------------------------------------------------------------------

PLAN_TTL_SECONDS = 180
MAX_TYPE_TEXT = 1000
_PLANS: dict = {}
_PLANS_LOCK = threading.Lock()


# ---------------------------------------------------------------------------
# OmegaBrowser: guarded CDP bridge
# ---------------------------------------------------------------------------

class OmegaBrowser:
    """Guarded browser bridge for the EarnStudio OMEGA Studio page.

    Fixed CDP port 9334 and a dedicated profile folder (never the owner's own
    browser or debug profile). Read-only actions: status, list_tabs, read_page,
    screenshot, open_url. Mutating actions (click, type) require a plan, owner
    approval within 180 s, run once, and are refused for owner-only / sensitive
    targets even with approval. Every action is written to the audit log.
    """

    DEFAULT_PORT = 9334

    def __init__(self, port: int | None = None):
        self.port = int(port or self.DEFAULT_PORT)
        self.profile_dir = PROFILE_DIR

    # ---- status ----

    def status(self) -> dict:
        """Return whether the OMEGA browser is reachable plus tabs, plans, audit."""
        tabs = self._page_tabs(timeout=0.4)
        running = tabs is not None
        public_tabs = [{"id": t["id"], "title": t["title"], "url": t["url"]} for t in (tabs or [])]
        now = time.time()
        pending = []
        with _PLANS_LOCK:
            for plan_id, plan in list(_PLANS.items()):
                if plan.get("used") or now - plan.get("created_at", 0) > PLAN_TTL_SECONDS:
                    _PLANS.pop(plan_id, None)
                    continue
                pending.append({
                    "plan_id": plan_id,
                    "action": plan["action"],
                    "tab_id": plan["tab_id"],
                    "url": plan["url"],
                    "target": plan["target"],
                    "expires_in": int(PLAN_TTL_SECONDS - (now - plan.get("created_at", 0))),
                })
        return {
            "running": running,
            "port": self.port,
            "profile_dir": str(self.profile_dir),
            "tabs": public_tabs,
            "pending_plans": sorted(pending, key=lambda p: p["expires_in"], reverse=True),
            "audit_tail": get_audit_tail(25),
        }

    # ---- CDP discovery ----

    def _page_tabs(self, timeout: float = 2.0) -> list | None:
        """Return page tabs from /json/list, or None when the browser is not reachable."""
        try:
            tabs = _cdp_http(self.port, "/json/list", timeout=timeout)
        except Exception:  # noqa: BLE001
            return None
        out = []
        if isinstance(tabs, list):
            for tab in tabs:
                if not isinstance(tab, dict) or tab.get("type") != "page":
                    continue
                out.append({
                    "id": str(tab.get("id", "")),
                    "title": str(tab.get("title", "")),
                    "url": str(tab.get("url", "")),
                    "ws_url": str(tab.get("webSocketDebuggerUrl") or ""),
                })
        return out

    def _find_tab(self, tab_id: str) -> dict | None:
        if not tab_id:
            return None
        for tab in self._page_tabs() or []:
            if tab["id"] == tab_id:
                return tab
        return None

    # ---- launch ----

    @staticmethod
    def _find_browser(browser: str | None = None) -> str | None:
        if browser:
            choice = str(browser).strip().strip('"')
            if len(choice) > 4 and os.path.isfile(choice) and choice.lower().endswith(".exe"):
                return choice
            names = {
                "edge": ("msedge.exe", "msedge"),
                "msedge": ("msedge.exe", "msedge"),
                "chrome": ("chrome.exe", "chrome"),
                "brave": ("brave.exe", "brave"),
                "chromium": ("chromium.exe", "chromium"),
            }
            for name in names.get(choice.lower(), ()):
                found = shutil.which(name)
                if found:
                    return found
            return None
        env = os.environ.get("OMEGA_BROWSER_PATH", "")
        if env and os.path.isfile(env):
            return env
        local = os.environ.get("LOCALAPPDATA", "")
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        candidates = [
            os.path.join(pf86, "Microsoft", "Edge", "Application", "msedge.exe"),
            os.path.join(pf, "Microsoft", "Edge", "Application", "msedge.exe"),
            os.path.join(pf, "Google", "Chrome", "Application", "chrome.exe"),
            os.path.join(pf86, "Google", "Chrome", "Application", "chrome.exe"),
            os.path.join(local, "Google", "Chrome", "Application", "chrome.exe") if local else "",
            os.path.join(local, "BraveSoftware", "Brave-Browser", "Application", "brave.exe") if local else "",
        ]
        for candidate in candidates:
            if candidate and os.path.isfile(candidate):
                return candidate
        for name in ("msedge", "chrome", "brave", "chromium"):
            found = shutil.which(name)
            if found:
                return found
        return None

    def launch(self, browser: str | None = None) -> dict:
        """Launch (or connect to) the OMEGA browser on port 9334 with its own profile."""
        tabs = self._page_tabs(timeout=1.0)
        if tabs is not None:
            return {
                "ok": True, "running": True, "already_running": True, "port": self.port,
                "tabs": [{"id": t["id"], "title": t["title"], "url": t["url"]} for t in tabs],
            }
        path = self._find_browser(browser)
        if not path:
            return {"ok": False, "running": False, "error": "No supported browser found (Edge, Chrome or Brave). Install one or pass its full path as browser."}
        _ensure_dir(self.profile_dir)
        cmd = [
            path,
            f"--remote-debugging-port={self.port}",
            f"--user-data-dir={self.profile_dir}",
            f"--remote-allow-origins=http://127.0.0.1:{self.port}",
            "--no-first-run",
            "--no-default-browser-check",
            "--window-size=1360,1000",
            "about:blank",
        ]
        kwargs = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        try:
            subprocess.Popen(cmd, **kwargs)
        except OSError as exc:
            return {"ok": False, "running": False, "error": f"Could not launch the browser: {exc}"}
        deadline = time.time() + 20
        while time.time() < deadline:
            tabs = self._page_tabs(timeout=1.0)
            if tabs is not None:
                _audit("browser_launch", port=self.port, browser=os.path.basename(path), already_running=False)
                return {
                    "ok": True, "running": True, "already_running": False, "port": self.port,
                    "tabs": [{"id": t["id"], "title": t["title"], "url": t["url"]} for t in tabs],
                }
            time.sleep(0.5)
        return {"ok": False, "running": False, "error": "Browser started but the CDP port 9334 did not answer within 20 seconds."}

    # ---- tabs ----

    def list_tabs(self) -> dict:
        tabs = self._page_tabs(timeout=1.0)
        if tabs is None:
            return {"ok": False, "running": False, "tabs": [], "error": "OMEGA browser is not running. Click Launch OMEGA Browser first."}
        return {
            "ok": True, "running": True,
            "tabs": [{"id": t["id"], "title": t["title"], "url": t["url"]} for t in tabs],
        }

    # ---- open URL (allowlist enforced) ----

    def open_url(self, url: str, tab_id: str | None = None) -> dict:
        url = (url or "").strip() if isinstance(url, str) else ""
        if not validate_url(url):
            _audit("open_url_refused", url=url[:AUDIT_MAX_STRING])
            return {"ok": False, "error": "URL refused: only http/https addresses on the allowlist (localhost and the owner's publishing sites) can be opened."}
        if self._page_tabs(timeout=1.0) is None:
            return {"ok": False, "error": "OMEGA browser is not running. Launch it first."}
        if tab_id:
            tab = self._find_tab(tab_id)
            if not tab or not tab.get("ws_url"):
                return {"ok": False, "error": "Tab not found. Refresh the tab list and try again."}
            try:
                _cdp_call(tab["ws_url"], "Page.navigate", {"url": url})
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": f"Navigation failed: {exc}"}
            _audit("open_url", url=url, tab_id=tab_id)
            return {"ok": True, "tab": {"id": tab_id, "title": tab["title"], "url": url}}
        try:
            quoted = urllib.parse.quote(url, safe="")
            req = urllib.request.Request(f"http://127.0.0.1:{self.port}/json/new?{quoted}", method="PUT")
            with urllib.request.urlopen(req, timeout=8) as resp:
                raw = resp.read()
            tab = json.loads(raw.decode("utf-8")) if raw else {}
            new_id = str(tab.get("id", "")) if isinstance(tab, dict) else ""
            _audit("open_url", url=url, tab_id=new_id)
            return {"ok": True, "tab": {"id": new_id, "title": str(tab.get("title", "")) if isinstance(tab, dict) else "", "url": url}}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": f"Could not open a new tab: {exc}"}

    # ---- read page (read-only) ----

    def read_page(self, tab_id: str) -> dict:
        tab = self._find_tab(tab_id)
        if not tab or not tab.get("ws_url"):
            return {"ok": False, "error": "Tab not found or OMEGA browser is not running."}
        if not validate_url(tab.get("url", "")):
            return {"ok": False, "error": "This tab is not on the allowlist; refusing to read it."}
        js = (
            "JSON.stringify({title: document.title, url: location.href, "
            "text: (document.body ? (document.body.innerText || '') : '').slice(0, 6000)})"
        )
        try:
            res = _cdp_eval(tab["ws_url"], js)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": f"Could not read the page: {exc}"}
        value = res.get("result", {}).get("value") if isinstance(res, dict) else None
        if not isinstance(value, str):
            return {"ok": False, "error": "The page returned no text. Try reloading the tab."}
        try:
            data = json.loads(value)
        except json.JSONDecodeError:
            return {"ok": False, "error": "The page returned an unexpected result."}
        text = str(data.get("text", ""))
        return {
            "ok": True,
            "tab_id": tab_id,
            "title": str(data.get("title", "")),
            "url": str(data.get("url", tab.get("url", ""))),
            "text": text,
            "snippet": text[:600],
        }

    # ---- screenshot (stays local) ----

    def screenshot(self, tab_id: str) -> dict:
        tab = self._find_tab(tab_id)
        if not tab or not tab.get("ws_url"):
            return {"ok": False, "error": "Tab not found or OMEGA browser is not running."}
        if not validate_url(tab.get("url", "")):
            return {"ok": False, "error": "This tab is not on the allowlist; refusing to capture it."}
        try:
            res = _cdp_call(tab["ws_url"], "Page.captureScreenshot", {"format": "png"})
            b64 = res.get("data") if isinstance(res, dict) else None
            if not isinstance(b64, str) or not b64:
                return {"ok": False, "error": "The browser returned no image data."}
            data = base64.b64decode(b64)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": f"Screenshot failed: {exc}"}
        _ensure_dir(SCREENSHOT_DIR)
        safe_tab = re.sub(r"[^A-Za-z0-9]", "", tab_id)[:6] or "tab"
        name = f"omega-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{safe_tab}.png"
        target = (SCREENSHOT_DIR / name).resolve()
        if target.parent != SCREENSHOT_DIR.resolve():
            return {"ok": False, "error": "Invalid screenshot path."}
        try:
            target.write_bytes(data)
        except OSError as exc:
            return {"ok": False, "error": f"Could not save the screenshot: {exc}"}
        _audit("screenshot", tab_id=tab_id, url=tab.get("url", ""), file=name)
        return {"ok": True, "tab_id": tab_id, "file": name, "url": f"/api/omega/screenshot/{name}", "bytes": len(data)}

    # ---- mutation guards ----

    @staticmethod
    def _sensitive_page_reason(url: str) -> str:
        try:
            parts = urllib.parse.urlsplit(url or "")
        except ValueError:
            return "URL could not be parsed."
        for segment in [s for s in parts.path.lower().split("/") if s]:
            for word in SENSITIVE_PAGE_WORDS:
                if segment == word or segment.startswith(word):
                    return f"URL path '/{segment}' looks like a login / payment / verification page. OMEGA does not click or type there; the owner does that step."
        query = (parts.query or "").lower()
        for word in ("otp", "password", "payment", "checkout", "token="):
            if word in query:
                return f"The URL query contains '{word}'. OMEGA does not click or type on that page."
        return ""

    def _mutation_block_reason(self, tab: dict) -> str:
        """Return '' if the tab is safe for a planned click/type, else the reason to refuse."""
        reason = self._sensitive_page_reason(tab.get("url", ""))
        if reason:
            return reason
        try:
            res = _cdp_eval(tab["ws_url"], SENSITIVE_FIELD_JS, timeout=8)
            value = res.get("result", {}).get("value") if isinstance(res, dict) else None
            if not isinstance(value, str):
                return "Could not inspect the page for password / OTP / card / ID fields, so OMEGA refuses to plan a mutating action here."
            info = json.loads(value)
        except Exception as exc:  # noqa: BLE001
            return f"Could not inspect the page for sensitive fields ({exc}), so OMEGA refuses to plan a mutating action here."
        if info.get("sensitive"):
            hint = info.get("hint") or "sensitive field"
            return f"This page has a password / OTP / card / bank / UPI / ID field ({hint}). OMEGA never clicks or types on such pages; the owner does that step."
        return ""

    def _add_plan(self, data: dict) -> dict:
        plan_id = f"{data['action']}-{uuid.uuid4().hex[:10]}"
        now = time.time()
        with _PLANS_LOCK:
            for key in [k for k, v in _PLANS.items() if v.get("used") or now - v.get("created_at", 0) > PLAN_TTL_SECONDS]:
                _PLANS.pop(key, None)
            _PLANS[plan_id] = {"plan_id": plan_id, "created_at": now, "used": False, **data}
        return {
            "plan_id": plan_id,
            "expires_in": PLAN_TTL_SECONDS,
            "note": "Plan saved; nothing has happened in the browser yet. Review it and press Approve & run within 3 minutes. A plan runs at most once.",
        }

    # ---- plan click ----

    def plan_click(self, tab_id: str, text_or_selector: str) -> dict:
        target = (text_or_selector or "").strip() if isinstance(text_or_selector, str) else ""
        if not target:
            return {"ok": False, "error": "Click target (button text or CSS selector) is required."}
        if len(target) > 200:
            return {"ok": False, "error": "Click target is too long (max 200 characters)."}
        tab = self._find_tab(tab_id)
        if not tab or not tab.get("ws_url"):
            return {"ok": False, "error": "Tab not found or OMEGA browser is not running."}
        if not validate_url(tab.get("url", "")):
            return {"ok": False, "error": "This tab is not on the allowlist."}
        if is_owner_only_target(target) or is_sensitive_label(target):
            _audit("plan_click_refused", tab_id=tab_id, url=tab.get("url", ""), target=target, reason="owner_only")
            return {
                "ok": False, "refused": True,
                "error": f"Refused: '{target}' is a pay / checkout / place order / delete / publish / verify / password action. Those are owner-only and OMEGA will not do them, even with approval.",
            }
        block = self._mutation_block_reason(tab)
        if block:
            _audit("plan_click_refused", tab_id=tab_id, url=tab.get("url", ""), target=target, reason="sensitive_page")
            return {"ok": False, "refused": True, "error": block}
        plan = self._add_plan({"action": "click", "tab_id": tab_id, "target": target, "url": tab.get("url", "")})
        _audit("plan_click", plan_id=plan["plan_id"], tab_id=tab_id, url=tab.get("url", ""), target=target)
        return {"ok": True, "action": "click", "tab_id": tab_id, "target": target, "url": tab.get("url", ""), **plan}

    # ---- plan type ----

    def plan_type(self, tab_id: str, label_or_selector: str, text: str = "") -> dict:
        label = (label_or_selector or "").strip() if isinstance(label_or_selector, str) else ""
        if not label:
            return {"ok": False, "error": "Field label or CSS selector is required."}
        if len(label) > 200:
            return {"ok": False, "error": "Field label is too long (max 200 characters)."}
        if text is None:
            text = ""
        if not isinstance(text, str):
            return {"ok": False, "error": "Text to type must be a string."}
        if len(text) > MAX_TYPE_TEXT:
            return {"ok": False, "error": f"Text is too long (max {MAX_TYPE_TEXT} characters)."}
        tab = self._find_tab(tab_id)
        if not tab or not tab.get("ws_url"):
            return {"ok": False, "error": "Tab not found or OMEGA browser is not running."}
        if not validate_url(tab.get("url", "")):
            return {"ok": False, "error": "This tab is not on the allowlist."}
        if is_owner_only_target(label) or is_sensitive_label(label):
            _audit("plan_type_refused", tab_id=tab_id, url=tab.get("url", ""), target=label, reason="owner_only")
            return {
                "ok": False, "refused": True,
                "error": f"Refused: '{label}' is a password / OTP / card / bank / UPI / Aadhaar / PAN / payment field. OMEGA never types into these.",
            }
        block = self._mutation_block_reason(tab)
        if block:
            _audit("plan_type_refused", tab_id=tab_id, url=tab.get("url", ""), target=label, reason="sensitive_page")
            return {"ok": False, "refused": True, "error": block}
        plan = self._add_plan({"action": "type", "tab_id": tab_id, "target": label, "text": text, "url": tab.get("url", "")})
        # Audit only the length, never the typed text.
        _audit("plan_type", plan_id=plan["plan_id"], tab_id=tab_id, url=tab.get("url", ""), target=label, text_length=len(text))
        return {
            "ok": True, "action": "type", "tab_id": tab_id, "target": label,
            "text_length": len(text), "url": tab.get("url", ""), **plan,
        }

    # ---- run plan (approval gate + replay guard + execute) ----

    def run_plan(self, plan_id: str, approved: bool = False) -> dict:
        plan_id = (plan_id or "").strip() if isinstance(plan_id, str) else ""
        now = time.time()
        with _PLANS_LOCK:
            plan = _PLANS.get(plan_id)
            if plan is None:
                return {"ok": False, "error": "Plan not found (it may have expired or already run). Create a new plan."}
            if plan.get("used"):
                return {"ok": False, "error": "This plan was already used. Plans run once (replay guard)."}
            if now - plan.get("created_at", 0) > PLAN_TTL_SECONDS:
                _PLANS.pop(plan_id, None)
                return {"ok": False, "error": "Plan expired (3-minute limit). Create a new plan."}
            plan = dict(plan)
        if approved is not True:
            return {"ok": False, "error": "Not approved. Press 'Approve & run' to allow this single action."}
        target = plan.get("target", "")
        if is_owner_only_target(target) or is_sensitive_label(target):
            with _PLANS_LOCK:
                _PLANS.pop(plan_id, None)
            _audit("run_plan_refused", plan_id=plan_id, action=plan.get("action", ""), target=target, reason="owner_only")
            return {"ok": False, "refused": True, "error": "Refused: owner-only / sensitive action."}
        tab = self._find_tab(plan.get("tab_id", ""))
        if not tab or not tab.get("ws_url"):
            return {"ok": False, "error": "The planned tab is gone. Create a new plan."}
        if _norm_url(tab.get("url", "")) != _norm_url(plan.get("url", "")):
            return {"ok": False, "error": "The page changed since the plan was made. Review the page and create a new plan."}
        block = self._mutation_block_reason(tab)
        if block:
            with _PLANS_LOCK:
                _PLANS.pop(plan_id, None)
            _audit("run_plan_refused", plan_id=plan_id, action=plan.get("action", ""), target=target, reason="sensitive_page")
            return {"ok": False, "refused": True, "error": block}
        # Consume the plan before executing so it can never run twice.
        with _PLANS_LOCK:
            current = _PLANS.get(plan_id)
            if current is None or current.get("used"):
                return {"ok": False, "error": "This plan was already used."}
            current["used"] = True
        try:
            if plan.get("action") == "click":
                result = self._execute_click(plan)
            elif plan.get("action") == "type":
                result = self._execute_type(plan)
            else:
                result = {"ok": False, "error": "Unknown plan action."}
        except Exception as exc:  # noqa: BLE001
            result = {"ok": False, "error": f"Execution error: {exc}"}
        _audit(
            "run_plan", plan_id=plan_id, action=plan.get("action", ""), tab_id=plan.get("tab_id", ""),
            url=plan.get("url", ""), target=target, ok=bool(result.get("ok")),
            error=(result.get("error") or "")[:AUDIT_MAX_STRING],
        )
        result["plan_id"] = plan_id
        result["action"] = plan.get("action", "")
        return result

    def _execute_click(self, plan: dict) -> dict:
        tab = self._find_tab(plan.get("tab_id", ""))
        if not tab or not tab.get("ws_url"):
            return {"ok": False, "error": "Tab is gone."}
        js = CLICK_JS.replace("__TARGET__", json.dumps(plan.get("target", "")))
        try:
            res = _cdp_eval(tab["ws_url"], js)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": f"Click failed: {exc}"}
        value = res.get("result", {}).get("value") if isinstance(res, dict) else None
        if not isinstance(value, str):
            return {"ok": False, "error": "The page returned no result for the click."}
        try:
            data = json.loads(value)
        except json.JSONDecodeError:
            return {"ok": False, "error": "The page returned an unexpected result for the click."}
        if not data.get("found"):
            return {"ok": False, "error": str(data.get("error") or "Target element was not found. Nothing was clicked.")}
        return {
            "ok": True, "clicked": True, "element": str(data.get("tag", "")),
            "text": str(data.get("text", "")), "tab_id": plan.get("tab_id", ""), "url": tab.get("url", ""),
        }

    def _execute_type(self, plan: dict) -> dict:
        tab = self._find_tab(plan.get("tab_id", ""))
        if not tab or not tab.get("ws_url"):
            return {"ok": False, "error": "Tab is gone."}
        js = (
            TYPE_JS
            .replace("__TARGET__", json.dumps(plan.get("target", "")))
            .replace("__VALUE__", json.dumps(plan.get("text", "")))
        )
        try:
            res = _cdp_eval(tab["ws_url"], js)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": f"Typing failed: {exc}"}
        value = res.get("result", {}).get("value") if isinstance(res, dict) else None
        if not isinstance(value, str):
            return {"ok": False, "error": "The page returned no result for typing."}
        try:
            data = json.loads(value)
        except json.JSONDecodeError:
            return {"ok": False, "error": "The page returned an unexpected result for typing."}
        if not data.get("found"):
            return {"ok": False, "refused": bool(data.get("refused")), "error": str(data.get("error") or "Input field was not found. Nothing was typed.")}
        return {
            "ok": True, "typed": True, "element": str(data.get("tag", "")),
            "text_length": len(plan.get("text", "")), "tab_id": plan.get("tab_id", ""), "url": tab.get("url", ""),
        }


# ---------------------------------------------------------------------------
# Deploy Kit (stage allowlisted static files for owner upload; never publishes)
# ---------------------------------------------------------------------------

DEPLOY_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
DEPLOY_KIT_ROOT = DATA_DIR / "omega" / "deploy-kit"
DEPLOY_MAX_TOTAL_BYTES = 25 * 1024 * 1024
DEPLOY_MAX_FILES = 50
DEPLOY_DENY_SUFFIXES = frozenset({".db", ".json", ".env", ".key", ".pem"})
DEPLOY_DENY_WORDS = frozenset({
    "key", "token", "password", "passwd", "secret", "credential", "credentials", "private",
})

# Known deploy slugs. Source folders are read-only inputs located next to the
# EarnStudio folder under Ai Earnings; kits are written only under DATA_DIR.
DEPLOY_SLUGS = {
    "portfolio": {
        "title": "Portfolio pay page",
        "source_dir": BASE_DIR.parent / "Portfolio",
        "files": ["index.html", "pay.html", "pay-qr.png"],
        "markers": {
            "pay_link": "pay.html",
            "index_html": "index.html",
            "pay_qr": "pay-qr.png",
            "qr_image": "pay-qr.png",
        },
    },
    "resume-pack": {
        "title": "Resume template pack",
        "source_dir": BASE_DIR.parent / "Anand" / "agents" / "output" / "passive-income" / "resume-template-pack",
        "files": [
            "README.txt",
            "gumroad_listing_draft.md",
            "template-classic.html",
            "template-minimal.html",
            "template-modern-sidebar.html",
            "previews/preview-classic.png",
            "previews/preview-minimal.png",
            "previews/preview-modern-sidebar.png",
        ],
        "markers": {
            "readme": "README.txt",
            "listing_draft": "gumroad_listing_draft.md",
            "templates": "template-classic.html",
        },
    },
}


def _deploy_is_denied(name: str) -> bool:
    """True if a filename looks like a data/secret file that must never be copied."""
    lower = str(name).lower()
    base = lower.replace("\\", "/").rstrip("/").split("/")[-1]
    suffix = "." + base.rsplit(".", 1)[-1] if "." in base else ""
    if suffix in DEPLOY_DENY_SUFFIXES:
        return True
    if base.startswith(".env"):
        return True
    tokens = [t for t in re.split(r"[^a-z0-9]+", base) if t]
    return any(token in DEPLOY_DENY_WORDS for token in tokens)


def _deploy_inside(child: Path, parent: Path) -> bool:
    """True if resolved child is parent itself or underneath resolved parent."""
    try:
        child_resolved = child.resolve()
        parent_resolved = parent.resolve()
        return child_resolved == parent_resolved or parent_resolved in child_resolved.parents
    except (OSError, RuntimeError):
        return False


def _deploy_file_info(source_dir: Path, rel: str):
    """Return (resolved_path_or_None, size, present) using presence/size only."""
    try:
        source_root = source_dir.resolve()
        candidate = (source_root / rel).resolve()
    except (OSError, RuntimeError):
        return None, 0, False
    if not _deploy_inside(candidate, source_root):
        return None, 0, False
    try:
        if candidate.is_file():
            return candidate, int(candidate.stat().st_size), True
    except OSError:
        return candidate, 0, False
    return candidate, 0, False


def deploy_preflight(slug) -> dict:
    """Read-only presence/size check for a deploy slug. Never returns file contents."""
    slug_text = slug if isinstance(slug, str) else str(slug)
    if not isinstance(slug, str) or not DEPLOY_SLUG_RE.match(slug):
        _audit("deploy_preflight", slug=slug_text, ok=False, error="Invalid deploy slug.")
        return {"ok": False, "slug": slug_text, "error": "Invalid deploy slug."}
    entry = DEPLOY_SLUGS.get(slug)
    if entry is None:
        _audit("deploy_preflight", slug=slug, ok=False, error="Unknown deploy slug.")
        return {"ok": False, "slug": slug, "error": "Unknown deploy slug."}
    source_dir = entry["source_dir"]
    files = []
    notes = []
    by_name = {}
    for rel in entry["files"]:
        if _deploy_is_denied(rel):
            files.append({"name": rel, "bytes": 0, "present": False})
            by_name[rel] = files[-1]
            notes.append(f"Skipped denied file name: {rel}")
            continue
        resolved, size, present = _deploy_file_info(source_dir, rel)
        if resolved is None:
            files.append({"name": rel, "bytes": 0, "present": False})
            by_name[rel] = files[-1]
            notes.append(f"Refused path outside source folder: {rel}")
            continue
        info = {"name": rel, "bytes": size if present else 0, "present": bool(present)}
        files.append(info)
        by_name[rel] = info
        if not present:
            notes.append(f"Missing source file: {rel}")
    markers = {}
    for marker, rel in (entry.get("markers") or {}).items():
        info = by_name.get(rel) or {}
        markers[marker] = bool(info.get("present") and info.get("bytes", 0) > 0)
    ok = bool(files) and all(f["present"] for f in files)
    if not ok and not any(f["present"] for f in files):
        notes.append("No files found for this deploy slug.")
    result = {"ok": ok, "slug": slug, "files": files, "markers": markers, "notes": notes}
    if ok:
        _audit("deploy_preflight", slug=slug, ok=True)
    else:
        _audit("deploy_preflight", slug=slug, ok=False, error="Preflight incomplete.")
    return result


def build_deploy_kit(slug) -> dict:
    """Stage allowlisted copies of a deploy slug under DATA_DIR/omega/deploy-kit/<slug>/.

    The owner uploads the staged files by hand; OMEGA never publishes.
    """
    slug_text = slug if isinstance(slug, str) else str(slug)
    if not isinstance(slug, str) or not DEPLOY_SLUG_RE.match(slug):
        _audit("deploy_kit", slug=slug_text, ok=False, error="Invalid deploy slug.")
        return {"ok": False, "slug": slug_text, "error": "Invalid deploy slug."}
    entry = DEPLOY_SLUGS.get(slug)
    if entry is None:
        _audit("deploy_kit", slug=slug, ok=False, error="Unknown deploy slug.")
        return {"ok": False, "slug": slug, "error": "Unknown deploy slug."}

    notes = []
    source_dir = entry["source_dir"]
    try:
        source_root = source_dir.resolve()
    except (OSError, RuntimeError):
        _audit("deploy_kit", slug=slug, ok=False, error="Source folder unavailable.")
        return {"ok": False, "slug": slug, "error": "Source folder unavailable.", "notes": notes}

    allowlist = list(entry["files"])
    if len(allowlist) > DEPLOY_MAX_FILES:
        _audit("deploy_kit", slug=slug, ok=False, error="Deploy allowlist exceeds file cap.")
        return {"ok": False, "slug": slug, "error": "Deploy allowlist exceeds the file cap.", "notes": notes}

    to_copy = []
    total = 0
    for rel in allowlist:
        if _deploy_is_denied(rel):
            notes.append(f"Skipped denied file name: {rel}")
            continue
        resolved, size, present = _deploy_file_info(source_dir, rel)
        if resolved is None:
            notes.append(f"Refused path outside source folder: {rel}")
            continue
        if not present:
            notes.append(f"Missing source file skipped: {rel}")
            continue
        if total + size > DEPLOY_MAX_TOTAL_BYTES:
            _audit("deploy_kit", slug=slug, ok=False, error="Deploy kit exceeds size cap.")
            return {"ok": False, "slug": slug, "error": "Deploy kit would exceed the 25 MB cap.", "notes": notes}
        to_copy.append((rel, resolved, size))
        total += size

    if not to_copy:
        _audit("deploy_kit", slug=slug, ok=False, error="No files found.")
        return {
            "ok": False, "slug": slug,
            "error": "No files found for this deploy slug.",
            "notes": notes,
        }

    kit_root = DEPLOY_KIT_ROOT
    try:
        kit_root_resolved = kit_root.resolve()
        dest_dir = (kit_root_resolved / slug)
        dest_resolved = dest_dir.resolve()
    except (OSError, RuntimeError):
        _audit("deploy_kit", slug=slug, ok=False, error="Deploy kit folder unavailable.")
        return {"ok": False, "slug": slug, "error": "Could not create deploy kit folder.", "notes": notes}
    if dest_resolved.parent != kit_root_resolved or not _deploy_inside(dest_resolved, kit_root_resolved):
        _audit("deploy_kit", slug=slug, ok=False, error="Invalid deploy kit path.")
        return {"ok": False, "slug": slug, "error": "Invalid deploy kit path.", "notes": notes}

    try:
        if dest_dir.is_symlink():
            dest_dir.unlink()
        elif dest_dir.exists():
            shutil.rmtree(dest_dir)
        dest_dir.mkdir(parents=True, exist_ok=False)
        # Re-check after creation (protects against a swapped-in symlink).
        if dest_dir.resolve().parent != kit_root_resolved:
            _audit("deploy_kit", slug=slug, ok=False, error="Invalid deploy kit path.")
            return {"ok": False, "slug": slug, "error": "Invalid deploy kit path.", "notes": notes}
    except OSError:
        _audit("deploy_kit", slug=slug, ok=False, error="Could not create deploy kit folder.")
        return {"ok": False, "slug": slug, "error": "Could not create deploy kit folder.", "notes": notes}

    copied = []
    total_bytes = 0
    try:
        for rel, src, size in to_copy:
            dest = dest_dir / rel
            if not _deploy_inside(dest, dest_dir):
                notes.append(f"Refused destination outside kit folder: {rel}")
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not _deploy_inside(dest, dest_dir):
                notes.append(f"Refused destination outside kit folder: {rel}")
                continue
            shutil.copyfile(src, dest)
            copied_size = int(dest.stat().st_size)
            copied.append({"name": rel, "bytes": copied_size})
            total_bytes += copied_size
        if not copied:
            _audit("deploy_kit", slug=slug, ok=False, error="No files could be staged.")
            return {"ok": False, "slug": slug, "error": "No files could be staged.", "notes": notes}
        generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lines = [
            f"Deploy kit: {slug} ({entry.get('title', slug)})",
            f"Generated: {generated_at}",
            "",
            "Files in this kit:",
        ]
        for item in copied:
            lines.append(f"- {item['name']} ({item['bytes']} bytes)")
        lines.append(f"Total: {total_bytes} bytes")
        lines.append("")
        lines.append("Owner uploads these files to the host manually; OMEGA does not publish.")
        lines.append("This folder was staged locally only. Check DEPLOY-NOTES.txt before uploading.")
        (dest_dir / "DEPLOY-NOTES.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError:
        _audit("deploy_kit", slug=slug, ok=False, error="Could not write deploy kit files.")
        return {"ok": False, "slug": slug, "error": "Could not write deploy kit files.", "notes": notes}

    notes.append("DEPLOY-NOTES.txt written inside the kit folder.")
    notes.append("Owner uploads these files to the host manually; OMEGA does not publish.")
    _audit("deploy_kit", slug=slug, ok=True)
    return {
        "ok": True,
        "slug": slug,
        "dir": f"deploy-kit/{slug}",
        "files": copied,
        "total_bytes": total_bytes,
        "generated_at": generated_at,
        "notes": notes,
    }


# ---------------------------------------------------------------------------
# Agents Hub summary (read-only, for OMEGA dashboard)
# ---------------------------------------------------------------------------

# Map agent IDs from the hub snapshot to safe, allowlisted site buttons.
# Every URL must pass validate_url() (allowlisted hosts only).
HUB_SITES = {
    "fiverr": [
        {"label": "Fiverr", "url": "https://www.fiverr.com/"},
    ],
    "books": [
        {"label": "KDP", "url": "https://kdp.amazon.com/"},
        {"label": "Etsy", "url": "https://www.etsy.com/"},
    ],
    "passive": [
        {"label": "Gumroad", "url": "https://gumroad.com/"},
    ],
    "builders": [
        {"label": "GitHub", "url": "https://github.com/"},
    ],
    "omega-studio": [
        {"label": "OMEGA Studio", "url": "http://127.0.0.1:8765/omega"},
    ],
}

_HUB_AGENT_KEYS = ("id", "name", "icon", "status", "progress", "tagline", "next_action", "open_tasks", "sites")
_HUB_DELEG_KEYS = ("id", "title", "status", "worker", "updated")
_HUB_DONE_STATUSES = frozenset({"done", "complete", "completed"})


def _hub_text(value, max_len=400) -> str:
    if isinstance(value, str):
        return value.strip()[:max_len]
    if value is None:
        return ""
    if isinstance(value, (int, float, bool)):
        return str(value)[:max_len]
    return ""


def _hub_int(value, default=0, minimum=0, maximum=1000000) -> int:
    try:
        if isinstance(value, bool):
            num = int(value)
        elif isinstance(value, int):
            num = value
        elif isinstance(value, float) and value.is_integer():
            num = int(value)
        elif isinstance(value, str) and value.strip().lstrip("-").isdigit():
            num = int(value.strip())
        else:
            return default
    except (TypeError, ValueError):
        return default
    if num < minimum:
        return minimum
    if num > maximum:
        return maximum
    return num


def _hub_sites_for(agent_id: str) -> list:
    out = []
    for item in HUB_SITES.get(agent_id, []):
        if not isinstance(item, dict):
            continue
        label = _hub_text(item.get("label"), 60)
        url = _hub_text(item.get("url"), 2048)
        if label and url and validate_url(url):
            out.append({"label": label, "url": url})
    return out


def get_hub_summary(hub_file=None) -> dict:
    """Return a safe, read-only summary of the Agents Hub snapshot.

    Never raises, never writes, never includes paths or raw/untrusted nested data.
    """
    try:
        path = HUB_FILE if hub_file is None else Path(hub_file)
        raw_text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {"available": False, "error": "Hub snapshot not found.", "agents": [], "delegations": [], "counts": {}}
    except (OSError, TypeError, ValueError):
        return {"available": False, "error": "Hub snapshot could not be read.", "agents": [], "delegations": [], "counts": {}}

    try:
        data = json.loads(raw_text)
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        return {"available": False, "error": "Hub snapshot is not valid JSON.", "agents": [], "delegations": [], "counts": {}}
    if not isinstance(data, dict):
        return {"available": False, "error": "Hub snapshot format is invalid.", "agents": [], "delegations": [], "counts": {}}

    meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
    generated_at = _hub_text(meta.get("generated_at"), 80)

    counts = {}
    raw_counts = data.get("counts")
    if isinstance(raw_counts, dict):
        for key, value in raw_counts.items():
            if isinstance(key, str) and isinstance(value, (int, float)) and not isinstance(value, bool):
                if value.is_integer() if isinstance(value, float) else True:
                    counts[_hub_text(key, 60)] = int(value)

    agents = []
    raw_agents = data.get("agents")
    if isinstance(raw_agents, list):
        for item in raw_agents[:60]:
            if not isinstance(item, dict):
                continue
            agent_id = _hub_text(item.get("id"), 80)
            name = _hub_text(item.get("name"), 120)
            if not agent_id and not name:
                continue
            next_action = item.get("next_action")
            if isinstance(next_action, dict):
                next_action_text = _hub_text(next_action.get("title"), 200)
            else:
                next_action_text = _hub_text(next_action, 200)

            tasks = item.get("tasks")
            open_tasks = 0
            if isinstance(tasks, list):
                for task in tasks:
                    if not isinstance(task, dict):
                        continue
                    status = _hub_text(task.get("status"), 40).lower()
                    if status and status not in _HUB_DONE_STATUSES:
                        open_tasks += 1
                    elif not status:
                        open_tasks += 1

            agent = {
                "id": agent_id,
                "name": name,
                "icon": _hub_text(item.get("icon"), 8),
                "status": _hub_text(item.get("status"), 40),
                "progress": _hub_int(item.get("progress"), default=0, minimum=0, maximum=100),
                "tagline": _hub_text(item.get("tagline"), 240),
                "next_action": next_action_text,
                "open_tasks": open_tasks,
                "sites": _hub_sites_for(agent_id),
            }
            # ensure only the safe keys exist (defensive)
            agents.append({k: agent[k] for k in _HUB_AGENT_KEYS})

    delegations = []
    raw_delegs = data.get("delegations")
    if isinstance(raw_delegs, list):
        for item in raw_delegs[:40]:
            if not isinstance(item, dict):
                continue
            deleg = {
                "id": _hub_text(item.get("id"), 80),
                "title": _hub_text(item.get("title"), 200),
                "status": _hub_text(item.get("status"), 40),
                "worker": _hub_text(item.get("worker"), 120),
                "updated": _hub_text(item.get("updated"), 80),
            }
            if not any(deleg[k] for k in _HUB_DELEG_KEYS):
                continue
            delegations.append({k: deleg[k] for k in _HUB_DELEG_KEYS})

    return {
        "available": True,
        "generated_at": generated_at,
        "counts": counts,
        "agents": agents,
        "delegations": delegations,
    }


# ---------------------------------------------------------------------------
# CLI entry point (manual debugging; no browser launch unless asked)
# ---------------------------------------------------------------------------

def main():
    import sys

    if len(sys.argv) < 2:
        print("Usage: python omega_ops.py <command> [args...]")
        print("Commands: runbooks, next-actions, status, step-status <rb> <step>, set-step <rb> <step> <status> [note]")
        sys.exit(1)

    cmd = sys.argv[1]
    if cmd == "runbooks":
        for rb in get_runbooks().values():
            print(f"\n{rb['title']} ({rb['category']})")
            print(f"  Summary: {rb['summary']}")
            for step in rb["steps"]:
                print(f"    - {step['id']}: {step['text']}  [{step['status']}] owner_only={step['owner_only']}")
    elif cmd == "next-actions":
        for action in get_next_actions():
            print(f"  [{action['status']}] {action['runbook_id']}:{action['step_id']} - {action['text']}")
    elif cmd == "status":
        print(json.dumps(OmegaBrowser().status(), indent=2))
    elif cmd == "step-status":
        if len(sys.argv) < 4:
            print("Usage: omega_ops.py step-status <runbook_id> <step_id>")
            sys.exit(1)
        print(json.dumps(get_step_status(sys.argv[2], sys.argv[3]), indent=2))
    elif cmd == "set-step":
        if len(sys.argv) < 5:
            print("Usage: omega_ops.py set-step <runbook_id> <step_id> <status> [note]")
            sys.exit(1)
        note = sys.argv[5] if len(sys.argv) > 5 else None
        ok = update_step_status(sys.argv[2], sys.argv[3], sys.argv[4], note)
        print("saved" if ok else "not saved (unknown runbook/step or invalid status)")
        sys.exit(0 if ok else 2)
    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)


if __name__ == "__main__":
    main()
