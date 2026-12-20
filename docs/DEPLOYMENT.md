# Deployment guide

FoundIt is one Python process (FastAPI) plus one SQLite file and an uploads folder. There are two realistic ways to put it online:

| | **A. Public demo on Render** | **B. Real pilot on a campus PC** |
|---|---|---|
| Best for | Portfolio link, showing the project to others | The actual community pilot |
| Cost | Free | Free |
| Setup time | About 10 minutes | About 30 minutes |
| Data survives restarts? | **No** (it resets and re-seeds demo data) | **Yes** |
| Always on? | Sleeps after ~15 min idle (first load takes 30-60 s) | Yes, if the PC stays on |
| HTTPS | Automatic | Cloudflare Tunnel (free) |

**Recommendation:** do A first so you have a link to share, then use B for the pilot with real users.

> Do not collect real personal data on the free Render demo: its disk is temporary and the site is public.

---

## A. Public demo on Render (free)

### What you need
- The project pushed to GitHub, with `render.yaml` in the repository root (it is already in the project).
- A free account at <https://render.com>. Sign up with your GitHub account.

### Steps
1. In Render, click **New +** → **Blueprint**.
2. Connect your GitHub account and choose the **`foundit`** repository. (For a private repo, allow Render to access it when asked.)
3. Render reads `render.yaml` and shows one web service called `foundit`. Click **Apply**.
4. Wait for the first build, about 3-5 minutes. In the logs you should see the dependencies install, then `Seeded 84 demo items`, then the server start.
5. Open the address Render shows, such as `https://foundit-xxxx.onrender.com`.
6. Find your admin password: **foundit → Environment → `FOUNDIT_ADMIN_PASSWORD`** (click the eye icon). Use it at `/admin.html`.

You can also use the **Deploy to Render** button once your repo is public:

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/RaginiGupta21/foundit)

### Check it works
- `/health` shows `{"status":"ok",...}`
- The home page loads with a demo banner and the welcome dialog
- `/guide.html#demo`: the 2-minute mission runs from start to finish
- `/admin.html` accepts your generated password and rejects `change-me`

### Manual setup (without the blueprint)
**New + → Web Service** → pick the repo, then:

| Field | Value |
|---|---|
| Runtime | Python 3 |
| Build command | `pip install -r requirements.txt` |
| Start command | `python scripts/seed_demo_db.py --if-empty && uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1` |
| Plan | Free |
| Health check path | `/health` |
| Environment | `PYTHON_VERSION=3.12.3`, `FOUNDIT_ADMIN_PASSWORD=<long random text>`, `FOUNDIT_TRUST_PROXY=1` |

### How it behaves on the free plan
- **Sleeps after about 15 minutes without visitors.** The next visit takes 30-60 seconds to wake it. Open the link yourself a minute before showing it to someone.
- **The disk is temporary.** Every restart or redeploy wipes the database and photos, and the start command loads the demo data again. This is what you want for a demo. `--if-empty` guarantees it never wipes data that exists.
- **Memory:** the server peaked at about 215 MB in testing (limit 512 MB).
- **Updating:** push to GitHub and Render redeploys automatically (`autoDeploy: true`).
- Free-tier limits change over time, so check Render's pricing page.

### Troubleshooting
| Symptom | Fix |
|---|---|
| Build fails with a Python or wheel error | Set `PYTHON_VERSION=3.12.3` in Environment |
| "Port scan timeout" or the service never goes live | The start command must use `--host 0.0.0.0 --port $PORT` |
| `ModuleNotFoundError: app` | The repo root must be the service's root directory (leave "Root Directory" empty) |
| Page takes a minute to load | The free service was asleep; wait and refresh |
| Data disappeared | Expected on the free plan (temporary disk) |
| Admin says 401 | Copy the password from Environment; it is not `change-me` |

---

## B. Real pilot on a campus PC (free, keeps your data)

Use an always-on computer: a lab PC, a mini-PC or a Raspberry Pi. The data stays on its disk, and Cloudflare Tunnel gives you free HTTPS without opening any router ports.

### 1. Install and configure (Windows PowerShell)
```powershell
git clone https://github.com/RaginiGupta21/foundit.git C:\foundit
cd C:\foundit
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

New-Item -ItemType Directory -Force C:\foundit-data | Out-Null
$env:FOUNDIT_DATA_DIR = "C:\foundit-data"
$env:FOUNDIT_ADMIN_PASSWORD = "choose-a-long-random-passphrase"
$env:FOUNDIT_TRUST_PROXY = "1"

# edit data\campus_zones.csv for your real campus places first (x, y in metres)
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```
Do **not** load demo data for a real pilot. If you tried the demo earlier, run `python scripts\clear_demo.py`.

Variables set with `$env:` last only for that window. To make them permanent use `setx FOUNDIT_ADMIN_PASSWORD "..."` (then open a new window).

### 2. Get HTTPS with Cloudflare Tunnel
```powershell
winget install --id Cloudflare.cloudflared
cloudflared tunnel --url http://localhost:8000
```
It prints an address like `https://something-random.trycloudflare.com`. That link works from any phone with HTTPS. It changes every time you restart the tunnel, so it is good for testing.

For a **stable address** (needed for posters and QR codes) you need a domain on a free Cloudflare account:
```powershell
cloudflared tunnel login
cloudflared tunnel create foundit
cloudflared tunnel route dns foundit foundit.yourdomain.com
```
Create the file `%USERPROFILE%\.cloudflared\config.yml`:
```yaml
tunnel: foundit
credentials-file: C:\Users\<you>\.cloudflared\<tunnel-id>.json
ingress:
  - hostname: foundit.yourdomain.com
    service: http://localhost:8000
  - service: http_status:404
```
Then `cloudflared tunnel run foundit`, or `cloudflared service install` to run it automatically. Cloudflare's instructions change occasionally, so follow their current "Create a tunnel" guide if a command differs.

*Campus Wi-Fi only (no internet exposure):* start uvicorn with `--host 0.0.0.0`, allow port 8000 in Windows Firewall, and share `http://<PC-IP>:8000`. It works, but without HTTPS, so some phone features are limited.

### 3. Keep it running after a reboot
- **Windows:** create `C:\foundit\start.bat`:
  ```bat
  @echo off
  cd /d C:\foundit
  set FOUNDIT_DATA_DIR=C:\foundit-data
  set FOUNDIT_ADMIN_PASSWORD=choose-a-long-random-passphrase
  set FOUNDIT_TRUST_PROXY=1
  call .venv\Scripts\activate.bat
  uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
  ```
  Then in **Task Scheduler** → *Create Task* → trigger *At startup* → action: run `start.bat` → tick "Run whether user is logged on or not". Do the same for `cloudflared`.
- **Linux / Raspberry Pi** (`/etc/systemd/system/foundit.service`):
  ```ini
  [Service]
  WorkingDirectory=/opt/foundit
  Environment=FOUNDIT_ADMIN_PASSWORD=change-me FOUNDIT_TRUST_PROXY=1 FOUNDIT_DATA_DIR=/var/lib/foundit
  ExecStart=/opt/foundit/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
  Restart=always
  [Install]
  WantedBy=multi-user.target
  ```

### 4. Back up every night
```powershell
python scripts\backup_db.py        # safe online backup into backups\ (keeps the last 14)
```
Schedule it daily in Task Scheduler (Linux cron: `0 2 * * * cd /opt/foundit && .venv/bin/python scripts/backup_db.py`). Also copy the `uploads` folder. Do a test restore once.

### 5. Launch checklist
- [ ] Non-default admin password, and demo data removed
- [ ] HTTPS link works on a real phone, including uploading a photo
- [ ] `data\campus_zones.csv` matches your real places
- [ ] Privacy notice and consent form adapted (`docs/PRIVACY_POLICY.md`, `docs/CONSENT_FORM.md`)
- [ ] Nightly backup scheduled, and a restore tested
- [ ] One named maintainer and an incident contact
- [ ] Posters with the QR code and the guide link (`/guide.html`)
- [ ] End-of-pilot date in the calendar for export and purge (Admin → *Anonymised export*)

---

## C. Other hosts (Railway, Fly.io, a VPS)

The same start command works anywhere: run `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`. For real data, mount a **persistent volume** and point `FOUNDIT_DATA_DIR` at it. Without one, the database is lost on each deploy. Always use **one worker**: the rate limiter is in memory and SQLite prefers a single writer.

---

## Settings reference

| Variable | Purpose | Default |
|---|---|---|
| `FOUNDIT_ADMIN_PASSWORD` | Admin console password | `change-me` (change it!) |
| `FOUNDIT_DATA_DIR` | Folder for `foundit.db` and `uploads/` | project folder |
| `FOUNDIT_TRUST_PROXY` | `1` when behind Render, Cloudflare or nginx, so rate limits use the real visitor IP | `0` |
| `FOUNDIT_RATE_LIMIT` | `0` turns rate limiting off (tests only) | `1` |
| `FOUNDIT_WEIGHTS_FILE` | JSON file with custom matching weights | none |

## Day-to-day operations
- **Health check:** `GET /health`
- **After changing matching weights:** edit `app/config.py` (or set `FOUNDIT_WEIGHTS_FILE`), restart, then Admin → *Recompute all matches*.
- **Expire old reports now:** Admin → *Expire old reports* (it also runs every 6 hours).
- **Remove demo and practice reports:** Admin → *Delete demo & practice data*.
- **Pilot results:** `python scripts/pilot_report.py`

## Security checklist
- [ ] Strong, unique admin password · [ ] HTTPS only · [ ] `foundit.db` and `uploads/` not world-readable
- [ ] Backups tested · [ ] Only one worker process · [ ] Keep dependencies updated (`pip install -U -r requirements.txt`, then run the tests)

## Scaling beyond a pilot
Move to PostgreSQL (change `FOUNDIT_DB_URL`; the models are portable), run matching in a background worker, cache the TF-IDF vectorizer, store photos in object storage, and replace the in-memory rate limiter with Redis.
