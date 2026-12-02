#!/usr/bin/env bash
# One-command launcher: venv + dependencies + (optional) demo data + server.
#   ./run.sh            -> with demo data   |   ./run.sh --empty  -> empty database
set -e
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
[ -d .venv ] || "$PY" -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -r requirements.txt
if [ ! -f foundit.db ] && [ "$1" != "--empty" ]; then
  echo "Loading demo data (flagged as demo; remove later with: python scripts/clear_demo.py)"
  python scripts/seed_demo_db.py >/dev/null
fi
echo
echo "  FoundIt is starting ->  http://127.0.0.1:8000   (Ctrl+C to stop)"
echo "  Admin password: ${FOUNDIT_ADMIN_PASSWORD:-change-me}"
echo
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
