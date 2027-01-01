# Job Copilot

> **Archived reference (standalone Job Copilot).** The separate Job Copilot app was removed and folded into EarnStudio (`~/Desktop/EarnStudio`). It now runs on the same local server at `http://127.0.0.1:8765` (not 8091), shares the EarnStudio UI, stores its database/config/profile in `data/copilot/`, and adds six original AI Team agents + 7 core specialized agents + 25 passive-income agents. Paths, `run.sh`, the desktop shell and token-protected standalone API described below no longer apply.

A private, local-first **six-agent** assistant for career, cash, build and calm monitoring goals:

1. **Career:** find, score and prepare job applications, interviews and relocation.
2. **Cash:** track online store, freelance and salary money in one ledger, plus a client pipeline.
3. **Build:** engineering/development reviews, code and tests.
4. **Monitor:** a read-only always-on watcher that tells you what needs attention now so you can step back and relax.

Every specialist also works as a persistent assistant with saved chats and quick prompts.
It can run on a laptop, or on an always-on VPS/mini-PC when you need remote access.

```
Control Agent (team lead, supervisor, assistant)
   ├── Career Agent     jobs, CVs, interviews, visas
   ├── Commerce Agent   stores, pricing, bookkeeping, leads
   ├── Engineer Agent   architecture, security, reliability
   ├── Developer Agent  code, debugging, tests, docs
   └── Monitor Agent    read-only alerts, follow-ups, daily briefs
              │
        Ollama (local AI, switchable models)
              │
   SQLite + local web app + optional Cloudflare Tunnel
```

## What it does

- Scores job postings with explainable skill/role/visa/language matching.
- Flags scam and eligibility signals: fees, "no visa sponsorship",
  "must already reside", "own accommodation", EU-only filters.
- Drafts cover letters and application emails from **verified profile facts**.
- Builds an application packet with a `DO-NOT-AUTOSUBMIT` marker and checklist.
- Tracks multi-currency earnings and expenses by source.
- Imports store/freelance CSV exports.
- Triages email read-only: interview, assessment, offer, rejection, receipt, risk.
- Runs a durable 24/7 **advisory** task queue.
- Provides a relocation checklist for Finland/Netherlands with official links.
- **Money Lab:** evaluates get-rich-quick claims, calculates unit economics and
  break-even, turns a target into required sales, builds a service offer and
  tracks bounded experiments with a stop-loss.
- **Six persistent assistants:** Control, Career, Commerce, Engineer,
  Developer and Monitor each keep saved conversations, use local app data as
  context and offer quick prompts (`/api/assistants`, `/api/chat`).
- **Client pipeline:** track real leads from first contact to payment, with
  follow-up dates, stage changes and editable outreach drafts (never sent by the app).
- **STORE tab (OMEGA AI Store preview):** the dashboard's fifth tab lazy-loads
  the generated static storefront from `../ai-store/site` at `/store/`
  (`/store` redirects to `/store/`). It is read-only and honest: preview mode
  disables payment/contact links until real UPI/payee/contact details are
  configured and rebuilt; `/store/` serves only resolved files inside `site/`
  (traversal and private `downloads/`/`products_src/` blocked). The app never
  processes payments or delivers files automatically.
- **Always-on monitor:** read-only snapshot of worker, model health, profile
  issues and lead follow-ups (`/api/monitor`, `jobcopilot monitor`). A
  background watcher checks every 30s and records only status changes; use
  `jobcopilot monitor --watch` for a CLI watch mode. See
  `prompts/monitor-and-relax.md` and `plans/monitor-and-relax.md`.
- **Local model switch:** pick any installed Ollama model from the dashboard
  (`/api/models/use`); the fallback chain tries the configured models automatically.
- Protects the server with a token, rate limits and sensitive-data rejection.

## What it does **not** do

- It does not process payments, place orders or serve paid store files. The
  STORE tab is a read-only preview of the static storefront (`/store/` only
  serves generated public files from `../ai-store/site`).
- It does not create accounts, solve CAPTCHAs, or submit applications.
- It does not send email, move money, place orders or change a live store.
- It cannot guarantee INR 5-10 lakh in six months. It can help you plan and track it.
- It cannot run while your laptop is switched off. That needs an always-on host.
- It does not store Aadhaar, PAN, bank, card, CVV or PIN numbers.

## Quick start

Requirements: Python 3.10+ and (for AI answers) [Ollama](https://ollama.com).

```bash
cd job-copilot
./install.sh                 # Linux/macOS
# or: py -3 install.bat       # Windows

./run.sh                     # starts the web app at http://127.0.0.1:8091
./run-app.sh                 # native GTK3 + WebKit2 desktop window with tray
```

Open <http://127.0.0.1:8091>. The **STORE** tab and <http://127.0.0.1:8091/store/>
show the OMEGA AI Store preview once `../ai-store/site` has been built
(`cd ~/Desktop/ksa/ai-store && python3 build.py`). Edit `data/profile.json`
with your verified facts before trusting any draft. For phone/Android use
(including honest limits), see [`../ANDROID-ONBOARDING.md`](../ANDROID-ONBOARDING.md).

Deployment options (local, VPS, Cloudflare, GitHub, Google Drive) are in
[`DEPLOY.md`](DEPLOY.md). A clean upload archive can be built at
`dist/job-copilot-clean.zip`.

Ollama:

```bash
ollama serve
ollama pull qwen2.5-coder:3b
```

Installed on this PC: `qwen2.5-coder:3b`, `deepseek-r1:1.5b`,
`dolphin-phi:2.7b`, `tinyllama:latest` and `mistral:7b`. The default is
`qwen2.5-coder:3b`; the first three small models are fallbacks.

List or switch models:

```bash
python3 -m jobcopilot models list
python3 -m jobcopilot models use deepseek-r1:1.5b
```

This PC has only 3.6 GB RAM. `mistral:7b` is installed but will be very slow
and may swap heavily. Keep it for occasional use, not as the default.

## CLI

```bash
python3 -m jobcopilot init
python3 -m jobcopilot profile check
python3 -m jobcopilot job add --title "IT Support" --company "Example" --file job.txt
python3 -m jobcopilot job list
python3 -m jobcopilot job score 1
python3 -m jobcopilot draft 1 --kind cover
python3 -m jobcopilot packet 1
python3 -m jobcopilot app list
python3 -m jobcopilot app status 1 --status interview --note "Call booked"
python3 -m jobcopilot app status 1 --status hired
python3 -m jobcopilot mail compose --to hr@example.com --subject "Application" --body-file email.txt
python3 -m jobcopilot dashboard
python3 -m jobcopilot security check
python3 -m jobcopilot security harden
```

Money:

```bash
python3 -m jobcopilot money source add --name "Shopify store" --kind dropshipping --currency USD
python3 -m jobcopilot money add --source 1 --direction in --type sale --amount 129.99 --currency USD
python3 -m jobcopilot money add --source 1 --direction out --type ads --amount 40 --currency USD
python3 -m jobcopilot money summary
python3 -m jobcopilot money import --source 1 --file store-export.csv

# Money Lab
python3 -m jobcopilot money lab claim --text "no ads, no clients, make $4800 in 10 days"
python3 -m jobcopilot money lab unit --price 1000 --product-cost 300 --ad-cost 100 --platform-fee-pct 5
python3 -m jobcopilot money lab goal --target 500000 --days 180 --avg-price 8000 --margin-pct 70
python3 -m jobcopilot money lab offer --service "Excel dashboard" --customer "small shops" --price 8000
python3 -m jobcopilot money experiment add --name "Dashboard pilot" \
  --hypothesis "2 shops will pay for a dashboard" --end 2027-01-15 \
  --budget 500 --stop-loss 500 --success-metric "2 paid pilots"
python3 -m jobcopilot money experiment list
```

CSV columns: `date,type,direction,amount` and optional `currency,note,external_id`.

A simple weekly routine:

1. Add every store, freelance client and salary source once.
2. Import each platform's CSV or add entries manually the same day.
3. Run `money summary --month 2026-12` and check contribution margin, not just revenue.
4. Run `dashboard` to see career applications and cash together.
5. Back up `data/` and never paste bank/Aadhaar/card numbers into the app.

Agents:

```bash
python3 -m jobcopilot agent run --agent career --task "Review this job description..."
python3 -m jobcopilot agent control --goal "Plan one career step and one cash step for 30 days"
python3 -m jobcopilot agent enqueue --agent commerce --task "Review my monthly unit economics"
python3 -m jobcopilot agent tasks
python3 -m jobcopilot worker          # headless advisory worker
python3 -m jobcopilot server --no-worker
```

Email triage uses environment variables (app password, never your main password):

```bash
export IMAP_HOST=imap.gmail.com
export IMAP_USER=you@example.com
export IMAP_PASSWORD='app-password'
python3 -m jobcopilot inbox scan --limit 20
python3 -m jobcopilot inbox list
```

## Earnings

See [`plans/zero-cost-earnings.md`](plans/zero-cost-earnings.md) for a
zero-upfront-cost service plan. Dropshipping is not zero cost, and no app can
guarantee INR 5-10 lakh.

## Remote access and 24/7

- `Cloudflare Tunnel` gives remote access **while the app is running**.
- It does **not** keep a switched-off laptop alive. For 24/7 use a VPS, mini-PC or
  Raspberry Pi (or keep a home PC on).
- Put **Cloudflare Access** (email/OTP) in front of the tunnel and keep the app
  token secret. Tailscale is a simpler private alternative.
- Do not expose the raw HTTP port to the public internet.

See [`deploy/README.md`](deploy/README.md) and [`SECURITY.md`](SECURITY.md).

## Privacy

- Local SQLite under `data/`; no analytics, no telemetry.
- Prompts go to your Ollama endpoint. If you change it to a remote endpoint,
  prompts leave the machine.
- Only document **paths** belong in the profile, not passport/Aadhaar/bank
  numbers.
- Use full-disk encryption, a long server token, and encrypted backups.
- Run `python3 -m jobcopilot security check` after setup.

## Finland / Netherlands, March 2027

March is realistic only with a signed job offer (or another residence basis)
and an approved permit. Student intakes are usually later. Verify the current
salary thresholds and rules directly:

- Finland: <https://migri.fi/en/residence-permit-for-a-specialist>
- Netherlands: <https://ind.nl/en/residence-permits/work/highly-skilled-migrant>
- Jobs: <https://tyomarkkinatori.fi/en>, <https://www.werk.nl/>
- Study backup: <https://studyinfo.fi/>, <https://studyinnl.org/>

As of 2026, Finland's specialist threshold was EUR 3,937/month (fast track
about two weeks). The Netherlands had separate IND thresholds and a recognised
sponsor requirement. Amounts change; verify before acting.

## Architecture

| Path | Purpose |
|---|---|
| `jobcopilot/orchestrator.py` | Control routing, JSON plan validation, Ollama/fallback |
| `jobcopilot/ollama.py` | Local model client, retries, model fallback |
| `jobcopilot/scoring.py` | Explainable job matching |
| `jobcopilot/safety.py` | Red flags, sponsorship signal, sensitive-data scan |
| `jobcopilot/ledger.py` | Multi-currency cash ledger and CSV import |
| `jobcopilot/inbox.py` | Read-only IMAP triage |
| `jobcopilot/worker.py` | Durable 24/7 advisory queue |
| `jobcopilot/server.py` | Token-auth HTTP API and web app |
| `jobcopilot/cli.py` | CLI for every module |
| `deploy/` | Docker, systemd, Cloudflare Tunnel, backup |
| `prompts/agent-system.md` | Copy-paste agent system prompt |
| `prompts/monitor-and-relax.md` | Copy-paste Monitor Agent daily-brief prompt |
| `plans/monitor-and-relax.md` | Always-on monitor watch plan and relaxation loop |
| `PLAN.md` | Scope, acceptance criteria and 30-minute plan |

## Tests

```bash
python3 -m unittest discover -s tests -v
```

94 tests cover safety, scoring, ledger, inbox, application tracking, money-lab
calculators, the six-month plan, experiments, engineer/developer/monitor
routing, orchestrator fallback, persistent assistants, client pipeline,
monitor watcher, security checks, the worker queue, and the read-only store
route (`/store` redirect, `/store/` index/products, traversal and
private-file blocking).

## Honest status

This is a complete MVP for the documented scope. Production use with real
money, real applications or a public server still needs your review, real
credentials, backups, and a security pass on the actual host.
