from datetime import date, timedelta

from tests.conftest import photo_bytes

H = lambda it: {"X-Manage-Token": it["manage_token"]}


def test_true_match_ranks_first_with_explanations(client, make_item):
    lost = make_item("lost", image=photo_bytes("Phone", "black", seed=1), title="Black Samsung phone",
                     description="cracked screen transparent case", zone_id="3")
    wrong1 = make_item("found", title="Red leather wallet", category="Wallet", color="red", description="zip pocket", zone_id="9")
    wrong2 = make_item("found", title="Blue Milton bottle", category="Bottle", color="blue", brand="Milton", zone_id="14")
    right = make_item("found", image=photo_bytes("Phone", "black", seed=2), title="Black Samsung mobile",
                      description="screen is cracked, clear case", zone_id="4")
    m = client.get(f"/api/items/{lost['id']}/matches").json()["matches"]
    assert m and m[0]["other"]["id"] == right["id"]
    top = m[0]
    assert top["rank"] == 1 and top["confidence"] in ("high", "medium") and top["score_total"] > 0.6
    assert set(top["breakdown"]) == {"text", "image", "category", "location", "date"}
    assert top["breakdown"]["image"] is not None and top["breakdown"]["category"] == 1.0
    assert any("share" in r.lower() for r in top["reasons"]) and top["weights_used"]
    assert all(x["other"]["id"] != wrong1["id"] or x["score_total"] < top["score_total"] for x in m)


def test_match_is_symmetric_view_for_found_item(client, make_item):
    lost = make_item("lost", title="Silver keys with red tag", category="Keys", color="silver", description="red tag")
    found = make_item("found", title="Keys with red keychain", category="Keys", color="silver", description="red keychain tag")
    m = client.get(f"/api/items/{found['id']}/matches").json()["matches"]
    assert m[0]["other"]["id"] == lost["id"]


def test_missing_photo_drops_image_weight(client, make_item):
    a = make_item("lost", title="Black wallet", category="Wallet", color="black")
    make_item("found", title="Black wallet", category="Wallet", color="black")
    m = client.get(f"/api/items/{a['id']}/matches").json()["matches"][0]
    assert m["breakdown"]["image"] is None and "image" not in m["weights_used"]
    assert abs(sum(m["weights_used"].values()) - 1) < 0.01


def test_date_impossible_order_is_penalised(client, make_item):
    today = date.today()
    lost = make_item("lost", title="Black wallet", category="Wallet", color="black", event_date=today.isoformat())
    early = make_item("found", title="Black wallet", category="Wallet", color="black", event_date=(today - timedelta(days=20)).isoformat())
    ontime = make_item("found", title="Black wallet", category="Wallet", color="black", event_date=today.isoformat())
    m = {x["other"]["id"]: x for x in client.get(f"/api/items/{lost['id']}/matches").json()["matches"]}
    assert m[ontime["id"]]["breakdown"]["date"] == 1.0
    assert early["id"] not in m or m[early["id"]]["breakdown"]["date"] == 0.0
    assert m[ontime["id"]]["score_total"] > m.get(early["id"], {"score_total": 0})["score_total"]


def test_feedback_requires_token_of_a_party(client, make_item):
    lost = make_item("lost", title="Black wallet", category="Wallet", color="black")
    other = make_item("lost", title="Another lost thing", category="Bag")
    make_item("found", title="Black wallet", category="Wallet", color="black")
    mid = client.get(f"/api/items/{lost['id']}/matches").json()["matches"][0]["match_id"]
    url = f"/api/matches/{mid}/feedback"
    assert client.post(url, json={"feedback": "good"}).status_code == 403
    assert client.post(url, json={"feedback": "good"}, headers=H(other)).status_code == 403
    assert client.post(url, json={"feedback": "good"}, headers=H(lost)).json()["feedback"] == "good"
    assert client.get(f"/api/items/{lost['id']}/matches").json()["matches"][0]["feedback"] == "good"


def test_resolved_items_disappear_from_suggestions(client, make_item):
    lost = make_item("lost", title="Black wallet", category="Wallet", color="black")
    found = make_item("found", title="Black wallet", category="Wallet", color="black")
    assert client.get(f"/api/items/{lost['id']}/matches").json()["matches"]
    client.post(f"/api/items/{found['id']}/close", headers=H(found))
    assert client.get(f"/api/items/{lost['id']}/matches").json()["matches"] == []


def test_recompute_all_matches_incremental(client, make_item, db):
    from app.db.models import Match
    from app.services import match_service
    lost = make_item("lost", title="Black wallet", category="Wallet", color="black")
    make_item("found", title="Black wallet", category="Wallet", color="black")
    before = [(m.lost_id, m.found_id, round(m.score_total, 6)) for m in db.query(Match).all()]
    match_service.recompute_all(db)
    after = [(m.lost_id, m.found_id, round(m.score_total, 6)) for m in db.query(Match).all()]
    assert sorted(before) == sorted(after) and before
