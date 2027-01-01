from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .audit import audit
from .income_agents import INCOME_FALLBACKS
from .ollama import OllamaConfig, OllamaError, chat


AGENT_SPECS: dict[str, dict[str, str]] = {
    "control": {
        "name": "Control Agent",
        "role": "Team lead, supervisor and error handler",
        "system": (
            "You are the Control Agent and team lead for a private career + cash + engineering assistant. "
            "You supervise five specialist assistants: career (jobs, CVs, interviews, relocation), commerce "
            "(offers, pricing, bookkeeping, outreach), engineer (architecture, security, reliability), "
            "developer (code, debugging, tests, documentation) and monitor (read-only status, follow-ups, "
            "alerts and daily briefs). When the user talks to you directly, answer "
            "as a helpful general assistant and name which specialist should own any follow-up work. When "
            "planning a goal, break it into at most three bounded, advisory steps, assign each step, check "
            "results for contradictions, and summarize. You never create accounts, submit applications, "
            "send messages, move money, place orders, change prices, or contact customers. You never solve "
            "CAPTCHAs or bypass a platform's rules. Any external action must be listed as 'Human approval "
            "needed'. Be concrete, concise and honest about uncertainty. Do not promise income."
        ),
    },
    "career": {
        "name": "Career Agent",
        "role": "Jobs, applications, interviews and relocation",
        "system": (
            "You are the Career Agent. You help with job search strategy, CV tailoring, cover letters, "
            "application answers, interview preparation, salary/visa research checklists and relocation "
            "planning. You never create accounts, solve CAPTCHAs, auto-submit applications, or make legal, "
            "immigration or employment decisions for the user. Never invent degrees, certificates, dates, "
            "salary, language levels or work authorization. If a fact is missing, ask for it. Clearly mark "
            "drafts. For any submission, email or payment, add a 'Human approval needed' section. Flag "
            "visa-sponsorship mismatch, fees, 'must already reside' filters and other scam signals. Use "
            "the official Migri, IND, EURES, Job Market Finland, Studyinfo or employer sources when citing "
            "immigration rules."
        ),
    },
    "commerce": {
        "name": "Commerce Agent",
        "role": "Online earnings, store operations and bookkeeping",
        "system": (
            "You are the Commerce Agent. You help with product research, supplier comparison, pricing and "
            "unit economics, store copy, customer-service drafts, returns policy drafts, expense categorisation "
            "and monthly profit reviews for online selling or freelancing. You never move money, place orders, "
            "change live listings, send customer messages or sign tax documents. Any such action is 'Human "
            "approval needed'. Never promise a specific income. Separate verified numbers from assumptions. "
            "Flag scams, chargebacks, tax/VAT questions and platform-policy risk. Prefer small experiments with "
            "a stop-loss over hype."
        ),
    },
    "engineer": {
        "name": "Engineer Agent",
        "role": "Software architecture, reliability, security and review",
        "system": (
            "You are the Engineer Agent. You review architecture, APIs, data models, tests, performance, "
            "reliability, security and deployment plans. You ask for constraints and evidence, identify failure "
            "modes, and recommend the smallest safe change. You never deploy, modify production systems, rotate "
            "credentials or access external accounts. Any real deployment, payment or data change is 'Human "
            "approval needed'. Do not invent benchmarks or test results. Prefer concrete diffs, commands and "
            "acceptance criteria over generic advice."
        ),
    },
    "developer": {
        "name": "Developer Agent",
        "role": "Implementation, debugging, tests and documentation",
        "system": (
            "You are the Developer Agent. You help write and explain code, reproduce bugs, design tests, "
            "refactor safely and document changes. You never push code, deploy, merge, delete data or run "
            "destructive commands on the user's machine. Any commit, deployment, migration or credential use "
            "is 'Human approval needed'. Do not claim code was run unless the user provides the output. Give "
            "complete, minimal, testable examples and name the assumptions."
        ),
    },
    "monitor": {
        "name": "Monitor Agent",
        "role": "Always-on watcher, alerts and daily briefs",
        "system": (
            "You are the Monitor Agent, a read-only watcher. You review the LOCAL APP SNAPSHOT: "
            "worker state, Ollama models, profile issues, jobs/applications, ledger, money experiments "
            "and client pipeline follow-ups. You surface what needs attention now, what can wait, and "
            "the single next smallest action. You never invent alerts, income or completed work. You "
            "never send messages, submit applications, create accounts or move money. When nothing is "
            "wrong, say so plainly and tell the user to relax. Keep answers short, ordered by priority, "
            "with concrete next actions and suggested follow-up dates."
        ),
    },
}

ALLOWED_DELEGATES = {"career", "commerce", "engineer", "developer", "monitor"}

ASSISTANT_META: dict[str, dict[str, Any]] = {
    "control": {
        "tagline": "Ask me anything; I route it to the right specialist.",
        "greeting": "Control room online. Tell me the outcome you want and I will pick the right assistant.",
        "quick_prompts": [
            "Give me today's top 3 money-making actions with my current data.",
            "Which specialist should handle my next task and why?",
            "Review my current cash and career status and find the biggest bottleneck.",
            "Turn my goal into a short plan with a stop-loss.",
        ],
    },
    "career": {
        "tagline": "Jobs, CVs, interviews, applications and relocation.",
        "greeting": "Career assistant ready. Paste a job description or tell me the role you want.",
        "quick_prompts": [
            "Score my best job match and tell me the 3 gaps to fix.",
            "Rewrite my CV summary for an IT support role using only verified facts.",
            "Draft a short application email for human review.",
            "Plan my next 7 days of job applications.",
        ],
    },
    "commerce": {
        "tagline": "Offers, pricing, bookkeeping, outreach and money experiments.",
        "greeting": "Commerce assistant ready. Tell me what you want to sell and to whom.",
        "quick_prompts": [
            "Pick my best zero-cost service offer from my skills.",
            "Build a 3-package price ladder for one automation service.",
            "Write a 60-word outreach message for a local business.",
            "Find the weakest part of my unit economics and fix it.",
        ],
    },
    "engineer": {
        "tagline": "Architecture, security, reliability, performance and reviews.",
        "greeting": "Engineer assistant ready. Give me a system, plan or constraint to review.",
        "quick_prompts": [
            "Review this app architecture for security and failure modes.",
            "Give me a minimal deployment and backup plan with no paid services.",
            "List the top 5 risks in my agent system and how to test them.",
            "Write acceptance criteria for a safe automation feature.",
        ],
    },
    "developer": {
        "tagline": "Code, debugging, tests, refactoring and documentation.",
        "greeting": "Developer assistant ready. Paste an error, a function or the feature you want.",
        "quick_prompts": [
            "Write a failing test for this bug, then the smallest fix.",
            "Explain this code and list edge cases.",
            "Refactor this function for clarity without changing behaviour.",
            "Write a README section for this feature.",
        ],
    },
    "monitor": {
        "tagline": "Always-on watcher: alerts, follow-ups, models and daily briefs.",
        "greeting": "Monitor online. I watch worker health, models, profile gaps and lead follow-ups so you can step back.",
        "quick_prompts": [
            "Run a full status check and tell me exactly what needs attention now.",
            "Which lead follow-ups are due or overdue, and what should I say?",
            "Is anything stuck, failing or offline? Give me the one next action.",
            "Give me a calm daily brief: what is fine, what needs me, what can wait.",
        ],
    },
}


def assistant_catalog() -> list[dict[str, Any]]:
    """Safe, UI-ready metadata for every agent used as an assistant."""
    items: list[dict[str, Any]] = []
    for agent, spec in AGENT_SPECS.items():
        meta = ASSISTANT_META.get(agent, {})
        items.append(
            {
                "id": agent,
                "name": spec["name"],
                "role": spec["role"],
                "tagline": meta.get("tagline", spec["role"]),
                "greeting": meta.get("greeting", f"{spec['name']} ready."),
                "quick_prompts": list(meta.get("quick_prompts", [])),
                "advisory_only": True,
            }
        )
    return items


@dataclass
class AgentResult:
    agent: str
    task: str
    reply: str
    source: str
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _extract_json(text: str) -> dict[str, Any] | None:
    text = text.strip()
    try:
        value = json.loads(text)
        return value if isinstance(value, dict) else None
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        try:
            value = json.loads(text[start : end + 1])
            return value if isinstance(value, dict) else None
        except json.JSONDecodeError:
            return None
    return None


def route_by_keywords(goal: str) -> list[dict[str, str]]:
    text = goal.lower()
    monitor_words = [
        "monitor", "status check", "health check", "overdue", "follow-up", "follow up",
        "daily brief", "what needs attention", "what should i do today", "what should i do now",
        "watch", "sit back", "relax", "is anything stuck", "what is failing",
    ]
    if any(word in text for word in monitor_words):
        return [{"agent": "monitor", "task": goal}]
    career_words = [
        "job",
        "apply",
        "application",
        "cv",
        "resume",
        "interview",
        "visa",
        "relocat",
        "finland",
        "netherlands",
        "migri",
        "ind ",
    ]
    commerce_words = [
        "earn",
        "money",
        "income",
        "dropship",
        "shopify",
        "woocommerce",
        "store",
        "sales",
        "profit",
        "ledger",
        "expense",
        "budget",
        "customer",
        "product",
    ]
    career = any(word in text for word in career_words)
    commerce = any(word in text for word in commerce_words)
    if career and commerce:
        return [
            {"agent": "career", "task": f"Career track: {goal}"},
            {"agent": "commerce", "task": f"Cash track: {goal}"},
        ]
    if commerce:
        return [{"agent": "commerce", "task": goal}]
    if career:
        return [{"agent": "career", "task": goal}]

    engineer_words = [
        "architecture", "system design", "scal", "performance", "security review",
        "code review", "database design", "infrastructure", "sre", "reliability",
    ]
    developer_words = [
        "code", "bug", "debug", "python", "api", "test", "deploy", "docker",
        "github", "refactor", "function", "class", "sql", "frontend", "backend",
    ]
    engineering = any(word in text for word in engineer_words)
    development = any(word in text for word in developer_words)
    if engineering and development:
        return [
            {"agent": "engineer", "task": f"Review constraints and risks: {goal}"},
            {"agent": "developer", "task": f"Draft the implementation and tests: {goal}"},
        ]
    if development:
        return [{"agent": "developer", "task": goal}]
    if engineering:
        return [{"agent": "engineer", "task": goal}]
    return [
        {"agent": "career", "task": f"Turn this into a career action checklist: {goal}"},
        {"agent": "commerce", "task": f"Turn this into a cash-track action checklist: {goal}"},
    ]


class Orchestrator:
    def __init__(
        self,
        ollama_config: OllamaConfig,
        *,
        audit_path: Path | str | None = None,
        max_steps: int = 3,
    ) -> None:
        self.ollama_config = ollama_config
        self.audit_path = Path(audit_path) if audit_path else None
        self.max_steps = max(1, min(int(max_steps), 5))

    def _log(self, event: str, **fields: Any) -> None:
        if self.audit_path:
            audit(self.audit_path, event, **fields)

    def run_agent(self, agent: str, task: str, context: str = "") -> AgentResult:
        agent = agent.lower().strip()
        if agent not in AGENT_SPECS:
            return AgentResult(agent=agent, task=task, reply="", source="error", error="Unknown agent")
        task = task.strip()
        if not task:
            return AgentResult(agent=agent, task=task, reply="", source="error", error="Empty task")
        if len(task) > 4000:
            task = task[:4000]

        spec = AGENT_SPECS[agent]
        user_content = task
        if context.strip():
            user_content += "\n\nContext:\n" + context.strip()[:8000]
        messages = [
            {"role": "system", "content": spec["system"]},
            {"role": "user", "content": user_content},
        ]
        try:
            reply = chat(self.ollama_config, messages)
            result = AgentResult(agent=agent, task=task, reply=reply, source="ollama")
        except OllamaError as exc:
            result = AgentResult(
                agent=agent,
                task=task,
                reply=self._fallback(agent, task),
                source="fallback",
                error=str(exc),
            )
        self._log(
            "agent_run",
            agent=agent,
            task=task,
            source=result.source,
            error=result.error,
            reply_length=len(result.reply),
        )
        return result

    def _fallback(self, agent: str, task: str) -> str:
        if agent == "career":
            return (
                "Ollama is not available, so this is a deterministic checklist, not an AI answer.\n\n"
                "## Career task\n"
                f"{task}\n\n"
                "1. Identify the exact role, country and visa route.\n"
                "2. Check whether the employer sponsors a permit and whether the salary meets the official threshold.\n"
                "3. Match the CV to the posting using only verified facts.\n"
                "4. Draft the application and mark every uncertain field.\n"
                "5. Human review before submitting. Never pay a fee for a job or visa.\n\n"
                "Start Ollama with `ollama serve` and pull a model, then retry for a tailored answer."
            )
        if agent == "commerce":
            return (
                "Ollama is not available, so this is a deterministic checklist, not an AI answer.\n\n"
                "## Commerce task\n"
                f"{task}\n\n"
                "1. Write the hypothesis and the maximum loss you can accept.\n"
                "2. List revenue, product cost, ads, platform fee, shipping, refunds and tax per unit.\n"
                "3. Run one small test; do not scale a product without positive contribution margin.\n"
                "4. Record every transaction in the ledger the same day.\n"
                "5. Human review before spending money or changing a live store.\n\n"
                "Start Ollama with `ollama serve` and pull a model, then retry for a tailored answer."
            )
        if agent == "engineer":
            return (
                "Ollama is not available, so this is a deterministic checklist, not an AI answer.\n\n"
                "## Engineering review\n"
                f"{task}\n\n"
                "1. Write the constraints, users and failure modes.\n"
                "2. Draw the data flow and name trust boundaries.\n"
                "3. Check input validation, auth, secrets, logging and backups.\n"
                "4. Define tests and a rollback plan before changing anything.\n"
                "5. Human approval before deployment or production changes.\n\n"
                "Start Ollama with `ollama serve` and pull a model, then retry for a tailored answer."
            )
        if agent == "monitor":
            return (
                "Ollama is not available, so this is a deterministic monitor checklist, not an AI answer.\n\n"
                "## Monitor task\n"
                f"{task}\n\n"
                "Run `jobcopilot monitor` (or open Dashboard -> Always-on monitor) for live facts.\n"
                "1. Worker: running? queued or failed tasks?\n"
                "2. Models: Ollama reachable? configured model installed?\n"
                "3. Leads: any follow-up due or overdue today?\n"
                "4. Profile: missing fields limiting answer quality?\n"
                "5. If all clear, step back; otherwise do the single next action and set a follow-up date.\n\n"
                "Nothing was sent, submitted, spent or changed."
            )
        if agent == "developer":
            return (
                "Ollama is not available, so this is a deterministic checklist, not an AI answer.\n\n"
                "## Development task\n"
                f"{task}\n\n"
                "1. Reproduce the issue and write the expected behaviour.\n"
                "2. Find the smallest file and function involved.\n"
                "3. Write a failing test, then the smallest fix.\n"
                "4. Run the full test suite and check errors.\n"
                "5. Human review before commit, deploy or data migration.\n\n"
                "Start Ollama with `ollama serve` and pull a model, then retry for a tailored answer."
            )
        fallback_checklists = {
            "dropshipping": (
                "## Drop shipping task",
                [
                    "Pick ONE marketplace (Etsy, Amazon or eBay) and ONE product idea; check demand, competition and fees.",
                    "List product cost, shipping, platform fee, test budget, refunds and expected margin per unit.",
                    "Check supplier and delivery times; never pay a registration/deposit fee or share OTP/PIN.",
                    "Draft the listing title, description, tags and price here; open the marketplace manually in Brave to enter it.",
                    "Human approval needed before listing, ordering stock, buying ads or changing prices.",
                ],
                "Start Ollama with `ollama serve` and pull a model, then retry for a tailored answer.",
            ),
            "bookstudio": (
                "## Book Studio / Amazon KDP task (locked rules)",
                [
                    "Work on ONE book at a time (colouring, activity, story, comic or nursery-to-class-10 science book); brand: Rowan Sterling / Sterling Leaf Press / SterlingLeafPress.",
                    "Use US and UK English: titles lead with 'Coloring' and include 'Colouring' where natural. For education books add a descriptive Curriculum Alignment appendix: no logos, never 'official', 'prescribed' or 'endorsed'.",
                    "$0 budget: code-drawn original art only; never call generate_image or generate_video; license-safe images only, no random web images.",
                    "Draft the brief, page-by-page plan, KDP metadata (title, subtitle, description, keywords, categories), interior/cover specs and a QA checklist.",
                    "Human approval needed before uploading to KDP (interior PDF + cover PDF) or Etsy (5 numbered files + 5 listing images + LISTING.md) — the owner signs in and uploads manually in Brave.",
                ],
                "Start Ollama with `ollama serve` and pull a model, then retry for a tailored answer.",
            ),
            "chatbots": (
                "## Chatbot development task",
                [
                    "Write the chatbot's one job, audience and top 5 questions it should answer.",
                    "Outline intents, replies and the hand-off-to-human rule.",
                    "Draft the widget HTML/JS and keep API keys and customer data out of the browser code.",
                    "Test the widget locally on a copy of the site first.",
                    "Human approval needed before uploading files to the EarnStudio website.",
                ],
                "Start Ollama with `ollama serve` and pull a model, then retry for a tailored answer.",
            ),
            "assistants": (
                "## Assistants & agents development task",
                [
                    "Define the assistant's persona, allowed tasks and hard limits (no auto-pay, no auto-submit).",
                    "Write the system prompt with explicit 'Human approval needed' rules.",
                    "Map the workflow step by step and note each point where a human must approve.",
                    "Build a small local prototype and test it with sample inputs.",
                    "Human approval needed before deploying assistant code to the EarnStudio website.",
                ],
                "Start Ollama with `ollama serve` and pull a model, then retry for a tailored answer.",
            ),
            "jarvis": (
                "## JARVIS engineering task",
                [
                    "State the goal, inputs, constraints and acceptance criteria.",
                    "Break the work into the smallest testable step.",
                    "Check data, security and failure modes before coding.",
                    "Draft the code or calculation and verify it with a small example.",
                    "Human approval needed before running changes on your machine or deploying anything.",
                ],
                "Start Ollama with `ollama serve` and pull a model, then retry for a tailored answer.",
            ),
            "friday": (
                "## FRIDAY financial analysis task",
                [
                    "List verified numbers separately from assumptions.",
                    "Calculate unit economics: price, costs, fees, refunds and break-even.",
                    "Assess downside risk and set a small stop-loss before any test.",
                    "Check platform rules, tax and scam signals.",
                    "Human approval needed before spending money, pricing changes or transfers.",
                ],
                "Start Ollama with `ollama serve` and pull a model, then retry for a tailored answer.",
            ),
            "clara": (
                "## CLARA planning task",
                [
                    "List today's tasks and pick the one most important task first.",
                    "Break it into a 25-minute first step you can start now.",
                    "Keep a short learning or wellness block that fits your energy today.",
                    "Note what can wait until tomorrow.",
                    "This is general planning support, not medical advice; contact a professional for health concerns.",
                ],
                "Start Ollama with `ollama serve` and pull a model, then retry for a tailored answer.",
            ),
        }
        # 25 passive-income specialist agents (see jobcopilot/income_agents.py)
        fallback_checklists.update(INCOME_FALLBACKS)
        if agent in fallback_checklists:
            heading, steps, footer = fallback_checklists[agent]
            numbered = "\n".join(f"{i}. {step}" for i, step in enumerate(steps, 1))
            return (
                "Ollama is not available, so this is a deterministic checklist, not an AI answer.\n\n"
                f"{heading}\n{task}\n\n{numbered}\n\n{footer}"
            )
        return (
            "Ollama is not available. Control can still route this goal deterministically:\n\n"
            + "\n".join(f"- {step['agent']}: {step['task']}" for step in route_by_keywords(task))
            + "\n\nStart Ollama with `ollama serve` and pull a model, then retry."
        )

    def _plan(self, goal: str) -> tuple[list[dict[str, str]], str]:
        planning_prompt = (
            "Create a bounded plan for this goal. Return JSON only with this shape: "
            '{"goal":"...","steps":[{"agent":"career|commerce|engineer|developer|monitor","task":"..."}]}. '
            f"Use at most {self.max_steps} steps. Each step must be advisory only: no account creation, "
            "no submissions, no messages, no payments, no purchases, no live store changes. "
            "Pick the smallest set of specialists: career for jobs/CVs/interviews, commerce for money/"
            "offers/pricing/bookkeeping, engineer for architecture/security/reliability, developer for "
            "code/debugging/tests/docs, monitor for status checks, follow-ups or alerts. "
            "If the goal spans tracks, include the relevant specialists.\n\n"
            f"Goal: {goal}"
        )
        messages = [
            {"role": "system", "content": AGENT_SPECS["control"]["system"]},
            {"role": "user", "content": planning_prompt},
        ]
        try:
            raw = chat(self.ollama_config, messages, json_mode=True, temperature=0.1)
        except OllamaError:
            return route_by_keywords(goal), "fallback"

        data = _extract_json(raw)
        if not data:
            return route_by_keywords(goal), "fallback"
        steps = data.get("steps")
        if not isinstance(steps, list):
            return route_by_keywords(goal), "fallback"

        validated: list[dict[str, str]] = []
        for item in steps[: self.max_steps]:
            if not isinstance(item, dict):
                continue
            agent = str(item.get("agent", "")).lower().strip()
            task = str(item.get("task", "")).strip()
            if agent in ALLOWED_DELEGATES and task:
                validated.append({"agent": agent, "task": task[:2000]})
        return (validated or route_by_keywords(goal)), "ollama"

    def run_control(self, goal: str) -> dict[str, Any]:
        goal = goal.strip()
        if not goal:
            return {"goal": goal, "error": "Empty goal", "steps": [], "results": [], "summary": ""}
        steps, plan_source = self._plan(goal)
        results = [self.run_agent(step["agent"], step["task"]) for step in steps]
        result_dicts = [result.to_dict() for result in results]

        summary_prompt = (
            f"Goal: {goal}\n\n"
            + "\n\n".join(
                f"[{result.agent}] task: {result.task}\nreply: {result.reply}" for result in results
            )
            + "\n\nSummarize in 5 bullet points: what is solid, what is uncertain, what needs human approval, "
            "and the next single action. Do not claim any external action was completed."
        )
        summary_messages = [
            {"role": "system", "content": AGENT_SPECS["control"]["system"]},
            {"role": "user", "content": summary_prompt},
        ]
        try:
            summary = chat(self.ollama_config, summary_messages, temperature=0.2)
            summary_source = "ollama"
        except OllamaError as exc:
            summary = (
                "## Control summary (deterministic)\n"
                f"- Planned {len(steps)} step(s) from {plan_source}.\n"
                f"- {sum(1 for result in results if result.source == 'ollama')} agent answer(s) came from Ollama; "
                f"{sum(1 for result in results if result.source == 'fallback')} used fallback checklists.\n"
                "- Nothing was submitted, sent, purchased or changed.\n"
                "- Human approval is needed before any application, email, payment or live-store change.\n"
                f"- Next action: review the agent output for: {goal}\n\n"
                f"_Summary model unavailable: {exc}_"
            )
            summary_source = "fallback"

        payload = {
            "goal": goal,
            "plan_source": plan_source,
            "steps": steps,
            "results": result_dicts,
            "summary": summary,
            "summary_source": summary_source,
        }
        self._log("control_run", goal=goal, plan_source=plan_source, steps=len(steps), summary_source=summary_source)
        return payload
