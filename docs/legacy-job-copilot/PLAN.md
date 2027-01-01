# Job Copilot: delivery plan

> **Archived reference (standalone Job Copilot).** The separate Job Copilot app was removed and folded into EarnStudio (`~/Desktop/EarnStudio`). It now runs on the same local server at `http://127.0.0.1:8765` (not 8091), shares the EarnStudio UI, stores its database/config/profile in `data/copilot/`, and adds six original AI Team agents + 7 core specialized agents + 25 passive-income agents. Paths, `run.sh`, the desktop shell and token-protected standalone API described below no longer apply.

Date: 2026-12-23
Target: a working, private, local-first six-agent assistant app that can also run on an
always-on server. The sixth agent is a read-only Monitor Agent plus a background
watcher and `monitor --watch` CLI loop for calm, low-effort oversight.

## 1. What "100%" means

This plan defines a **complete MVP**, not a guaranteed money machine. "100%"
means every acceptance criterion below is implemented and tested.

It does **not** mean:

- guaranteed earnings of INR 5-10 lakh in six months;
- autonomous submission of job applications;
- automatic creation of accounts or CAPTCHA solving;
- storing Aadhaar, bank account numbers, card numbers or passwords;
- running while the laptop is switched off without a separate server.

## 2. Product shape

```
                         browser / phone / laptop
                                    |
                         Cloudflare Tunnel + Access
                                    |
                    +-------------------------------+
                    |  Job Copilot server (Python)  |
                    |  token auth, JSON API, UI     |
                    +---------------+---------------+
                                    |
              +---------------------+---------------------+
              |                     |                     |
      +-------+-------+     +-------+-------+     +-------+-------+
      |  Control      |     |  Career       |     |  Commerce     |
      |  supervisor   |---->|  agent        |     |  agent        |
      |  error/retry  |---->|  jobs, visas  |     |  cash, store  |
      +-------+-------+     +-------+-------+     +-------+-------+
              |                     |                     |
              +---------------------+---------------------+
                                    |
                         Ollama (local models)
                                    |
                     SQLite: jobs, ledger, tasks, audit
```

The laptop can host it while it is on. For 24/7 operation, the same folder runs
on a small VPS, home mini-PC or Raspberry Pi. Cloudflare gives remote access; it
does not keep a switched-off laptop alive.

## 3. Safety rules (hard requirements)

1. The three agents produce advice and drafts. They never submit an
   application, send an email, buy anything, move money or change a live store
   without explicit human approval.
2. No account creation, CAPTCHA solving or platform-rule bypass.
3. No Aadhaar, PAN, bank account, card, CVV, PIN or password in the database,
   prompts or logs. The app rejects obvious identity/bank numbers in agent
   tasks and ledger notes.
4. Secrets live in environment variables or a token file with mode `0600`.
5. The server binds `127.0.0.1` by default. Remote access requires a token and
   should use Cloudflare Access or Tailscale.
6. Every agent run is audited with sensitive values redacted.
7. Scam heuristics flag fees, "no visa sponsorship", "must already reside",
   "own accommodation", EU-only filters and early document requests.

## 4. Advanced features in scope

- **Control Agent** decomposes a goal into at most three bounded steps,
  delegates to Career and Commerce, validates JSON, retries Ollama failures,
  and summarizes uncertainty and approval needs.
- **Career Agent** handles job scoring, CV tailoring, cover-letter drafts,
  application packets, interview prep, visa/relocation checklists.
- **Commerce Agent** handles product research, unit economics, store copy,
  customer-service drafts and monthly profit reviews.
- **Two apples dashboard**: one career pipeline, one multi-currency cash
  ledger.
- **24/7 advisory worker queue**: SQLite-backed, crash recovery, one task at a
  time, cancel support.
- **Ollama integration** with timeout, retries, JSON mode and honest fallback
  when the model is offline.
- **Multi-currency ledger** with CSV import, source-level summaries and
  idempotent external IDs.
- **Email triage** over read-only IMAP: interview, assessment, offer,
  rejection, verification, receipt and risk.
- **Application packets** written to disk with a DO-NOT-AUTOSUBMIT marker.
- **Security checks**: token permissions, data-directory permissions,
  sensitive-identifier scan.
- **Deployment assets**: Docker, docker-compose, systemd, Cloudflare Tunnel
  example, backup script and a security guide.

## 5. Acceptance criteria

- [x] SQLite schema for jobs, applications, emails, ledger, agent tasks and events.
- [x] Explainable job scoring with red-flag detection.
- [x] Cover letter/email drafts and application packets.
- [x] Read-only IMAP triage.
- [x] Relocation checklist with official links and honest March constraints.
- [x] Ollama client with retry/fallback.
- [x] Control/Career/Commerce orchestrator with JSON plan validation.
- [x] Local HTTP server, token auth and web dashboard.
- [x] 24/7 advisory task worker with crash recovery.
- [x] CLI wired for all modules.
- [x] Rate limiting and sensitive-data rejection in the API.
- [x] Security check/harden command.
- [x] Deployment files and docs.
- [x] Unit tests pass (87 tests).
- [x] End-to-end smoke test: server health/status, Ollama model fallback, queued worker task, CLI packet/ledger.

## 6. 30-minute parallel build plan

| Minute | Workstream A (main) | Workstream B (subagent) | Workstream C (subagent) |
|---|---|---|---|
| 0-4 | Write this plan; audit existing files | Deployment docs/assets | Agent prompt + README |
| 4-12 | Finish CLI and worker API | Docker/Cloudflare/systemd files | Unit tests for scoring/safety/ledger |
| 12-20 | Security hardening + rate limits | Privacy/security guide | End-to-end test script |
| 20-26 | Run tests, fix failures | Review deployment docs | Review prompt and README |
| 26-30 | Smoke test, final status | Final doc check | Final test check |

The deadline is a target for the MVP. Production hardening, real payment
integrations and a real VPS deployment need more time and the user's accounts.

## 7. Risks and stop conditions

- **Earnings target:** cannot be guaranteed. Stop and revise the plan if the
  unit economics are negative.
- **Visa rules:** change yearly. Verify on Migri/IND before acting.
- **Ollama hardware:** a 7B model needs meaningful RAM; on a weak laptop use a
  smaller model or a cloud model.
- **Remote access:** never expose the raw port publicly. Use Cloudflare Access
  or Tailscale.
- **Sensitive data:** if Aadhaar/bank data is ever pasted, delete it, rotate
  anything exposed, and do not put it in the app.
