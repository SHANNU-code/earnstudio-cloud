"""EarnStudio Agent Team - the seven OMEGA agents as background workers.

Agents produce real work products (gig/listing drafts, proposals, portfolio
pages, social packs, research briefs, follow-ups, KDP outlines) in a local
queue. A background thread (or the standalone `agent_worker.py` process) works
the queue while EarnStudio is open.

Honest publishing model: agents prepare everything, including a publish kit
folder with exact steps. They never log in, never enter passwords/OTPs, never
pay and never press Publish on the owner's behalf. The owner opens the target
site in her own already-logged-in browser, reviews the draft, and clicks
publish herself; then she pastes the live URL here and logs real income.

Stdlib only. API keys (owner's own Groq/OpenRouter keys, if configured on this
PC) are read locally and never printed or stored in this database.
"""
from __future__ import annotations

import html
import json
import os
import re
import sqlite3
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

import storage as _storage

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(_storage.DATA_DIR)
DB_PATH = DATA_DIR / "agent_workers.db"
PORTFOLIO_DIR = BASE_DIR.parent / "Portfolio"
DRAFTS_DIR = PORTFOLIO_DIR / "agent-drafts"

AGENTS = [
    {"name": "JARVIS", "role": "Operations manager - queues, deadlines, status", "icon": "J"},
    {"name": "FRIDAY", "role": "Research - market checks, proposals, prices", "icon": "F"},
    {"name": "CLARA", "role": "Social & clients - posts, follow-ups, reminders", "icon": "C"},
    {"name": "OMEGA", "role": "Coordinator - plans the week, assigns work", "icon": "O"},
    {"name": "ULTRON", "role": "Safety & quality audit - checks every draft", "icon": "U"},
    {"name": "VENOM", "role": "Builder - portfolio pages, sites, automation", "icon": "V"},
    {"name": "MAYA", "role": "Writer - listings, proposals, KDP outlines", "icon": "M"},
]
AGENT_NAMES = [a["name"] for a in AGENTS]

KINDS = {
    "listing": {"label": "Gig / listing draft (Fiverr, Etsy, Gumroad)", "agent": "MAYA",
                "targets": {"fiverr": "https://www.fiverr.com/", "etsy": "https://www.etsy.com/sell",
                            "gumroad": "https://gumroad.com/", "shopify": "https://www.shopify.com/"}},
    "proposal": {"label": "Client proposal / cover message", "agent": "FRIDAY",
                 "targets": {"fiverr": "https://www.fiverr.com/", "upwork": "https://www.upwork.com/"}},
    "portfolio_page": {"label": "Portfolio web page (HTML file + publish kit)", "agent": "VENOM",
                       "targets": {"github_pages": "https://pages.github.com/"}},
    "social_pack": {"label": "Social post pack (7 days)", "agent": "CLARA",
                    "targets": {"instagram": "https://www.instagram.com/", "linkedin": "https://www.linkedin.com/"}},
    "research": {"label": "Research brief (web-checked)", "agent": "FRIDAY", "targets": {}},
    "followup": {"label": "Client follow-up / payment reminder draft", "agent": "OMEGA", "targets": {}},
    "kdp_outline": {"label": "KDP book outline + chapter plan", "agent": "MAYA",
                    "targets": {"kdp": "https://kdp.amazon.com/"}},
}

STATUSES = ("queued", "working", "ready", "published", "done", "failed")
_lock = threading.Lock()
_thread = None
_stop_event = threading.Event()


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _con():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH), timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    return con


def init_db():
    with _con() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS agent_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agent TEXT NOT NULL,
            kind TEXT NOT NULL,
            title TEXT NOT NULL,
            brief TEXT NOT NULL DEFAULT '',
            target TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'queued',
            deliverable TEXT NOT NULL DEFAULT '',
            file_path TEXT NOT NULL DEFAULT '',
            publish_url TEXT NOT NULL DEFAULT '',
            income_id INTEGER,
            error TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS agent_settings (
            key TEXT PRIMARY KEY, value TEXT NOT NULL)""")
        con.commit()


def _setting(key, default=""):
    init_db()
    with _con() as con:
        row = con.execute("SELECT value FROM agent_settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default


def _set_setting(key, value):
    init_db()
    with _con() as con:
        con.execute("INSERT INTO agent_settings(key,value) VALUES(?,?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))
        con.commit()


def worker_on():
    return _setting("worker_on", "0") == "1"


def create_task(agent, kind, title, brief="", target=""):
    agent = (agent or "").strip().upper()
    kind = (kind or "").strip().lower()
    title = re.sub(r"\s+", " ", (title or "")).strip()[:160]
    if kind not in KINDS:
        raise ValueError("Unknown work kind. Choose: " + ", ".join(KINDS))
    if agent not in AGENT_NAMES:
        agent = KINDS[kind]["agent"]
    if not title:
        raise ValueError("Give the task a title.")
    targets = KINDS[kind]["targets"]
    target = (target or "").strip().lower()
    if target and target not in targets:
        target = ""
    init_db()
    now = _now()
    with _con() as con:
        cur = con.execute(
            "INSERT INTO agent_tasks(agent,kind,title,brief,target,status,created_at,updated_at) "
            "VALUES(?,?,?,?,?,'queued',?,?)", (agent, kind, title, brief[:6000], target, now, now))
        con.commit()
        tid = cur.lastrowid
    return get_task(tid)


def get_task(task_id):
    init_db()
    with _con() as con:
        row = con.execute("SELECT * FROM agent_tasks WHERE id=?", (int(task_id),)).fetchone()
        return dict(row) if row else None


def list_tasks(limit=100):
    init_db()
    with _con() as con:
        rows = con.execute("SELECT * FROM agent_tasks ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()
        return [dict(r) for r in rows]


def team_summary():
    init_db()
    counts = {}
    with _con() as con:
        for row in con.execute("SELECT agent, status, COUNT(*) c FROM agent_tasks GROUP BY agent, status"):
            counts.setdefault(row["agent"], {})[row["status"]] = row["c"]
        total = con.execute("SELECT COUNT(*) c FROM agent_tasks").fetchone()["c"]
        ready = con.execute("SELECT COUNT(*) c FROM agent_tasks WHERE status='ready'").fetchone()["c"]
        published = con.execute("SELECT COUNT(*) c FROM agent_tasks WHERE status='published'").fetchone()["c"]
    team = []
    for a in AGENTS:
        c = counts.get(a["name"], {})
        team.append({**a, "counts": c, "done": c.get("ready", 0) + c.get("published", 0) + c.get("done", 0)})
    return {"agents": team, "kinds": {k: {"label": v["label"], "agent": v["agent"],
                                          "targets": sorted(v["targets"])} for k, v in KINDS.items()},
            "worker_on": worker_on(), "llm_ready": bool(llm_candidates()),
            "totals": {"tasks": total, "ready_for_review": ready, "published": published}}


def set_status(task_id, status, publish_url="", income_id=None):
    task = get_task(task_id)
    if not task:
        raise ValueError("Task not found.")
    if status not in STATUSES:
        raise ValueError("Bad status.")
    if status == "published":
        pu = (publish_url or "").strip()
        if not re.match(r"^https?://\S+$", pu):
            raise ValueError("Paste the real live URL after you publish it yourself.")
        publish_url = pu
    with _con() as con:
        con.execute("UPDATE agent_tasks SET status=?, publish_url=?, income_id=COALESCE(?,income_id), "
                    "updated_at=? WHERE id=?",
                    (status, publish_url or task["publish_url"], income_id, _now(), int(task_id)))
        con.commit()
    return get_task(task_id)


# --------------------------------------------------------------------- LLM
def llm_candidates():
    """(base, model, key) options from env or this PC's configured OMEGA keys. Never logged."""
    out = []
    if os.environ.get("GROQ_API_KEY"):
        out.append(("https://api.groq.com/openai/v1", os.environ.get("GROQ_MODEL") or "qwen/qwen3.8-27b",
                    os.environ["GROQ_API_KEY"]))
    secrets = BASE_DIR.parent.parent / "Apps" / "OmegaDesktop" / "data" / "secrets"
    # (path above is relative to EarnStudio; also try the known install location)
    for cand_dir in (secrets, Path(r"C:\Users\CHANDU\Apps\OmegaDesktop\data\secrets")):
        gf = cand_dir / "groq_api_key.txt"
        if gf.is_file():
            try:
                k = gf.read_text(encoding="utf-8").strip()
                if k:
                    out.append(("https://api.groq.com/openai/v1", "qwen/qwen3.8-27b", k))
            except OSError:
                pass
            break
    if os.environ.get("OPENROUTER_API_KEY"):
        out.append(("https://openrouter.ai/api/v1", "google/gemma-4-26b-a4b-it:free",
                    os.environ["OPENROUTER_API_KEY"]))
    return out


def _llm(prompt, max_tokens=1400):
    for base, model, key in llm_candidates():
        try:
            body = json.dumps({"model": model, "temperature": 0.6, "max_tokens": max_tokens,
                               "messages": [{"role": "user", "content": prompt}]}).encode()
            req = urllib.request.Request(base + "/chat/completions", data=body, headers={
                "Content-Type": "application/json", "Authorization": "Bearer " + key,
                "User-Agent": "EarnStudio-AgentTeam/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
            text = (data["choices"][0]["message"].get("content") or "").strip()
            if len(text) > 80:
                return text
        except Exception:
            continue
    return None


def _web_search(query, limit=4):
    """DDG Lite search (same verified pattern as OMEGA tools); [] on failure."""
    try:
        data = urllib.parse.urlencode({"q": query, "kl": "in-en"}).encode()
        req = urllib.request.Request("https://lite.duckduckgo.com/lite/", data=data, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
            "Content-Type": "application/x-www-form-urlencoded", "Accept-Language": "en-IN"})
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read().decode("utf-8", "replace")
        if "anomaly" in raw.lower():
            return []
        out = []
        snips = re.findall(r'<td[^>]*class=["\']?result-snippet["\']?[^>]*>(.*?)</td>', raw, re.S | re.I)
        for m in re.finditer(r"<a\b[^>]*>(.*?)</a>", raw, re.S | re.I):
            tag = m.group(0)
            if "result-link" not in tag.lower():
                continue
            hm = re.search(r'href=["\']([^"\']+)["\']', tag)
            if not hm:
                continue
            title = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(1))).strip()
            url = hm.group(1).replace("&amp;", "&")
            if title and "duckduckgo.com" not in url:
                out.append({"title": title[:120], "url": url[:200]})
            if len(out) >= limit:
                break
        return out
    except Exception:
        return []


# ------------------------------------------------------------------- produce
_RULES = ("Rules: write only the deliverable itself, ready for the owner to review. "
          "Never invent credentials, reviews, client names, income or results. "
          "Use [bracketed placeholders] for owner-only details (name, price, links). "
          "No fake guarantees ('I will double your sales'). Honest, specific, useful English.")


def _parse_fields(brief):
    fields = {}
    for line in (brief or "").splitlines():
        m = re.match(r"\s*([A-Za-z ]{2,24})\s*:\s*(.+)$", line)
        if m:
            fields[m.group(1).strip().lower()] = m.group(2).strip()
    return fields


def _template(task):
    f = _parse_fields(task["brief"])
    title = task["title"]
    service = f.get("service") or title
    price = f.get("price") or "[your price]"
    audience = f.get("audience") or "[your target customer]"
    kind = task["kind"]
    head = ("DRAFT - review and edit before publishing\n"
            "Prepared by %s (EarnStudio Agent Team)\nTask: %s\n\n" % (task["agent"], title))
    if kind == "listing":
        body = (head + "Title options:\n1. I will do %s for %s\n2. %s - honest, fast delivery\n\n"
                "About this service:\nI help %s with %s. You get clear communication, "
                "one revision round, and delivery on time. [Add your real experience and samples here.]\n\n"
                "Packages:\n- Basic: %s starter version\n- Standard: %s complete version\n- Premium: %s + extras\n\n"
                "FAQ:\nQ: What do you need from me? A: [list inputs, e.g. logo files, text, links]\n"
                "Q: How fast? A: [honest delivery days]\n\n"
                "Before publishing: add 3 real sample images, set the real price, read the platform rules."
                % (service, audience, service, audience, service, price, price, price))
    elif kind == "proposal":
        body = (head + "Hello, I can help with: %s\n\nMy plan:\n1. Understand your goal and deadline.\n"
                "2. Build a first draft and share it for your feedback.\n3. Revise once and deliver final files.\n\n"
                "Price: %s. Delivery: [your honest days].\n\n"
                "Samples of my work: [link 2-3 real samples]\n\nThank you for reading - tell me your "
                "deadline and I will confirm if I can meet it.\n[Your name]" % (service, price))
    elif kind == "social_pack":
        body = (head + "7-day post pack for %s:\n"
                "Day 1: Meet the maker - who I am and what I do. [your photo]\n"
                "Day 2: Before/after sample. [real sample]\n"
                "Day 3: One practical tip for %s.\n"
                "Day 4: Behind the scenes - my process in 3 steps.\n"
                "Day 5: Common mistake to avoid. [your tip]\n"
                "Day 6: FAQ answer - [most asked question].\n"
                "Day 7: Offer post - service + price + how to order. [link]\n\n"
                "Use real photos only. Post one per day; never buy followers or fake engagement."
                % (service, audience))
    elif kind == "followup":
        body = (head + "Follow-up draft:\n\nHi [client name], just checking in on %s. "
                "We agreed on %s delivery by [date]. Please let me know if anything changed on your side.\n\n"
                "If payment is pending, my UPI details are on the invoice I shared. Happy to resend them.\n\n"
                "Thanks,\n[Your name]" % (service, f.get("date") or "[date]"))
    elif kind == "kdp_outline":
        body = (head + "Book working title: %s\nAudience: %s\nPromise: [one honest outcome the book helps with]\n\n"
                "Outline:\n1. Introduction - the problem in plain words\n2. First steps anyone can do today\n"
                "3. The main method, step by step\n4. Common mistakes and how to avoid them\n"
                "5. Real examples (your own, written by you)\n6. Checklist to finish\n7. Conclusion + next steps\n\n"
                "Before KDP: write the full text yourself (AI help must be disclosed per Amazon rules), "
                "make a cover, set categories honestly." % (title, audience))
    else:  # research handled in produce() with live search; generic fallback
        body = (head + "Brief notes:\n%s\n\nNext steps: [add sources and your decision here. "
                "No income is guaranteed by this draft.]" % (task["brief"] or "[brief empty - add details to this task]"))
    return body


def _is_complete_html(text):
    """True only for a full HTML document (some LLM replies stop mid-CSS when max_tokens is hit)."""
    low = (text or "").lower()
    return "<html" in low and "</html>" in low and len(low) > 500


def _portfolio_html(task, llm_text):
    f = _parse_fields(task["brief"])
    title = html.escape(task["title"])
    service = html.escape(f.get("service") or task["title"])
    price = html.escape(f.get("price") or "[your price]")
    if _is_complete_html(llm_text):
        return llm_text
    # Incomplete LLM reply (e.g. truncated at max_tokens) -> use the complete built-in template.
    return ("<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<title>%s</title><style>body{font-family:system-ui,Arial,sans-serif;max-width:760px;margin:32px auto;padding:0 18px;line-height:1.6;color:#0f172a}"
            "h1{font-size:32px}.cta{display:inline-block;background:#0f766e;color:#fff;padding:12px 20px;border-radius:10px;text-decoration:none}"
            ".card{border:1px solid #ccfbf1;border-radius:14px;padding:18px;background:#f0fdfa}</style></head><body>"
            "<h1>%s</h1><p>%s</p><div class=\"card\"><h2>What you get</h2><p>[Describe your real deliverables here.]</p>"
            "<p><b>Price:</b> %s</p></div><h2>How to order</h2><p>[Your contact / order link]</p>"
            "<p><a class=\"cta\" href=\"[your order link]\">Order now</a></p>"
            "<p><small>Replace every [bracket] with your real details before publishing.</small></p>"
            "</body></html>" % (title, service,
                                 html.escape(f.get("audience") or "I help small businesses with clean, honest work."),
                                 price))


def produce(task):
    """Create the deliverable for one task. Returns (deliverable_text, file_path)."""
    info = KINDS[task["kind"]]
    kind = task["kind"]
    if kind == "portfolio_page":
        prompt = ("Write a complete single-file HTML page (inline CSS, no external scripts) for this portfolio "
                  "offer:\nTitle: %s\nBrief:\n%s\n%s\nUse [brackets] for owner details. Return only HTML."
                  % (task["title"], task["brief"], _RULES))
        # A full styled HTML page needs more than 1600 tokens; 1600 cut the page off mid-CSS
        # (task 2 on 2027-01-01 produced a 4 KB file with no </style> or <body>). _portfolio_html
        # now rejects incomplete HTML and falls back to the complete template.
        doc = _portfolio_html(task, _llm(prompt, 5000))
        slug = re.sub(r"[^a-z0-9-]+", "-", task["title"].lower()).strip("-")[:40] or "page"
        folder = DRAFTS_DIR / ("%s-%d" % (slug, task["id"]))
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_text(doc, encoding="utf-8")
        steps = ("Publish kit ready: %s\n\nTo publish on GitHub Pages:\n"
                 "1. Open https://pages.github.com while signed in to YOUR GitHub account.\n"
                 "2. Create a repository, upload index.html from this folder (edit [brackets] first).\n"
                 "3. Settings > Pages > deploy from branch main / root.\n"
                 "4. Copy the live URL back into EarnStudio Agent Team to mark Published.\n"
                 "Agents never log in or upload for you." % folder)
        (folder / "PUBLISH-STEPS.md").write_text(steps, encoding="utf-8")
        return steps + "\n\n--- index.html saved in the kit folder ---", str(folder / "index.html")
    context = ""
    if kind == "research":
        hits = _web_search(task["title"] + " " + (task["brief"] or ""), 4)
        if hits:
            context = "\nWeb results found:\n" + "\n".join(
                "- %s (%s)" % (h["title"], h["url"]) for h in hits) + "\n"
    prompt = ("You are %s on the owner's EarnStudio agent team. Produce this work deliverable:\n"
              "Kind: %s\nTitle: %s\nBrief:\n%s\nLive context:%s\n%s"
              % (task["agent"], info["label"], task["title"], task["brief"] or "(no brief given)",
                 context or " (none)", _RULES))
    text = _llm(prompt)
    if text:
        return text, ""
    if kind == "research":
        hits = _web_search(task["title"], 5)
        lines = ["Research brief (web-checked): %s" % task["title"]]
        if hits:
            lines.append("\nTop results:")
            lines += ["%d. %s\n   %s" % (i + 1, h["title"], h["url"]) for i, h in enumerate(hits)]
        else:
            lines.append("\nSearch engines did not return results right now (rate limits happen). "
                         "No facts were invented; try again in a few minutes or check manually.")
        lines.append("\nYour decision: [write your conclusion here]")
        return "\n".join(lines), ""
    return _template(task), ""


def process_one(task):
    with _lock:
        with _con() as con:
            con.execute("UPDATE agent_tasks SET status='working', updated_at=? WHERE id=?",
                        (_now(), task["id"]))
            con.commit()
    try:
        deliverable, file_path = produce(task)
        if not deliverable or len(deliverable.strip()) < 40:
            raise ValueError("Deliverable came out empty.")
        with _lock:
            with _con() as con:
                con.execute("UPDATE agent_tasks SET status='ready', deliverable=?, file_path=?, error='', "
                            "updated_at=? WHERE id=?",
                            (deliverable[:20000], file_path, _now(), task["id"]))
                con.commit()
        return get_task(task["id"])
    except Exception as exc:  # noqa: BLE001
        with _con() as con:
            con.execute("UPDATE agent_tasks SET status='failed', error=?, updated_at=? WHERE id=?",
                        ("%s: %s" % (type(exc).__name__, str(exc)[:200]), _now(), task["id"]))
            con.commit()
        return get_task(task["id"])


def process_queue(limit=20):
    init_db()
    done = []
    with _con() as con:
        ids = [r["id"] for r in con.execute(
            "SELECT id FROM agent_tasks WHERE status='queued' ORDER BY id LIMIT ?", (int(limit),))]
    for tid in ids:
        task = get_task(tid)
        if task:
            done.append(process_one(task))
    return done


# ---------------------------------------------------------------- background
def _loop():
    while not _stop_event.is_set():
        try:
            if worker_on():
                process_queue(limit=5)
        except Exception:
            pass
        _stop_event.wait(5)


def start_background():
    global _thread
    if _thread and _thread.is_alive():
        return True
    _stop_event.clear()
    _thread = threading.Thread(target=_loop, daemon=True, name="earnstudio-agent-workers")
    _thread.start()
    return True


def stop_background():
    _stop_event.set()
    return True


def set_worker_on(on):
    _set_setting("worker_on", "1" if on else "0")
    if on:
        start_background()
    return worker_on()


def serve_file(task_id):
    """(path, content_type) for a task deliverable file, or None (path must stay inside drafts)."""
    task = get_task(task_id)
    if not task or not task.get("file_path"):
        return None
    p = Path(task["file_path"]).resolve()
    try:
        p.relative_to(DRAFTS_DIR.resolve())
    except ValueError:
        return None
    if not p.is_file():
        return None
    return p, "text/html; charset=utf-8"
