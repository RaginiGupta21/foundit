"""Deployment sanity checks: the cloud start command must be safe to run on every boot."""
import os
import sqlite3
from contextlib import closing
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_render_blueprint_is_valid_and_safe():
    svc = yaml.safe_load((ROOT / "render.yaml").read_text())["services"][0]
    assert svc["type"] == "web" and svc["runtime"] == "python" and svc["healthCheckPath"] == "/health"
    assert "requirements.txt" in svc["buildCommand"] and "requirements-dev" not in svc["buildCommand"]
    cmd = svc["startCommand"]
    assert "$PORT" in cmd and "--host 0.0.0.0" in cmd and "--workers 1" in cmd       # one worker: in-memory rate limiter + SQLite
    assert "--if-empty" in cmd and "--reset" not in cmd                                # must never wipe data on restart
    env = {e["key"]: e for e in svc["envVars"]}
    assert env["FOUNDIT_ADMIN_PASSWORD"].get("generateValue") is True                  # never ship the default password
    assert env["FOUNDIT_TRUST_PROXY"]["value"] == "1"


def test_seed_if_empty_is_idempotent_and_never_overwrites():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        env = {k: v for k, v in os.environ.items() if k != "FOUNDIT_DB_URL"}
        env["FOUNDIT_DATA_DIR"] = tmp
        run = lambda *a: subprocess.run([sys.executable, "scripts/seed_demo_db.py", *a], cwd=ROOT, env=env, capture_output=True, text=True, check=True)
        assert "Seeded" in run("--if-empty").stdout
        def count():                                                                    # close the file: Windows cannot delete an open one
            with closing(sqlite3.connect(Path(tmp) / "foundit.db")) as con:
                return con.execute("select count(*) from items").fetchone()[0]
        n = count()
        assert n > 50
        assert "skipping" in run("--if-empty").stdout and count() == n                # second boot leaves the data alone
