H = lambda tok: {"X-Manage-Token": tok}


def _setup(make_item):
    lost = make_item("lost", title="Black Samsung phone", description="cracked screen", reporter_contact="owner@x.com")
    found = make_item("found", title="Black Samsung phone", description="found near library")
    return lost, found


def test_full_flow_lost_matched_claimed_returned(client, make_item):
    lost, found = _setup(make_item)
    r = client.post("/api/claims", json={"found_id": found["id"], "answer": "mountain lake", "contact": "owner@x.com",
                                         "lost_id": lost["id"], "lost_token": lost["manage_token"]})
    assert r.status_code == 201
    claim = r.json()
    assert claim["status"] == "pending"
    cid, ctok = claim["id"], claim["claim_token"]
    assert client.get(f"/api/items/{found['id']}").json()["status"] == "claim_pending"

    # claimant cannot see finder contact yet
    c = client.get(f"/api/claims/{cid}", headers={"X-Claim-Token": ctok}).json()
    assert c["status"] == "pending" and "finder_contact" not in c
    # wrong / missing token
    assert client.get(f"/api/claims/{cid}").status_code == 403
    assert client.get(f"/api/claims/{cid}", headers={"X-Claim-Token": "nope"}).status_code == 403

    # finder sees claim + answer similarity; only finder can decide
    claims = client.get(f"/api/items/{found['id']}/claims", headers=H(found["manage_token"])).json()
    assert claims[0]["claimant_contact"] == "owner@x.com" and claims[0]["answer_similarity"] > 0.95
    assert client.get(f"/api/items/{found['id']}/claims").status_code == 403
    assert client.post(f"/api/claims/{cid}/decide", json={"decision": "approve"}, headers=H(lost["manage_token"])).status_code == 403
    assert client.post(f"/api/claims/{cid}/decide", json={"decision": "approve"}, headers=H(found["manage_token"])).json()["status"] == "approved"

    # contact revealed only now
    c = client.get(f"/api/claims/{cid}", headers={"X-Claim-Token": ctok}).json()
    assert c["status"] == "approved" and c["finder_contact"] == "Hostel A desk, ext 22"
    assert client.get(f"/api/items/{found['id']}").json()["status"] == "matched"
    assert client.get(f"/api/items/{lost['id']}").json()["status"] == "matched"

    # claimant confirms they got it back
    assert client.post(f"/api/claims/{cid}/received", headers={"X-Claim-Token": ctok}).json()["status"] == "approved"
    assert client.get(f"/api/items/{found['id']}").json()["status"] == "returned"
    assert client.get(f"/api/items/{lost['id']}").json()["status"] == "returned"
    # timeline records the journey
    to = [e["to"] for e in client.get(f"/api/items/{found['id']}/timeline").json()]
    assert to == ["open", "claim_pending", "matched", "returned"]


def test_reject_reopens_item(client, make_item):
    _, found = _setup(make_item)
    c = client.post("/api/claims", json={"found_id": found["id"], "answer": "no idea", "contact": "x@y.z"}).json()
    assert client.post(f"/api/claims/{c['id']}/decide", json={"decision": "reject"}, headers=H(found["manage_token"])).json()["status"] == "rejected"
    assert client.get(f"/api/items/{found['id']}").json()["status"] == "open"
    assert client.get(f"/api/claims/{c['id']}", headers={"X-Claim-Token": c["claim_token"]}).json().get("finder_contact") is None
    # cannot decide twice
    assert client.post(f"/api/claims/{c['id']}/decide", json={"decision": "approve"}, headers=H(found["manage_token"])).status_code == 409


def test_approving_one_claim_rejects_the_rest(client, make_item):
    _, found = _setup(make_item)
    a = client.post("/api/claims", json={"found_id": found["id"], "answer": "mountain lake", "contact": "a@a.aa"}).json()
    b = client.post("/api/claims", json={"found_id": found["id"], "answer": "beach", "contact": "b@b.bb"}).json()
    client.post(f"/api/claims/{a['id']}/decide", json={"decision": "approve"}, headers=H(found["manage_token"]))
    st = client.get(f"/api/claims/{b['id']}", headers={"X-Claim-Token": b["claim_token"]}).json()
    assert st["status"] == "rejected" and "finder_contact" not in st


def test_lost_link_only_with_valid_token_and_validation(client, make_item):
    lost, found = _setup(make_item)
    r = client.post("/api/claims", json={"found_id": found["id"], "answer": "x y", "contact": "a@a.aa",
                                         "lost_id": lost["id"], "lost_token": "forged"}).json()
    from app.db.database import SessionLocal
    from app.db.models import Claim
    with SessionLocal() as db:
        assert db.get(Claim, r["id"]).lost_id is None
    assert client.post("/api/claims", json={"found_id": lost["id"], "answer": "x y", "contact": "a@a.aa"}).status_code == 400   # can't claim a lost report
    assert client.post("/api/claims", json={"found_id": 9999, "answer": "x y", "contact": "a@a.aa"}).status_code == 404
    assert client.post("/api/claims", json={"found_id": found["id"], "answer": "x", "contact": "a"}).status_code == 400


def test_claim_cap_and_closed_item(client, make_item):
    _, found = _setup(make_item)
    codes = [client.post("/api/claims", json={"found_id": found["id"], "answer": f"guess {i}", "contact": f"c{i}@x.com"}).status_code for i in range(6)]
    assert codes[:5] == [201] * 5 and codes[5] == 429
    client.post(f"/api/items/{found['id']}/close", headers=H(found["manage_token"]))
    assert client.post("/api/claims", json={"found_id": found["id"], "answer": "mountain", "contact": "z@z.zz"}).status_code == 409


def test_owner_can_mark_returned_directly(client, make_item):
    _, found = _setup(make_item)
    c = client.post("/api/claims", json={"found_id": found["id"], "answer": "mountain lake", "contact": "a@a.aa"}).json()
    assert client.post(f"/api/items/{found['id']}/returned", headers=H(found["manage_token"])).status_code == 409   # not matched yet
    client.post(f"/api/claims/{c['id']}/decide", json={"decision": "approve"}, headers=H(found["manage_token"]))
    assert client.post(f"/api/items/{found['id']}/returned", headers=H(found["manage_token"])).json()["status"] == "returned"
