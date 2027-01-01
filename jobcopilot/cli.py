from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
import urllib.parse
import webbrowser
from contextlib import closing
from datetime import date
from pathlib import Path
from typing import Any

from .applications import APPLICATION_STATUSES, list_applications, status_counts, update_application_status
from .assistants import (
    AssistantService,
    delete_conversation,
    get_conversation,
    list_conversations,
)
from .config import default_config, load_config, save_config
from .db import init_db
from .drafting import application_email, cover_letter, create_packet
from .inbox import list_emails, save_emails, scan_imap
from .jobs import add_job, analyze_job, get_job, job_as_dict, list_jobs
from .ledger import (
    add_entry,
    add_source,
    earnings_summary,
    import_csv,
    list_entries,
    list_sources,
    resolve_source,
)
from .money_lab import (
    add_experiment,
    evaluate_claim,
    experiment_summary,
    goal_plan,
    list_experiments,
    offer_plan,
    six_month_earning_plan,
    six_month_plan_markdown,
    unit_economics,
    update_experiment,
)
from .ollama import OllamaConfig, is_available, list_models
from .orchestrator import Orchestrator, assistant_catalog
from .pipeline import (
    LEAD_STAGES,
    add_lead,
    delete_lead,
    get_lead,
    list_leads,
    outreach_draft,
    pipeline_summary,
    update_lead,
)
from .planning import relocation_plan
from .profile import default_profile, load_profile, save_profile, validate_profile
from .security import format_report, harden_permissions, security_report
from .worker import AgentWorker, cancel_task, enqueue_task, list_tasks


def _data_dir(args: argparse.Namespace) -> Path:
    return Path(args.data_dir).expanduser().resolve()


def _config_path(args: argparse.Namespace) -> Path:
    return Path(args.config).expanduser() if args.config else _data_dir(args) / "config.json"


def _profile_path(args: argparse.Namespace) -> Path:
    return _data_dir(args) / "profile.json"


def _load_profile(args: argparse.Namespace, *, required: bool = False) -> dict[str, Any]:
    path = _profile_path(args)
    if not path.exists():
        if required:
            raise FileNotFoundError(f"Profile not found: {path}. Run `jobcopilot init` first.")
        return default_profile()
    return load_profile(path)


def _read_text(path: str | None) -> str:
    if not path or path == "-":
        return sys.stdin.read()
    return Path(path).expanduser().read_text(encoding="utf-8")


def _table(headers: list[str], rows: list[list[Any]]) -> str:
    if not rows:
        return "(none)\n"
    cells = [[str(value) for value in row] for row in rows]
    widths = [len(header) for header in headers]
    for row in cells:
        for index, value in enumerate(row):
            if index < len(widths):
                widths[index] = min(60, max(widths[index], len(value)))
    def line(row: list[str]) -> str:
        return "  ".join(value[: widths[index]].ljust(widths[index]) for index, value in enumerate(row))
    output = [line(headers), line(["-" * width for width in widths])]
    output.extend(line(row) for row in cells)
    return "\n".join(output) + "\n"


def _format_analysis(analysis: dict[str, Any]) -> str:
    lines = [
        f"Score: {analysis.get('score')}/100",
        f"Recommendation: {analysis.get('recommendation')}",
        f"Visa sponsorship signal: {analysis.get('sponsorship')}",
        "Matched skills: " + (", ".join(analysis.get("matched_skills", [])) or "none"),
        "Missing profile skills mentioned nowhere: "
        + (", ".join(analysis.get("missing_skills", [])[:10]) or "none"),
    ]
    if analysis.get("role_hits"):
        lines.append("Role matches: " + ", ".join(analysis["role_hits"]))
    if analysis.get("language_requirements"):
        lines.append(
            "Language requirements: "
            + ", ".join(analysis["language_requirements"])
            + (" (missing: " + ", ".join(analysis.get("missing_languages", [])) + ")" if analysis.get("missing_languages") else "")
        )
    flags = analysis.get("red_flags", [])
    if flags:
        lines.append("Red flags:")
        lines.extend(f"  - [{flag.get('severity')}] {flag.get('label')}: {flag.get('why')}" for flag in flags)
    notes = analysis.get("notes", [])
    if notes:
        lines.append("Notes:")
        lines.extend(f"  - {note}" for note in notes)
    return "\n".join(lines) + "\n"


def _format_money(summary: dict[str, Any]) -> str:
    lines: list[str] = []
    by_currency = summary.get("by_currency", {})
    if not by_currency:
        lines.append("No ledger entries.\n")
    else:
        for currency, totals in by_currency.items():
            lines.append(
                f"{currency}: in {totals['in']:.2f} | out {totals['out']:.2f} | net {totals['net']:.2f}"
            )
    by_source = summary.get("by_source", [])
    if by_source:
        lines.append("")
        lines.extend(
            f"  {item['source']} [{item['currency']}]: net {item['net']:.2f} "
            f"(in {item['in']:.2f}, out {item['out']:.2f})"
            for item in by_source
        )
    return "\n".join(lines) + "\n"


def cmd_init(args: argparse.Namespace) -> int:
    data = _data_dir(args)
    data.mkdir(parents=True, exist_ok=True)
    config_path = _config_path(args)
    profile_path = _profile_path(args)
    if not config_path.exists() or args.force:
        save_config(default_config(), config_path)
    if not profile_path.exists() or args.force:
        save_profile(default_profile(), profile_path)
    with closing(init_db(data / "jobcopilot.db")):
        pass
    print(f"Data:    {data}")
    print(f"Config:  {config_path}")
    print(f"Profile: {profile_path}")
    print("Next: edit profile.json with verified facts, then open EarnStudio (python3 app.py) and use the AI Team tab.")


def cmd_profile_check(args: argparse.Namespace) -> int:
    profile = _load_profile(args, required=True)
    issues = validate_profile(profile)
    if not issues:
        print("Profile has no local validation issues. This is not a legal or factual verification.")
        return 0
    print(f"{len(issues)} issue(s):")
    for issue in issues:
        print(f"- {issue}")
    return 1


def cmd_job_add(args: argparse.Namespace) -> int:
    description = _read_text(args.file)
    if not description.strip():
        raise ValueError("Empty job description")
    profile = _load_profile(args)
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        job_id = add_job(
            conn,
            title=args.title or "Untitled role",
            company=args.company or "",
            location=args.location or "",
            description=description,
            url=args.url or "",
            source=args.source,
        )
        analysis = analyze_job(conn, job_id, profile)
    print(f"Job #{job_id} added.\n")
    print(_format_analysis(analysis))
    return 0


def cmd_job_list(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        rows = list_jobs(conn, limit=args.limit)
    print(_table(
        ["ID", "Score", "Status", "Company", "Title"],
        [[row["id"], row["score"] or "-", row["recommendation"] or "-", row["company"], row["title"]] for row in rows],
    ))
    return 0


def cmd_job_show(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        row = get_job(conn, args.id)
        if row is None:
            raise ValueError(f"Job {args.id} not found")
        data = job_as_dict(row)
    print(json.dumps(data, indent=2, ensure_ascii=False))
    return 0


def cmd_job_score(args: argparse.Namespace) -> int:
    profile = _load_profile(args)
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        analysis = analyze_job(conn, args.id, profile)
    print(_format_analysis(analysis))
    return 0


def cmd_draft(args: argparse.Namespace) -> int:
    profile = _load_profile(args)
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        row = get_job(conn, args.id)
        if row is None:
            raise ValueError(f"Job {args.id} not found")
        analysis = analyze_job(conn, args.id, profile)
        job = dict(row)
    if args.kind == "email":
        print(application_email(profile, job))
    else:
        print(cover_letter(profile, job, analysis))
    return 0


def cmd_packet(args: argparse.Namespace) -> int:
    profile = _load_profile(args)
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        analysis = analyze_job(conn, args.id, profile)
        packet_dir = create_packet(
            conn,
            job_id=args.id,
            profile=profile,
            out_root=_data_dir(args) / "applications",
            analysis=analysis,
        )
    print(f"Packet created: {packet_dir}")
    print("Review checklist.md. Submission is manual; nothing was sent.")
    return 0


def cmd_app_list(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        rows = list_applications(conn, limit=args.limit)
    print(_table(
        ["ID", "Job", "Role", "Status", "Created", "Submitted"],
        [
            [
                row["id"],
                row["job_id"],
                f"{row['title']} @ {row['company']}",
                row["status"],
                row["created_at"],
                row["submitted_at"] or "-",
            ]
            for row in rows
        ],
    ))
    return 0


def cmd_app_status(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        ok = update_application_status(conn, args.id, args.status, note=args.note)
    if not ok:
        raise ValueError(f"Application {args.id} not found")
    print(f"Application #{args.id} -> {args.status}")
    return 0


def cmd_app_mark_submitted(args: argparse.Namespace) -> int:
    if not args.confirm:
        raise ValueError("Refusing to mark submitted without --confirm. This app never submits for you.")
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        ok = update_application_status(conn, args.id, "submitted", note="Recorded manually by the user.")
    if not ok:
        raise ValueError(f"Application {args.id} not found")
    print(f"Application #{args.id} marked submitted (manual record only).")
    return 0


def cmd_inbox_scan(args: argparse.Namespace) -> int:
    host = args.host or os.environ.get("IMAP_HOST", "")
    user = args.user or os.environ.get("IMAP_USER", "")
    password = os.environ.get("IMAP_PASSWORD", "")
    if not host or not user or not password:
        print("Set IMAP_HOST, IMAP_USER and IMAP_PASSWORD (use an app password, never your main password).", file=sys.stderr)
        return 2
    records = scan_imap(host=host, user=user, password=password, port=args.port, folder=args.folder, limit=args.limit)
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        inserted = save_emails(conn, records)
    counts: dict[str, int] = {}
    for record in records:
        counts[record["classification"]] = counts.get(record["classification"], 0) + 1
    print(f"Scanned {len(records)} message(s); saved {inserted} new.")
    for classification, count in sorted(counts.items()):
        print(f"  {classification}: {count}")
    print("Read-only scan: nothing was marked read, deleted, replied to or sent.")
    return 0


def cmd_inbox_list(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        rows = list_emails(conn, limit=args.limit)
    print(_table(
        ["ID", "Class", "From", "Subject"],
        [[row["id"], row["classification"], row["sender"][:34], row["subject"][:50]] for row in rows],
    ))
    return 0


def cmd_money_source_add(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        source_id = add_source(conn, name=args.name, kind=args.kind, currency=args.currency)
    print(f"Income source #{source_id} added: {args.name}")
    return 0


def cmd_money_source_list(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        rows = list_sources(conn)
    print(_table(
        ["ID", "Name", "Kind", "Currency"],
        [[row["id"], row["name"], row["kind"], row["currency"]] for row in rows],
    ))
    return 0


def cmd_money_add(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        source_id = resolve_source(conn, args.source) if args.source else None
        if args.source and source_id is None:
            raise ValueError(f"Unknown income source: {args.source}")
        entry_id = add_entry(
            conn,
            entry_date=args.date or date.today().isoformat(),
            entry_type=args.type,
            direction=args.direction,
            amount=args.amount,
            currency=args.currency,
            source_id=source_id,
            note=args.note,
        )
    print(f"Ledger entry #{entry_id} added." if entry_id else "Duplicate entry ignored.")
    return 0


def cmd_money_import(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        source_id = resolve_source(conn, args.source) if args.source else None
        if args.source and source_id is None:
            raise ValueError(f"Unknown income source: {args.source}")
        result = import_csv(conn, source_id, args.file)
    print(f"Inserted {result['inserted']}, skipped {result['skipped']} (duplicates or invalid rows).")
    return 0


def cmd_money_list(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        source_id = resolve_source(conn, args.source) if args.source else None
        rows = list_entries(conn, source_id=source_id, month=args.month, limit=args.limit)
    print(_table(
        ["ID", "Date", "Source", "Type", "Dir", "Amount", "Currency"],
        [[row["id"], row["entry_date"], row["source_name"][:20], row["entry_type"], row["direction"], f"{row['amount']:.2f}", row["currency"]] for row in rows],
    ))
    return 0


def cmd_money_summary(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        source_id = resolve_source(conn, args.source) if args.source else None
        summary = earnings_summary(conn, source_id=source_id, month=args.month)
    print(_format_money(summary))
    return 0


def cmd_money_claim(args: argparse.Namespace) -> int:
    text = args.text or _read_text(args.file)
    result = evaluate_claim(text)
    print(f"Risk: {result['risk_score']}/100 - {result['verdict']}")
    if result["amounts_mentioned"]:
        print("Amounts mentioned: " + ", ".join(result["amounts_mentioned"]))
    if result["flags"]:
        print("\nFlags:")
        for flag in result["flags"]:
            print(f"- [{flag['severity']}] {flag['label']}: {flag['why']}")
    print("\nAsk before spending time or money:")
    for question in result["questions"]:
        print(f"- {question}")
    print(f"\n{result['disclaimer']}")
    return 0


def cmd_money_unit(args: argparse.Namespace) -> int:
    result = unit_economics(
        price=args.price,
        product_cost=args.product_cost,
        shipping=args.shipping,
        platform_fee_pct=args.platform_fee_pct,
        payment_fee_pct=args.payment_fee_pct,
        payment_fee_fixed=args.payment_fee_fixed,
        ad_cost=args.ad_cost,
        refund_rate_pct=args.refund_rate_pct,
        tax_pct=args.tax_pct,
        fixed_monthly_cost=args.fixed_monthly_cost,
        units=args.units,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def cmd_money_goal(args: argparse.Namespace) -> int:
    result = goal_plan(
        target_amount=args.target,
        currency=args.currency,
        days=args.days,
        average_price=args.avg_price,
        margin_pct=args.margin_pct,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def cmd_money_offer(args: argparse.Namespace) -> int:
    skills = [item.strip() for item in args.skills.split(",") if item.strip()] if args.skills else _load_profile(args).get("skills", [])
    result = offer_plan(
        service=args.service,
        customer=args.customer,
        price=args.price,
        currency=args.currency,
        delivery_hours=args.hours,
        skills=list(skills),
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def cmd_money_sixmonth(args: argparse.Namespace) -> int:
    plan = six_month_earning_plan(
        target_amount=args.target,
        currency=args.currency,
        months=args.months,
        average_price=args.avg_price,
        margin_pct=args.margin_pct,
    )
    text = six_month_plan_markdown(plan)
    if args.out:
        out = Path(args.out).expanduser()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"Six-month plan written to {out}")
    else:
        print(text)
    return 0


def cmd_experiment_add(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        experiment_id = add_experiment(
            conn,
            name=args.name,
            hypothesis=args.hypothesis,
            start_date=args.start,
            end_date=args.end,
            budget=args.budget,
            currency=args.currency,
            stop_loss=args.stop_loss,
            success_metric=args.success_metric,
            notes=args.notes,
        )
    print(f"Experiment #{experiment_id} created.")
    return 0


def cmd_experiment_list(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        rows = list_experiments(conn, limit=args.limit)
    print(_table(
        ["ID", "Status", "Name", "Budget", "Revenue", "Cost", "Net"],
        [
            [
                row["id"],
                row["status"],
                row["name"][:34],
                f"{row['budget']:.2f} {row['currency']}",
                f"{row['revenue']:.2f}",
                f"{row['cost']:.2f}",
                f"{row['revenue'] - row['cost']:.2f}",
            ]
            for row in rows
        ],
    ))
    return 0


def cmd_experiment_update(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        ok = update_experiment(
            conn,
            args.id,
            status=args.status,
            revenue=args.revenue,
            cost=args.cost,
            notes=args.notes,
        )
    if not ok:
        raise ValueError(f"Experiment {args.id} not found")
    print(f"Experiment #{args.id} updated.")
    return 0


def cmd_experiment_summary(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        summary = experiment_summary(conn)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


def cmd_models_list(args: argparse.Namespace) -> int:
    config = load_config(_config_path(args))
    client = OllamaConfig.from_dict(config.get("ollama"))
    if not is_available(client):
        print(f"Ollama is not reachable at {client.base_url}", file=sys.stderr)
        return 1
    models = list_models(client)
    print(f"Ollama: {client.base_url}")
    print(f"Active: {client.model}")
    if client.fallback_models:
        print("Fallbacks: " + ", ".join(client.fallback_models))
    print("Installed:")
    for name in models:
        print(("  * " if name == client.model else "    ") + name)
    return 0


def cmd_models_use(args: argparse.Namespace) -> int:
    config = load_config(_config_path(args))
    client = OllamaConfig.from_dict(config.get("ollama"))
    if not is_available(client):
        raise ValueError(f"Ollama is not reachable at {client.base_url}")
    installed = list_models(client)
    if args.name not in installed:
        raise ValueError("Model not installed. Choose one of: " + ", ".join(installed))
    config.setdefault("ollama", {})["model"] = args.name
    save_config(config, _config_path(args))
    print(f"Active Ollama model set to {args.name}")
    return 0


def cmd_mail_compose(args: argparse.Namespace) -> int:
    body = _read_text(args.body_file) if args.body_file else args.body
    query = urllib.parse.urlencode(
        {"view": "cm", "fs": "1", "to": args.to, "su": args.subject, "body": body}
    )
    url = "https://mail.google.com/mail/?" + query
    print(url)
    if args.open:
        webbrowser.open(url)
        print("Opened in the default browser. Review before sending; nothing was sent.")
    else:
        print("Open this URL in Brave or Firefox, review, and send manually.")
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    profile = _load_profile(args)
    country = args.country or profile.get("relocation", {}).get("target_country", "FI")
    arrival = args.arrival or "2027-03-01"
    text = relocation_plan(country, arrival, profile)
    if args.out:
        out = Path(args.out).expanduser()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"Plan written to {out}")
    else:
        print(text)
    return 0


def cmd_dashboard(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        job_count = conn.execute("SELECT count(*) AS n FROM jobs").fetchone()["n"]
        app_count = conn.execute("SELECT count(*) AS n FROM applications").fetchone()["n"]
        task_count = conn.execute("SELECT count(*) AS n FROM agent_tasks WHERE status = 'queued'").fetchone()["n"]
        latest_jobs = list_jobs(conn, limit=5)
        app_statuses = status_counts(conn)
        summary = earnings_summary(conn)
        email_classes = list(conn.execute(
            "SELECT classification, count(*) AS n FROM emails GROUP BY classification ORDER BY n DESC"
        ))
    print("=" * 60)
    print("APPLE 1 - CAREER")
    print("=" * 60)
    print(f"Jobs tracked: {job_count} | application packets: {app_count} | queued agent tasks: {task_count}")
    if app_statuses:
        print("Application stages: " + ", ".join(f"{name}={count}" for name, count in sorted(app_statuses.items())))
    else:
        print("Application stages: none yet (create a packet, then record each real stage).")
    for row in latest_jobs:
        print(f"  #{row['id']} [{row['score'] or '-'}] {row['title']} - {row['company']} ({row['recommendation'] or 'unscored'})")
    if email_classes:
        print("Inbox triage: " + ", ".join(f"{row['classification']}={row['n']}" for row in email_classes))
    print()
    print("=" * 60)
    print("APPLE 2 - CASH")
    print("=" * 60)
    print(_format_money(summary))
    print("Nothing is submitted, sent, purchased or changed automatically.")
    return 0


def cmd_security_check(args: argparse.Namespace) -> int:
    data = _data_dir(args)
    profile = _load_profile(args)
    config = load_config(_config_path(args))
    print(format_report(security_report(data, profile=profile, config=config)))
    return 0


def cmd_security_harden(args: argparse.Namespace) -> int:
    changed = harden_permissions(_data_dir(args))
    print(f"Hardened {len(changed)} path(s).")
    for item in changed[:30]:
        print(f"  {item}")
    if len(changed) > 30:
        print(f"  ... and {len(changed) - 30} more")
    return 0


def _orchestrator(args: argparse.Namespace) -> Orchestrator:
    config = load_config(_config_path(args))
    ollama_config = OllamaConfig.from_dict(config.get("ollama"))
    return Orchestrator(
        ollama_config,
        audit_path=_data_dir(args) / "audit.log",
        max_steps=int(config.get("agents", {}).get("control", {}).get("max_steps", 3)),
    )


def cmd_agent_run(args: argparse.Namespace) -> int:
    orchestrator = _orchestrator(args)
    result = orchestrator.run_agent(args.agent, args.task)
    print(f"Agent: {result.agent}\nSource: {result.source}")
    if result.error:
        print(f"Error: {result.error}")
    print()
    print(result.reply)
    return 0 if result.source != "error" else 1


def cmd_agent_control(args: argparse.Namespace) -> int:
    orchestrator = _orchestrator(args)
    payload = orchestrator.run_control(args.goal)
    print(payload["summary"])
    print()
    print("Plan:")
    for index, step in enumerate(payload["steps"], start=1):
        print(f"  {index}. [{step['agent']}] {step['task']}")
    print()
    for index, result in enumerate(payload["results"], start=1):
        print(f"--- {index}. {result['agent'].upper()} ({result['source']}) ---")
        if result["error"]:
            print(f"Error: {result['error']}")
        print(result["reply"])
        print()
    return 0


def cmd_agent_enqueue(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        task_id = enqueue_task(conn, args.agent, args.task)
    print(f"Task #{task_id} queued for the 24/7 advisory worker.")
    return 0


def cmd_agent_tasks(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        rows = list_tasks(conn, limit=args.limit)
    print(_table(
        ["ID", "Agent", "Status", "Created", "Task"],
        [[row["id"], row["agent"], row["status"], row["created_at"], row["task"][:60]] for row in rows],
    ))
    return 0


def cmd_agent_cancel(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        ok = cancel_task(conn, args.id)
    print("Cancelled." if ok else "Task not found or already finished.")
    return 0 if ok else 1


def cmd_monitor(args: argparse.Namespace) -> int:
    import time
    from .db import utc_now
    from .monitor import monitor_snapshot

    config = load_config(_config_path(args))
    ollama_config = OllamaConfig.from_dict(config.get("ollama"))
    profile = _load_profile(args)

    def take_snapshot() -> dict[str, Any]:
        available = is_available(ollama_config)
        models = list_models(ollama_config) if available else []
        with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
            return monitor_snapshot(
                conn,
                profile=profile,
                worker={"running": False, "counts": {}},
                ollama={
                    "available": available,
                    "model": ollama_config.model,
                    "model_installed": ollama_config.model in models,
                    "models": models,
                },
                profile_issues=validate_profile(profile),
            )

    def render(snapshot: dict[str, Any]) -> str:
        lines = [f"STATUS: {snapshot['status'].upper()} · {snapshot['checked_at']}"]
        for alert in snapshot["alerts"]:
            lines.append(f"  ! {alert}")
        for action in snapshot["next_actions"]:
            lines.append(f"  -> {action}")
        lines.append("Advisory only. Nothing is sent or changed.")
        return "\n".join(lines)

    interval = max(5, int(getattr(args, "interval", 30) or 30))
    limit = max(0, int(getattr(args, "count", 0) or 0))
    if not getattr(args, "watch", False):
        print(render(take_snapshot()))
        return 0
    print(f"Watch mode: checking every {interval}s. Press Ctrl+C to stop. Nothing is sent or changed.", flush=True)
    seen = 0
    last_signature = None
    try:
        while True:
            snapshot = take_snapshot()
            signature = repr((snapshot["alerts"], snapshot["next_actions"], snapshot["status"]))
            if signature != last_signature:
                print(f"\n[{utc_now()}]")
                print(render(snapshot), flush=True)
                last_signature = signature
            else:
                print(f"[{utc_now()}] no change ({snapshot['status']})", flush=True)
            seen += 1
            if limit and seen >= limit:
                break
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nMonitor stopped. Nothing is sent or changed.")
    return 0


def cmd_assistant_agents(args: argparse.Namespace) -> int:
    for item in assistant_catalog():
        print(f"{item['id']}: {item['name']} — {item['role']}")
        print(f"  {item['tagline']}")
        for prompt in item["quick_prompts"]:
            print(f"  - {prompt}")
    return 0


def cmd_assistant_chat(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        service = AssistantService(conn, _orchestrator(args), _load_profile(args))
        result = service.ask(args.agent, args.message, conversation_id=args.conversation)
    print(f"[{result['agent_name']}] conversation #{result['conversation_id']} · {result['source']}")
    if result["error"]:
        print(f"Note: {result['error']}")
    print()
    print(result["reply"])
    return 0 if result.get("ok", True) else 1


def cmd_assistant_chats(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        rows = list_conversations(conn, agent=args.agent, limit=args.limit)
    print(_table(
        ["ID", "Agent", "Updated", "Messages", "Title"],
        [[row["id"], row["agent"], row["updated_at"], row["message_count"], row["title"][:50]] for row in rows],
    ))
    return 0


def cmd_assistant_show(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        conversation = get_conversation(conn, args.id)
    if conversation is None:
        raise ValueError(f"Conversation {args.id} not found")
    print(f"# Conversation {conversation['id']} · {conversation['agent']} · {conversation['title']}")
    for message in conversation["messages"]:
        role = "YOU" if message["role"] == "user" else message["role"].upper()
        print(f"\n[{role}] {message['created_at']}")
        print(message["content"])
    return 0


def cmd_assistant_delete(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        deleted = delete_conversation(conn, args.id)
    print("Conversation deleted." if deleted else "Conversation not found.")
    return 0 if deleted else 1


def cmd_leads_add(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        lead_id = add_lead(
            conn,
            name=args.name,
            contact=args.contact,
            channel=args.channel,
            service=args.service,
            stage=args.stage,
            value=args.value,
            currency=args.currency,
            next_action=args.next_action,
            next_follow_up=args.next_follow_up,
            notes=args.notes,
        )
    print(f"Lead #{lead_id} added.")
    return 0


def cmd_leads_list(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        rows = list_leads(conn, stage=args.stage, limit=args.limit)
    print(_table(
        ["ID", "Name", "Stage", "Service", "Value", "Next follow-up", "Next action"],
        [
            [
                row["id"], row["name"][:28], row["stage"], row["service"][:28],
                f"{row['value']:.0f} {row['currency']}", row["next_follow_up"] or "-",
                row["next_action"][:36],
            ]
            for row in rows
        ],
    ))
    return 0


def cmd_leads_update(args: argparse.Namespace) -> int:
    fields: dict[str, Any] = {}
    for key in ("name", "contact", "channel", "service", "stage", "value", "currency",
                "next_action", "next_follow_up", "notes"):
        value = getattr(args, key)
        if value is not None:
            fields[key] = value
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        updated = update_lead(conn, args.id, **fields)
    if not updated:
        raise ValueError(f"Lead {args.id} not found")
    print(f"Lead #{args.id} updated.")
    return 0


def cmd_leads_delete(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        deleted = delete_lead(conn, args.id)
    print("Lead deleted." if deleted else "Lead not found.")
    return 0 if deleted else 1


def cmd_leads_summary(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        summary = pipeline_summary(conn)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


def cmd_leads_outreach(args: argparse.Namespace) -> int:
    with closing(init_db(_data_dir(args) / "jobcopilot.db")) as conn:
        row = get_lead(conn, args.id)
    if row is None:
        raise ValueError(f"Lead {args.id} not found")
    draft = outreach_draft(row, profile=_load_profile(args))
    print(f"Subject: {draft['subject']}\n")
    print("--- First message ---")
    print(draft["first_message"])
    print("\n--- Follow-up ---")
    print(draft["follow_up"])
    print("\n--- Proposal outline ---")
    print("\n".join(draft["proposal_outline"]))
    print(f"\n{draft['disclaimer']}")
    return 0


def cmd_worker_run(args: argparse.Namespace) -> int:
    config = load_config(_config_path(args))
    worker = AgentWorker(
        _data_dir(args) / "jobcopilot.db",
        _orchestrator(args),
        poll_seconds=float(config.get("worker", {}).get("poll_seconds", 5)),
    )
    worker.start()
    print("Advisory worker running. Ctrl+C to stop. It cannot submit, send or spend.")
    try:
        while worker.is_alive():
            time.sleep(1)
    except KeyboardInterrupt:
        worker.stop()
        worker.join(timeout=5)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="jobcopilot", description="EarnStudio six-agent advisory engine (CLI)")
    parser.add_argument("--data-dir", default=os.environ.get("JOBCOPILOT_DATA", "data/copilot"))
    parser.add_argument("--config", default=None, help="Path to config.json (default: <data-dir>/config.json)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="Create data, config, profile and database")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_init)

    profile = sub.add_parser("profile", help="Profile commands")
    profile_sub = profile.add_subparsers(dest="profile_command", required=True)
    p = profile_sub.add_parser("check")
    p.set_defaults(func=cmd_profile_check)

    job = sub.add_parser("job", help="Job pipeline")
    job_sub = job.add_subparsers(dest="job_command", required=True)
    p = job_sub.add_parser("add")
    p.add_argument("--title")
    p.add_argument("--company", default="")
    p.add_argument("--location", default="")
    p.add_argument("--url", default="")
    p.add_argument("--source", default="manual")
    p.add_argument("--file", default="-", help="Job description file, or - for stdin")
    p.set_defaults(func=cmd_job_add)
    p = job_sub.add_parser("list")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=cmd_job_list)
    p = job_sub.add_parser("show")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_job_show)
    p = job_sub.add_parser("score")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_job_score)

    p = sub.add_parser("draft", help="Print a cover letter or email draft")
    p.add_argument("id", type=int)
    p.add_argument("--kind", choices=["cover", "email"], default="cover")
    p.set_defaults(func=cmd_draft)

    p = sub.add_parser("packet", help="Create an application packet for human review")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_packet)

    app = sub.add_parser("app", help="Application records")
    app_sub = app.add_subparsers(dest="app_command", required=True)
    p = app_sub.add_parser("list")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=cmd_app_list)
    p = app_sub.add_parser("mark-submitted", help="Record that YOU submitted an application")
    p.add_argument("id", type=int)
    p.add_argument("--confirm", action="store_true")
    p.set_defaults(func=cmd_app_mark_submitted)
    p = app_sub.add_parser("status", help="Update the real stage: interview, offer, hired, rejected...")
    p.add_argument("id", type=int)
    p.add_argument("--status", choices=APPLICATION_STATUSES, required=True)
    p.add_argument("--note", default="")
    p.set_defaults(func=cmd_app_status)

    inbox = sub.add_parser("inbox", help="Read-only email triage")
    inbox_sub = inbox.add_subparsers(dest="inbox_command", required=True)
    p = inbox_sub.add_parser("scan")
    p.add_argument("--host", default="")
    p.add_argument("--user", default="")
    p.add_argument("--port", type=int, default=993)
    p.add_argument("--folder", default="INBOX")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=cmd_inbox_scan)
    p = inbox_sub.add_parser("list")
    p.add_argument("--limit", type=int, default=30)
    p.set_defaults(func=cmd_inbox_list)

    money = sub.add_parser("money", help="Cash ledger for stores, freelance and salary")
    money_sub = money.add_subparsers(dest="money_command", required=True)
    source = money_sub.add_parser("source")
    source_sub = source.add_subparsers(dest="source_command", required=True)
    p = source_sub.add_parser("add")
    p.add_argument("--name", required=True)
    p.add_argument("--kind", default="other")
    p.add_argument("--currency", default="INR")
    p.set_defaults(func=cmd_money_source_add)
    p = source_sub.add_parser("list")
    p.set_defaults(func=cmd_money_source_list)
    p = money_sub.add_parser("add")
    p.add_argument("--date", default=date.today().isoformat())
    p.add_argument("--type", default="other")
    p.add_argument("--direction", choices=["in", "out"], required=True)
    p.add_argument("--amount", type=float, required=True)
    p.add_argument("--currency", default="INR")
    p.add_argument("--source", default="")
    p.add_argument("--note", default="")
    p.set_defaults(func=cmd_money_add)
    p = money_sub.add_parser("import")
    p.add_argument("--file", required=True)
    p.add_argument("--source", default="")
    p.set_defaults(func=cmd_money_import)
    p = money_sub.add_parser("list")
    p.add_argument("--month", default=None)
    p.add_argument("--source", default="")
    p.add_argument("--limit", type=int, default=50)
    p.set_defaults(func=cmd_money_list)
    p = money_sub.add_parser("summary")
    p.add_argument("--month", default=None)
    p.add_argument("--source", default="")
    p.set_defaults(func=cmd_money_summary)

    lab = money_sub.add_parser("lab", help="Calculators and hype/risk checks")
    lab_sub = lab.add_subparsers(dest="lab_command", required=True)
    p = lab_sub.add_parser("claim", help="Evaluate a get-rich-quick claim")
    p.add_argument("--text", default="")
    p.add_argument("--file", default="-", help="Text file or - for stdin")
    p.set_defaults(func=cmd_money_claim)
    p = lab_sub.add_parser("unit", help="Unit economics and break-even")
    p.add_argument("--price", type=float, required=True)
    p.add_argument("--product-cost", type=float, default=0)
    p.add_argument("--shipping", type=float, default=0)
    p.add_argument("--platform-fee-pct", type=float, default=0)
    p.add_argument("--payment-fee-pct", type=float, default=0)
    p.add_argument("--payment-fee-fixed", type=float, default=0)
    p.add_argument("--ad-cost", type=float, default=0)
    p.add_argument("--refund-rate-pct", type=float, default=0)
    p.add_argument("--tax-pct", type=float, default=0)
    p.add_argument("--fixed-monthly-cost", type=float, default=0)
    p.add_argument("--units", type=int, default=100)
    p.set_defaults(func=cmd_money_unit)
    p = lab_sub.add_parser("goal", help="Turn a money target into required sales")
    p.add_argument("--target", type=float, required=True)
    p.add_argument("--currency", default="INR")
    p.add_argument("--days", type=int, required=True)
    p.add_argument("--avg-price", type=float, required=True)
    p.add_argument("--margin-pct", type=float, required=True)
    p.set_defaults(func=cmd_money_goal)
    p = lab_sub.add_parser("offer", help="Build a service offer and outreach plan")
    p.add_argument("--service", required=True)
    p.add_argument("--customer", required=True)
    p.add_argument("--price", type=float, required=True)
    p.add_argument("--currency", default="INR")
    p.add_argument("--hours", type=float, default=6)
    p.add_argument("--skills", default="", help="Comma-separated; defaults to profile skills")
    p.set_defaults(func=cmd_money_offer)
    p = lab_sub.add_parser("sixmonth", help="Build a 6-month plan using the seven OMEGA agent roles in order")
    p.add_argument("--target", type=float, required=True)
    p.add_argument("--currency", default="INR")
    p.add_argument("--months", type=int, default=6)
    p.add_argument("--avg-price", type=float, default=8000)
    p.add_argument("--margin-pct", type=float, default=70)
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_money_sixmonth)

    experiment = money_sub.add_parser("experiment", help="Small, bounded money experiments")
    experiment_sub = experiment.add_subparsers(dest="experiment_command", required=True)
    p = experiment_sub.add_parser("add")
    p.add_argument("--name", required=True)
    p.add_argument("--hypothesis", required=True)
    p.add_argument("--start", default=date.today().isoformat())
    p.add_argument("--end", required=True)
    p.add_argument("--budget", type=float, default=0)
    p.add_argument("--currency", default="INR")
    p.add_argument("--stop-loss", type=float, default=0)
    p.add_argument("--success-metric", default="")
    p.add_argument("--notes", default="")
    p.set_defaults(func=cmd_experiment_add)
    p = experiment_sub.add_parser("list")
    p.add_argument("--limit", type=int, default=30)
    p.set_defaults(func=cmd_experiment_list)
    p = experiment_sub.add_parser("update")
    p.add_argument("id", type=int)
    p.add_argument("--status", default=None)
    p.add_argument("--revenue", type=float, default=None)
    p.add_argument("--cost", type=float, default=None)
    p.add_argument("--notes", default=None)
    p.set_defaults(func=cmd_experiment_update)
    p = experiment_sub.add_parser("summary")
    p.set_defaults(func=cmd_experiment_summary)

    mail = sub.add_parser("mail", help="Open a pre-filled Gmail compose draft (never sends)")
    mail_sub = mail.add_subparsers(dest="mail_command", required=True)
    p = mail_sub.add_parser("compose")
    p.add_argument("--to", default="")
    p.add_argument("--subject", default="")
    p.add_argument("--body", default="")
    p.add_argument("--body-file", default=None)
    p.add_argument("--open", action="store_true", help="Open the compose URL in the default browser")
    p.set_defaults(func=cmd_mail_compose)

    models = sub.add_parser("models", help="List or switch installed Ollama models")
    models_sub = models.add_subparsers(dest="models_command", required=True)
    p = models_sub.add_parser("list")
    p.set_defaults(func=cmd_models_list)
    p = models_sub.add_parser("use")
    p.add_argument("name")
    p.set_defaults(func=cmd_models_use)

    p = sub.add_parser("plan", help="Write a relocation/income plan")
    p.add_argument("--country", default=None)
    p.add_argument("--arrival", default=None)
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_plan)

    p = sub.add_parser("dashboard", help="Print the two-apple dashboard")
    p.set_defaults(func=cmd_dashboard)

    security = sub.add_parser("security", help="Local security checks")
    security_sub = security.add_subparsers(dest="security_command", required=True)
    p = security_sub.add_parser("check")
    p.set_defaults(func=cmd_security_check)
    p = security_sub.add_parser("harden")
    p.set_defaults(func=cmd_security_harden)

    agent = sub.add_parser("agent", help="Run the Control/Career/Commerce agents")
    agent_sub = agent.add_subparsers(dest="agent_command", required=True)
    p = agent_sub.add_parser("run")
    p.add_argument("--agent", choices=["control", "career", "commerce", "engineer", "developer", "monitor"], required=True)
    p.add_argument("--task", required=True)
    p.set_defaults(func=cmd_agent_run)
    p = agent_sub.add_parser("control")
    p.add_argument("--goal", required=True)
    p.set_defaults(func=cmd_agent_control)
    p = agent_sub.add_parser("enqueue")
    p.add_argument("--agent", choices=["control", "career", "commerce", "engineer", "developer", "monitor"], required=True)
    p.add_argument("--task", required=True)
    p.set_defaults(func=cmd_agent_enqueue)
    p = agent_sub.add_parser("tasks")
    p.add_argument("--limit", type=int, default=30)
    p.set_defaults(func=cmd_agent_tasks)
    p = agent_sub.add_parser("cancel")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_agent_cancel)

    p = sub.add_parser("monitor", help="Read-only monitor; use --watch to keep checking")
    p.add_argument("--watch", action="store_true", help="Keep checking and print when alerts change")
    p.add_argument("--interval", type=int, default=30, help="Seconds between watch checks (min 5)")
    p.add_argument("--count", type=int, default=0, help="Stop after N checks (0 = until Ctrl+C)")
    p.set_defaults(func=cmd_monitor)

    assistant = sub.add_parser("assistant", help="Chat with any agent as a persistent assistant")
    assistant_sub = assistant.add_subparsers(dest="assistant_command", required=True)
    p = assistant_sub.add_parser("agents", help="Show all assistants and their quick prompts")
    p.set_defaults(func=cmd_assistant_agents)
    p = assistant_sub.add_parser("chat", help="Send one message to an assistant")
    p.add_argument("--agent", choices=["control", "career", "commerce", "engineer", "developer", "monitor"], default="control")
    p.add_argument("--message", required=True)
    p.add_argument("--conversation", type=int, default=None)
    p.set_defaults(func=cmd_assistant_chat)
    p = assistant_sub.add_parser("chats", help="List saved conversations")
    p.add_argument("--agent", choices=["control", "career", "commerce", "engineer", "developer", "monitor"], default=None)
    p.add_argument("--limit", type=int, default=30)
    p.set_defaults(func=cmd_assistant_chats)
    p = assistant_sub.add_parser("show", help="Show one conversation")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_assistant_show)
    p = assistant_sub.add_parser("delete", help="Delete one conversation")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_assistant_delete)

    leads = sub.add_parser("leads", help="Zero-cost client and outreach pipeline")
    leads_sub = leads.add_subparsers(dest="leads_command", required=True)
    p = leads_sub.add_parser("add")
    p.add_argument("--name", required=True)
    p.add_argument("--contact", default="")
    p.add_argument("--channel", default="")
    p.add_argument("--service", default="")
    p.add_argument("--stage", choices=LEAD_STAGES, default="lead")
    p.add_argument("--value", type=float, default=0)
    p.add_argument("--currency", default="USD")
    p.add_argument("--next-action", default="")
    p.add_argument("--next-follow-up", default="")
    p.add_argument("--notes", default="")
    p.set_defaults(func=cmd_leads_add)
    p = leads_sub.add_parser("list")
    p.add_argument("--stage", choices=LEAD_STAGES, default=None)
    p.add_argument("--limit", type=int, default=100)
    p.set_defaults(func=cmd_leads_list)
    p = leads_sub.add_parser("update")
    p.add_argument("id", type=int)
    p.add_argument("--name", default=None)
    p.add_argument("--contact", default=None)
    p.add_argument("--channel", default=None)
    p.add_argument("--service", default=None)
    p.add_argument("--stage", choices=LEAD_STAGES, default=None)
    p.add_argument("--value", type=float, default=None)
    p.add_argument("--currency", default=None)
    p.add_argument("--next-action", default=None)
    p.add_argument("--next-follow-up", default=None)
    p.add_argument("--notes", default=None)
    p.set_defaults(func=cmd_leads_update)
    p = leads_sub.add_parser("delete")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_leads_delete)
    p = leads_sub.add_parser("summary")
    p.set_defaults(func=cmd_leads_summary)
    p = leads_sub.add_parser("outreach", help="Draft editable outreach for a lead")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_leads_outreach)

    p = sub.add_parser("worker", help="Run the 24/7 advisory task worker headless")
    p.set_defaults(func=cmd_worker_run)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except (ValueError, FileNotFoundError, sqlite3.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130
