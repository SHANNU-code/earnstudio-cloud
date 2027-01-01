# Deploying Job Copilot

> **Archived reference (standalone Job Copilot).** The separate Job Copilot app was removed and folded into EarnStudio (`~/Desktop/EarnStudio`). It now runs on the same local server at `http://127.0.0.1:8765` (not 8091), shares the EarnStudio UI, stores its database/config/profile in `data/copilot/`, and adds six original AI Team agents + 7 core specialized agents + 25 passive-income agents. Paths, `run.sh`, the desktop shell and token-protected standalone API described below no longer apply.

## What you have now

- A local web app: `./run.sh` → <http://127.0.0.1:8091>
- A native desktop shell: `./run-app.sh` (GTK3 + WebKit2 + tray)
- A token-protected JSON API and a SQLite database
- A 24/7 advisory worker when the server runs
- A read-only **STORE** tab and `/store/` route serving the generated OMEGA AI
  Store preview from `../ai-store/site` (never private downloads/sources; not a
  payment processor)

## The important rule

Deploying an app to many websites does **not** create income. One working
product, real users and distribution create income. Start with one deployment.

## Option 1 - keep it local (recommended first)

```bash
cd /home/rs/Desktop/ksa/job-copilot
./run-app.sh
```

Your data stays on this PC. Back up `data/` regularly.

## Option 2 - private remote access (VPS + Cloudflare Tunnel)

Use this when you want to use the app from another device while the PC is off.

1. Rent a small VPS (or use a home mini-PC that stays on).
2. Install Docker.
3. Copy the project to the VPS.
4. Run:

```bash
cd job-copilot
cp deploy/.env.example deploy/.env
# edit deploy/.env and set a long random JOBCOPILOT_TOKEN
docker compose -f deploy/docker-compose.yml up -d --build
```

5. Put Cloudflare Access in front of the tunnel, or use Tailscale.
6. Never expose the raw port to the public internet.

See `deploy/README.md` for the full steps.

## Option 3 - app hosting (Render, Railway, Fly.io, etc.)

You can deploy the container, but check three things:

- **Persistent disk:** SQLite needs a persistent volume, or data disappears on
  restart.
- **HTTPS and auth:** keep `JOBCOPILOT_TOKEN` secret.
- **Sleep/free tier:** the 24/7 worker stops when the service sleeps.

Use the included `deploy/Dockerfile` and set:

```text
JOBCOPILOT_TOKEN=<long random secret>
```

## Option 4 - static landing page only

GitHub Pages, Netlify or Vercel can host a marketing page, but **not** the Python
API, SQLite database or agent worker. Do not upload your `data/` folder.

## GitHub

From a machine with Git installed:

```bash
cd /home/rs/Desktop/ksa/job-copilot
git init
git add .
git commit -m "Job Copilot MVP"
git branch -M main
git remote add origin https://github.com/<your-user>/<your-repo>.git
git push -u origin main
```

Before pushing:

- `data/` is ignored by `.gitignore`.
- Never commit `server-token.txt`, `.env`, certificates, API keys or customer
  data.
- Make the repository private unless you have reviewed every file.
- Enable 2FA on GitHub.

I cannot push for you because I do not have your GitHub login, and you should
not send me a password or token.

## Google Drive

Create a clean archive (no `data/`, no secrets):

```bash
cd /home/rs/Desktop/ksa/job-copilot
mkdir -p dist
python3 - <<'PY'
import zipfile
from pathlib import Path
root = Path('.')
out = Path('dist/job-copilot-clean.zip')
skip = {'.git', 'data', 'dist', '__pycache__', '.venv', 'venv', 'backups', 'tests'}
# keep tests out of the public archive; they are in the private source tree
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
    for p in sorted(root.rglob('*')):
        if not p.is_file():
            continue
        if any(part in skip for part in p.parts):
            continue
        if p.name in {'.env'} or p.suffix in {'.db', '.log', '.pyc'}:
            continue
        z.write(p, p.as_posix())
print(out.resolve())
PY
```

Upload `dist/job-copilot-clean.zip` to Google Drive yourself. I cannot access
your Drive account without your login, and you should not share it.

## Where to deploy: decision table

| Goal | Best option | Notes |
|---|---|---|
| Use it on this PC | `./run-app.sh` | simplest, most private |
| Use it from phone/laptop | VPS + Cloudflare Access or Tailscale | needs an always-on host |
| Public demo | Render/Railway/Fly + persistent disk | protect with a token |
| Marketing page | GitHub Pages/Netlify | static only |
| Code backup | private GitHub repo | no secrets |
| Document backup | Google Drive zip | no `data/` |

## Security checklist

- [ ] Long random `JOBCOPILOT_TOKEN`
- [ ] HTTPS only (Cloudflare/Tailscale/VPS proxy)
- [ ] 2FA on GitHub, Google and hosting accounts
- [ ] No `.env`, `data/` or tokens in Git
- [ ] Backups encrypted and tested
- [ ] Server not exposed on the raw public port
- [ ] Do not store Aadhaar, bank, card, CVV, PIN or passwords in the app
- [ ] Rotate any token that was ever pasted into a chat

## What I can do next

I can prepare the GitHub repository files, a Docker build, a Cloudflare Tunnel
config, or a static landing page. I cannot log into your GitHub or Google Drive
without your credentials - and you should not give them to me.
