# Deployment

FoundIt is a single FastAPI process + one SQLite file + an uploads folder. Pick the option that matches your stage.

| Stage | Option | Pros / cons |
|---|---|---|
| Develop | `./run.sh` or `uvicorn app.main:app --reload` | fastest |
| **Pilot (recommended)** | A college/lab PC, mini-PC or Raspberry Pi **on the campus network** + **Cloudflare Tunnel** (free HTTPS) | persistent disk, full control, no cost; needs a machine that stays on |
| Public demo | Render / Railway / Hugging Face Spaces (Docker) free tier | easy, but free tiers often have **ephemeral disks** → the database and photos can vanish on restart; fine for a demo, not for the pilot unless you attach a persistent disk |

## 1. Production settings (any option)
```bash
export FOUNDIT_ADMIN_PASSWORD='a-long-random-passphrase'
export FOUNDIT_TRUST_PROXY=1            # when behind Cloudflare/nginx (rate limits use the real client IP)
export FOUNDIT_DATA_DIR=/var/lib/foundit  # database + uploads (keep on a persistent disk)
python scripts/clear_demo.py            # remove demo data
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
```
Use **one worker**: rate limiting is in-memory, and SQLite favours a single writer. This is plenty for a few hundred users.

## 2. Pilot on a campus PC with HTTPS (Cloudflare Tunnel)
Phone cameras and secure features need HTTPS.
1. Install `cloudflared` (free), then `cloudflared tunnel --url http://localhost:8000` for a quick temporary `https://….trycloudflare.com` address, or create a named tunnel with your own domain for a stable URL (put it on the posters/QR codes).
2. Keep the app running as a service (systemd on Linux, Task Scheduler / NSSM on Windows, or `docker compose up -d`).
3. Set `FOUNDIT_TRUST_PROXY=1`.

Example systemd unit (`/etc/systemd/system/foundit.service`):
```ini
[Service]
WorkingDirectory=/opt/foundit
Environment=FOUNDIT_ADMIN_PASSWORD=change-me FOUNDIT_TRUST_PROXY=1 FOUNDIT_DATA_DIR=/var/lib/foundit
ExecStart=/opt/foundit/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
Restart=always
[Install]
WantedBy=multi-user.target
```

## 3. Docker
```bash
cp .env.example .env     # set FOUNDIT_ADMIN_PASSWORD
docker compose up -d --build
```
Data lives in the `foundit-data` volume (`/data`). *The Dockerfile/compose file were written carefully but not executed in the environment where this project was built — test them once before relying on them.*

## 4. Backups and housekeeping
* `python scripts/backup_db.py` — safe online SQLite backup into `backups/` (keeps the last 14). Schedule nightly (cron: `0 2 * * * cd /opt/foundit && .venv/bin/python scripts/backup_db.py`). Also copy the `uploads/` folder.
* Expiry runs automatically every 6 h; Admin → "Expire old reports" runs it on demand.
* Health check: `GET /health`.
* Logs: uvicorn prints to stdout; capture with systemd/Docker.
* Updating the matching weights: edit `app/config.py` (or set `FOUNDIT_WEIGHTS_FILE`), restart, Admin → "Recompute all matches".

## 5. Hardening checklist
- [ ] Non-default admin password · [ ] HTTPS only · [ ] demo data removed · [ ] backups tested (restore once) · [ ] `uploads/` and `foundit.db` not world-readable · [ ] privacy notice + consent live · [ ] one named maintainer and an incident contact · [ ] end-of-pilot purge date in the calendar.

## 6. Scaling beyond a pilot
Move to PostgreSQL (change `FOUNDIT_DB_URL`; SQLAlchemy models are portable), run matching in a worker queue, cache the TF-IDF vectorizer, store photos in object storage, and replace the in-memory rate limiter with Redis.
