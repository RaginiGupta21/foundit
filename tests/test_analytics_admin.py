from datetime import timedelta

H = lambda tok: {"X-Manage-Token": tok}
ADMIN = {"X-Admin-Password": "testpw"}


def _journey(client, make_item):
    lost = make_item("lost", title="Black Samsung phone", description="cracked screen")
    found = make_item("found", title="Black Samsung phone", description="found")
    c = client.post("/api/claims", json={"found_id": found["id"], "answer": "mountain lake", "contact": "a@a.aa",
                                         "lost_id": lost["id"], "lost_token": lost["manage_token"]}).json()
    client.post(f"/api/claims/{c['id']}/decide", json={"decision": "approve"}, headers=H(found["manage_token"]))
    client.post(f"/api/claims/{c['id']}/received", headers={"X-Claim-Token": c["claim_token"]})
    return lost, found


def test_summary_counts_and_hit_at_k(client, make_item):
    _journey(client, make_item)
    make_item("lost", title="Green bottle", category="Bottle")
    s = client.get("/api/analytics/summary").json()
    assert s["lost"] == 2 and s["found"] == 1 and s["returned"] == 2
    assert s["recovery_rate"] == 0.5 and s["claims_approved"] == 1 and s["claim_approval_rate"] == 1
    assert s["hit_at_1_confirmed"] == 1.0 and s["confirmed_with_rank_n"] == 1
    assert s["median_hours_to_return"] is not None and s["median_hours_to_return"] >= 0


def test_charts_endpoints(client, make_item):
    _journey(client, make_item)
    ts = client.get("/api/analytics/timeseries", params={"days": 14}).json()
    assert len(ts) == 14 and ts[-1]["lost"] == 1 and ts[-1]["found"] == 1 and ts[-1]["cumulative_lost"] == 1
    cats = client.get("/api/analytics/by-category").json()
    assert cats[0]["category"] == "Phone" and cats[0]["resolved"] == 2
    hs = client.get("/api/analytics/hotspots").json()
    assert hs[0]["total"] == 2 and "x" in hs[0]
    mq = client.get("/api/analytics/match-quality").json()
    assert len(mq["top_score_histogram"]) == 10


def test_analytics_on_empty_db(client):
    s = client.get("/api/analytics/summary").json()
    assert s["total_items"] == 0 and s["recovery_rate"] is None
    assert len(client.get("/api/analytics/timeseries").json()) == 60
    assert client.get("/api/analytics/by-category").json() == [] and client.get("/api/analytics/hotspots").json() == []


def test_feedback_form(client):
    assert client.post("/api/feedback", json={"rating": 5, "comment": "great"}).status_code == 201
    assert client.post("/api/feedback", json={"rating": 9}).status_code == 422
    assert client.get("/api/analytics/summary").json()["avg_rating"] == 5


def test_admin_requires_password(client):
    assert client.get("/api/admin/items").status_code == 401
    assert client.get("/api/admin/items", headers={"X-Admin-Password": "wrong"}).status_code == 401
    assert client.get("/api/admin/ping", headers=ADMIN).status_code == 200


def test_admin_view_never_leaks_contacts(client, make_item):
    make_item("found", reporter_contact="secret-phone-98765")
    r = client.get("/api/admin/items", headers=ADMIN)
    assert "secret-phone-98765" not in r.text and "mountain lake" not in r.text


def test_admin_moderation_flags_status_delete(client, make_item):
    it = make_item("lost")
    client.post(f"/api/items/{it['id']}/flag", json={"reason": "inappropriate text"})
    assert client.get("/api/admin/flags", headers=ADMIN).json()[0]["item_id"] == it["id"]
    assert client.get("/api/admin/items", params={"flagged_only": True}, headers=ADMIN).json()["total"] == 1
    assert client.post(f"/api/admin/items/{it['id']}/status", json={"status": "closed"}, headers=ADMIN).json()["status"] == "closed"
    assert client.delete(f"/api/admin/items/{it['id']}", headers=ADMIN).json()["deleted"]
    assert client.get(f"/api/items/{it['id']}").status_code == 404


def test_admin_export_is_anonymised(client, make_item):
    import io, zipfile
    _journey(client, make_item)
    r = client.get("/api/admin/export", headers=ADMIN)
    z = zipfile.ZipFile(io.BytesIO(r.content))
    assert {"items.csv", "matches.csv", "claims.csv", "status_events.csv", "feedback.csv"} <= set(z.namelist())
    blob = b" ".join(z.read(n) for n in z.namelist()).decode()
    for secret in ("a@a.aa", "mountain lake", "Hostel A desk", "manage_token", "contact"):
        assert secret not in blob


def test_expiry_and_purge(client, make_item, db):
    from app.db.models import Item, utcnow
    from app.services import privacy
    old = make_item("lost", title="Old thing")
    fresh = make_item("lost", title="Fresh thing")
    it = db.get(Item, old["id"])
    it.expires_at = utcnow() - timedelta(days=1)
    db.commit()
    assert privacy.expire_old_items(db) == 1
    assert client.get(f"/api/items/{old['id']}").json()["status"] == "expired"
    assert client.post("/api/admin/purge", headers=ADMIN).status_code == 400            # needs a criterion
    assert client.post("/api/admin/purge", params={"finished": True}, headers=ADMIN).json()["deleted"] == 1
    assert client.get(f"/api/items/{fresh['id']}").status_code == 200


def test_admin_recompute(client, make_item):
    make_item("lost", title="Black wallet", category="Wallet")
    make_item("found", title="Black wallet", category="Wallet")
    assert client.post("/api/admin/recompute", headers=ADMIN).json()["matches"] >= 1
