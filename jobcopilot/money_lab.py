from __future__ import annotations

import math
import re
import sqlite3
from typing import Any

from .db import utc_now


EXPERIMENT_STATUSES = ["planned", "running", "succeeded", "failed", "stopped"]


def _pct(value: float, name: str) -> float:
    value = float(value)
    if not 0 <= value <= 100:
        raise ValueError(f"{name} must be between 0 and 100")
    return value


def _non_negative(value: float, name: str) -> float:
    value = float(value)
    if value < 0:
        raise ValueError(f"{name} must be non-negative")
    return value


def evaluate_claim(text: str) -> dict[str, Any]:
    """Evaluate a get-rich-quick claim. This is a heuristic, not proof."""
    text = (text or "").strip()
    low = text.lower()
    flags: list[dict[str, str]] = []
    amounts = re.findall(r"(?:[$€£₹]\s?[\d,]+|\b\d[\d,]*\s?(?:usd|eur|inr|dollars?|rupees?|euros?))", text, re.I)

    def add(flag_id: str, severity: str, label: str, why: str) -> None:
        if not any(item["id"] == flag_id for item in flags):
            flags.append({"id": flag_id, "severity": severity, "label": label, "why": why})

    if re.search(r"\b(no|zero)\s+(ads|advertising|marketing)\b", low):
        add("no_ads", "high", "Claims growth with no advertising", "A new business still needs attention, traffic or referrals. 'No ads' is not a business model by itself.")
    if re.search(r"\b(no|zero)\s+clients?\b", low):
        add("no_clients", "high", "Claims revenue with no clients or customers", "Someone must pay. Identify the customer and why they would buy.")
    if amounts and re.search(r"\bday\s*[12510]+\b|\bin\s+\d+\s+days?\b", low):
        add("specific_fast_returns", "high", "Specific fast-dollar promises", "Precise dollar amounts by short deadlines are a common engagement-bait pattern, not evidence.")
    if re.search(r"secret\s+prompt|prompt\s*#?\d+|3000\+\s+premium", low):
        add("secret_prompt", "medium", "Relies on a 'secret prompt'", "A prompt is not a product, distribution or proof of demand.")
    if re.search(r"\bguaranteed?\b|\brisk[- ]free\b|\bpassive\s+income\b", low):
        add("guarantee", "high", "Guaranteed or passive-income language", "No legitimate operator can guarantee profit.")
    if re.search(r"faceless\s+system|just\s+me.*laptop|no\s+team", low):
        add("faceless_hype", "medium", "Faceless/one-person hype framing", "Automation can help, but content, sales and support still consume time or money.")
    if re.search(r"\b(deposit|fee|invest\s+now|send\s+.*money|crypto\s+wallet)\b", low):
        add("fee_risk", "high", "Possible payment request", "Never pay to unlock a job, course or 'system'. Verify independently.")
    if re.search(r"\b(no\s+skills?|anyone\s+can)\b", low):
        add("no_skill_claim", "medium", "Claims anyone can do it with no skill", "Real margins come from a skill, distribution or an asset.")

    weights = {"high": 24, "medium": 12, "low": 5}
    risk = min(100, sum(weights[flag["severity"]] for flag in flags)) if flags else 10
    if not text:
        risk = 0
    if risk >= 60:
        verdict = "High-risk hype: do not spend money on this."
    elif risk >= 30:
        verdict = "Unproven: ask for evidence before spending time or money."
    else:
        verdict = "No strong hype signal found, but this is not proof of a real business."

    questions = [
        "What exactly is sold, and who pays for it?",
        "Where do customers come from without ads or an existing audience?",
        "What are the product, platform, refund and tax costs?",
        "What evidence exists besides a screenshot or a prompt?",
        "What is the maximum you can lose, and what is the stop-loss?",
    ]
    return {
        "risk_score": risk,
        "verdict": verdict,
        "flags": flags,
        "amounts_mentioned": amounts,
        "questions": questions,
        "disclaimer": "A local heuristic only. It cannot prove that an opportunity is legitimate or fraudulent.",
    }


def unit_economics(
    *,
    price: float,
    product_cost: float = 0,
    shipping: float = 0,
    platform_fee_pct: float = 0,
    payment_fee_pct: float = 0,
    payment_fee_fixed: float = 0,
    ad_cost: float = 0,
    refund_rate_pct: float = 0,
    tax_pct: float = 0,
    fixed_monthly_cost: float = 0,
    units: int = 100,
) -> dict[str, Any]:
    price = float(price)
    if price <= 0:
        raise ValueError("price must be greater than zero")
    product_cost = _non_negative(product_cost, "product_cost")
    shipping = _non_negative(shipping, "shipping")
    payment_fee_fixed = _non_negative(payment_fee_fixed, "payment_fee_fixed")
    ad_cost = _non_negative(ad_cost, "ad_cost")
    fixed_monthly_cost = _non_negative(fixed_monthly_cost, "fixed_monthly_cost")
    units = int(units)
    if units <= 0:
        raise ValueError("units must be greater than zero")
    platform_fee_pct = _pct(platform_fee_pct, "platform_fee_pct")
    payment_fee_pct = _pct(payment_fee_pct, "payment_fee_pct")
    refund_rate_pct = _pct(refund_rate_pct, "refund_rate_pct")
    tax_pct = _pct(tax_pct, "tax_pct")

    refund_loss = price * refund_rate_pct / 100
    platform_fee = price * platform_fee_pct / 100
    payment_fee = price * payment_fee_pct / 100 + payment_fee_fixed
    tax = price * tax_pct / 100
    net_revenue = price - refund_loss - platform_fee - payment_fee - tax
    contribution = net_revenue - product_cost - shipping - ad_cost
    margin_pct = (contribution / price * 100) if price else 0
    max_cpa = net_revenue - product_cost - shipping
    break_even_roas = (price / max_cpa) if max_cpa > 0 else None
    break_even_units = (
        math.ceil(fixed_monthly_cost / contribution) if contribution > 0 and fixed_monthly_cost > 0 else None
    )
    profit_at_units = contribution * units - fixed_monthly_cost
    warnings: list[str] = []
    if contribution <= 0:
        warnings.append("Negative contribution margin: every sale loses money. Do not scale.")
    elif margin_pct < 20:
        warnings.append("Thin margin (<20%). One refund or ad mistake can erase profit.")
    if ad_cost > max_cpa:
        warnings.append("Ad cost is above the maximum CPA; this unit loses money on paid traffic.")
    if refund_rate_pct >= 10:
        warnings.append("High refund assumption; verify the real rate.")
    if not warnings:
        warnings.append("Positive unit economics under these assumptions. Validate with real sales.")

    return {
        "price": round(price, 2),
        "net_revenue": round(net_revenue, 2),
        "total_variable_cost": round(product_cost + shipping + ad_cost + platform_fee + payment_fee + tax + refund_loss, 2),
        "contribution_per_unit": round(contribution, 2),
        "margin_pct": round(margin_pct, 2),
        "max_cpa": round(max_cpa, 2),
        "break_even_roas": round(break_even_roas, 2) if break_even_roas else None,
        "break_even_units": break_even_units,
        "profit_at_units": round(profit_at_units, 2),
        "units": units,
        "warnings": warnings,
    }


def goal_plan(
    *,
    target_amount: float,
    currency: str,
    days: int,
    average_price: float,
    margin_pct: float,
) -> dict[str, Any]:
    target_amount = float(target_amount)
    average_price = float(average_price)
    days = int(days)
    margin_pct = _pct(margin_pct, "margin_pct")
    if target_amount <= 0:
        raise ValueError("target_amount must be greater than zero")
    if average_price <= 0:
        raise ValueError("average_price must be greater than zero")
    if days <= 0:
        raise ValueError("days must be greater than zero")
    profit_per_unit = average_price * margin_pct / 100
    if profit_per_unit <= 0:
        raise ValueError("margin_pct must produce a positive profit per unit")
    sales_needed = math.ceil(target_amount / profit_per_unit)
    sales_per_day = sales_needed / days
    gross_revenue = sales_needed * average_price
    estimated_costs = gross_revenue - target_amount
    weekly = []
    for week in range(1, math.ceil(days / 7) + 1):
        elapsed = min(days, week * 7)
        weekly.append(
            {
                "week": week,
                "cumulative_profit_target": round(target_amount * elapsed / days, 2),
                "cumulative_sales_target": math.ceil(sales_needed * elapsed / days),
            }
        )
    warnings: list[str] = []
    if sales_per_day > 5:
        warnings.append("This needs more than 5 sales per day. Verify delivery capacity and demand.")
    if sales_per_day > 20:
        warnings.append("Extremely high volume for one person. Recheck the price or margin.")
    if margin_pct < 30:
        warnings.append("Low margin. A refund or platform fee can wipe out the month.")
    if target_amount > 500000 and days <= 30:
        warnings.append("Aggressive target for 30 days. Do not rely on it for rent or an emergency.")
    warnings.append("This is arithmetic, not a forecast. Demand must be validated with real customers.")

    return {
        "target_amount": round(target_amount, 2),
        "currency": currency.upper(),
        "days": days,
        "profit_per_unit": round(profit_per_unit, 2),
        "sales_needed": sales_needed,
        "sales_per_day": round(sales_per_day, 2),
        "gross_revenue_needed": round(gross_revenue, 2),
        "estimated_costs": round(estimated_costs, 2),
        "weekly_milestones": weekly,
        "warnings": warnings,
    }


def offer_plan(
    *,
    service: str,
    customer: str,
    price: float,
    currency: str,
    delivery_hours: float,
    skills: list[str] | None = None,
) -> dict[str, Any]:
    price = float(price)
    delivery_hours = float(delivery_hours)
    if price <= 0 or delivery_hours <= 0:
        raise ValueError("price and delivery_hours must be greater than zero")
    skills = skills or []
    diagnostic = max(500, round(price * 0.25 / 100) * 100)
    retainer = max(1000, round(price * 0.5 / 100) * 100)
    return {
        "service": service,
        "customer": customer,
        "currency": currency.upper(),
        "positioning": f"I help {customer} with {service} using a clear, fixed-scope process.",
        "packages": [
            {
                "name": "Paid diagnostic",
                "price": diagnostic,
                "scope": "Audit, written findings and a fix plan. Credited toward a project.",
                "risk": "Low",
            },
            {
                "name": "Core project",
                "price": round(price, 2),
                "scope": f"Fixed deliverable, {delivery_hours:g} hours, one revision round.",
                "risk": "Medium",
            },
            {
                "name": "Monthly support",
                "price": retainer,
                "scope": "Priority support, small fixes and a monthly report.",
                "risk": "Low",
            },
        ],
        "proof": [
            "One before/after example with dummy or anonymised data.",
            "A one-page scope and what is not included.",
            "A simple payment schedule: 50% start, 50% delivery.",
        ],
        "outreach": [
            f"List 30 {customer} leads with a real contact route.",
            "Send 5 short, specific messages per day. No mass spam.",
            "Follow up once after 2 days and once after 7 days.",
            "Ask every happy client for a testimonial and referral.",
        ],
        "skills_used": skills,
        "warnings": [
            "Do not promise a guaranteed result, ranking or income.",
            "Do not take a job that needs a certificate or legal permission you do not have.",
            "Track hours and costs; raise the price if the margin is negative.",
        ],
    }


AGENT_ROLES = [
    {"agent": "OMEGA", "role": "Orchestrator", "job": "Set the monthly target, split work, check every agent's output and stop bad experiments."},
    {"agent": "FRIDAY", "role": "Research", "job": "Find niches, competitors, prices and proof of demand before building anything."},
    {"agent": "MAYA", "role": "Offer and content", "job": "Write the offer, portfolio, outreach and customer-facing copy."},
    {"agent": "CLARA", "role": "Money and follow-up", "job": "Track every rupee, invoices, email and follow-up in the ledger."},
    {"agent": "JARVIS", "role": "Systems", "job": "Set up the store, templates, backups, forms and repeatable delivery."},
    {"agent": "VENOM", "role": "Defense", "job": "Check scams, fees, data exposure, refund risk and platform policy before spending."},
    {"agent": "ULTRON", "role": "Strategy", "job": "Review unit economics, kill weak offers and scale only what has positive margin."},
]


def six_month_earning_plan(
    *,
    target_amount: float,
    currency: str = "INR",
    months: int = 6,
    average_price: float = 8000,
    margin_pct: float = 70,
) -> dict[str, Any]:
    """A bounded six-month plan using the seven OMEGA agent roles in order.

    The plan is a schedule and a scorecard, not a forecast or a guarantee.
    """
    target_amount = float(target_amount)
    average_price = float(average_price)
    months = int(months)
    margin_pct = _pct(margin_pct, "margin_pct")
    if target_amount <= 0 or average_price <= 0 or months <= 0:
        raise ValueError("target_amount, average_price and months must be positive")
    profit_per_unit = average_price * margin_pct / 100
    if profit_per_unit <= 0:
        raise ValueError("margin_pct must produce positive profit per unit")

    weights = list(range(1, months + 1))
    total_weight = sum(weights)
    monthly: list[dict[str, Any]] = []
    cumulative = 0.0
    for month in range(1, months + 1):
        target = round(target_amount * weights[month - 1] / total_weight, 2)
        cumulative = round(cumulative + target, 2)
        sales = math.ceil(target / profit_per_unit)
        monthly.append(
            {
                "month": month,
                "profit_target": target,
                "cumulative_profit_target": cumulative,
                "sales_needed": sales,
                "sales_per_day": round(sales / 30, 2),
                "lead_agent": ["OMEGA", "FRIDAY", "MAYA", "CLARA", "JARVIS", "ULTRON"][
                    (month - 1) % 6
                ],
                "auditor": "VENOM",
            }
        )

    phases = [
        {
            "month": 1,
            "theme": "Foundation and first paid work",
            "tasks": [
                "Fix one canonical CV, phone, email and degree status.",
                "Choose two service offers: IT support and Excel/Python cleanup.",
                "Build a one-page portfolio with 3 dummy before/after examples.",
                "List 50 real leads and contact 10 per week.",
                "Apply to 20 high-fit jobs and prepare 2 application packets.",
                "Open the ledger and record every sale, cost and hour.",
                "Deliver 1-2 small paid jobs; ask for testimonials.",
            ],
            "gate": "At least one real paid job and a positive contribution margin.",
        },
        {
            "month": 2,
            "theme": "Repeatable delivery",
            "tasks": [
                "Turn the best job into a fixed-scope package.",
                "Deliver 5-8 paid jobs or one monthly retainer.",
                "Apply to 30 more jobs and do 4 interview practice sessions.",
                "Publish 4 useful proof posts; no spam.",
                "Review refunds, hours and errors every Friday.",
            ],
            "gate": "Two testimonials and at least 50% of the month from repeatable work.",
        },
        {
            "month": 3,
            "theme": "Productize and raise margin",
            "tasks": [
                "Raise the price on the offer with the best demand.",
                "Create a paid diagnostic and a monthly support package.",
                "Contact 100 qualified leads and follow up twice.",
                "Apply to 30 jobs; track interviews and visa questions.",
                "Cut any offer below 30% margin.",
            ],
            "gate": "Positive margin for 4 consecutive weeks and a 3-month pipeline.",
        },
        {
            "month": 4,
            "theme": "Systemize and prepare relocation",
            "tasks": [
                "Automate quotes, reports and follow-ups.",
                "Get two retainer clients or one larger project.",
                "Prepare passport, transcripts, certificates and permit checklist.",
                "Apply to 30 sponsored roles and rehearse the relocation answer.",
                "Back up the ledger weekly.",
            ],
            "gate": "Relocation documents ready and 2+ live interview processes.",
        },
        {
            "month": 5,
            "theme": "Scale only what works",
            "tasks": [
                "Double down on the best channel; stop the worst.",
                "Ask every client for a referral.",
                "Raise prices again if demand is strong.",
                "Apply to 30 jobs and negotiate offers.",
                "Stress-test the plan with VENOM: fees, scams, data, refunds.",
            ],
            "gate": "A signed offer or a stable self-employed runway.",
        },
        {
            "month": 6,
            "theme": "Stabilize and fly",
            "tasks": [
                "Finish or hand over client work with written scope.",
                "Collect invoices and statements.",
                "Complete permit, insurance, housing and travel steps.",
                "Keep a 3-month cash buffer if possible.",
                "Freeze experiments and write the next 90-day plan.",
            ],
            "gate": "Permit, cash buffer and signed work/study arrangement verified.",
        },
    ]
    phases = phases[:months] if months <= len(phases) else phases + [
        {"month": m, "theme": "Continue the operating loop", "tasks": [
            "Keep 10 leads/day, 3 proposals/week, 1 delivery improvement/week.",
            "Review the ledger and stop-loss every Friday.",
        ], "gate": "Positive margin and a live pipeline."}
        for m in range(len(phases) + 1, months + 1)
    ]

    return {
        "target_amount": round(target_amount, 2),
        "currency": currency.upper(),
        "months": months,
        "average_price": round(average_price, 2),
        "margin_pct": margin_pct,
        "profit_per_unit": round(profit_per_unit, 2),
        "agent_roles": AGENT_ROLES,
        "monthly_targets": monthly,
        "phases": phases,
        "scorecard": [
            "Revenue and gross profit",
            "Contribution margin %",
            "Active clients / retainers",
            "Pipeline value",
            "Applications, interviews and offers",
            "Hours per delivery",
            "Refunds and errors",
            "Cash buffer (months)",
        ],
        "stop_rules": [
            "Stop an offer if contribution margin is below 20% for two weeks.",
            "Stop paid ads if cost per sale is above max CPA.",
            "Refuse any job, course or visa that asks for a deposit or fee.",
            "Pause a client who expands scope without a written change order.",
            "If you are 30% behind for two months, cut the target or double outreach.",
            "If 30 applications produce no interview, fix the CV, role fit or language.",
        ],
        "disclaimer": (
            "This is a schedule and scorecard, not a promise of income. The Instagram "
            "'secret prompt' claim is not evidence of a business. Real demand, delivery, "
            "costs and visa rules decide the outcome."
        ),
    }


def six_month_plan_markdown(plan: dict[str, Any]) -> str:
    lines = [
        f"# Six-month earning plan ({plan['months']} months)",
        "",
        f"**Target:** {plan['currency']} {plan['target_amount']:,.0f} profit  ",
        f"**Assumption:** average sale {plan['currency']} {plan['average_price']:,.0f}, "
        f"margin {plan['margin_pct']:g}%, profit/unit {plan['currency']} {plan['profit_per_unit']:,.0f}",
        "",
        "> This is a plan and scorecard, not a guarantee. The 'secret prompt' reel is hype.",
        "",
        "## Seven agents, one after another",
        "| Agent | Role | Job |",
        "|---|---|---|",
    ]
    for item in plan["agent_roles"]:
        lines.append(f"| {item['agent']} | {item['role']} | {item['job']} |")

    lines.extend(["", "## Monthly targets", "| Month | Lead | Profit target | Cumulative | Sales needed | Sales/day |",
                  "|---|---|---|---|---|---|"])
    for item in plan["monthly_targets"]:
        lines.append(
            f"| {item['month']} | {item['lead_agent']} | {plan['currency']} {item['profit_target']:,.0f} | "
            f"{plan['currency']} {item['cumulative_profit_target']:,.0f} | {item['sales_needed']} | {item['sales_per_day']} |"
        )

    for phase in plan["phases"]:
        lines.extend(["", f"## Month {phase['month']}: {phase['theme']}", ""])
        lines.extend(f"- [ ] {task}" for task in phase["tasks"])
        lines.append(f"\n**Gate:** {phase['gate']}")

    lines.extend(["", "## Weekly scorecard", ""])
    lines.extend(f"- [ ] {item}" for item in plan["scorecard"])
    lines.extend(["", "## Stop rules", ""])
    lines.extend(f"- {item}" for item in plan["stop_rules"])
    lines.extend(["", "## Honest note", "", plan["disclaimer"], ""])
    return "\n".join(lines)


def add_experiment(
    conn: sqlite3.Connection,
    *,
    name: str,
    hypothesis: str,
    start_date: str,
    end_date: str,
    budget: float,
    currency: str = "INR",
    stop_loss: float,
    success_metric: str,
    notes: str = "",
) -> int:
    if not name.strip() or not hypothesis.strip():
        raise ValueError("name and hypothesis are required")
    if float(budget) < 0 or float(stop_loss) < 0:
        raise ValueError("budget and stop_loss must be non-negative")
    now = utc_now()
    cursor = conn.execute(
        """
        INSERT INTO money_experiments
            (name, hypothesis, start_date, end_date, budget, currency, stop_loss,
             success_metric, status, revenue, cost, notes, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'planned', 0, 0, ?, ?, ?)
        """,
        (
            name.strip(),
            hypothesis.strip(),
            start_date,
            end_date,
            round(float(budget), 2),
            currency.upper(),
            round(float(stop_loss), 2),
            success_metric.strip(),
            notes.strip(),
            now,
            now,
        ),
    )
    conn.commit()
    return int(cursor.lastrowid)


def list_experiments(conn: sqlite3.Connection, limit: int = 50) -> list[sqlite3.Row]:
    return list(conn.execute("SELECT * FROM money_experiments ORDER BY id DESC LIMIT ?", (limit,)))


def update_experiment(
    conn: sqlite3.Connection,
    experiment_id: int,
    *,
    status: str | None = None,
    revenue: float | None = None,
    cost: float | None = None,
    notes: str | None = None,
) -> bool:
    row = conn.execute("SELECT * FROM money_experiments WHERE id = ?", (experiment_id,)).fetchone()
    if row is None:
        return False
    fields: list[str] = []
    values: list[Any] = []
    if status is not None:
        status = status.strip().lower()
        if status not in EXPERIMENT_STATUSES:
            raise ValueError("status must be one of: " + ", ".join(EXPERIMENT_STATUSES))
        fields.append("status = ?")
        values.append(status)
    if revenue is not None:
        if float(revenue) < 0:
            raise ValueError("revenue must be non-negative")
        fields.append("revenue = ?")
        values.append(round(float(revenue), 2))
    if cost is not None:
        if float(cost) < 0:
            raise ValueError("cost must be non-negative")
        fields.append("cost = ?")
        values.append(round(float(cost), 2))
    if notes is not None:
        fields.append("notes = ?")
        values.append(notes)
    if not fields:
        return True
    fields.append("updated_at = ?")
    values.append(utc_now())
    values.append(experiment_id)
    conn.execute(f"UPDATE money_experiments SET {', '.join(fields)} WHERE id = ?", values)
    conn.commit()
    return True


def experiment_summary(conn: sqlite3.Connection) -> dict[str, Any]:
    rows = list_experiments(conn, limit=1000)
    total_revenue = round(sum(float(row["revenue"]) for row in rows), 2)
    total_cost = round(sum(float(row["cost"]) for row in rows), 2)
    by_status: dict[str, int] = {}
    for row in rows:
        by_status[row["status"]] = by_status.get(row["status"], 0) + 1
    return {
        "count": len(rows),
        "by_status": by_status,
        "revenue": total_revenue,
        "cost": total_cost,
        "net": round(total_revenue - total_cost, 2),
    }
