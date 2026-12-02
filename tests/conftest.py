"""Test isolation: every test gets a fresh temp database and upload folder."""
import io
import os
import shutil
import tempfile

_TMP = tempfile.mkdtemp(prefix="foundit_test_")
os.environ["FOUNDIT_DATA_DIR"] = _TMP
os.environ["FOUNDIT_RATE_LIMIT"] = "0"
os.environ["FOUNDIT_ADMIN_PASSWORD"] = "testpw"

import numpy as np                      # noqa: E402
import pytest                           # noqa: E402
from fastapi.testclient import TestClient   # noqa: E402
from PIL import Image                   # noqa: E402

from app import config                 # noqa: E402
from app.db.database import Base, SessionLocal, engine, init_db   # noqa: E402
from app.deps import reset_rate_limits  # noqa: E402
from app.main import app                # noqa: E402
from data.synthetic_seed import render_photo   # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    init_db()
    for f in config.UPLOAD_DIR.glob("*"):
        f.unlink()
    reset_rate_limits()
    yield


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


def photo_bytes(cat="Phone", color="black", seed=1, acc=0, style=0, aspect=1.0, fmt="JPEG"):
    img = render_photo(cat, "phone", color, acc, style, np.random.default_rng(seed), aspect=aspect)
    buf = io.BytesIO()
    img.save(buf, fmt)
    return buf.getvalue()


def base_form(kind="lost", **over):
    from datetime import date
    f = {"kind": kind, "title": "Black Samsung phone", "description": "Cracked screen, transparent case",
         "category": "Phone", "zone_id": "3", "event_date": date.today().isoformat(), "color": "black", "brand": "Samsung"}
    if kind == "found":
        f.update({"reporter_contact": "Hostel A desk, ext 22", "verification_question": "What is the wallpaper?",
                  "verification_answer": "mountain lake"})
    f.update(over)
    return f


@pytest.fixture
def make_item(client):
    def _make(kind="lost", image=None, **over):
        files = {"image": ("p.jpg", image, "image/jpeg")} if image else None
        r = client.post("/api/items", data=base_form(kind, **over), files=files)
        assert r.status_code == 201, r.text
        return r.json()
    return _make
