"""Safe SQLite backup (works while the server is running). Cron/Task Scheduler friendly.

    python scripts/backup_db.py            -> backups/foundit-YYYYmmdd-HHMMSS.db (keeps last 14)
"""
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import config

src = Path(config.DATABASE_URL.replace("sqlite:///", ""))
dest_dir = config.DATA_DIR / "backups"
dest_dir.mkdir(exist_ok=True)
dest = dest_dir / f"foundit-{datetime.now():%Y%m%d-%H%M%S}.db"
with sqlite3.connect(src) as a, sqlite3.connect(dest) as b:
    a.backup(b)
for old in sorted(dest_dir.glob("foundit-*.db"))[:-14]:
    old.unlink()
print("backup written:", dest)
