# Security and privacy guide

> **Archived reference (standalone Job Copilot).** The separate Job Copilot app was removed and folded into EarnStudio (`~/Desktop/EarnStudio`). It now runs on the same local server at `http://127.0.0.1:8765` (not 8091), shares the EarnStudio UI, stores its database/config/profile in `data/copilot/`, and adds six original AI Team agents + 7 core specialized agents + 25 passive-income agents. Paths, `run.sh`, the desktop shell and token-protected standalone API described below no longer apply.

Job Copilot runs on your own machine, keeps its data in a local SQLite database, and talks to a local Ollama model. This guide explains what you are protecting, how to run it safely, and what to do if something leaks. It is written for a non-expert. It is not legal advice.

The goal is not perfect security. The goal is a small blast radius: if something goes wrong, the attacker gets little and you can recover.

## What you are protecting

| Asset | Where it lives | Why it matters |
|---|---|---|
| Job, application and email data | `data/jobcopilot.db` | Your plans, history and contacts |
| Cash ledger | `data/jobcopilot.db` | Income, expenses, customers |
| Profile and drafts | `data/profile.json`, packets on disk | Personal details, CV, letters |
| Server token | `data/server-token.txt` or `JOBCOPILOT_TOKEN` | Full access to the local API |
| Audit log | `data/audit.log` | What the agents did |

Likely threats: a stolen laptop, a leaked token, a scammer in a job posting, a misconfigured tunnel, or a curious person on the same Wi-Fi. Most incidents are mistakes, not master hackers.

## The short checklist

- Keep the server on `127.0.0.1` unless you deliberately add remote access.
- Keep the token file `0600` and the data directory `0700`.
- Never enter Aadhaar, PAN, bank, card, CVV, PIN, password or OTP.
- Turn on full-disk encryption before you store anything real.
- Use Cloudflare Access or Tailscale for remote access. Never expose the raw port.
- Keep encrypted backups and test one restore.
- If a token or document leaks, rotate and clean up quickly (section 12).

## Laptop-only vs always-on VPS

**Laptop-only (default).** The app runs while the laptop is on. This is the most private option: the data never leaves hardware you control. A closed or sleeping laptop stops the server and the worker. That is fine for advisory use during the day.

**Always-on host.** A small VPS, home mini-PC or Raspberry Pi can run the same folder 24/7. This is what you need for a background worker, inbox triage or access from your phone at any hour. Trade-off: a VPS is someone else's computer. Encrypt its disk, patch it, restrict who can log in, and treat it as less trusted than your laptop.

**Why "runs when the laptop is off" needs another host.** A program needs a powered, running machine. Cloudflare Tunnel only forwards traffic to a server that is already running; it does not wake or host your laptop. If the laptop is off, the work must run somewhere else - a VPS, mini-PC or Pi - or wait until the laptop is on.

## Remote access option A: Cloudflare Tunnel + Access

A Cloudflare Tunnel makes an **outbound** connection from your machine to Cloudflare. You do not open a port on your router.

1. Run `cloudflared` on the host and point it at the local server (`http://127.0.0.1:8091`).
2. Put the hostname behind **Cloudflare Access** with an explicit policy (for example, only your email, one-time PIN or SSO).
3. Keep the app token as a second layer. Access is the outer door; the token is the inner door.
4. Set a short session duration and review the allowed users regularly.
5. Never publish a hostname with "bypass" or no Access policy.

Be aware: Cloudflare terminates TLS at its edge, so Cloudflare is a trusted intermediary for that traffic. Access is a real gate, but it is still a third party. If you do not want that, use Tailscale.

## Remote access option B: Tailscale

Tailscale builds a private WireGuard network between only your devices. Nothing is exposed to the public internet.

1. Install Tailscale on the host, your phone and your laptop.
2. Reach the server over its tailnet IP (`100.x.y.z`) instead of a public hostname.
3. Use tailnet ACLs, device approval and key expiry to limit access.
4. Disable an old device immediately if you lose it.

Choose Tailscale when you want a private network; choose Cloudflare when you want a normal browser URL with an identity gate. Do not run both without a reason.

## Token handling

- The server token is effectively a password for the whole API.
- It lives in `data/server-token.txt` (mode `0600`) or in `JOBCOPILOT_TOKEN`.
- Never commit it, screenshot it, paste it into chat or put it in a URL.
- Do not store it in a shared browser or on a borrowed device. Use a private window.
- Rotate by deleting the token file (or changing the environment variable) and restarting the server.
- Never send the token to an agent or model. The agents do not need it.
- Treat every device that has it as fully trusted.

## Full-disk encryption

Turn this on **before** storing real data:

- Linux: LUKS (often enabled at install).
- macOS: FileVault.
- Windows: BitLocker.
- VPS: encrypted volume if the provider supports it, plus encrypted backups.

Encryption protects data when the disk is stolen or a snapshot leaks. It does not protect a running, unlocked machine. Use a strong login password, lock the screen, and enable auto-lock.

## Data minimization

The safest data is data you never stored.

- Do not enter Aadhaar, PAN, bank account, card, CVV, PIN, password or OTP. The app scans and redacts some patterns, but that is best-effort, not a guarantee.
- When a real application needs identity documents, handle them yourself in the official portal, outside this app.
- Store only what you need: job URL, status, a short note, ledger amounts, draft text.
- Remove personal details from pasted job descriptions and emails before saving them.
- Keep one canonical email and phone number, and nothing more.

## Ollama and local privacy

By default Ollama listens on `127.0.0.1:11434` and your prompts stay on your machine. A local model means your job descriptions, CV text and ledger notes are not sent to a model vendor.

- Do not expose the Ollama port to your LAN or the internet.
- If you change `ollama.base_url` to a remote or cloud model, prompts leave your machine. Make that choice deliberately.
- Local models can still be wrong. They do not know your facts unless you give them.
- Keep prompts and logs free of identity and banking data even when the model is local.

## What leaves the machine

By default, very little:

| Path | Data | Leaves the machine? |
|---|---|---|
| Ollama on `127.0.0.1` | Prompts and replies | No |
| Cloudflare Tunnel (if enabled) | Your traffic to the hostname | Yes, through Cloudflare |
| Tailscale (if enabled) | Encrypted traffic between your devices | Only to your own devices |
| IMAP (if configured) | Read-only email fetch | To your email provider |
| External model or web fetch | Whatever you send | Yes, to that service |

The app itself talks to local Ollama and, if you configure it, your email provider. Anything else is something you added. Review any integration before enabling it.

## Backups

- Back up `data/` (database, profile, packets) and any config you edited.
- Encrypt backups. An unencrypted backup defeats disk encryption.
- Prefer to exclude the token from backups, or store it separately.
- Follow 3-2-1: three copies, two media, one off-site.
- Test a restore on a spare directory. An untested backup is a hope.
- Stop the server, or use SQLite's backup command, so the database copy is consistent.
- Keep one backup before upgrades.

## Incident response

Stay calm. Rotate first, investigate second.

**If the token leaks:**
1. Delete `data/server-token.txt` or change `JOBCOPILOT_TOKEN`, then restart. The old token stops working.
2. Revoke Cloudflare Access sessions and any Tailscale device you do not recognize.
3. Read `data/audit.log` and the server output for unexpected requests.
4. Check the database and packets for changes you did not make.
5. If a real account was exposed, change its password and enable 2FA.

**If a document or identity number leaks** (Aadhaar, PAN, bank, card):
1. Remove it from the app, notes, drafts and logs.
2. Delete it from recent backups where you can.
3. Contact the bank or issuer to block or reissue the card or account if needed.
4. Monitor statements. Consider official reporting channels for identity theft.
5. Do not send more documents to the same party.

**If the laptop is lost or stolen:**
1. Revoke the Tailscale device and the Cloudflare Tunnel/Access sessions.
2. Rotate the token and any account passwords stored on it.
3. Use remote wipe if you set it up.
4. Disk encryption is what protects the data now.

**If a VPS is compromised:**
1. Isolate it (firewall, stop the service).
2. Take a snapshot for evidence if you care about the cause.
3. Rebuild from a clean image rather than cleaning in place.
4. Rotate every secret and restore a known-good backup.

Write down the time, what you saw and what you changed. It helps later.

## Hardening checklist

- [ ] Server binds `127.0.0.1` by default.
- [ ] Token file `0600`; data directory `0700`.
- [ ] Full-disk encryption enabled.
- [ ] No Aadhaar, PAN, bank, card or password data stored.
- [ ] Remote access only via Cloudflare Access or Tailscale, never a raw public port.
- [ ] Ollama port stays local.
- [ ] Encrypted, tested backups.
- [ ] OS and dependencies updated.
- [ ] Audit log reviewed occasionally.
- [ ] Token rotated after sharing a screen, a demo or a suspected leak.

## Honest limits

- Redaction and scam detection are heuristics, not guarantees.
- A local model can still hallucinate; verify every fact it writes.
- No setup is unbreakable. This guide reduces risk and speeds recovery.
- If you are unsure, choose the smaller exposure: keep it local, store less, and ask for help before exposing it.
