# Monitor & Relax — Always-On Task Plan

Zero spend. Read-only monitor. Human approval stays on every external action.
No income is guaranteed.

## What the monitor watches

| Watch item | Where it comes from | Alert when |
|---|---|---|
| 24/7 worker | Worker snapshot | Worker not running; failed or stuck tasks |
| Local model | Ollama health and installed list | Ollama offline, model missing, or no models |
| Client follow-ups | Client pipeline | Follow-up due today or overdue; contacted lead has no date |
| Profile readiness | Profile validation | Missing real profile facts that weaken answers |
| Money experiments | Money Lab | Experiment past its stop-loss date without a decision |

The monitor never sends mail, submits applications, creates accounts, solves
CAPTCHAs, places orders or moves money. It only observes and reports.

## How to run it

| Mode | Command / place | Notes |
|---|---|---|
| Background watcher | Runs inside the Job Copilot server every 30s | Records only status changes in `data/audit.log` and `/api/monitor` history |
| Dashboard | Job Copilot → Dashboard → Always-on monitor | Auto-refreshes every 15s; "Check now" for an immediate read |
| CLI one-shot | `jobcopilot monitor` | Prints alerts and next actions once |
| CLI watch | `jobcopilot monitor --watch --interval 60` | Prints only when alerts change; Ctrl+C to stop |
| Chat | Assistants → Monitor Agent | Use `prompts/monitor-and-relax.md` for calm daily briefs |

## Daily rhythm (sit back and relax)

| When | Action | Time |
|---|---|---|
| Morning | Read Dashboard monitor; ask Monitor Agent for a daily brief | 3 min |
| Midday | Ask Monitor Agent: "What needs attention now?" | 2 min |
| Evening | Clear overdue follow-ups manually; update lead dates; log real income | 10 min |
| Any alert | Do the single smallest next action, then click "Check now" | 5-15 min |
| Clean state | Stop working. Relax. Next check is automatic. | 0 min |

## Escalation rules

- **Worker down or Ollama offline:** restart the app/server or Ollama; if it
  persists, switch to a smaller installed model in Dashboard → Local model.
- **Overdue lead:** open Client Pipeline, read the outreach draft, edit it,
  send manually from your own email, then update stage and next follow-up date.
- **Failed queue task:** open the task output, fix the input, then re-queue.
  Never silently rerun a half-finished task.
- **Profile gap:** fill only real facts. Never store passwords, OTPs,
  Aadhaar/PAN, bank/card/CVV/PIN numbers.
- **Experiment stop-loss reached:** mark it stopped or write the next bounded
  test in Money Lab before spending any more time.

## 7-day earning loop with the monitor

| Day | Monitor-driven action | Done when |
|---|---|---|
| 1 | Fill profile, add 5 real leads with follow-up dates | Monitor shows no profile gap |
| 2 | Draft and manually send 3 outreach messages | Leads move to contacted with a date |
| 3 | Prepare 1 job packet or improve the demo | Control room task done |
| 4 | Add 5 more real leads; follow up due leads | Monitor has no overdue items |
| 5 | Ask Control for the smallest money move; act on it | One offer/proposal ready |
| 6 | Clear all follow-ups and log real cash | Ledger matches reality |
| 7 | Review what got replies; ask Monitor Agent for a calm weekly brief | Next week's 3 targets set |

## Hard stop rules

- No ads, paid tools, "unlock fee" jobs, crypto/gambling "guarantees" or
  registration fees.
- Never auto-send, auto-submit, auto-create accounts or move money.
- If the monitor is clean, step back. Do not invent work to feel busy.
